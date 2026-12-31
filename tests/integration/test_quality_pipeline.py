import json
from pathlib import Path

import polars as pl

from polars_profiler import (
    analyze_types,
    describe_source,
    export_html_report,
    export_json_report,
    load_dataset,
    profile_schema,
    profile_statistics,
    run_quality_checks,
)

ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC = ROOT / "data" / "synthetic"


def test_load_profile_quality_and_reporting_pipeline(tmp_path):
    path = SYNTHETIC / "synthetic_missing_values.csv"
    frame = load_dataset(path)

    profile = {
        "source": describe_source(path),
        "schema": profile_schema(frame),
        "statistics": profile_statistics(frame),
        "types": analyze_types(frame),
    }
    result = run_quality_checks(
        frame,
        rules={
            "missing": {
                "columns": ["customer_id", "product", "quantity", "unit_price"],
                "treat_empty_strings": True,
                "max_missing_percentage": 0.0,
                "severity": "error",
            },
            "duplicates": {"subset": ["order_id"], "severity": "warning"},
        },
        profile=profile,
        dataset_metadata={"source": path.name},
    )

    json_path = export_json_report(result, tmp_path / "quality.json")
    html_path = export_html_report(result, tmp_path / "quality.html")
    serialized = json.loads(json_path.read_text(encoding="utf-8"))

    assert result["status"] == "fail"
    assert serialized["profile"]["source"]["file_name"] == path.name
    assert serialized["profile"]["schema"]["dataset"]["row_count"] == 5
    assert serialized["profile"]["statistics"]["columns"]
    assert serialized["profile"]["types"]["columns"]
    assert html_path.is_file()
    assert "Data Quality Report" in html_path.read_text(encoding="utf-8")


def test_duplicate_fixture_is_used_by_quality_validation():
    frame = load_dataset(SYNTHETIC / "synthetic_duplicate_records.csv")
    result = run_quality_checks(
        frame,
        rules={"duplicates": {"subset": ["transaction_id"], "severity": "warning"}},
    )

    assert result["status"] == "warning"
    assert result["findings"][0]["count"] == 4
    assert result["findings"][0]["details"]["extra_duplicate_count"] == 2


def test_invalid_date_fixture_is_used_by_quality_validation():
    frame = load_dataset(SYNTHETIC / "synthetic_invalid_dates.csv")
    result = run_quality_checks(
        frame,
        rules={"dates": {"date_columns": {"event_date": "%Y-%m-%d"}}},
    )

    assert result["status"] == "warning"
    assert result["findings"][0]["details"]["invalid_date_count"] == 3


def test_business_rule_fixture_is_used_by_quality_validation():
    frame = load_dataset(SYNTHETIC / "synthetic_business_rule_violations.csv")
    result = run_quality_checks(
        frame,
        rules={
            "business": [
                {
                    "id": "non_positive_order_values",
                    "description": "Quantity must be positive and unit price must not be negative.",
                    "columns": ["quantity", "unit_price"],
                    "severity": "error",
                    "predicate": lambda data: (pl.col("quantity") <= 0)
                    | (pl.col("unit_price") < 0),
                }
            ]
        },
    )

    assert result["status"] == "fail"
    assert result["findings"][0]["count"] == 3
