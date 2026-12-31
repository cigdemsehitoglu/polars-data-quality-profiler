# Profiling Engine Notes

> **Contribution status:** the loader and the three profilers are implemented. The benchmark is still marked `NotImplementedError` and follows in the next pull request.

The profiling engine describes the source and observed values. It must not decide whether a value is acceptable, and it must never silently change source values. Quality policy belongs to the quality-validation layer.

## Quick start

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
- **Adult has one extra row.** Both files end with a blank line, which loads as an all-null row: 32,562 and 16,282 rows instead of 32,561 and 16,281. The loader keeps it, and `analyze_types` reports it as `all_null_rows`.
- **Adult values start with a space.** The missing marker is `" ?"`, not `"?"`, and most numeric columns load as text. Checks need to trim before comparing.
- **Headerless column names depend on the Polars version:** they start at `column_1` in Polars 1 and `column_0` in Polars 2. Pass `new_columns=[...]` if rules refer to columns by name.
- **`Customer ID` in Online Retail II is null** in 107,927 rows of the first sheet and 135,080 of the second. These are real gaps in the source.

## Profiling output schema

[`sample_profile_output.json`](sample_profile_output.json) shows the complete output of all four functions for `synthetic_mixed_types.csv`.

### `describe_source`

`sheet_name` and `sheet_names` are null for CSV and Parquet. When a workbook has several sheets and none was chosen, `sheet_name` is null and `sheet_names` lists the options.

### `profile_schema`

`category` is one of `numeric`, `text`, `boolean`, `temporal`, `nested`, `null` or `other`.

### `profile_statistics`

`settings` records the `quantiles` and `top_n` that were used. Each column has `name`, `dtype`, `category`, `null_count`, `null_percentage`, `non_null_count`, `unique_count` and `statistics`, as agreed in [`IMPLEMENTATION_CONTRACT.md`](docs/IMPLEMENTATION_CONTRACT.md).

The keys in `statistics` depend on the column's `category`:

| `category` | Keys in `statistics` |
|---|---|
| `numeric` | `nan_count`, `infinite_count`, `min`, `max`, `mean`, `median`, `std`, `quantiles` |
| `temporal` | `min`, `max` |
| `text`, `boolean` | `top_values`, `is_truncated` |
| `nested`, `null`, `other` | none (`{}`) |

- Percentages run from 0 to 100. They are null when there is nothing to divide by.
- `null_percentage` is a share of all rows. A top value's `percentage` is a share of the non-null values.
- `unique_count` ignores nulls.
- Numeric summaries cover finite values. NaN and infinity are counted in `nan_count` and `infinite_count`, and NaN is not a null.
- `std` is the sample standard deviation. Quantiles interpolate linearly.
- Top values are sorted by count, then by value. `is_truncated` says whether there are more. `top_n` can be 1 to 1000.
- Blank text is not a null. `value_patterns` in `analyze_types` counts it.
- Dates become ISO 8601 strings, and durations become seconds. Dates outside the years 1 to 9999 are written the way Polars prints them, such as `+20226-01-05`. Statistics of decimal columns are computed as floats.

### `analyze_types`

The top-level `observations` are about the file as a whole. `values_analyzed` is the number of non-null values that were looked at; with `sample_size`, that covers only the sample, while `dataset` always describes the whole file.

Examples and top values are raw source values. Escape them before writing them to HTML.

## Type-analysis methodology

**Full scan or sample.** Every row is analysed by default. `sample_size=n` uses at most `n` evenly spaced rows. That is repeatable and covers the whole file, but rare values can be missed, and counts then describe the sample. `scan` records the mode and row counts.

**Method.** Each distinct text value is trimmed for matching and put into one pattern: blank, integer, decimal, boolean, ISO date, other date or text. The mix of patterns gives the column's `apparent_type` and its observations.

| Column | Possible `apparent_type` |
|---|---|
| Text | `integer`, `decimal`, `boolean`, `date`, `mixed`, `text`, or `blank` when there is nothing but blank strings or no rows |
| Any type, all values null | `null` |
| Everything else | The same as `category` |

A real integer column therefore says `numeric`, while integers stored as text say `integer`.

Blank text and impossible dates have no code of their own; judging them is left to the quality checks. Blank text is counted in `value_patterns`, and `2026-13-01` counts as a date because of its shape. A missing-value marker such as `?` counts as text, so a column of numbers that contains one is `mixed`.

| Code | Reported when |
|---|---|
| `numeric_stored_as_text`, `boolean_stored_as_text`, `date_stored_as_text` | Every non-blank value fits that type, but the column is text |
| `mixed_numeric_and_text`, `mixed_date_and_text` | Some values fit and others do not. The count and examples show the smaller group. A column that mixes numbers and dates reports both |
| `mixed_boolean_representations` | Several styles are used, such as `true` and `yes` |
| `mixed_date_formats` | ISO dates appear next to another format |
| `leading_zeros` | Numeric-looking values that a cast would change, such as `007` |
| `surrounding_whitespace` | Whitespace around values |
| `placeholder_tokens` | Common missing-value markers: `?`, `-`, `--`, `n/a`, `na`, `nan`, `null`, `none`, `unknown` and `missing`, ignoring case and surrounding whitespace. They stay as they are |
| `whole_number_floats` | A float column that holds only whole numbers |
| `all_null_rows` (file) | Rows that are null in every column |
| `possible_wrong_delimiter` (file) | A single column whose name and values contain another delimiter |
| `possible_missing_header` (file) | Column names that are numbers |

**Known false positives**

- Codes that legitimately mix digits and letters, such as `StockCode` in Online Retail II, are reported as mixed.
- `unknown` in Bank Marketing is a real category, but it is reported as a placeholder.
- Version-like text such as `1.2.2026` looks like a date.
- Column names that are years look like a missing header.

**Known false negatives**

- Numbers with thousands separators, currency symbols or decimal commas count as text.
- Dates with month names count as text.
- Values that were already lost on load, for example through `ignore_errors=True`, cannot be seen.
- Rows with too few fields are padded with nulls by the Polars CSV reader and are not reported separately.

## Source-specific behavior to preserve

- **Online Retail II:** actual workbook header is `Invoice`; preserve it as string so `C...` cancellation identifiers are not converted to null. Keep its two sheets separate. Negative quantities may represent returns/cancellations.
- **Bank Marketing:** delimiter is `;`; literal `unknown` is a category, and `pdays=-1` is a sentinel.
- **Adult:** `adult.data` has no header; `adult.test` starts with a control line and target labels include a trailing period; use `file_format="csv"`. Compare the `?` marker with optional temporary whitespace trimming. Preserve the all-null final row if produced by the agreed reader behavior.

## Performance and limitations

- **Lazy frames are executed by the profilers, and each one reads the source again.** `profile_schema` needs a query for the row count; Parquet can answer it from metadata, but CSV has to be read. When running all three on a file that fits in memory, load it eagerly.
- **Unique counts, top values and the type analysis are the expensive steps.** They keep each column's distinct values in memory, so columns with many long distinct texts cost the most.
- Excel files are always read fully into memory.
- **Tables with hundreds of numeric columns are slow with Polars 2.2.** `profile_statistics` took about 4 seconds for 200 columns, against about 0.1 seconds with Polars 1.24.

Benchmark results belong in [`benchmarks/BENCHMARK_RESULTS_TEMPLATE.md`](benchmarks/BENCHMARK_RESULTS_TEMPLATE.md). No values should be entered until measured. Profiling test ownership and required cases are in [`docs/ADITYA_CONTRIBUTION_GUIDE.md`](docs/ADITYA_CONTRIBUTION_GUIDE.md).
