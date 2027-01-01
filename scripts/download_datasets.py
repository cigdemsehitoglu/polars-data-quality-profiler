#!/usr/bin/env python3
"""Restore UCI source files from official archives with checksum verification.

The manifest is authoritative. Each selected member is extracted into a
temporary file, validated by expected byte size and SHA-256, then atomically
moved into place. Existing files are never overwritten unless --force is set.

For nested ZIP archives, use a forward-slash member path such as
"bank.zip/bank-full.csv". Each archive level is resolved by member basename.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import tempfile
import urllib.request
import zipfile
from collections import defaultdict
from io import BytesIO
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "RAW_DATA_MANIFEST.csv"
USER_AGENT = "polars-data-quality-profiler/0.1.0 (dataset restoration; UCI attribution retained)"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_manifest() -> list[dict[str, str]]:
    with MANIFEST.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def valid_file(path: Path, expected_size: int, expected_hash: str) -> bool:
    return path.is_file() and path.stat().st_size == expected_size and sha256(path) == expected_hash


def download_archive(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response, destination.open("wb") as output:
        shutil.copyfileobj(response, output, length=1024 * 1024)


def find_archive_member(archive: zipfile.ZipFile, expected_name: str) -> str:
    names = [name for name in archive.namelist() if not name.endswith("/")]
    exact = [name for name in names if name == expected_name]
    matches = exact or [name for name in names if PurePosixPath(name).name == expected_name]
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly one archive member named {expected_name!r}; found {matches}"
        )
    return matches[0]


def extract_archive_member(
    archive: zipfile.ZipFile, expected_path: str, destination: Path
) -> None:
    """Extract a manifest member, supporting slash-separated nested ZIP paths.

    A simple name (for example, "adult.data") is read from the outer archive.
    A nested name (for example, "bank.zip/bank-full.csv") opens each ZIP member
    and streams only the final target file to destination.
    """
    member_path = PurePosixPath(expected_path)
    parts = member_path.parts
    if (
        not parts
        or member_path.is_absolute()
        or any(part in {"", ".", ".."} for part in parts)
    ):
        raise ValueError(f"Unsafe archive member path in manifest: {expected_path!r}")

    def copy_member(current: zipfile.ZipFile, member: str) -> None:
        with current.open(member) as source, destination.open("wb") as output:
            shutil.copyfileobj(source, output, length=1024 * 1024)

    def copy_from(current: zipfile.ZipFile, remaining: tuple[str, ...]) -> None:
        # Prefer an exact path in the current archive. This supports ordinary
        # directory entries such as "data/adult.data" without treating "data"
        # as a nested ZIP file.
        if len(remaining) > 1:
            exact_path = "/".join(remaining)
            exact_matches = [
                name
                for name in current.namelist()
                if name == exact_path and not name.endswith("/")
            ]
            if len(exact_matches) > 1:
                raise FileNotFoundError(
                    f"Expected exactly one archive member named {exact_path!r}; "
                    f"found {exact_matches}"
                )
            if exact_matches:
                copy_member(current, exact_matches[0])
                return

        member = find_archive_member(current, remaining[0])
        if len(remaining) == 1:
            copy_member(current, member)
            return

        nested_bytes = current.read(member)
        try:
            nested_archive = zipfile.ZipFile(BytesIO(nested_bytes))
        except zipfile.BadZipFile as error:
            raise zipfile.BadZipFile(
                f"Manifest expects {remaining[0]!r} to contain a nested ZIP archive"
            ) from error

        # Keep recursive extraction outside the handler. A CRC error in an
        # inner data file must identify that file, not mislabel the ZIP archive.
        with nested_archive:
            copy_from(nested_archive, remaining[1:])

    copy_from(archive, parts)


def restore_dataset(rows: list[dict[str, str]], *, force: bool, dry_run: bool) -> tuple[int, int]:
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        if row.get("kind") == "real_source" and row.get("source_url"):
            groups[row["source_url"]].append(row)

    restored = 0
    skipped = 0
    with tempfile.TemporaryDirectory(prefix="polars-profiler-download-") as temp_name:
        temp_root = Path(temp_name)
        for index, (url, group_rows) in enumerate(sorted(groups.items()), start=1):
            pending = []
            for row in group_rows:
                target = (ROOT / row["relative_path"]).resolve()
                if ROOT.resolve() not in target.parents:
                    raise ValueError(f"Unsafe output path in manifest: {row['relative_path']}")
                expected_size = int(row["file_size_bytes"])
                expected_hash = row["sha256"]
                if valid_file(target, expected_size, expected_hash):
                    print(f"[OK] already verified: {row['relative_path']}")
                    skipped += 1
                    continue
                if target.exists() and not force:
                    raise FileExistsError(
                        f"Existing file does not match manifest: {row['relative_path']}. "
                        "No overwrite was performed. Inspect it or rerun with --force."
                    )
                pending.append((row, target, expected_size, expected_hash))

            if not pending:
                continue
            if dry_run:
                print(f"[DRY RUN] would download {url} for {len(pending)} file(s)")
                restored += len(pending)
                continue

            archive_path = temp_root / f"archive-{index}.zip"
            print(f"[DOWNLOAD] {url}")
            download_archive(url, archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                for row, target, expected_size, expected_hash in pending:
                    temp_file = temp_root / f"extract-{index}-{Path(row['relative_path']).name}"
                    extract_archive_member(archive, row["archive_member"], temp_file)
                    actual_size = temp_file.stat().st_size
                    actual_hash = sha256(temp_file)
                    if actual_size != expected_size or actual_hash != expected_hash:
                        raise ValueError(
                            f"Checksum verification failed for {row['relative_path']}: "
                            f"expected {expected_size} bytes/{expected_hash}, "
                            f"got {actual_size} bytes/{actual_hash}. Target was not replaced."
                        )
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target_tmp = target.with_name(target.name + ".download.tmp")
                    shutil.copy2(temp_file, target_tmp)
                    target_tmp.replace(target)
                    print(f"[RESTORED] {row['relative_path']} ({actual_size:,} bytes; SHA-256 verified)")
                    restored += 1
    return restored, skipped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        choices=["all", "adult", "bank_marketing", "online_retail_ii"],
        default="all",
        help="Choose which UCI dataset archive to restore (default: all).",
    )
    parser.add_argument("--force", action="store_true", help="Allow replacing existing files that fail manifest verification.")
    parser.add_argument("--dry-run", action="store_true", help="Show planned restores without downloading or writing files.")
    args = parser.parse_args()

    rows = read_manifest()
    if args.dataset != "all":
        rows = [row for row in rows if row.get("dataset_key") == args.dataset]
    if not rows:
        raise SystemExit("No matching rows found in data/RAW_DATA_MANIFEST.csv")

    restored, skipped = restore_dataset(rows, force=args.force, dry_run=args.dry_run)
    print(f"Finished. Restored/planned: {restored}; already verified: {skipped}.")
    if not args.dry_run:
        print("Run 'python scripts/verify_package.py' to verify the complete package manifest.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
