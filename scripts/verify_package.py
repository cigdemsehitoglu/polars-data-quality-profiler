#!/usr/bin/env python3
"""Verify raw and synthetic files against the SHA-256 manifest."""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "RAW_DATA_MANIFEST.csv"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require-all",
        action="store_true",
        help="Fail when any manifest-listed file is missing, including Git-ignored raw UCI files.",
    )
    args = parser.parse_args()
    failures: list[str] = []
    missing_raw: list[str] = []
    verified = 0
    with MANIFEST.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    required = {"relative_path", "file_size_bytes", "sha256", "kind"}
    if not rows or not required.issubset(rows[0]):
        print("Package verification FAILED: manifest is empty or missing required columns.")
        return 1

    for row in rows:
        rel = row["relative_path"]
        path = (ROOT / rel).resolve()
        if ROOT.resolve() not in path.parents:
            failures.append(f"Unsafe path in manifest: {rel}")
            continue
        if not path.is_file():
            if row.get("kind") == "real_source" and not args.require_all:
                missing_raw.append(rel)
                continue
            failures.append(f"Missing: {rel}")
            continue
        if path.stat().st_size != int(row["file_size_bytes"]):
            failures.append(f"Size mismatch: {rel}")
        if sha256(path) != row["sha256"]:
            failures.append(f"SHA-256 mismatch: {rel}")
        else:
            verified += 1

    if failures:
        print("Package verification FAILED:")
        print("\n".join(failures))
        return 1
    print(f"Package verification PASSED: {verified} available manifest file(s) match.")
    if missing_raw:
        print(f"Skipped {len(missing_raw)} missing raw UCI file(s), intentionally excluded from Git.")
        print("Restore them with `python scripts/download_datasets.py --dataset all`, then run `python scripts/verify_package.py --require-all`.")
    elif args.require_all:
        print(f"All {len(rows)} manifest files are present and verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
