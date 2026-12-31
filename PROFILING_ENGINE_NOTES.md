# Profiling Engine Notes

> **Contribution status:** the loader (`load_dataset`, `describe_source`) is implemented. The profilers and the benchmark are still marked `NotImplementedError` and follow in the next two pull requests.

The profiling engine describes the source and observed values. It must not decide whether a value is acceptable, and it must never silently change source values. Quality policy belongs to the quality-validation layer.

## Quick start once the profilers are merged

```python
from polars_profiler import (
    analyze_types,
    describe_source,
    load_dataset,
    profile_schema,
    profile_statistics,
)

path = "data/raw/uci_bank_marketing/bank-full.csv"
options = {"separator": ";"}
frame = load_dataset(path, **options)
profile = {
    "source": describe_source(path, **options),
    "schema": profile_schema(frame),
    "statistics": profile_statistics(frame),
    "types": analyze_types(frame),
}
```

The two loader functions work now. The rest runs once the profilers are merged.

## Public API

| Function | Expected return |
|---|---|
| `load_dataset(path, *, lazy=False, file_format=None, **reader_options)` | `DataFrame` or supported `LazyFrame` |
| `describe_source(path, *, file_format=None, **reader_options)` | JSON-safe source metadata |
| `profile_schema(frame)` | Row/column counts, ordered names, dtypes, categories |
| `profile_statistics(frame, *, quantiles=(0.25, 0.50, 0.75), top_n=10)` | JSON-safe per-column statistics plus settings |
| `analyze_types(frame, *, sample_size=None)` | Type observations with evidence |
| `benchmark_dataset(path, *, repetitions=3, lazy=False, file_format=None, **reader_options)` | Environment and measured runtime/memory data |

Loader errors derive from `LoaderError` (`ValueError`): `UnsupportedFormatError`, `ReaderOptionError`, and `DatasetReadError`. Missing files raise `FileNotFoundError`.

## Agreed decisions

1. Percentages use a 0–100 scale.
2. `unique_count` excludes null values.
3. Every statistics column has `name`, `dtype`, `category`, `null_count`, `null_percentage`, `non_null_count`, `unique_count`, and `statistics`.
4. `profile_statistics` includes `dataset`, `settings`, and `columns` at the top level.
5. `null_percentage` uses all rows; `top_values[].percentage` uses non-null values.
6. `load_dataset` returns only a frame. `describe_source` returns metadata.
7. Adult extensionless files use `file_format="csv"`.
8. Multi-sheet workbooks require explicit selection in `load_dataset`; one-sheet workbooks may select automatically.
9. Preserve the trailing all-null Adult row when it is produced by the agreed reader behavior.
10. Polars 1.24.0 is the declared minimum; CI must test 1.24.0 and latest before compatibility is claimed.

## Reader behavior

Options are passed to the matching Polars reader. Unknown options raise an error that lists the accepted ones. Eager and lazy readers accept slightly different options; for example, `columns` works only when eager.

| Format | Eager | Lazy | Notes |
|---|---|---|---|
| CSV | `pl.read_csv` | `pl.scan_csv` | The comma is only the default; set `separator` for anything else |
| Parquet | `pl.read_parquet` | `pl.scan_parquet` | |
| XLSX | `pl.read_excel` | raises | Polars has no lazy Excel reader. Needs `fastexcel`, which the `excel` extra installs. Older Polars versions, including 1.24, also need `pyarrow`; the extra covers it |

The format comes from the file extension. Files without a known one, such as `adult.data`, need `file_format="csv"`; the loader does not guess.

Three defaults differ from Polars. All can be overridden.

- **Excel types are inferred from every row** (`infer_schema_length=None`). By default, Polars looks at the first rows only. In Online Retail II it then reads `Invoice` as an integer and turns every cancelled invoice (`C...`) and three `A...` invoices per sheet into null: 10,209 values in the first sheet and 9,291 in the second, without an error.
- **Empty Excel rows and columns are kept** (`drop_empty_rows=False`, `drop_empty_cols=False`).
- **Paths are literal** (`glob=False`), so `part[1].csv` means that file.

A lazy load reads only the header or metadata. Malformed rows further down raise a Polars error when a profiler runs, not a `LoaderError` at load time.

### Excel sheet behavior

- `load_dataset` raises when a workbook has several sheets and none is chosen. A single sheet is selected automatically.
- `describe_source` lists `sheet_names` in that case and leaves `sheet_name` null.
- Keep the Online Retail II sheets separate; do not merge periods during loading.

### Options for the supplied datasets

```python
import polars as pl

from polars_profiler import load_dataset

bank = load_dataset("data/raw/uci_bank_marketing/bank-full.csv", separator=";")
adult_train = load_dataset(
    "data/raw/uci_adult/adult.data", file_format="csv", has_header=False
)
adult_test = load_dataset(
    "data/raw/uci_adult/adult.test", file_format="csv", has_header=False, skip_rows=1
)
retail = load_dataset(
    "data/raw/uci_online_retail_ii/online_retail_II.xlsx",
    sheet_name="Year 2009-2010",
    schema_overrides={"Invoice": pl.String},
)
```

