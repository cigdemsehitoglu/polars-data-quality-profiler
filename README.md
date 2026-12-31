# Polars Data Quality Profiler

**A Polars-based data profiling, configurable data quality validation, and JSON/HTML reporting toolkit.**

A collaborative open-source project by Çiğdem Şehitoğlu and Aditya Vikram Mahendru (`DeathSurfing`). Profiling, quality validation, and reporting share one Python package while keeping clear module ownership.

> **Current handoff status:** quality-validation and reporting source modules are prepared; profiling-engine files are interface-aligned starter skeletons awaiting Aditya's implementation PR. Quality tests and the downloader are included, but runtime tests and live downloads still need to be executed in a local/CI environment with dependencies and internet access.

## Project purpose

The toolkit is designed to:

1. Load tabular data from CSV, Excel, or Parquet without modifying the source.
2. Describe dataset structure, statistics, and suspicious type patterns.
3. Evaluate configurable missing-value, duplicate, date, and business-rule checks.
4. Combine profiler output and validation findings into one result model.
5. Export JSON and HTML reports with safe HTML escaping.

The v1 scope deliberately excludes databases, APIs, machine learning, dashboards, orchestration systems, and hosted services.

## Start here

1. Read [`docs/PROJECT_OVERVIEW.md`](docs/PROJECT_OVERVIEW.md).
2. Read the shared API and result definitions in [`docs/IMPLEMENTATION_CONTRACT.md`](docs/IMPLEMENTATION_CONTRACT.md).
3. Review [`docs/OWNERSHIP_AND_TASKS.md`](docs/OWNERSHIP_AND_TASKS.md) and [`docs/COLLABORATION_AND_GIT_WORKFLOW.md`](docs/COLLABORATION_AND_GIT_WORKFLOW.md).
4. Before writing source-specific rules, read [`docs/DATASET_CATALOG.md`](docs/DATASET_CATALOG.md) and [`docs/DATA_INTERPRETATION_RULES.md`](docs/DATA_INTERPRETATION_RULES.md).
5. Aditya: follow [`docs/ADITYA_CONTRIBUTION_GUIDE.md`](docs/ADITYA_CONTRIBUTION_GUIDE.md).
6. Çiğdem: follow [`docs/PROJECT_OWNER_DELIVERY_PLAN.md`](docs/PROJECT_OWNER_DELIVERY_PLAN.md).

## Repository layout

```text
.
├── src/polars_profiler/
│   ├── io/                 # Aditya: loader + source metadata (PR pending)
│   ├── profiling/          # Aditya: schema, stats, type analysis, benchmark (PR pending)
│   ├── quality/            # Çiğdem: validation checks and orchestration
│   └── reporting/          # Çiğdem: JSON and HTML reports
├── tests/
│   ├── profiling/          # Aditya-owned tests (placeholders pending PR)
│   ├── quality/            # Çiğdem-owned tests
│   └── integration/        # Project-level quality pipeline tests
├── data/
│   ├── raw/                # Immutable UCI source data
│   ├── synthetic/          # Five small synthetic test fixtures
│   ├── RAW_DATA_MANIFEST.csv
│   └── DATASET_METADATA.json
├── docs/
├── scripts/
├── benchmarks/
├── reports/
├── pyproject.toml
├── requirements-dev.txt
└── LICENSE
```

## Development setup

Python 3.10+ and Polars 1.24+ are required. From the repository root:

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Verify files currently present and run tests:

```bash
python scripts/verify_package.py
python -m pytest
```

Raw UCI binaries are included in the collaboration handoff ZIP for convenience but are intentionally excluded from Git. After cloning the GitHub repository, restore them locally and verify the complete manifest with:

```bash
python scripts/download_datasets.py --dataset all
python scripts/verify_package.py --require-all
```

CI is configured to exercise Polars 1.24.0 and the latest available version. A local result should be recorded only after these commands have actually run.

## Quality validation example

The quality layer can already be used directly with a Polars DataFrame:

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

The complete profiler → quality → reporting example will be enabled after Aditya's profiling PR is implemented and merged.

## Datasets included

Three real UCI datasets are prepared in the handoff archive. Their raw binaries are Git-ignored; collaborators restore them locally from the official UCI archives using the manifest-driven downloader.

- **Online Retail II:** two Excel sheets; the actual workbook header is `Invoice`, which must remain a string to preserve cancellation identifiers beginning with `C`.
- **Bank Marketing:** semicolon-delimited CSV; `unknown` is a literal category and `pdays=-1` is a documented sentinel.
- **Adult:** extensionless CSV-like source files; `adult.test` begins with a control line; the `?` missing marker may have leading whitespace.

Five synthetic CSV fixtures cover missing values, duplicates, invalid dates, mixed types, and business-rule edge cases.

See [`docs/DATASET_CATALOG.md`](docs/DATASET_CATALOG.md) for records, files, and citations. Raw data is immutable.

## Download or verify source datasets

The handoff ZIP includes the real UCI files for convenience. In a fresh Git clone, restore real UCI files from official archives with:

```bash
python scripts/download_datasets.py --dataset all
python scripts/verify_package.py --require-all
```

The downloader verifies byte size and SHA-256 before writing files. It will not overwrite a mismatched existing file unless `--force` is explicitly provided. Synthetic fixtures are project-created and are not downloaded from UCI.

## Licensing and attribution

Project source code is distributed under the MIT License. The three UCI datasets remain under their respective CC BY 4.0 terms; the MIT license does not relicense third-party data. Preserve the citations in [`docs/SOURCE_ATTRIBUTION.md`](docs/SOURCE_ATTRIBUTION.md) and review [`docs/DATA_LICENSES.md`](docs/DATA_LICENSES.md) before redistribution.

## Current completion and remaining work

### Prepared in this handoff

- Unified `src/polars_profiler/` package structure.
- Implemented quality checks: missing values, duplicates, date values, and custom business rules.
- Implemented quality orchestration and JSON/HTML reporting with HTML escaping.
- Prepared quality and integration tests.
- Added checksum-verified UCI archive download script.
- Reconciled API, dataset interpretation, license, ownership, and review documentation.

### Pending

- Aditya's actual loader and profiling implementations, profiling tests, and measured benchmark report.
- Local/CI execution of the Python test suite after installing dependencies.
- Live verification of the UCI downloader on a network-enabled machine.
- GitHub repository creation, collaborator invitation acceptance, and initial push (owner actions; raw UCI binaries are Git-ignored and should not be pushed).

No benchmark values or test-pass claims are made until execution results are recorded.
