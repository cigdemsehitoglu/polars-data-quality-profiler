from datetime import date, datetime, timedelta
from decimal import Decimal

import polars as pl
import pytest
from conftest import BANK, assert_json_safe, by_name, needs

from polars_profiler import analyze_types, load_dataset, profile_schema, profile_statistics


def profile_column(values, dtype=None, **options):
    frame = pl.DataFrame({"x": pl.Series(values, dtype=dtype)})
    result = profile_statistics(frame, **options)
    assert_json_safe(result)
    return result["columns"][0]


def test_shared_contract():
    """The keys in docs/IMPLEMENTATION_CONTRACT.md. Discuss before changing."""
    result = profile_statistics(
        pl.DataFrame({"customer_id": [1, 1, 2, None]}), quantiles=(0.5,), top_n=3
    )
    assert set(result) == {"dataset", "settings", "columns"}
    assert result["dataset"] == {"row_count": 4, "column_count": 1}
    assert result["settings"] == {"quantiles": [0.5], "top_n": 3}
    column = result["columns"][0]
    assert column.pop("statistics")["quantiles"] == {"0.5": 1.0}
    assert column == {
        "name": "customer_id",
        "dtype": "Int64",
        "category": "numeric",
        "null_count": 1,
        "null_percentage": 25.0,
        "non_null_count": 3,
        "unique_count": 2,  # null is not a value
    }


def test_all_modules_share_the_dataset_block():
    frame = pl.DataFrame({"quantity": ["1", "five", None]})
    expected = {"row_count": 3, "column_count": 1}
    for profile in (profile_schema, profile_statistics, analyze_types):
        assert profile(frame)["dataset"] == expected
    assert analyze_types(frame, sample_size=1)["dataset"] == expected


def test_file_with_headers_but_no_rows():
    frame = pl.DataFrame(schema={"order_id": pl.Int64, "product": pl.String, "price": pl.Float64})
    for profile in (profile_schema, profile_statistics, analyze_types):
        result = profile(frame)
        assert_json_safe(result)
        assert result["dataset"] == {"row_count": 0, "column_count": 3}
    assert profile_statistics(frame)["columns"][0]["null_percentage"] is None


def test_numeric_summary():
    numeric = profile_column([1, 2, 3, 4, None])["statistics"]
    assert (numeric["min"], numeric["max"]) == (1, 4)
    assert (numeric["mean"], numeric["median"]) == (2.5, 2.5)
    assert numeric["std"] == pytest.approx(1.2909944)
    assert numeric["quantiles"] == {"0.25": 1.75, "0.5": 2.5, "0.75": 3.25}


def test_nan_and_infinity_are_counted_but_not_averaged():
    column = profile_column([1.0, 3.0, float("nan"), float("inf"), float("-inf"), None])
    numeric = column["statistics"]
    assert (numeric["nan_count"], numeric["infinite_count"]) == (1, 2)
    assert (numeric["min"], numeric["mean"], numeric["max"]) == (1.0, 2.0, 3.0)
    assert column["null_count"] == 1  # NaN is not null


def test_top_values_are_bounded_and_ordered():
    column = profile_column(["Plate", "Bowl", "Mug", "Mug", None], top_n=2)
    assert column["statistics"]["top_values"] == [
        {"value": "Mug", "count": 2, "percentage": 50.0},
        {"value": "Bowl", "count": 1, "percentage": 25.0},  # ties are sorted by value
    ]
    assert column["statistics"]["is_truncated"] is True


def test_blank_text_is_not_counted_as_null():
    column = profile_column(["", "  ", "Mug", None])
    assert (column["null_count"], column["unique_count"]) == (1, 3)


def test_boolean_top_values_stay_boolean():
    top = profile_column([True, True, False])["statistics"]["top_values"]
    assert top[0] == {"value": True, "count": 2, "percentage": pytest.approx(66.6667)}


def test_dates_times_and_durations_become_json_values():
    column = profile_column([date(2026, 1, 2), date(2025, 1, 1), None])
    assert column["statistics"] == {"min": "2025-01-01", "max": "2026-01-02"}
    assert profile_column([datetime(2026, 1, 2, 3)])["statistics"]["min"] == "2026-01-02T03:00:00"
    assert profile_column([timedelta(minutes=1)])["statistics"]["max"] == 60.0


