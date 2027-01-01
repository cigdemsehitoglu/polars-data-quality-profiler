"""Per-column descriptive statistics profiler."""
from __future__ import annotations

import math
from typing import Any

import polars as pl

from .._common import (
    Column,
    Frame,
    dataset_shape,
    json_safe,
    percentage,
    require_frame,
    with_safe_names,
)

MAX_TOP_N = 1000
TICKS_PER_SECOND = {"ms": 1_000, "us": 1_000_000, "ns": 1_000_000_000}


def profile_statistics(
    frame: Frame,
    *,
    quantiles: tuple[float, ...] = (0.25, 0.50, 0.75),
    top_n: int = 10,
) -> dict[str, Any]:
    """Return JSON-safe null, unique, numeric, temporal and categorical summaries.

    Each column's ``statistics`` depends on its ``category``: numeric and temporal
    columns get a value range, text and boolean columns get their top values, and
    for other categories it is empty.

    Conventions:

    - Percentages run from 0 to 100, and are None when the denominator is 0.
    - ``unique_count`` ignores nulls. It is None for dtypes Polars cannot compare.
    - Numeric summaries cover finite values only. NaN and infinite values are
      counted separately, so they cannot turn every statistic into null.
    - ``std`` is the sample standard deviation (ddof=1). Quantiles interpolate
      linearly.
    - Dates and times are ISO 8601 text at the column's own precision. Durations
      are seconds, rounded to the nearest float.
    - Top values are ordered by count, then by value. Their percentage is a share
      of the non-null values.

    ``quantiles`` may be empty. ``top_n`` must be between 1 and 1000.
    A LazyFrame is executed by this function.
    """
    require_frame(frame)
    quantiles = _check_quantiles(quantiles)
    if type(top_n) is not int or not 1 <= top_n <= MAX_TOP_N:
        raise ValueError(f"top_n must be an integer from 1 to {MAX_TOP_N}, got {top_n!r}")

    lazy, columns = with_safe_names(frame)
    listed = [column for column in columns if column.category in ("text", "boolean")]
    metrics = [pl.len().alias("rows"), *(_metrics(column, quantiles) for column in columns)]
    top_queries = [_top_values(lazy, column, top_n) for column in listed]
    if isinstance(frame, pl.DataFrame):
        # Polars 2 runs lazy queries on its streaming engine, which takes seconds for
        # hundreds of numeric columns. DataFrame.select uses the in-memory engine.
        totals = lazy.collect().select(metrics)
        top_values = pl.collect_all(top_queries)
    else:
        totals, *top_values = pl.collect_all([lazy.select(metrics), *top_queries])
    totals = totals.row(0, named=True)
    top_values = {column.key: top for column, top in zip(listed, top_values)}
    row_count = totals["rows"]

    profiles = []
    for column in columns:
        # Whatever is left after these two are taken out is specific to the category.
        summary = totals[column.key]
        null_count = summary.pop("null_count")
        unique_count = summary.pop("unique_count", None)
        if unique_count is None:
            unique_count = _unique_count(lazy, column)
        non_null_count = row_count - null_count

        if column.category == "numeric":
            summary["quantiles"] = {str(q): summary.pop(f"q{q}") for q in quantiles}
        elif column.dtype == pl.Duration:
            # Divide Python integers: Polars would round the ticks to floats first.
            scale = TICKS_PER_SECOND[column.dtype.time_unit]
            summary = {
                key: None if ticks is None else ticks / scale
                for key, ticks in summary.items()
            }
        elif column.category in ("text", "boolean"):
            top = top_values[column.key]
            summary = {
                "top_values": [
                    {
                        "value": value,
                        "count": count,
                        "percentage": percentage(count, non_null_count),
                    }
                    for value, count in top.iter_rows()
                ],
                "is_truncated": unique_count > top.height,
            }
        profiles.append(
            {
                "name": column.name,
                "dtype": str(column.dtype),
                "category": column.category,
                "null_count": null_count,
                "null_percentage": percentage(null_count, row_count),
                "non_null_count": non_null_count,
                "unique_count": unique_count,
                "statistics": json_safe(summary),
            }
        )

    return {
        "dataset": dataset_shape(row_count, len(columns)),
        "settings": {"quantiles": list(quantiles), "top_n": top_n},
        "columns": profiles,
    }


