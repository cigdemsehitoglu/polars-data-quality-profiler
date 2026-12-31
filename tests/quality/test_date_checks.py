import polars as pl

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
