import polars as pl
import pytest

from polars_profiler.quality.quality_engine import run_quality_checks


def test_quality_engine_combines_findings_and_summary():
    frame = pl.DataFrame({"id": [1, 1, 2], "label": ["a", "", "b"]})
    result = run_quality_checks(
        frame,
        rules={
            "missing": {"columns": ["label"], "treat_empty_strings": True},
            "duplicates": {"subset": ["id"]},
        },
        dataset_metadata={"source": "test.csv"},
    )
    assert result["dataset"]["row_count"] == 3
    assert result["dataset"]["metadata"]["source"] == "test.csv"
    assert result["status"] == "warning"
    assert result["summary"]["warning_count"] == 2


def test_unknown_quality_rule_family_is_rejected():
    frame = pl.DataFrame({"id": [1, 1]})

    with pytest.raises(ValueError, match="Unknown quality rule family.*duplicate"):
        run_quality_checks(
            frame,
            rules={"duplicate": {"subset": ["id"]}},
        )
