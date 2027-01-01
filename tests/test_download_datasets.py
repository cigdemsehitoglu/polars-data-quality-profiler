from io import BytesIO
import struct
import zipfile

import pytest

from scripts.download_datasets import extract_archive_member, read_manifest


def make_zip(files: dict[str, bytes], *, compression=zipfile.ZIP_DEFLATED) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=compression) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def corrupt_stored_member(zip_bytes: bytes, member_name: str) -> bytes:
    corrupted = bytearray(zip_bytes)
    with zipfile.ZipFile(BytesIO(zip_bytes)) as archive:
        info = archive.getinfo(member_name)
        filename_length, extra_length = struct.unpack_from("<HH", corrupted, info.header_offset + 26)
        payload_start = info.header_offset + 30 + filename_length + extra_length
        corrupted[payload_start] ^= 0x01
    return bytes(corrupted)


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


def test_exact_directory_member_path_wins_over_basename_fallback(tmp_path):
    outer_zip = make_zip(
        {
            "data/adult.data": b"correct path",
            "more/adult.data": b"wrong path",
        }
    )
    target = tmp_path / "adult.data"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        extract_archive_member(archive, "data/adult.data", target)

    assert target.read_bytes() == b"correct path"


def test_bare_basename_remains_ambiguous_without_a_root_match(tmp_path):
    outer_zip = make_zip(
        {
            "data/adult.data": b"first",
            "more/adult.data": b"second",
        }
    )
    target = tmp_path / "adult.data"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        with pytest.raises(FileNotFoundError, match="Expected exactly one archive member"):
            extract_archive_member(archive, "adult.data", target)

    assert not target.exists()


def test_rejects_parent_directory_segments_in_archive_path(tmp_path):
    outer_zip = make_zip({"adult.data": b"data"})
    target = tmp_path / "unsafe"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        with pytest.raises(ValueError, match="Unsafe archive member path"):
            extract_archive_member(archive, "../adult.data", target)

    assert not target.exists()


def test_corrupt_inner_file_keeps_its_crc_error(tmp_path):
    bank_zip = corrupt_stored_member(
        make_zip({"bank.csv": b"age;job\n58;management\n"}, compression=zipfile.ZIP_STORED),
        "bank.csv",
    )
    outer_zip = make_zip({"bank.zip": bank_zip})
    target = tmp_path / "bank.csv"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        with pytest.raises(zipfile.BadZipFile, match="Bad CRC-32 for file 'bank.csv'"):
            extract_archive_member(archive, "bank.zip/bank.csv", target)


def test_invalid_nested_zip_has_a_contextual_error(tmp_path):
    outer_zip = make_zip({"bank.zip": b"this is not a zip archive"})
    target = tmp_path / "bank.csv"

    with zipfile.ZipFile(BytesIO(outer_zip)) as archive:
        with pytest.raises(zipfile.BadZipFile, match="Manifest expects 'bank.zip'"):
            extract_archive_member(archive, "bank.zip/bank.csv", target)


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
}
