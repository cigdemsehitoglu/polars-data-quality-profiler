import polars as pl

from polars_profiler.quality.duplicate_checks import check_duplicates


def test_exact_duplicate_rows_are_counted():
    frame = pl.DataFrame({"id": [1, 2, 2], "item": ["a", "b", "b"]})
    result = check_duplicates(frame)
    assert result["count"] == 2
    assert result["details"]["extra_duplicate_count"] == 1
    assert result["status"] == "warning"


def test_duplicate_key_subset_is_explicit():
    frame = pl.DataFrame({"id": [1, 1, 2], "item": ["a", "b", "c"]})
    result = check_duplicates(frame, subset=["id"], severity="error")
    assert result["count"] == 2
    assert result["rule_id"] == "duplicate_keys"
    assert result["status"] == "fail"
