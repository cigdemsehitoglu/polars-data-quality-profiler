# Contributing

Thanks for contributing to Polars Data Quality Profiler.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

## Checks before opening a pull request

```bash
python scripts/verify_package.py
python -m pytest
```

Tests that need a raw UCI file are skipped until it is restored; see [`data/README.md`](data/README.md).

## Pull requests

- Changes reach `main` through a pull request. Keep each one focused on one logical change.
- Add or update tests when behavior changes.
- Keep public APIs aligned with [`docs/IMPLEMENTATION_CONTRACT.md`](docs/IMPLEMENTATION_CONTRACT.md). Discuss changes to signatures or result keys first, and update that file.
- Do not modify files in `data/raw/`, and do not write reports there.
- Publish only benchmark numbers that were measured.
- Keep the UCI citations and the boundary between the code and data licenses.
- Credit co-authors only for work they actually did and agree to be credited for.

## Review checklist

- Are raw input values preserved?
- Are delimiter, header and sheet choices explicit?
- Are missing markers and sentinel values read the way [`docs/DATA_INTERPRETATION_RULES.md`](docs/DATA_INTERPRETATION_RULES.md) describes?
- Are results JSON-safe and documented?
- Are errors clear rather than silently swallowed?
- Do the tests pass on Polars 1.24.0 and the latest version?

## Who maintains what

| Area | Code | Tests | Maintainer |
|---|---|---|---|
| Loading and profiling | `io/`, `profiling/`, `benchmarks/` | `tests/profiling/` | Aditya (`DeathSurfing`) |
| Quality checks and reports | `quality/`, `reporting/` | `tests/quality/`, `tests/integration/` | Çiğdem (`cigdemsehitoglu`) |
| Datasets and project documentation | `data/`, `scripts/`, `docs/` | | Çiğdem (`cigdemsehitoglu`) |
