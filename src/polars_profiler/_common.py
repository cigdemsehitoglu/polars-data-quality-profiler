"""Helpers shared by the profiling modules."""
from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date, time, timedelta
from typing import Any, NamedTuple

import polars as pl

Frame = pl.DataFrame | pl.LazyFrame


def json_safe(value: Any) -> Any:
    """Convert a value to something ``json.dumps(..., allow_nan=False)`` accepts.

    NaN and infinity become ``None``, temporal values become ISO 8601 strings,
    durations become seconds and bytes become hexadecimal text. Anything else, such
    as a decimal, a path or a Polars dtype, becomes ``str(value)``.
    """
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex()
    if isinstance(value, pl.Series):
        return [json_safe(item) for item in value.to_list()]
    if isinstance(value, Mapping):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return str(value)


def percentage(part: int, whole: int) -> float | None:
    """Return ``part`` as a 0-100 percentage of ``whole``, or None if undefined."""
    return round(100 * part / whole, 4) if whole else None


def dtype_category(dtype: pl.DataType) -> str:
    """Group a Polars dtype into a small, stable set of names."""
    if dtype.is_numeric():
        return "numeric"
    if dtype.is_temporal():
        return "temporal"
    if dtype == pl.Boolean:
        return "boolean"
    if dtype in (pl.String, pl.Categorical, pl.Enum):
        return "text"
    if dtype.is_nested():
        return "nested"
    if dtype == pl.Null:
        return "null"
    return "other"


def dataset_shape(row_count: int, column_count: int) -> dict[str, int]:
    """Return the ``dataset`` block that every profiling result starts with."""
    return {"row_count": int(row_count), "column_count": column_count}


def require_frame(frame: Any) -> None:
    if not isinstance(frame, (pl.DataFrame, pl.LazyFrame)):
        raise TypeError(
            f"frame must be a polars DataFrame or LazyFrame, got {type(frame).__name__}"
        )


class Column(NamedTuple):
    """One column of a frame returned by ``with_safe_names``."""

    key: str  # c0, c1, ...: the name to use in queries
    name: str  # the name in the caller's frame
    dtype: pl.DataType
    category: str


def value_frequencies(lazy: pl.LazyFrame, column: Column) -> pl.LazyFrame:
    """Count non-null values, breaking frequency ties by ascending value."""
    source = pl.col(column.key)
    if column.category == "text":
        source = source.cast(pl.String)  # sort categoricals by text, not by code
    return (
        lazy.select(source.alias("value"))
        .drop_nulls()
        .group_by("value").len(name="count")
        .sort(["count", "value"], descending=[True, False])
    )


def with_safe_names(frame: Frame) -> tuple[pl.LazyFrame, list[Column]]:
    """Return a lazy view with columns named c0, c1, ... and a description of each.

    ``pl.col`` treats names such as ``*`` and ``^a$`` as patterns. Internal names
    avoid that. The caller's frame is not changed.
    """
    lazy = frame.lazy()
    columns = [
        Column(f"c{i}", name, dtype, dtype_category(dtype))
        for i, (name, dtype) in enumerate(lazy.collect_schema().items())
    ]
    return lazy.rename({column.name: column.key for column in columns}), columns
