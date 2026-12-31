# Contributing

Thanks for contributing to Polars Data Quality Profiler.

## Development setup

```bash
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

## Checks before opening a PR

```bash
python scripts/verify_package.py
python -m pytest
```

## Contribution rules

- Keep one PR focused on one responsibility.
- Add or update tests for behavior changes.
- Keep public APIs aligned with `docs/IMPLEMENTATION_CONTRACT.md`.
- Do not modify `data/raw/` files; use generated test fixtures instead.
- Keep report output outside `data/raw/`.
- Never add fabricated benchmark numbers.
- Retain UCI attribution and the dataset/code licensing boundary.
