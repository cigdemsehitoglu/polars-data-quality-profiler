"""JSON and HTML report exporters with safe HTML escaping."""
from __future__ import annotations

import html
import json
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any, Mapping


def _json_default(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "item") and callable(value.item):
        return value.item()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _validate_output_path(output_path: str | Path) -> Path:
    path = Path(output_path).expanduser()
    resolved = path.resolve()
    for parent in (resolved, *resolved.parents):
        if parent.name == "raw" and parent.parent.name == "data":
            raise ValueError("Reports must not be written inside data/raw/")
    return path


def export_json_report(result: Mapping[str, Any], output_path: str | Path) -> Path:
    """Write a JSON-safe result without modifying it."""
    path = _validate_output_path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(dict(result), ensure_ascii=False, indent=2, allow_nan=False, default=_json_default)
    path.write_text(payload + "\n", encoding="utf-8")
    return path


def _e(value: Any) -> str:
    """Escape every dynamic value placed in HTML text or attribute context."""
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        value = json.dumps(value, ensure_ascii=False, default=_json_default)
    return html.escape(str(value), quote=True)


def render_html_report(result: Mapping[str, Any]) -> str:
    """Render an accessible report; source-derived values are always escaped."""
    dataset = dict(result.get("dataset") or {})
    summary = dict(result.get("summary") or {})
    findings = list(result.get("findings") or [])
    rows = []
    for item in findings:
        finding = dict(item)
        columns = finding.get("column") or ", ".join(finding.get("columns") or [])
        rows.append(
            "<tr>"
            f"<td>{_e(finding.get('rule_id'))}</td>"
            f"<td>{_e(columns)}</td>"
            f"<td>{_e(finding.get('status'))}</td>"
            f"<td>{_e(finding.get('severity'))}</td>"
            f"<td>{_e(finding.get('count', 0))}</td>"
            f"<td>{_e(finding.get('message'))}</td>"
            "</tr>"
        )
    if not rows:
        rows.append('<tr><td colspan="6">No validation rules were executed.</td></tr>')
    metadata = dataset.get("metadata") or {}
    profile_json = json.dumps(result.get("profile"), ensure_ascii=False, indent=2, default=_json_default)
    profile_block = f"<pre>{_e(profile_json)}</pre>" if result.get("profile") is not None else "<p>No profiling output attached.</p>"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Data Quality Report</title>
  <style>
    :root {{ color-scheme: light; font-family: system-ui, -apple-system, Segoe UI, sans-serif; }}
    body {{ margin: 2rem auto; max-width: 1100px; padding: 0 1rem; color: #172033; line-height: 1.5; }}
    h1, h2 {{ line-height: 1.2; }}
    .summary {{ display: flex; flex-wrap: wrap; gap: 1rem; margin: 1rem 0 2rem; }}
    .metric {{ border: 1px solid #d7dce5; border-radius: .6rem; padding: .8rem 1rem; min-width: 120px; }}
    .metric strong {{ display: block; font-size: 1.35rem; }}
    table {{ width: 100%; border-collapse: collapse; margin: 1rem 0 2rem; }}
    th, td {{ border: 1px solid #d7dce5; padding: .65rem; text-align: left; vertical-align: top; }}
    th {{ background: #f2f4f8; }}
    pre {{ overflow: auto; padding: 1rem; background: #f5f6f8; border-radius: .5rem; }}
    .status {{ font-weight: 700; text-transform: uppercase; }}
  </style>
</head>
<body>
  <h1>Data Quality Report</h1>
  <p>Generated: {_e(result.get('generated_at'))}</p>
  <section aria-label="Dataset summary">
    <h2>Dataset</h2>
    <p>Rows: <strong>{_e(dataset.get('row_count'))}</strong> · Columns: <strong>{_e(dataset.get('column_count'))}</strong></p>
    <p>Metadata: {_e(metadata)}</p>
  </section>
  <section aria-label="Validation summary">
    <h2>Validation summary</h2>
    <div class="summary">
      <div class="metric">Status<strong class="status">{_e(summary.get('status', result.get('status')))}</strong></div>
      <div class="metric">Findings<strong>{_e(summary.get('finding_count', len(findings)))}</strong></div>
      <div class="metric">Pass<strong>{_e(summary.get('pass_count', 0))}</strong></div>
      <div class="metric">Warnings<strong>{_e(summary.get('warning_count', 0))}</strong></div>
      <div class="metric">Failures<strong>{_e(summary.get('fail_count', 0))}</strong></div>
    </div>
    <table>
      <thead><tr><th>Rule</th><th>Column(s)</th><th>Status</th><th>Severity</th><th>Count</th><th>Details</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
  </section>
  <section aria-label="Profiling output">
    <h2>Profiling output</h2>
    {profile_block}
  </section>
  <footer><p>Generated by Polars Data Quality Profiler {_e(result.get('tool_version', ''))}</p></footer>
</body>
</html>
"""


def export_html_report(result: Mapping[str, Any], output_path: str | Path) -> Path:
    """Render and write an HTML report, escaping every dynamic field."""
    path = _validate_output_path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html_report(result), encoding="utf-8")
    return path
