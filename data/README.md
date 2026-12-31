# Data Directory

- `raw/` holds the source files of the three UCI datasets. They are not committed, so each contributor restores them locally. Treat them as immutable.
- `synthetic/` contains five deliberately imperfect CSV fixtures created for software testing.
- `RAW_DATA_MANIFEST.csv` records byte size, SHA-256, source page, archive URL, and archive member for each real source file. Synthetic files have no external source URL.
- The downloader and verifier do not normalize or rewrite data values.

## Restore the UCI files

```bash
python scripts/download_datasets.py --dataset all
python scripts/verify_package.py --require-all
```

The downloader checks the size and SHA-256 of each file before writing it. It does not overwrite an existing file that differs unless `--force` is given. Without `--require-all`, the verifier skips raw files that are missing.

Processed copies, temporary files, and report outputs belong outside `raw/`.
