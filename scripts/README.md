# Utility Scripts

## Verify included files

```bash
python scripts/verify_package.py
```

The read-only verifier checks every manifest path, byte size, and SHA-256 checksum.

## Restore real UCI files

```bash
python scripts/download_datasets.py --dataset all
```

The downloader reads `data/RAW_DATA_MANIFEST.csv`, downloads each distinct archive once, extracts only the listed members, verifies expected byte size and SHA-256, and then writes each file. Existing matching files are skipped. A mismatched existing file is not overwritten unless `--force` is supplied. Synthetic fixtures are project-created and are not downloaded.
