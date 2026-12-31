import json

import pytest

from polars_profiler.reporting.report import export_html_report, export_json_report, render_html_report


def test_html_renderer_escapes_source_derived_values():
    payload = {
        "dataset": {"row_count": 1, "column_count": 1, "metadata": {}},
        "summary": {"status": "warning", "finding_count": 1, "pass_count": 0, "warning_count": 1, "fail_count": 0},
        "findings": [{"rule_id": "raw_value", "column": "comment", "status": "warning", "severity": "warning", "count": 1, "message": '<script>alert("x")</script>'}],
        "profile": {"example": '<img src=x onerror=alert(1)>'},
        "status": "warning",
        "generated_at": "2026-12-31T00:00:00+00:00",
    }
    rendered = render_html_report(payload)
    assert "<script>" not in rendered
    assert "&lt;script&gt;" in rendered
    assert "&lt;img" in rendered


def test_json_export_preserves_raw_values(tmp_path):
    payload = {"raw": "<script>alert(1)</script>"}
    path = export_json_report(payload, tmp_path / "report.json")
    assert json.loads(path.read_text(encoding="utf-8")) == payload


def test_reports_cannot_be_written_under_data_raw(tmp_path):
    raw_dir = tmp_path / "data" / "raw"
    raw_dir.mkdir(parents=True)
    with pytest.raises(ValueError):
        export_html_report({"findings": []}, raw_dir / "report.html")
