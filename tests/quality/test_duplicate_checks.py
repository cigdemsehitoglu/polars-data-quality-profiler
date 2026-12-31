from datetime import time, timedelta
import json

import polars as pl

from polars_profiler.quality.duplicate_checks import check_duplicates
from polars_profiler.reporting.report import export_json_report


def test_exact_duplicate_rows_are_counted():
    frame = pl.DataFrame({"id": [1, 2, 2], "item": ["a", "b", "b"]})
    result = check_duplicates(frame)
    assert result["count"] == 2
    assert result["details"]["extra_duplicate_count"] == 1
    assert result["status"] == "warning"
    assert "examples" not in result


def test_duplicate_key_subset_is_explicit():
    frame = pl.DataFrame({"id": [1, 1, 2], "item": ["a", "b", "c"]})
    result = check_duplicates(frame, subset=["id"], severity="error")
    assert result["count"] == 2
    assert result["rule_id"] == "duplicate_keys"
    assert result["status"] == "fail"


def test_duplicate_examples_are_json_safe_with_nan_time_and_duration(tmp_path):
    frame = pl.DataFrame(
        {
            "order_id": [1001, 1001],
            "price": [float("nan"), float("inf")],
            "created_at": [time(12, 30), time(12, 30)],
            "elapsed": [timedelta(seconds=30), timedelta(seconds=30)],
        }
    )

    finding = check_duplicates(
        frame,
        subset=["order_id"],
        include_examples=True,
        max_examples=1,
    )
    report_path = export_json_report(
        {"findings": [finding]},
        tmp_path / "duplicate-examples.json",
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    examples = report["findings"][0]["examples"]

    assert examples == [
        {
            "order_id": 1001,
            "price": None,
            "created_at": "12:30:00",
            "elapsed": 30.0,
        }
    ]