What to expect from them:

- **The invoice column is called `Invoice`.** `InvoiceNo` is the name in UCI's documentation, not in the file. An override for a column that does not exist raises an error for Excel, but Polars ignores it for CSV.
- **The `Invoice` override is a safeguard.** The full type scan already gives the same result; the override keeps it that way if the inference settings change.
- **Adult has one extra row.** Both files end with a blank line, which loads as an all-null row: 32,562 and 16,282 rows instead of 32,561 and 16,281. The loader keeps it.
- **Adult values start with a space.** The missing marker is `" ?"`, not `"?"`, and most numeric columns load as text. Checks need to trim before comparing.
- **Headerless column names depend on the Polars version:** they start at `column_1` in Polars 1 and `column_0` in Polars 2. Pass `new_columns=[...]` if rules refer to columns by name.
- **`Customer ID` in Online Retail II is null** in 107,927 rows of the first sheet and 135,080 of the second. These are real gaps in the source.

## Statistics output schema

The full illustrative example is `sample_profile_output.json`. The combined envelope keys are `source`, `schema`, `statistics`, and `types`.

```json
{
  "dataset": {"row_count": 100, "column_count": 3},
  "settings": {"quantiles": [0.25, 0.5, 0.75], "top_n": 10},
  "columns": [
    {
      "name": "customer_id",
      "dtype": "Int64",
      "category": "numeric",
      "null_count": 5,
      "null_percentage": 5.0,
      "non_null_count": 95,
      "unique_count": 90,
      "statistics": {}
    }
  ]
}
```

### Category-specific `statistics` keys

| `category` | Expected statistics |
|---|---|
| `numeric` | `finite_count`, `nan_count`, `infinite_count`, `min`, `max`, `mean`, `median`, `std`, `quantiles` |
| `temporal` | `min`, `max` |
| `text` | `top_values`, `is_truncated`, `empty_count`, `whitespace_only_count`, `min_length`, `max_length` |
| `boolean` | `top_values`, `is_truncated` |
| `nested`, `null`, `other` | `{}` unless another field is agreed |

- Numeric summaries cover finite values. NaN and infinity are counted separately; NaN is not a Polars null.
- `std` is sample standard deviation; quantiles use linear interpolation.
- Top values are sorted by count, then by value. `top_n` is configurable and bounded to 1–1000.
- Text summaries distinguish null, empty, and whitespace-only values.
- Dates are rendered as ISO 8601 strings; durations are rendered in seconds.
- Convert values to JSON-safe forms; `json.dumps(result, allow_nan=False)` must succeed.

## Type-analysis methodology

The supplied design proposes a full scan by default and a repeatable, evenly spaced sample when `sample_size` is set. The result records scan mode, sample size, and rows analyzed. Sampling can miss rare values, so sample-based counts must be labelled as sample observations.

Proposed value patterns include blank, integer, decimal, boolean, ISO date, other date, and text. Observations may include `numeric_stored_as_text`, `boolean_stored_as_text`, `date_stored_as_text`, mixed numeric/text values, mixed boolean/date formats, impossible ISO dates, leading zeros, surrounding whitespace, blank strings, placeholder tokens, whole-number floats, all-null columns/rows, possible wrong delimiters, and possible missing headers.

These observations are evidence, not quality verdicts. Known false positives include legitimate codes containing letters and digits (such as `StockCode`) and literal categories such as `unknown` in Bank Marketing. Values already lost during loading cannot be recovered by the type analyzer.

Examples and top values are raw source values. Escape them before writing them to HTML; do not modify JSON/profile values for presentation.

## Source-specific behavior to preserve

- **Online Retail II:** actual workbook header is `Invoice`; preserve it as string so `C...` cancellation identifiers are not converted to null. Keep its two sheets separate. Negative quantities may represent returns/cancellations.
- **Bank Marketing:** delimiter is `;`; literal `unknown` is a category, and `pdays=-1` is a sentinel.
- **Adult:** `adult.data` has no header; `adult.test` starts with a control line and target labels include a trailing period; use `file_format="csv"`. Compare the `?` marker with optional temporary whitespace trimming. Preserve the all-null final row if produced by the agreed reader behavior.

## Performance, tests, and limitations

Lazy profiling may execute the source more than once. Schema row counts, unique counts, top values, and type analysis may require data scans. Excel is eager-only. Use synthetic fixtures for fast tests and run larger real datasets deliberately.

Benchmark results belong in [`benchmarks/BENCHMARK_RESULTS_TEMPLATE.md`](benchmarks/BENCHMARK_RESULTS_TEMPLATE.md). No values should be entered until measured. Profiling test ownership and required cases are in [`docs/ADITYA_CONTRIBUTION_GUIDE.md`](docs/ADITYA_CONTRIBUTION_GUIDE.md).