def _check_quantiles(quantiles: Any) -> tuple[float, ...]:
    if isinstance(quantiles, (str, bytes)):
        raise ValueError("quantiles must be a sequence of numbers from 0 to 1")
    checked = []
    for q in quantiles:
        if isinstance(q, bool) or not isinstance(q, (int, float)) or not (
            math.isfinite(q) and 0 <= q <= 1
        ):
            raise ValueError(f"quantiles must be numbers from 0 to 1, got {q!r}")
        checked.append(float(q))
    return tuple(dict.fromkeys(checked))


def _metrics(column: Column, quantiles: tuple[float, ...]) -> pl.Expr:
    """Return one struct with the column's counts and its category's statistics.

    Field names and their order are those of the output, except for the quantiles,
    which profile_statistics puts in their place. It also converts duration bounds
    from ticks to seconds.
    """
    source = pl.col(column.key)
    metrics = {"null_count": source.null_count()}
    if column.category not in ("nested", "other"):  # these are counted by _unique_count
        metrics["unique_count"] = source.drop_nulls().n_unique()

    if column.category == "numeric":
        finite = source
        nan_count = infinite_count = pl.lit(0)
        if column.dtype.is_float():
            finite = source.filter(source.is_finite())
            nan_count = source.is_nan().sum()
            infinite_count = source.is_infinite().sum()
        elif column.dtype.is_decimal():
            finite = source.cast(pl.Float64)
        metrics |= {
            "nan_count": nan_count,
            "infinite_count": infinite_count,
            "min": finite.min(),
            "max": finite.max(),
            "mean": finite.mean(),
            "median": finite.median(),
            "std": finite.std(),
        }
        for q in quantiles:
            metrics[f"q{q}"] = finite.quantile(q, interpolation="linear")
    elif column.category == "temporal":
        metrics["min"] = _temporal_bound(source.min(), column.dtype)
        metrics["max"] = _temporal_bound(source.max(), column.dtype)
    return pl.struct(**metrics).alias(column.key)


def _temporal_bound(bound: pl.Expr, dtype: pl.DataType) -> pl.Expr:
    """Convert a bound to integer ticks or ISO 8601 text before it leaves Polars.

    Python's temporal types have no nanoseconds and a smaller range.
    """
    if dtype == pl.Duration:
        return bound.to_physical()
    if dtype != pl.Datetime:
        return bound.dt.to_string("iso")
    if dtype.time_zone is None:
        return bound.dt.to_string("%Y-%m-%dT%H:%M:%S%.f")
    # Historical offsets can have seconds (+05:53:28). Drop them only when zero.
    return bound.dt.to_string("%Y-%m-%dT%H:%M:%S%.f%::z").str.replace(":00$", "")


def _top_values(lazy: pl.LazyFrame, column: Column, top_n: int) -> pl.LazyFrame:
    source = pl.col(column.key)
    if column.category == "text":
        source = source.cast(pl.String)  # sort categoricals by text, not by code
    return (
        lazy.select(source.alias("value"))
        .drop_nulls()
        .group_by("value")
        .agg(pl.len().alias("count"))
        .sort(["count", "value"], descending=[True, False])
        .head(top_n)
    )


def _unique_count(lazy: pl.LazyFrame, column: Column) -> int | None:
    """Count distinct nested values, or return None where Polars cannot."""
    try:
        return lazy.select(pl.col(column.key).drop_nulls().n_unique()).collect().item()
    except pl.exceptions.PolarsError:
        return None
