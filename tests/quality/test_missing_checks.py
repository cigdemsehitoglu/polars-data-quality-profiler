import polars as pl

from polars_profiler.quality.missing_checks import check_missing_values


def test_missing_values_count_nulls_tokens_and_empty_values_without_mutation():
    frame = pl.DataFrame({"status": [" ?", "?", None, "", "ok"]})
    original = frame.clone()
    result = check_missing_values(
        frame,
        missing_tokens={"status": ["?"]},
        trim_tokens=True,
        treat_empty_strings=True,
        severity="error",
    )[0]
    assert result["count"] == 4
    assert result["details"]["null_count"] == 1
    assert result["details"]["missing_token_count"] == 2
    assert result["details"]["empty_string_count"] == 1
    assert result["status"] == "fail"
    assert frame.equals(original)


def test_missing_percentage_uses_all_rows():
    frame = pl.DataFrame({"value": [None, "a", "b", "c"]})
    assert check_missing_values(frame)[0]["percentage"] == 25.0
