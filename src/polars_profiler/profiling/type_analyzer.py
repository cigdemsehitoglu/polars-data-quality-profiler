"""Type inference and suspicious mixed-value analysis.

Text columns are the interesting case: a reader falls back to text when values do
not fit a narrower type. Each distinct text value is put into exactly one pattern
(blank, integer, decimal, boolean word, ISO date, other date, or text), and the
mix of patterns decides which observations are reported.
"""
from __future__ import annotations

import re
from typing import Any

import polars as pl

from .._common import (
    Column,
    Frame,
    dataset_shape,
    percentage,
    require_frame,
    with_safe_names,
)

MAX_EXAMPLES = 5

_TIME = r"([ T]\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?"
_INTEGER = r"^[+-]?\d+$"
_DECIMAL = r"^[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?$"
_ISO_DATE = rf"^\d{{4}}-\d{{1,2}}-\d{{1,2}}{_TIME}$"
_OTHER_DATE = rf"^(\d{{4}}/\d{{1,2}}/\d{{1,2}}|\d{{1,2}}[-/.]\d{{1,2}}[-/.]\d{{2,4}}){_TIME}$"
_LEADING_ZERO = r"^[+-]?0\d+$"

_BOOLEAN_STYLES = {
    "true/false": ("true", "false"),
    "yes/no": ("yes", "no"),
    "t/f": ("t", "f"),
    "y/n": ("y", "n"),
    "1/0": ("1", "0"),  # matches the integer pattern first; see _boolean_styles
}
_BOOLEAN_WORDS = [word for pair in _BOOLEAN_STYLES.values() for word in pair]
_MISSING_MARKERS = ["?", "-", "--", "n/a", "na", "nan", "null", "none", "unknown", "missing"]
_DELIMITERS = {";": "semicolon", "\t": "tab", "|": "pipe", ",": "comma"}
_PATTERNS = ("blank", "integer", "decimal", "boolean", "iso_date", "other_date", "text")


