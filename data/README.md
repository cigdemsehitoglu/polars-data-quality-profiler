# Data Directory

- `raw/` contains the three official UCI dataset archives' extracted source files in the collaboration handoff ZIP. Treat these files as immutable. Raw binaries are intentionally Git-ignored so the Excel workbook and other source files are not committed to the repository; each contributor restores them locally from the manifest.
- `synthetic/` contains five deliberately imperfect CSV fixtures created for software testing.
- `RAW_DATA_MANIFEST.csv` records byte size, SHA-256, source page, archive URL, and archive member for each real source file. Synthetic files have no external source URL.
- The downloader and verifier do not normalize or rewrite data values.

Use `python scripts/verify_package.py` to verify supplied files. Use `python scripts/download_datasets.py --dataset all` to restore missing real UCI files from official archives. Processed copies, temporary files, and report outputs belong outside `raw/`.
