# Implementation Contract

**Status:** agreed integration contract, 31 December 2026. Any breaking change must be discussed by both contributors before implementation.

This document is the single source of truth for public interfaces and result semantics across profiling, quality validation, and reporting.

## 1. Shared types and guarantees

- Runtime: Python 3.10+ and Polars 1.24+.
- Frames: `polars.DataFrame` and `polars.LazyFrame` where supported.
- Paths: `str` or `pathlib.Path`.
- Results: JSON-serializable Python dictionaries, lists, strings, numbers, booleans, and nulls. No Polars objects may escape into report payloads.
- Source preservation: no silent cast, trim, fill, drop, deduplication, sorting, or rewrite of caller data. Any comparison normalization must be transient and documented.
- Errors: invalid paths, unsupported formats, ambiguous workbook selection, and incompatible reader options must fail clearly.

## 2. Profiling API — Aditya

```python
load_dataset(
    path,
    *,
    lazy=False,
    file_format=None,
    **reader_options,
)

describe_source(
    path,
    *,
    file_format=None,
    **reader_options,
)

profile_schema(frame)
profile_statistics(frame, *, quantiles=(0.25, 0.50, 0.75), top_n=10)
analyze_types(frame, *, sample_size=None)

benchmark_dataset(
    path,
    *,
    repetitions=3,
    lazy=False,
    file_format=None,
    **reader_options,
)
```

`load_dataset` returns only a DataFrame or LazyFrame. `describe_source` returns JSON-safe source metadata. `file_format` accepts `csv`, `xlsx`, or `parquet` and must be explicit when a file extension cannot identify the format, including `adult.data` and `adult.test`.

### Loader behavior

- CSV: eager `read_csv`, lazy `scan_csv`.
- Parquet: eager `read_parquet`, lazy `scan_parquet`.
- XLSX: eager only; `lazy=True` raises a documented error. `fastexcel` is the expected engine dependency.
- A workbook with multiple sheets requires an explicit `sheet_name`. Do not silently select the first sheet.
- A workbook with one sheet may select it automatically.
- `describe_source` may list `sheet_names` for a multi-sheet workbook even when no sheet has been selected. `load_dataset` still raises in that ambiguous case.
- Reader options are passed through only when valid for the selected format/mode. Do not silently discard unknown options.
- Paths are literal by default; do not implicitly glob.

### Profiling result envelope

The combined profile envelope uses these top-level keys:

```json
{
  "source": {},
  "schema": {},
  "statistics": {},
  "types": {}
}
```

These keys contain the outputs of `describe_source`, `profile_schema`, `profile_statistics`, and `analyze_types`, respectively. Function names are not used as envelope keys.

### `profile_statistics` contract

Top-level keys: `dataset` (`row_count`, `column_count`), `settings` (effective `quantiles` and `top_n`), and `columns` (ordered per-column results).

Every column contains these required fields:

| Field | Meaning |
|---|---|
| `name` | Original column name |
| `dtype` | Polars dtype rendered as a stable string |
| `category` | `numeric`, `text`, `boolean`, `temporal`, `nested`, `null`, or `other` |
| `null_count` | Number of true Polars nulls |
| `null_percentage` | `null_count / row_count * 100`; denominator is all rows |
| `non_null_count` | `row_count - null_count` |
| `unique_count` | Distinct non-null values; null is excluded |
| `statistics` | Category-specific descriptive statistics |

For `top_values`, `percentage` is calculated against non-null values, not total rows. Percentages use a 0–100 scale. If a denominator is zero, return null rather than NaN or Infinity. The complete payload must pass `json.dumps(result, allow_nan=False)`.

### Other profiler boundaries

- `profile_schema` describes structure; it does not decide validity.
- `analyze_types` reports observations and evidence; it does not cast, clean, or label business violations.
- `benchmark_dataset` records environment, operation, repetition count, timing units, and memory method/units. No unmeasured result may be published.
- LazyFrame operations that execute a query/collect data must be documented. Eager loading is recommended when running several profiles on an in-memory-sized file.

## 3. Quality API — Çiğdem

```python
check_missing_values(frame, *, columns=None, missing_tokens=None,
                     trim_tokens=False, treat_empty_strings=False,
                     treat_whitespace_only=False, max_missing_count=None,
                     max_missing_percentage=None, severity="warning")

check_duplicates(frame, *, subset=None, severity="warning",
                  include_examples=False, max_examples=5)

check_date_values(frame, *, date_columns, min_dates=None, max_dates=None,
                  severity="warning")

check_business_rules(frame, *, rules)

run_quality_checks(frame, *, rules=None, profile=None,
                   dataset_metadata=None, include_passes=True,
                   tool_version="0.1.0")
```

A missing `rules` family means that family is disabled. Supported keys: `missing`, `duplicates`, `dates`, and `business`. Business predicates return a Boolean mask where `True` means the row violates the rule. Arbitrary expression strings and `eval` are not supported.

Each finding includes `rule_id`, `status`, `severity`, `count`, `row_count` where applicable, explanatory `message`, and structured `details`. Status values: `pass`, `warning`, `fail`. Severity values: `info`, `warning`, `error`. An error-severity violation maps to `fail`; info/warning violations map to `warning`.

## 4. Reporting API — Çiğdem

```python
export_json_report(result, output_path)
export_html_report(result, output_path)
render_html_report(result)
```

JSON export preserves source values and writes with `allow_nan=False`. HTML output escapes every dynamic text/attribute value with `html.escape(..., quote=True)` or an equivalent context-safe mechanism. Raw source values must never be inserted as markup. Reports must not be written under `data/raw/`.

## 5. Integration and versioning

- Aditya owns `io/` and `profiling/` modules plus their unit tests and profiling benchmark evidence.
- Çiğdem owns `quality/`, `reporting/`, data-source tooling, project-level tests, and project documentation.
- Changes to public signatures, result keys, or denominator semantics require discussion and an update to this file before implementation diverges.
- Contributors work in focused branches and submit pull requests against the default branch.
