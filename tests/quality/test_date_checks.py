from datetime import datetime, timezone

import polars as pl
import pytest

from polars_profiler.quality.date_checks import check_date_values


def test_invalid_dates_are_separated_from_missing_values():
    frame = pl.DataFrame({"event_date": ["2026-01-15", "31/02/2026", None, ""]})
    result = check_date_values(frame, date_columns={"event_date": "%Y-%m-%d"})[0]
    assert result["details"]["invalid_date_count"] == 1
    assert result["details"]["missing_or_blank_count_ignored"] == 2
    assert result["status"] == "warning"


def test_date_range_is_inclusive_and_configurable():
    frame = pl.DataFrame({"event_date": ["2026-01-01", "2026-02-01", "2026-03-01"]})
    result = check_date_values(
        frame,
        date_columns={"event_date": "%Y-%m-%d"},
        min_dates={"event_date": "2026-01-01"},
        max_dates={"event_date": "2026-02-01"},
    )[0]
    assert result["details"]["out_of_range_count"] == 1


def test_naive_bounds_are_interpreted_in_timezone_aware_column_timezone():
    frame = pl.DataFrame(
        {"created_at": [datetime(2026, 1, 1, tzinfo=timezone.utc)]}
    )

    result = check_date_values(
        frame,
        date_columns={"created_at": "%Y-%m-%d"},
        min_dates={"created_at": "2025-01-01"},
    )[0]

    assert result["status"] == "pass"
    assert result["details"]["minimum"] == "2025-01-01T00:00:00+00:00"
    assert result["details"]["out_of_range_count"] == 0


def test_timezone_aware_bound_rejects_naive_column_values():
    frame = pl.DataFrame({"created_at": [datetime(2026, 1, 1)]})

    with pytest.raises(ValueError, match="Timezone-aware date bounds"):
        check_date_values(
            frame,
            date_columns={"created_at": "%Y-%m-%d"},
            min_dates={"created_at": datetime(2025, 1, 1, tzinfo=timezone.utc)},
        )
