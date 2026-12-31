# Aditya Contribution Guide — Profiling Engine

Hi Aditya,

The project now uses one canonical package and one shared contract. Please target the paths below in your profiling-engine pull request.

## Your implementation paths

| Module | Required contribution |
|---|---|
| `src/polars_profiler/io/loader.py` | CSV/XLSX/Parquet loading, source metadata, eager/lazy handling, clear errors |
| `src/polars_profiler/profiling/schema_profiler.py` | Dataset shape, ordered column names, stable dtype/category values |
| `src/polars_profiler/profiling/statistics_profiler.py` | Null/unique counts, percentages, category-specific statistics, `settings` |
| `src/polars_profiler/profiling/type_analyzer.py` | Full/sample type observations with evidence and documented limitations |
| `src/polars_profiler/profiling/benchmark.py` | Reproducible timing/memory results and environment metadata |
| `tests/profiling/` | Unit, edge-case, error, serialization, and source-specific tests |
| `benchmarks/BENCHMARK_RESULTS_TEMPLATE.md` | Actual measured results only; no estimates |

## Mandatory shared interfaces

See [`IMPLEMENTATION_CONTRACT.md`](IMPLEMENTATION_CONTRACT.md). In particular:

- `load_dataset(..., file_format=None, ...)`
- `describe_source(..., file_format=None, ...)`
- `benchmark_dataset(..., file_format=None, ...)`
- `profile_statistics` includes `category`, `non_null_count`, and top-level `settings`.
- Null is excluded from `unique_count`.
- `null_percentage` denominator is all rows; top-value percentage denominator is non-null rows.
- Multi-sheet Excel workbooks require explicit selection in `load_dataset`.
- The original frame and raw source files are not silently changed.

## Source-specific test cases

- Bank Marketing: semicolon delimiter; literal `unknown` is not automatically null; `pdays=-1` is a documented sentinel.
- Adult: use `file_format="csv"`; `adult.data` has no header; `adult.test` has one leading control line; the missing marker is `?` and may have surrounding whitespace in raw rows. Trim only a temporary comparison value; do not normalize the source.
- Adult blank final row: preserve the all-null row when produced by the agreed reader behavior; do not silently drop it.
- Online Retail II: actual workbook column is `Invoice`; preserve it as string so cancellation identifiers beginning with `C` remain intact; keep the two sheets distinct.

## Test and benchmark expectations

Run the minimum Polars version (1.24.0) and a current version. Use small deterministic fixtures for normal cases and narrowly scoped real-data tests for source quirks. Do not assert platform-specific speed thresholds. Report exact environment, repetitions, units, and measured operation in the benchmark file.

## Pull request scope

Open one focused PR for the profiling engine. Include:

1. implementation code;
2. profiling tests;
3. updated profiling notes;
4. actual benchmark output, or a clear note explaining which measurements remain outstanding;
5. a short handoff summary and test commands/results.

Do not add or modify raw data files. Do not create a second `polars_profiler` package under a contributor-specific directory.
