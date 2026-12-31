# Project Owner Delivery Plan — Çiğdem

This file separates what is prepared in this handoff from actions still requiring the repository owner. It is a completion tracker, not a claim that every test has passed.

## 1. Deliverables prepared in this package

| Area | File(s) | State |
|---|---|---|
| Missing-value validation | `src/polars_profiler/quality/missing_checks.py` | Implemented; runtime tests pending dependency installation |
| Duplicate validation | `src/polars_profiler/quality/duplicate_checks.py` | Implemented; runtime tests pending dependency installation |
| Date validation | `src/polars_profiler/quality/date_checks.py` | Implemented; runtime tests pending dependency installation |
| Configurable business rules | `src/polars_profiler/quality/business_rules.py` | Implemented; runtime tests pending dependency installation |
| Quality orchestration | `src/polars_profiler/quality/quality_engine.py` | Implemented; runtime tests pending dependency installation |
| JSON/HTML reporting | `src/polars_profiler/reporting/report.py` | Implemented with JSON-safe export and HTML escaping; runtime tests pending |
| Quality unit tests | `tests/quality/` | Prepared for the implemented checks |
| Project integration test | `tests/integration/` | Prepared around the synthetic fixtures |
| Dataset download | `scripts/download_datasets.py` | Implemented; external download not yet executed |
| Package integrity | `scripts/verify_package.py` | Read-only verifier retained and strengthened |
| Contract and handoff documentation | `docs/` and `README.md` | Rewritten to match shared decisions |

## 2. Three Aditya deliverables still required

The profiling starter files are in the correct locations, but are not completed implementations.

1. **Loader and source metadata:** implement `src/polars_profiler/io/loader.py`, including `load_dataset`, `describe_source`, `file_format`, eager/lazy behavior, and explicit Excel sheet selection.
2. **Profiling engine:** implement `schema_profiler.py`, `statistics_profiler.py`, `type_analyzer.py`, and `benchmark.py` according to the shared contract.
3. **Profiling tests and evidence:** complete `tests/profiling/`, provide actual benchmark results in `benchmarks/BENCHMARK_RESULTS_TEMPLATE.md`, and open a focused PR with a short handoff note.

## 3. Three owner actions still required

1. **Create the GitHub repository and invite Aditya.** Create `cigdemsehitoglu/polars-data-quality-profiler` as Public, with the Python `.gitignore`, README, and MIT code license. Invite `DeathSurfing` with Write access. Aditya must accept the invitation.
2. **Run local verification.** In VS Code terminal, from the repository root:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   python -m pip install -r requirements-dev.txt
   python scripts/verify_package.py
   python scripts/download_datasets.py --dataset all
   python scripts/verify_package.py --require-all
   python -m pytest
   ```

   Record the real command output in the PR or project notes. Do not describe tests as passing until they have actually run.
3. **Review and integrate Aditya's PR.** Check the actual implementation against `docs/ADITYA_REVIEW_AND_DECISIONS.md`, run the full test suite, and add integration coverage for the profiler → quality engine → JSON/HTML report flow.

## 4. Dataset work: what is already available and what is still needed

- All three real UCI datasets and all five synthetic fixtures are included in this handoff ZIP. The raw UCI binaries are deliberately Git-ignored so the large Excel workbook is not pushed; synthetic fixtures remain tracked.
- Original raw/synthetic file sizes and SHA-256 values passed the original manifest verification before packaging edits.
- No additional dataset upload from Çiğdem is required for the current v1 scope.
- The downloader uses official UCI archive download links, but its live execution still needs to be tested on a machine with internet access. The verification script skips missing Git-ignored raw files by default; use `--require-all` after restoration.
- If a URL or archive member changes, update the manifest deliberately and re-check expected hashes. Do not weaken checksum verification to force a download to pass.

## 5. Suggested order

1. Create the public GitHub repository and add `DeathSurfing`.
2. Push this package as the initial project baseline.
3. Ask Aditya to open his profiling PR against `src/polars_profiler/` and `tests/profiling/`.
4. Install the environment and run the quality tests locally.
5. Review and merge the profiling PR only after the contract and tests pass.
6. Add a full end-to-end example and actual benchmark results; then update the README status.

## 6. Important completion boundary

The profiling engine is not complete in this handoff. Quality and reporting source files are implemented, but runtime tests could not be executed in this build environment: Polars was not installed, and package installation could not reach the Python package index because network name resolution was unavailable. The downloader is prepared and its dry-run passed against the supplied files, but live UCI archive retrieval has not been verified here. Keep these limitations visible until the checks are completed.