@pytest.mark.parametrize(
    "ticks, dtype, low, high",
    [
        ([0, 1], pl.Datetime("ns"), "1970-01-01T00:00:00", "1970-01-01T00:00:00.000000001"),
        ([1, 2], pl.Time, "00:00:00.000000001", "00:00:00.000000002"),
        ([1, 2], pl.Duration("ns"), 1e-9, 2e-9),
        # As a float64, 2**53 + 1 rounds to 2**53. The seconds must still differ.
        ([2**53, 2**53 + 1], pl.Duration("us"), 9007199254.740992, 9007199254.740993),
        ([0, 10**17], pl.Duration("ms"), 0.0, 1e14),  # more than a timedelta can hold
    ],
)
def test_temporal_bounds_keep_the_precision_and_range_of_the_column(ticks, dtype, low, high):
    frame = pl.DataFrame({"x": pl.Series([*ticks, None]).cast(dtype)})
    for source in (frame, frame.lazy()):
        result = profile_statistics(source)
        assert_json_safe(result)
        assert result["columns"][0]["statistics"] == {"min": low, "max": high}
    assert profile_column([None], dtype)["statistics"] == {"min": None, "max": None}


def test_time_zone_offsets_are_written_in_full():
    values = pl.Series([-(5 * 10**15), 0]).cast(pl.Datetime("us", "Asia/Kolkata"))
    assert profile_column(values)["statistics"] == {
        "min": "1811-07-23T21:00:08+05:53:28",  # local mean time, before standard zones
        "max": "1970-01-01T05:30:00+05:30",
    }


def test_dates_after_year_9999_do_not_stop_the_profile():
    typo = pl.Series([20458, 6667871]).cast(pl.Date)  # 2026-01-05 and 20226-01-05
    for values in (typo, typo.cast(pl.Datetime)):
        statistics = profile_column(values)["statistics"]
        assert statistics["min"].startswith("2026-01-05")
        assert "20226-01-05" in statistics["max"]


def test_decimal_prices_and_list_columns():
    assert profile_column([Decimal("1.50"), Decimal("2.50")])["statistics"]["mean"] == 2.0
    column = profile_column([["Mug"], ["Mug"], None])
    assert (column["category"], column["null_count"]) == ("nested", 1)
    assert column["statistics"] == {}


@pytest.mark.parametrize("dtype", [pl.Float64, pl.String, pl.Null])
def test_column_that_was_never_filled_in(dtype):
    column = profile_column([None, None], dtype)
    assert (column["null_percentage"], column["unique_count"]) == (100.0, 0)


def test_column_names_are_never_patterns():
    frame = pl.DataFrame({"*": [1, 2], "^c.*$": ["x", "y"], "c1": [3, 3], "c0": [4, 5]})
    columns = by_name(profile_statistics(frame))
    assert list(columns) == frame.columns
    assert columns["*"]["statistics"]["max"] == 2
    assert columns["c1"]["unique_count"] == 1
    assert columns["c0"]["statistics"]["max"] == 5


def test_lazy_matches_eager_and_input_is_unchanged():
    frame = pl.DataFrame({"id": [1, 2], "name": ["Mug", None], "price": [4.5, None]})
    before = frame.clone()
    assert profile_statistics(frame) == profile_statistics(frame.lazy())
    assert frame.equals(before) and frame.schema == before.schema


@pytest.mark.parametrize("options", [{"top_n": 0}, {"top_n": 1001}, {"quantiles": (25, 50, 75)}])
def test_settings_out_of_range(options):
    with pytest.raises(ValueError):
        profile_statistics(pl.DataFrame({"quantity": [1]}), **options)


@needs(BANK)
def test_bank_sentinels_are_described_not_changed():
    columns = by_name(profile_statistics(load_dataset(BANK, separator=";")))
    assert all(column["null_count"] == 0 for column in columns.values())
    assert columns["pdays"]["statistics"]["min"] == -1
    top_contact = {e["value"]: e["count"] for e in columns["contact"]["statistics"]["top_values"]}
    assert top_contact["unknown"] == 13020
