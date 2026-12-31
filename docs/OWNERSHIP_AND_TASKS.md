# Ownership and Task Split

The project has one repository and one Python package: `polars_profiler`. Ownership is divided by responsibility, not by separate applications.

## Aditya — profiling engine

| Module | Responsibility | Expected output |
|---|---|---|
| `io/loader.py` | CSV, XLSX, Parquet loading; explicit options; eager/lazy where supported; source metadata | DataFrame/LazyFrame and JSON-safe source description |
| `profiling/schema_profiler.py` | Row/column counts, ordered columns, names, dtypes, categories | JSON-safe schema summary |
| `profiling/statistics_profiler.py` | Null/unique counts and percentages, category summaries, quantiles, top values, `settings` | Contract-compliant statistics payload |
| `profiling/type_analyzer.py` | Suspicious type inference and mixed-value evidence | Observations, not business pass/fail decisions |
| `profiling/benchmark.py` | Reproducible runtime/memory measurements | Structured results and methodology |
| `tests/profiling/` | Normal, edge, error, and source-specific tests | Passing pytest suite |
| `PROFILING_ENGINE_NOTES.md` | Public API and methodology | Updated profiling notes |
| `benchmarks/` | Actual benchmark evidence | Completed report with real measurements |

## Çiğdem — quality, reporting, and project integration

| Module | Responsibility |
|---|---|
| `quality/missing_checks.py` | Configurable null, blank, and marker-token checks |
| `quality/duplicate_checks.py` | Exact-row and configured-key duplicate checks |
| `quality/date_checks.py` | Explicit-format parsing and date-range checks |
| `quality/business_rules.py` | Explicit callable/Polars-expression business rules |
| `quality/quality_engine.py` | Orchestrate checks and normalize findings/statuses |
| `reporting/report.py` | JSON and HTML output with safe escaping |
| `scripts/download_datasets.py` | Retrieve official archives and verify expected file hashes |
| Project docs/tests | Dataset catalog, README, integration checks, ownership, and interpretation rules |

## Shared responsibilities

- Keep `docs/IMPLEMENTATION_CONTRACT.md` as the single shared interface reference.
- Review one another's pull requests.
- Integrate profiling → quality → reporting end to end.
- Check raw-data checksums before and after source-related work.
- Review benchmark claims and release notes.

## Boundaries

- Profiling describes what is present; quality checks decide whether configured policy is violated.
- Aditya may report missing counts; Çiğdem's rules decide whether they exceed configured thresholds.
- Distinct counts are not duplicate-row checks.
- Type observations are not business-rule failures.
- Neither contributor silently cleans, casts, drops, deduplicates, or rewrites raw source data.
