from io import BytesIO
import zipfile

import pytest

from scripts.download_datasets import extract_archive_member, read_manifest


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_extracts_a_flat_archive_member(tmp_path):
    outer_zip = make_zip({"adult.data": b"age,income\n39,>50K\n"})
    target = tmp_path / "adult.data"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        extract_archive_member(archive, "adult.data", target)

    assert target.read_bytes() == b"age,income\n39,>50K\n"


def test_extracts_a_member_from_a_nested_zip(tmp_path):
    bank_zip = make_zip(
        {
            "bank-full.csv": b"age;job\n58;management\n",
            "bank.csv": b"age;job\n30;student\n",
            "bank-names.txt": b"Bank Marketing dataset description",
        }
    )
    outer_zip = make_zip({"bank.zip": bank_zip})
    target = tmp_path / "bank-full.csv"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        extract_archive_member(archive, "bank.zip/bank-full.csv", target)

    assert target.read_bytes() == b"age;job\n58;management\n"


def test_nested_archive_member_can_be_found_by_basename(tmp_path):
    bank_zip = make_zip({"bank-full.csv": b"age;job\n58;management\n"})
    outer_zip = make_zip({"UCI Bank Marketing/bank.zip": bank_zip})
    target = tmp_path / "bank-full.csv"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        extract_archive_member(archive, "bank.zip/bank-full.csv", target)

    assert target.read_bytes() == b"age;job\n58;management\n"


def test_rejects_parent_directory_segments_in_archive_path(tmp_path):
    outer_zip = make_zip({"adult.data": b"data"})
    target = tmp_path / "unsafe"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        with pytest.raises(ValueError, match="Unsafe archive member path"):
            extract_archive_member(archive, "../adult.data", target)

    assert not target.exists()


def test_bank_manifest_uses_canonical_source_and_nested_members():
    rows = [
        row
        for row in read_manifest()
        if row["dataset_key"] == "bank_marketing" and row["kind"] == "real_source"
    ]

    assert len(rows) == 3
    assert {row["source_url"] for row in rows} == {
        "https://archive.ics.uci.edu/static/public/222/bank%2Bmarketing.zip"
    }
    assert {row["archive_member"] for row in rows} == {
        "bank.zip/bank-full.csv",
        "bank.zip/bank.csv",
        "bank.zip/bank-names.txt",
    }
