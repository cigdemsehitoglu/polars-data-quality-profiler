from datetime import datetime, timezone
from zoneinfo import ZoneInfo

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
    event_times = pl.Series(
        "created_at",
        [datetime(2026, 1, 1, 3, tzinfo=timezone.utc)],
    ).dt.convert_time_zone("America/New_York")
    frame = pl.DataFrame({"created_at": event_times})

    result = check_date_values(
        frame,
        date_columns={"created_at": "%Y-%m-%d"},
        min_dates={"created_at": "2026-01-01"},
    )[0]

    assert result["details"]["minimum"] == "2026-01-01T00:00:00-05:00"
    assert result["details"]["out_of_range_count"] == 1


def test_timezone_aware_bound_rejects_naive_column_values():
    frame = pl.DataFrame({"created_at": [datetime(2026, 1, 1)]})

    with pytest.raises(ValueError, match="Timezone-aware date bounds"):
        check_date_values(
            frame,
            date_columns={"created_at": "%Y-%m-%d"},
            min_dates={"created_at": datetime(2025, 1, 1, tzinfo=timezone.utc)},
        )


def test_aware_date_checks_are_stable_for_mixed_offsets_and_empty_batches():
    rows = ["2026-01-01T00:15+0000", "2026-01-01T01:15+0100"]
    options = {"date_columns": {"event_time": "%Y-%m-%dT%H:%M%z"}}

    for values in (rows, rows[::-1]):
        frame = pl.DataFrame({"event_time": values})
        with pytest.raises(ValueError, match="explicit offset"):
            check_date_values(
                frame,
                min_dates={"event_time": "2026-01-01T00:30"},
                **options,
            )

        result = check_date_values(
            frame,
            min_dates={"event_time": "2026-01-01T00:30+00:00"},
            **options,
        )[0]
        assert result["count"] == 2

    empty = pl.DataFrame(schema={"event_time": pl.Datetime("us", "UTC")})
    result = check_date_values(
        empty,
        date_columns={"event_time": "%Y-%m-%d"},
        min_dates={"event_time": "2026-01-01T00:30+00:00"},
    )[0]
    assert result["count"] == 0


def test_date_range_compares_absolute_instants_during_dst_rollback():
    events = pl.Series(
        "event_time",
        [datetime(2026, 11, 1, 6, 15, tzinfo=timezone.utc)],
    )
    frame = pl.DataFrame(
        {"event_time": events.dt.convert_time_zone("America/New_York")}
    )
    cutoff = datetime(
        2026, 11, 1, 1, 30, tzinfo=ZoneInfo("America/New_York"), fold=0
    )

    for maximum in (cutoff, cutoff.astimezone(timezone.utc)):
        result = check_date_values(
            frame,
            date_columns={"event_time": "%Y-%m-%d"},
            max_dates={"event_time": maximum},
        )[0]
        assert result["count"] == 1

    with pytest.raises(ValueError, match="cannot be later"):
        check_date_values(
            frame,
            date_columns={"event_time": "%Y-%m-%d"},
            min_dates={
                "event_time": datetime(
                    2026, 11, 1, 1, 0,
                    tzinfo=ZoneInfo("America/New_York"),
                    fold=1,
                )
            },
            max_dates={"event_time": cutoff},
        )