def analyze_types(
    frame: Frame,
    *,
    sample_size: int | None = None,
) -> dict[str, Any]:
    """Report type observations and suspicious patterns without changing the data.

    By default every row is analysed. With ``sample_size``, at most that many
    evenly spaced rows are used, so the result is repeatable and covers the whole
    file, but rare values can be missed. All counts and percentages then describe
    the sample. ``scan`` in the result says which was done.

    Observations are evidence, not verdicts: each has a ``code``, a ``message``, a
    ``count`` with its ``percentage``, and up to five example values.
    A LazyFrame is executed by this function.
    """
    require_frame(frame)
    if sample_size is not None and (type(sample_size) is not int or sample_size < 1):
        raise ValueError(f"sample_size must be a positive integer or None, got {sample_size!r}")

    lazy, columns = with_safe_names(frame)
    total_rows = lazy.select(pl.len()).collect().item()
    sampled = sample_size is not None and sample_size < total_rows
    if sampled:
        lazy = lazy.gather_every(-(-total_rows // sample_size))  # rounds up

    text_columns = [column for column in columns if column.category == "text"]
    totals, *distinct = pl.collect_all(
        [
            lazy.select(_totals(columns)),
            *(_distinct_text(lazy, column) for column in text_columns),
        ]
    )
    totals = totals.row(0, named=True)
    distinct = {column.key: values for column, values in zip(text_columns, distinct)}

    profiles = []
    for column in columns:
        apparent_type, patterns, observations = _analyze_column(column, totals, distinct)
        profiles.append(
            {
                "name": column.name,
                "dtype": str(column.dtype),
                "category": column.category,
                "apparent_type": apparent_type,
                "values_analyzed": totals[column.key]["non_null"],
                "value_patterns": patterns,
                "observations": observations,
            }
        )

    return {
        "dataset": dataset_shape(total_rows, len(columns)),
        "scan": {
            "mode": "sample" if sampled else "full",
            "sample_size": sample_size,
            "rows_analyzed": totals["rows"],
        },
        "observations": _frame_observations(columns, totals, distinct),
        "columns": profiles,
    }


def _totals(columns: list[Column]) -> list[pl.Expr]:
    """Return the row count, the all-null row count and one struct for each column."""
    expressions = [pl.len().alias("rows")]
    for column in columns:
        source = pl.col(column.key)
        counts = {"non_null": source.count()}
        if column.dtype.is_float():
            # NaN and infinity count as fractional: such a column cannot be integer.
            whole = source.is_finite() & (source == source.floor())
            counts["fractional"] = (~whole).sum()
        expressions.append(pl.struct(**counts).alias(column.key))
    if columns:
        all_null = pl.all_horizontal(pl.col(column.key).is_null() for column in columns)
        expressions.append(all_null.sum().alias("all_null_rows"))
    return expressions


def _analyze_column(
    column: Column, totals: dict[str, Any], distinct: dict[str, pl.DataFrame]
) -> tuple[str, dict[str, int] | None, list[dict[str, Any]]]:
    """Return the apparent type, the pattern counts (text only) and the observations."""
    rows = totals["rows"]
    non_null = totals[column.key]["non_null"]
    if rows and not non_null:
        return "null", None, []
    if column.category == "text":
        return _analyze_text(distinct[column.key], non_null)
    observations = []
    if non_null and totals[column.key].get("fractional") == 0:
        observations.append(
            _observation(
                "whole_number_floats",
                "Float column holds only whole numbers; it may be an integer "
                "column that was read as float, for example because of nulls.",
                non_null,
                non_null,
            )
        )
    return column.category, None, observations


def _distinct_text(lazy: pl.LazyFrame, column: Column) -> pl.LazyFrame:
    """Return each distinct value with its count, stripped form and pattern."""
    stripped = pl.col("stripped")
    # The first match wins: integers also match _DECIMAL.
    pattern = (
        pl.when(stripped == "").then(pl.lit("blank"))
        .when(stripped.str.contains(_INTEGER)).then(pl.lit("integer"))
        .when(stripped.str.contains(_DECIMAL)).then(pl.lit("decimal"))
        .when(stripped.str.to_lowercase().is_in(_BOOLEAN_WORDS)).then(pl.lit("boolean"))
        .when(stripped.str.contains(_ISO_DATE)).then(pl.lit("iso_date"))
        .when(stripped.str.contains(_OTHER_DATE)).then(pl.lit("other_date"))
        .otherwise(pl.lit("text"))
    )
    return (
        lazy.select(pl.col(column.key).cast(pl.String).alias("value"))
        .drop_nulls()
        .group_by("value")
        .agg(pl.len().alias("count"))
        .with_columns(pl.col("value").str.strip_chars().alias("stripped"))
        .with_columns(pattern.alias("pattern"))
        .sort(["count", "value"], descending=[True, False])
    )


def _analyze_text(
    distinct: pl.DataFrame, non_null: int
) -> tuple[str, dict[str, int], list[dict[str, Any]]]:
    counts = dict(distinct.group_by("pattern").agg(pl.col("count").sum()).iter_rows())
    patterns = {name: counts.get(name, 0) for name in _PATTERNS}
    filled = non_null - patterns["blank"]
    numeric = patterns["integer"] + patterns["decimal"]
    dates = patterns["iso_date"] + patterns["other_date"]
    boolean_styles = _boolean_styles(distinct, filled)

    pattern, stripped = pl.col("pattern"), pl.col("stripped")
    is_filled = pattern != "blank"
    is_numeric = pattern.is_in(["integer", "decimal"])
    is_date = pattern.is_in(["iso_date", "other_date"])
    observations = []

    def observe(code: str, message: str, matching: pl.Expr) -> None:
        """Add an observation if any value matches."""
        rows = distinct.filter(matching)
        if rows.height:
            observations.append(
                _observation(code, message, rows["count"].sum(), non_null, rows["value"])
            )

    # What the column as a whole looks like.
    if not filled:
        apparent_type = "blank"
    elif boolean_styles:
        apparent_type = "boolean"
        observe(
            "boolean_stored_as_text",
            "Every non-blank value looks like a boolean, but the column is text.",
            is_filled,
        )
        if len(boolean_styles) > 1:
            observe(
                "mixed_boolean_representations",
                f"Booleans are written in several ways: {', '.join(boolean_styles)}.",
                is_filled,
            )
    elif numeric == filled:
        apparent_type = "decimal" if patterns["decimal"] else "integer"
        observe(
            "numeric_stored_as_text",
            "Every non-blank value looks numeric, but the column is text.",
            is_numeric,
        )
    elif dates == filled:
        apparent_type = "date"
        observe(
            "date_stored_as_text",
            "Every non-blank value looks like a date, but the column is text.",
            is_date,
        )
    elif numeric or dates:
        apparent_type = "mixed"
        # Report whichever side is smaller: those are the values that stand out.
        for code, label, count, matching in (
            ("mixed_numeric_and_text", "numbers", numeric, is_numeric),
            ("mixed_date_and_text", "dates", dates, is_date),
        ):
            if count > filled / 2:
                message = f"Some non-blank values do not look like {label}, but most do."
                observe(code, message, is_filled & ~matching)
            elif count == filled / 2:
                observe(code, f"Half of the non-blank values look like {label}.", matching)
            else:
                message = f"Some non-blank values look like {label}, but most do not."
                observe(code, message, matching)
    else:
        apparent_type = "text"

    # Details that are worth knowing whatever the column looks like.
    if patterns["iso_date"] and patterns["other_date"]:
        observe(
            "mixed_date_formats",
            "Some dates are ISO 8601 (YYYY-MM-DD); the examples use another format.",
            pattern == "other_date",
        )
    if numeric == filled:
        observe(
            "leading_zeros",
            "Numeric-looking values have leading zeros, which a numeric cast would lose.",
            stripped.str.contains(_LEADING_ZERO),
        )
    observe(
        "surrounding_whitespace",
        "Values have leading or trailing whitespace.",
        is_filled & (pl.col("value") != stripped),
    )
    observe(
        "placeholder_tokens",
        "Values match common missing-value markers. They are not treated as null.",
        stripped.str.to_lowercase().is_in(_MISSING_MARKERS),
    )
    return apparent_type, patterns, observations


def _boolean_styles(distinct: pl.DataFrame, filled: int) -> list[str]:
    """Return the boolean styles a column uses, or [] if it is not a boolean column.

    1 and 0 alone are numbers; they only count next to boolean words. One repeated
    word is not enough either: a column of only "F" may be a code.
    """
    words = distinct.select(pl.col("stripped").str.to_lowercase(), "count").filter(
        pl.col("stripped").is_in(_BOOLEAN_WORDS)
    )
    used = set(words["stripped"])
    styles = [style for style, pair in _BOOLEAN_STYLES.items() if used & set(pair)]
    is_boolean = words["count"].sum() == filled and len(used) > 1 and styles != ["1/0"]
    return styles if is_boolean else []


def _frame_observations(
    columns: list[Column], totals: dict[str, Any], distinct: dict[str, pl.DataFrame]
) -> list[dict[str, Any]]:
    observations = []
    if totals.get("all_null_rows"):
        observations.append(
            _observation(
                "all_null_rows",
                "Rows are null in every column; blank lines in the file cause this.",
                totals["all_null_rows"],
                totals["rows"],
            )
        )
    if len(columns) == 1 and columns[0].category == "text":
        values = distinct[columns[0].key]
        for delimiter, label in _DELIMITERS.items():
            hits = values.filter(pl.col("value").str.contains(delimiter, literal=True))
            if delimiter in columns[0].name and hits.height:
                observations.append(
                    _observation(
                        "possible_wrong_delimiter",
                        f"The only column has a {label} in its name and values; "
                        "the file may use that as its delimiter.",
                        hits["count"].sum(),
                        totals["rows"],
                        hits["value"],
                    )
                )
                break
    numeric_names = [column.name for column in columns if re.match(_DECIMAL, column.name.strip())]
    if numeric_names:
        observations.append(
            _observation(
                "possible_missing_header",
                "Some column names are numbers; the first data row may have been "
                "read as the header.",
                len(numeric_names),
                len(columns),
                numeric_names,
            )
        )
    return observations


def _observation(
    code: str, message: str, count: int, whole: int, examples: pl.Series | list[str] | None = None
) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "count": count,
        "percentage": percentage(count, whole),
        "examples": [] if examples is None else list(examples[:MAX_EXAMPLES]),
    }
