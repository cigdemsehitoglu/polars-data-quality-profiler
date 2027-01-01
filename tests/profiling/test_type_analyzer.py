import polars as pl
import pytest
from conftest import ADULT_TRAIN, BANK, RETAIL, assert_json_safe, by_name, codes, needs

from polars_profiler import analyze_types, load_dataset


def analyze_column(values, dtype=pl.String):
    result = analyze_types(pl.DataFrame({"x": pl.Series(values, dtype=dtype)}))
    assert_json_safe(result)
    column = result["columns"][0]
    return column["apparent_type"], codes(column)


@pytest.mark.parametrize(
    "values, apparent",
    [
        (["1", " 2", "-3"], "integer"),
        (["12.50", "9", "1e3"], "decimal"),
        (["yes", "NO"], "boolean"),
        (["2026-01-01", "2026-01-02T10:00:00Z"], "date"),
        (["Mug", "Plate"], "text"),
        (["3", "five"], "mixed"),
        (["", " "], "blank"),
        ([None, None], "null"),
        (["1", "0", "1"], "integer"),  # flags or counts: the values cannot tell
        (["F", "F"], "text"),  # one repeated word is not enough for a boolean
    ],
)
def test_apparent_type(values, apparent):
    assert analyze_column(values)[0] == apparent


def test_mixed_columns_report_the_values_that_stand_out():
    _, quantity = analyze_column(["3", "2", "-1", "five", None])
    odd = quantity["mixed_numeric_and_text"]
    assert (odd["count"], odd["percentage"], odd["examples"]) == (1, 25.0, ["five"])
    _, description = analyze_column(["LAMP", "MUG", "BOWL", "21494"])
    assert description["mixed_numeric_and_text"]["examples"] == ["21494"]


def test_evenly_mixed_column_does_not_claim_a_majority():
    _, found = analyze_column(["3", "five"])
    assert found["mixed_numeric_and_text"]["message"] == (
        "Half of the non-blank values look like numbers."
    )


def test_messy_dates():
    _, found = analyze_column(["2026-01-15", "31/02/2026", "not-a-date", "2026-13-01"])
    assert found["mixed_date_and_text"]["examples"] == ["not-a-date"]
    assert found["mixed_date_formats"]["examples"] == ["31/02/2026"]


def test_booleans_written_in_several_ways():
    _, found = analyze_column(["true", "false", "yes", "1", "no"])
    assert "true/false, yes/no, 1/0" in found["mixed_boolean_representations"]["message"]


def test_postcodes_with_leading_zeros_and_whitespace():
    _, found = analyze_column(["00745", "10115", " 80331 "])
    assert found["leading_zeros"]["examples"] == ["00745"]
    assert found["surrounding_whitespace"]["examples"] == [" 80331 "]


def test_postcodes_keep_leading_zero_evidence_with_placeholders():
    apparent, found = analyze_column(["007", "008", "?"])
    assert apparent == "mixed"
    assert found["mixed_numeric_and_text"]["examples"] == ["?"]
    assert found["placeholder_tokens"]["examples"] == ["?"]
    assert found["leading_zeros"]["examples"] == ["007", "008"]
    assert "leading_zeros" not in analyze_column(["123", "00abc"])[1]


def test_missing_markers_are_reported_but_not_judged():
    _, found = analyze_column([" ?", "Private", "Unknown", "unknown street", None])
    marker = found["placeholder_tokens"]
    assert (marker["count"], marker["percentage"]) == (2, 50.0)
    assert marker["examples"] == [" ?", "Unknown"]


def test_customer_ids_read_as_floats_because_of_nulls():
    assert "whole_number_floats" in analyze_column([13085.0, 13078.0, None], pl.Float64)[1]
    assert analyze_column([6.95, 2.0], pl.Float64)[1] == {}


def test_examples_are_bounded():
    _, found = analyze_column([str(n) for n in range(100)])
    assert found["numeric_stored_as_text"]["count"] == 100
    assert len(found["numeric_stored_as_text"]["examples"]) == 5


def test_full_scan_finds_what_a_sample_can_miss():
    frame = pl.DataFrame({"quantity": ["1"] * 99 + ["five"]})
    full, sample = analyze_types(frame), analyze_types(frame, sample_size=10)
    assert full["scan"] == {"mode": "full", "sample_size": None, "rows_analyzed": 100}
    assert "mixed_numeric_and_text" in codes(full["columns"][0])
    assert sample["scan"] == {"mode": "sample", "sample_size": 10, "rows_analyzed": 10}
    assert "mixed_numeric_and_text" not in codes(sample["columns"][0])


def test_sample_is_spread_over_the_whole_file():
    frame = pl.DataFrame({"code": ["A"] * 60 + ["1"] * 41})
    result = analyze_types(frame, sample_size=10)
    assert result["scan"]["rows_analyzed"] <= 10
    assert result["columns"][0]["apparent_type"] == "mixed"


def test_sample_size_must_be_positive():
    with pytest.raises(ValueError):
        analyze_types(pl.DataFrame({"quantity": ["1"]}), sample_size=0)


@pytest.mark.parametrize("sample_size", [None, 3])
def test_lazy_matches_eager_and_input_is_unchanged(sample_size):
    frame = pl.DataFrame(
        {"quantity": ["3", "five", None, "-1"], "is_active": ["true", "no", "1", "yes"]}
    )
    before = frame.clone()
    eager = analyze_types(frame, sample_size=sample_size)
    assert eager == analyze_types(frame.lazy(), sample_size=sample_size)
    assert frame.equals(before) and frame.schema == before.schema


# Project datasets


@needs(BANK)
def test_wrong_delimiter_is_reported():
    assert "possible_wrong_delimiter" in codes(analyze_types(load_dataset(BANK)))
    assert codes(analyze_types(load_dataset(BANK, separator=";"))) == {}


@needs(ADULT_TRAIN)
def test_adult_quirks_are_reported():
    result = analyze_types(load_dataset(ADULT_TRAIN, file_format="csv", has_header=False))
    assert codes(result)["all_null_rows"]["count"] == 1
    fnlwgt = result["columns"][2]
    assert fnlwgt["apparent_type"] == "integer"
    assert {"numeric_stored_as_text", "surrounding_whitespace"} <= set(codes(fnlwgt))
    workclass = codes(result["columns"][1])
    assert "surrounding_whitespace" in workclass
    assert workclass["placeholder_tokens"]["examples"] == [" ?"]
    assert workclass["placeholder_tokens"]["count"] == 1836

    header_read_as_data = analyze_types(load_dataset(ADULT_TRAIN, file_format="csv"))
    assert "possible_missing_header" in codes(header_read_as_data)


@needs(RETAIL)
def test_retail_invoices_are_reported_as_mixed():
    frame = load_dataset(RETAIL, sheet_name="Year 2009-2010")
    invoice = by_name(analyze_types(frame))["Invoice"]
    assert codes(invoice)["mixed_numeric_and_text"]["count"] == 10209
