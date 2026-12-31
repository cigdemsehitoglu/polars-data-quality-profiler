# Polars Data Quality Profiler

**A Polars-based data profiling, configurable data quality validation, and JSON/HTML reporting toolkit.**

A collaborative open-source project by Çiğdem Şehitoğlu and Aditya Vikram Mahendru (`DeathSurfing`).

## What it does

1. Loads tabular data from CSV, Excel, or Parquet without modifying the source.
2. Describes dataset structure, statistics, and suspicious type patterns.
3. Evaluates configurable missing-value, duplicate, date, and business-rule checks.
4. Combines the profile and the findings into one result.
5. Exports JSON and HTML reports with safe HTML escaping.

Profiling only describes the data. Whether a value is acceptable is decided by the rules you configure. Delimiters, sheet names, missing markers, and date formats are configured too, not guessed.

Databases, APIs, machine learning, dashboards, orchestration systems, and hosted services are out of scope for v1.

## Architecture and workflow

The architecture separates observation from policy: the profiler describes the data, while configured quality rules decide whether findings are acceptable.

### Architecture

```mermaid
flowchart LR
    A[CSV / Excel / Parquet] --> B[Dataset loader]
    B --> C[Polars DataFrame or LazyFrame]
    C --> D[Profiling engine]
    C --> E[Quality validation engine]
    D -->|optional profile| E
    D --> F[Result envelope]
    E --> F
    F --> G[JSON report]
    F --> H[HTML report]
```

### Contribution workflow

```mermaid
flowchart TD
    I[GitHub Issue] --> B[Create feature branch]
    B --> C[Commit a focused change]
    C --> P[Open pull request against main]
    P --> R[Peer review]
    P --> T[Automated tests: Polars 1.24 and latest]
    P -. Review notes, walkthroughs, temporary reports .-> A[Pull Request Artifacts]
    R --> M[Approval and checks pass]
    T --> M
    M --> X[Merge to main]
```

Track work in GitHub Issues. Keep temporary review evidence attached to the relevant pull request; keep permanent, user-facing documentation in the repository.

## Installation

Python 3.10+ and Polars 1.24+ are required. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[excel]"
```

Leave out `[excel]` if you do not need to read Excel files.

## Quick start

This runs on a small file that is part of the repository:

```python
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

path = "data/synthetic/synthetic_missing_values.csv"
frame = load_dataset(path)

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
    profile={
        "source": describe_source(path),
        "schema": profile_schema(frame),
        "statistics": profile_statistics(frame),
        "types": analyze_types(frame),
    },
    dataset_metadata={"source": "synthetic_missing_values.csv"},
)

export_json_report(result, "reports/missing_values.json")
export_html_report(result, "reports/missing_values.html")
```

`profile` is optional, and each function also works on its own.

## Datasets

The project is tested with five small synthetic files, which are included, and three real datasets from the UCI Machine Learning Repository, which are not:

- **Online Retail II:** two Excel sheets; the actual workbook header is `Invoice`, which must remain a string to preserve cancellation identifiers beginning with `C`.
- **Bank Marketing:** semicolon-delimited CSV; `unknown` is a literal category and `pdays=-1` is a documented sentinel.
- **Adult:** extensionless CSV-like source files; `adult.test` begins with a control line; the `?` missing marker may have leading whitespace.

[`data/README.md`](data/README.md) explains how to restore the real files.

## Documentation

| Document | Contents |
|---|---|
| [Profiling notes](docs/PROFILING_ENGINE_NOTES.md) | Loading options, profile output, type observations, and limitations |
| [Quality validation](docs/QUALITY_VALIDATION_SPEC.md) | The checks, their configuration, and the reports |
| [Implementation contract](docs/IMPLEMENTATION_CONTRACT.md) | Public functions and result formats |
| [Dataset catalog](docs/DATASET_CATALOG.md) | Files, sizes, and sources of each dataset |
| [Data interpretation rules](docs/DATA_INTERPRETATION_RULES.md) | Values that look wrong but are not |
| [Benchmark results](benchmarks/BENCHMARK_RESULTS.md) | Measured time and memory |

To contribute, see [`CONTRIBUTING.md`](CONTRIBUTING.md).

## License

The code is distributed under the [MIT License](LICENSE). The three UCI datasets remain under CC BY 4.0; [`docs/DATA_LICENSES.md`](docs/DATA_LICENSES.md) has the required citations.
