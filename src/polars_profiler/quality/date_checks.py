"""Explicit-format date parsing and optional date-range checks."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

import polars as pl

from ._frame import as_dataframe, require_columns, status_for, validate_severity

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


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


def _is_timezone_aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


def _apply_column_timezone(
    bound: datetime | None, column_timezone: Any
) -> datetime | None:
    """Interpret a naive bound in the timezone used by an aware date column."""
    if bound is None or _is_timezone_aware(bound):
        return bound
    return bound.replace(tzinfo=column_timezone)


def _comparable(value: datetime) -> datetime | timedelta:
    """Return aware datetimes as elapsed time from the UTC epoch.

    Python compares datetimes that share a tzinfo by wall time. Converting
    aware values to elapsed UTC time keeps comparisons correct during the
    repeated hour when daylight saving time ends.
    """
    return value - _EPOCH if _is_timezone_aware(value) else value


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

    When a column contains timezone-aware datetimes, a range bound without a
    timezone is interpreted in that column's timezone. Text values with
    different UTC offsets have no single timezone, so their bounds need an
    explicit offset. A timezone-aware bound is compared as an absolute instant.
    Mixed aware/naive values, or an aware bound for a naive column, raise a
    clear ValueError rather than failing with Python's offset-naive/offset-aware
    TypeError.
    """
    df = as_dataframe(frame)
    severity = validate_severity(severity)
    require_columns(df, list(date_columns))
    min_dates = dict(min_dates or {})
    max_dates = dict(max_dates or {})
    results: list[dict[str, Any]] = []

    for column, format_spec in date_columns.items():
        formats = _normalise_formats(format_spec)
        if not formats:
            raise ValueError(f"At least one date format is required for {column!r}")
        minimum = _parse_bound(min_dates.get(column))
        maximum = _parse_bound(max_dates.get(column))
        series = df.get_column(column)
        values = series.to_list()
        parsed_values = [_parse_date(value, formats) for value in values]

        has_bounds = minimum is not None or maximum is not None
        if has_bounds:
            aware_values = [
                parsed for parsed in parsed_values
                if parsed is not None and _is_timezone_aware(parsed)
            ]
            naive_values = [
                parsed for parsed in parsed_values
                if parsed is not None and not _is_timezone_aware(parsed)
            ]
            if aware_values and naive_values:
                raise ValueError(
                    f"Column {column!r} mixes timezone-aware and timezone-naive date values; "
                    "use one timezone convention before applying date bounds."
                )

            declared_timezone = getattr(series.dtype, "time_zone", None)
            if declared_timezone:
                # Ask Polars for the declared timezone, so empty/all-null batches work too.
                timezones = {pl.Series([0]).cast(series.dtype).item().tzinfo}
            else:
                timezones = {parsed.tzinfo for parsed in aware_values}

            bounds = [bound for bound in (minimum, maximum) if bound is not None]
            if timezones:
                if len(timezones) > 1 and not all(map(_is_timezone_aware, bounds)):
                    raise ValueError(
                        f"Column {column!r} contains different UTC offsets; "
                        "its date bounds need an explicit offset."
                    )
                column_timezone = timezones.pop()
                minimum = _apply_column_timezone(minimum, column_timezone)
                maximum = _apply_column_timezone(maximum, column_timezone)
            elif len({_is_timezone_aware(item) for item in (*bounds, *naive_values)}) > 1:
                raise ValueError(
                    f"Timezone-aware date bounds for column {column!r} cannot be compared "
                    "with timezone-naive date values or bounds. Supply timezone-naive bounds or "
                    "timezone-aware column values."
                )

        earliest = None if minimum is None else _comparable(minimum)
        latest = None if maximum is None else _comparable(maximum)
        if earliest is not None and latest is not None and earliest > latest:
            raise ValueError(f"min_dates[{column!r}] cannot be later than max_dates[{column!r}]")

        missing_count = invalid_count = out_of_range_count = 0
        for value, parsed in zip(values, parsed_values):
            if value is None or (isinstance(value, str) and value.strip() == ""):
                missing_count += 1
                continue
            if parsed is None:
                invalid_count += 1
                continue
            instant = _comparable(parsed)
            if (earliest is not None and instant < earliest) or (
                latest is not None and instant > latest
            ):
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
