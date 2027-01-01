"""Configurable missing-value checks that preserve source values."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import polars as pl

from ._frame import as_dataframe, require_columns, scalar_or_column_value, status_for, validate_severity


def check_missing_values(
    frame: pl.DataFrame | pl.LazyFrame,
    *,
    columns: Sequence[str] | None = None,
    missing_tokens: Mapping[str, Sequence[str] | str] | None = None,
    trim_tokens: bool = False,
    treat_empty_strings: bool = False,
    treat_whitespace_only: bool = False,
    max_missing_count: int | Mapping[str, int] | None = None,
    max_missing_percentage: float | Mapping[str, float] | None = None,
    severity: str = "warning",
) -> list[dict[str, Any]]:
    """Return one missingness result per selected column.

    missing_tokens is keyed by column; the '*' key applies to all columns.
    With trim_tokens=True, whitespace is trimmed only in a temporary
    comparison value. Original strings and the input frame are never changed.
    Without thresholds, any observed missing value is reported as a warning.
    Unknown missing_tokens columns raise ValueError instead of being silently
    ignored.
    """
    df = as_dataframe(frame)
    selected = list(columns) if columns is not None else list(df.columns)
    require_columns(df, selected)
    severity = validate_severity(severity)
    tokens_map = dict(missing_tokens or {})
    unknown_token_columns = [
        column for column in tokens_map if column != "*" and column not in df.columns
    ]
    if unknown_token_columns:
        raise ValueError(
            f"missing_tokens contains unknown column(s): {unknown_token_columns!r}"
        )
    results: list[dict[str, Any]] = []
    row_count = df.height

    for column in selected:
        configured = tokens_map.get(column, tokens_map.get("*", ()))
        if isinstance(configured, str):
            configured = [configured]
        token_set = set(configured or ())
        values = df.get_column(column).to_list()
        null_count = token_count = empty_count = whitespace_only_count = missing_count = 0

        for value in values:
            if value is None:
                null_count += 1
                missing_count += 1
                continue
            is_empty = isinstance(value, str) and value == ""
            is_whitespace = isinstance(value, str) and value != "" and value.strip() == ""
            comparison_value = value.strip() if trim_tokens and isinstance(value, str) else value
            is_token = comparison_value in token_set if isinstance(comparison_value, str) else False
            empty_count += int(is_empty)
            whitespace_only_count += int(is_whitespace)
            token_count += int(is_token)
            if ((is_empty and treat_empty_strings)
                    or (is_whitespace and treat_whitespace_only)
                    or is_token):
                missing_count += 1

        percentage = (100.0 * missing_count / row_count) if row_count else 0.0
        count_limit = scalar_or_column_value(max_missing_count, column)
        percentage_limit = scalar_or_column_value(max_missing_percentage, column)
        if count_limit is not None and count_limit < 0:
            raise ValueError("max_missing_count values must be non-negative")
        if percentage_limit is not None and not 0 <= percentage_limit <= 100:
            raise ValueError("max_missing_percentage values must be between 0 and 100")
        if count_limit is None and percentage_limit is None:
            violated = missing_count > 0
        else:
            violated = ((count_limit is not None and missing_count > count_limit)
                        or (percentage_limit is not None and percentage > percentage_limit))

        results.append({
            "rule_id": "missing_values",
            "column": column,
            "status": status_for(violated, severity),
            "severity": severity,
            "count": missing_count,
            "row_count": row_count,
            "percentage": round(percentage, 6),
            "details": {
                "null_count": null_count,
                "missing_token_count": token_count,
                "empty_string_count": empty_count,
                "whitespace_only_count": whitespace_only_count,
                "max_missing_count": count_limit,
                "max_missing_percentage": percentage_limit,
                "trim_tokens_for_comparison_only": trim_tokens,
            },
            "message": f"Column '{column}' contains {missing_count} configured missing value(s) out of {row_count} row(s).",
        })
    return results
