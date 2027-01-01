# Quality Validation Specification

The quality layer decides whether observed data violates explicitly configured rules. It consumes a Polars frame and may consume profiler output, but it should not duplicate profiling metrics unnecessarily.

## 1. Missing-value checks — `quality/missing_checks.py`

- Count true Polars nulls.
- Optionally treat empty strings and whitespace-only strings as missing.
- Support configured per-column tokens and the `"*"` wildcard.
- `trim_tokens=True` trims only a temporary comparison value. Never write the trimmed string back to the DataFrame.
- Adult's missing marker is `?`, commonly represented with surrounding whitespace in raw rows (for example, `" ?"`). Configure `"?"` and compare with `trim_tokens=True`.
- Do not globally convert literal `unknown` to null; it is a legitimate category in Bank Marketing.
- Allow count and percentage thresholds. Percentage thresholds use 0–100 and all rows as denominator.
- Report null, token, empty-string, and whitespace-only counts separately.

## 2. Duplicate checks — `quality/duplicate_checks.py`

- Support exact duplicate rows when `subset=None`.
- Support duplicates based on explicitly configured identity columns.
- Report all rows participating in duplicate groups and the count beyond the first occurrence separately.
- Never assume a column is a primary key without configuration.
- Do not expose row examples by default; they may contain sensitive source values.

## 3. Date checks — `quality/date_checks.py`

- Require explicit per-column date formats.
- Distinguish unparsable values from missing/blank values; missing values are handled by the missing-value check.
- Optionally check inclusive minimum and maximum date bounds.
- When the column contains timezone-aware datetimes, a bound without a timezone is interpreted in that column's timezone. Text values with different UTC offsets have no single timezone, so their bounds must include an explicit offset.
- Compare timezone-aware values and bounds as absolute instants, including during daylight-saving transitions. Keep the original offsets in report details.
- Reject mixed timezone-aware/naive values when bounds are applied, and reject timezone-aware bounds for timezone-naive date values with a clear `ValueError`; never silently assume UTC.
- Use a typed column's declared timezone even when a batch is empty or contains only nulls.
- Preserve original source text; parsing must not overwrite raw columns.

## 4. Business rules — `quality/business_rules.py`

- Use user-supplied callables or Polars Boolean expressions; do not evaluate arbitrary strings with `eval`.
- `True` in the returned Boolean mask means the row violates the rule.
- Each rule has an ID, columns, severity, description, and predicate.
- Do not hard-code Online Retail II negative quantities as failures or Bank `pdays=-1` as invalid.
- Do not use Adult data to make contemporary population or social claims.

## 5. Orchestration — `quality/quality_engine.py`

- Accept a DataFrame or LazyFrame, a configuration, optional profiler output, and optional source metadata.
- Collect a LazyFrame once at the orchestration boundary.
- Return dataset metadata, optional profile, findings, summary counts, overall status, generation time, and tool version.
- Statuses: `pass`, `warning`, `fail`; severities: `info`, `warning`, `error`.
- An `error`-severity violation maps to `fail`; lower severities map to `warning`.

## 6. Reporting — `reporting/report.py`

- Export the same result structure to JSON and HTML.
- JSON export rejects non-finite numbers (`allow_nan=False`) and retains original values.
- Escape every dynamic HTML text/attribute with `html.escape(..., quote=True)` or an equivalent context-safe function. Never insert raw source values as HTML.
- Do not write reports inside `data/raw/`.

## 7. Quality API example

```python
import polars as pl
from polars_profiler import run_quality_checks, export_html_report, export_json_report

frame = pl.read_csv("data/synthetic/synthetic_missing_values.csv")
result = run_quality_checks(
    frame,
    rules={
        "missing": {
            "columns": ["customer_id", "product", "quantity", "unit_price"],
            "treat_empty_strings": True,
            "treat_whitespace_only": True,
            "max_missing_percentage": 0.0,
            "severity": "error",
        },
        "duplicates": {"subset": ["order_id"], "severity": "warning"},
    },
    dataset_metadata={"source": "synthetic_missing_values.csv"},
)
export_json_report(result, "reports/missing_values.json")
export_html_report(result, "reports/missing_values.html")
```

The profiler output can be passed through `profile=`; the [README](../README.md#quick-start) has a complete example.
