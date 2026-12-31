from pathlib import Path

import polars as pl

from polars_profiler.quality.quality_engine import run_quality_checks
from polars_profiler.reporting.report import export_html_report, export_json_report

ROOT = Path(__file__).resolve().parents[2]


def test_synthetic_missing_fixture_runs_through_quality_and_reporting(tmp_path):
    frame = pl.read_csv(ROOT / "data/synthetic/synthetic_missing_values.csv")
    result = run_quality_checks(
        frame,
        rules={
            "missing": {
                "columns": ["customer_id", "product", "quantity", "unit_price"],
                "treat_empty_strings": True,
                "max_missing_percentage": 0.0,
                "severity": "error",
            }
        },
        dataset_metadata={"source": "synthetic_missing_values.csv"},
    )
    json_path = export_json_report(result, tmp_path / "quality.json")
    html_path = export_html_report(result, tmp_path / "quality.html")
    assert json_path.is_file()
    assert html_path.is_file()
    assert result["status"] == "fail"
