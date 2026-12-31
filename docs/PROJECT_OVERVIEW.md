# Project Overview

## Goal

Build a compact, reusable data-quality toolkit using Polars. A user can point it at a CSV, Excel workbook, or Parquet file, inspect structure and statistics, run explicit validation rules, and export machine-readable JSON and readable HTML reports.

## Intended workflow

1. Load a source file without changing it.
2. Profile schema, statistics, and suspicious type patterns.
3. Run configurable missing, duplicate, date, and business-rule checks.
4. Combine source metadata, profile output, and validation findings.
5. Export JSON and HTML reports to a separate output location.

## Design principles

- **Raw-data preservation:** source files and loaded values remain unchanged.
- **Explicit configuration:** delimiters, headers, sheet names, missing markers, date formats, and business rules are configured, not guessed.
- **Separation of concerns:** profiling describes; quality validation evaluates configured policy; reporting presents.
- **Explainable findings:** each finding has a rule ID, severity, status, count, and explanation.
- **JSON safety:** report payloads contain serializable Python values only and reject NaN/Infinity.
- **Small v1:** no databases, APIs, machine learning, dashboards, orchestration platforms, or hosted service.

## Current handoff status

- Real UCI datasets and five synthetic fixtures are included; their original manifest checks passed before packaging edits.
- Quality-validation and JSON/HTML reporting modules are prepared in source.
- Aditya's profiling source files are interface-aligned starter skeletons; implementation and profiling tests are pending PR.
- The dataset downloader is written but live network execution remains to be tested.
- Runtime pytest validation requires installing Polars in the local/CI environment.

## Definition of done for v1

- CSV, XLSX, and Parquet loading paths implemented and tested.
- Schema, statistics, and type-analysis modules return the agreed JSON-safe structures.
- Missing, duplicate, date, and business-rule checks are configurable and tested.
- One quality engine orchestrates checks without duplicating profiling logic.
- JSON and HTML reports render from one result model with safe escaping.
- Synthetic fixtures and selected real-data quirks have unit/integration coverage.
- CI passes on Polars 1.24.0 and latest; benchmark methodology and environment are recorded.
