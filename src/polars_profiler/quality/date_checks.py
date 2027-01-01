"""Explicit-format date parsing and optional date-range checks."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, time
from typing import Any

import polars as pl

from ._frame import as_dataframe, require_columns, status_for, validate_severity


def _normalise_formats(value: str | Sequence[str]) -> tuple[str, ...]:
    return (value,) if isinstance(value, str) else tuple(value)


def _parse_date(value: Any, formats: tuple[str, ...]) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    for fmt in formats:
        try:
            return datetime.strptime(candidate, fmt)
        except ValueError:
            continue
    return None


def _parse_bound(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"Date range bounds must be ISO-8601 strings or date objects: {value!r}") from exc
    raise TypeError("Date range bounds must be strings, date, datetime, or None")


def check_date_values(
    frame: pl.DataFrame | pl.LazyFrame,
    *,
    date_columns: Mapping[str, str | Sequence[str]],
    min_dates: Mapping[str, str | date | datetime] | None = None,
    max_dates: Mapping[str, str | date | datetime] | None = None,
    severity: str = "warning",
) -> list[dict[str, Any]]:
    """Check parseability and optional inclusive ranges for configured columns.

    Null, empty, and whitespace-only values are ignored here and should be
    handled by the missing-value check. Original values are not overwritten.
    Unknown range-bound columns raise ValueError rather than being silently
    ignored.
    """
    df = as_dataframe(frame)
    severity = validate_severity(severity)
    require_columns(df, list(date_columns))
    min_dates = dict(min_dates or {})
    max_dates = dict(max_dates or {})
    for option_name, bounds in (("min_dates", min_dates), ("max_dates", max_dates)):
        unknown_columns = [column for column in bounds if column not in df.columns]
        if unknown_columns:
            raise ValueError(
                f"{option_name} contains unknown column(s): {unknown_columns!r}"
            )
    results: list[dict[str, Any]] = []

    for column, format_spec in date_columns.items():
        formats = _normalise_formats(format_spec)
        if not formats:
            raise ValueError(f"At least one date format is required for {column!r}")
        minimum = _parse_bound(min_dates.get(column))
        maximum = _parse_bound(max_dates.get(column))
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError(f"min_dates[{column!r}] cannot be later than max_dates[{column!r}]")

        missing_count = invalid_count = out_of_range_count = 0
        for value in df.get_column(column).to_list():
            if value is None or (isinstance(value, str) and value.strip() == ""):
                missing_count += 1
                continue
            parsed = _parse_date(value, formats)
            if parsed is None:
                invalid_count += 1
                continue
            if (minimum is not None and parsed < minimum) or (maximum is not None and parsed > maximum):
                out_of_range_count += 1

        violation_count = invalid_count + out_of_range_count
        results.append({
            "rule_id": "date_validity",
            "column": column,
            "status": status_for(violation_count > 0, severity),
            "severity": severity,
            "count": violation_count,
            "row_count": df.height,
            "details": {
                "invalid_date_count": invalid_count,
                "out_of_range_count": out_of_range_count,
                "missing_or_blank_count_ignored": missing_count,
                "accepted_formats": list(formats),
                "minimum": minimum.isoformat() if minimum else None,
                "maximum": maximum.isoformat() if maximum else None,
            },
            "message": f"Column '{column}' has {invalid_count} unparsable date value(s) and {out_of_range_count} value(s) outside the configured range.",
        })
    return results
