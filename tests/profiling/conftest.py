import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

DATA = Path(__file__).resolve().parents[2] / "data"
SYNTHETIC = DATA / "synthetic"
BANK = DATA / "raw/uci_bank_marketing/bank-full.csv"
ADULT_TRAIN = DATA / "raw/uci_adult/adult.data"
ADULT_TEST = DATA / "raw/uci_adult/adult.test"
RETAIL = DATA / "raw/uci_online_retail_ii/online_retail_II.xlsx"


def needs(path):
    """Skip a test when a dataset is not in this checkout."""
    return pytest.mark.skipif(not path.exists(), reason=f"{path.name} is not available")


def assert_json_safe(result):
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def by_name(result):
    return {column["name"]: column for column in result["columns"]}


def codes(entry):
    return {observation["code"]: observation for observation in entry["observations"]}


@pytest.fixture
def write_xlsx(tmp_path):
    """Return a function that writes {sheet name: rows} to a minimal Excel file."""
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rels = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006/relationships"

    def cell(column, row, value):
        ref = f"{chr(65 + column)}{row}"
        if value is None:
            return ""
        if isinstance(value, str):
            return f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        return f'<c r="{ref}"><v>{value}</v></c>'

    def write(sheets):
        path = tmp_path / "book.xlsx"
        entries, links = "", ""
        with zipfile.ZipFile(path, "w") as book:
            for number, (name, rows) in enumerate(sheets.items(), start=1):
                entries += f'<sheet name="{escape(name)}" sheetId="{number}" r:id="r{number}"/>'
                links += (
                    f'<Relationship Id="r{number}" Type="{rels}/worksheet" '
                    f'Target="worksheets/sheet{number}.xml"/>'
                )
                body = "".join(
                    f'<row r="{y}">{"".join(cell(x, y, v) for x, v in enumerate(row))}</row>'
                    for y, row in enumerate(rows, start=1)
                )
                book.writestr(
                    f"xl/worksheets/sheet{number}.xml",
                    f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData></worksheet>',
                )
            book.writestr(
                "xl/workbook.xml",
                f'<workbook xmlns="{main}" xmlns:r="{rels}"><sheets>{entries}</sheets></workbook>',
            )
            book.writestr(
                "_rels/.rels",
                f'<Relationships xmlns="{package}"><Relationship Id="r1" '
                f'Type="{rels}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
            )
            book.writestr(
                "xl/_rels/workbook.xml.rels",
                f'<Relationships xmlns="{package}">{links}</Relationships>',
            )
        return path

    return write
