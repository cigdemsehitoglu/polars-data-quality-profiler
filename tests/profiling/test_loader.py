from unittest.mock import patch

import polars as pl
import pytest
from conftest import ADULT_TEST, ADULT_TRAIN, BANK, RETAIL, SYNTHETIC, assert_json_safe, needs

from polars_profiler import (
    DatasetReadError,
    ReaderOptionError,
    UnsupportedFormatError,
    describe_source,
    load_dataset,
)

ADULT = {"file_format": "csv", "has_header": False}
ORDERS = "order_id,product,quantity\n1001,Mug,2\n1002,Plate,1\n"
TWO_SHEETS = {
    "2025": [["order_id", "product"], [1001, "Mug"]],
    "2026": [["order_id", "product"], [2001, "Plate"]],
}


@pytest.fixture
def csv(tmp_path):
    def write(text, name="orders.csv"):
        path = tmp_path / name
        path.write_text(text)
        return path

    return write


# CSV and Parquet


def test_csv_eager_and_lazy_agree(csv):
    path = csv(ORDERS)
    eager, lazy = load_dataset(path), load_dataset(path, lazy=True)
    assert isinstance(lazy, pl.LazyFrame)
    assert eager.equals(lazy.collect())
    assert eager.rows() == [(1001, "Mug", 2), (1002, "Plate", 1)]


def test_csv_options_are_forwarded(csv):
    frame = load_dataset(
        csv("1001;00745\n1002;?\n"),
        separator=";",
        has_header=False,
        new_columns=["order_id", "postcode"],
        schema_overrides={"postcode": pl.String},
        null_values="?",
    )
    assert frame.to_dict(as_series=False) == {
        "order_id": [1001, 1002],
        "postcode": ["00745", None],
    }


def test_source_values_and_headers_are_not_cleaned(csv):
    frame = load_dataset(csv(" Name ,City\n Ada ,?\n"))
    assert frame.columns == [" Name ", "City"]
    assert frame.row(0) == (" Ada ", "?")


def test_brackets_in_a_file_name_are_not_a_pattern(csv):
    csv("order_id\n1\n", "orders1.csv")
    assert load_dataset(csv("order_id\n2\n", "orders[1].csv")).item() == 2


@pytest.mark.parametrize(
    "text",
    [ORDERS + "1003,Bowl,3,extra\n", "quantity\n" + "1\n" * 200 + "five\n"],
    ids=["extra field", "late text in a number column"],
)
def test_malformed_csv_raises(csv, text):
    with pytest.raises(DatasetReadError, match="orders.csv"):
        load_dataset(csv(text))


def test_malformed_rows_in_a_lazy_csv_raise_on_collect(csv):
    frame = load_dataset(csv("quantity\n" + "1\n" * 200 + "five\n"), lazy=True)
    with pytest.raises(pl.exceptions.PolarsError):
        frame.collect()


def test_parquet_eager_and_lazy(tmp_path):
    source = pl.DataFrame({"order_id": [1001, 1002], "product": ["Mug", None]})
    path = tmp_path / "orders.parquet"
    source.write_parquet(path)
    assert load_dataset(path).equals(source)
    assert load_dataset(path, lazy=True).collect().equals(source)


# Excel


def test_single_sheet_is_selected_automatically(write_xlsx):
    path = write_xlsx({"Orders": TWO_SHEETS["2025"]})
    assert load_dataset(path).rows() == [(1001, "Mug")]


def test_sheet_selection(write_xlsx):
    path = write_xlsx(TWO_SHEETS)
    assert load_dataset(path, sheet_name="2026").rows() == [(2001, "Plate")]
    assert load_dataset(path, sheet_id=1).rows() == [(1001, "Mug")]


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"sheet_name": "2027"},
        {"sheet_name": ["2025", "2026"]},
        {"sheet_id": 0},
        {"sheet_id": [1, 2]},
    ],
)
def test_unclear_sheet_choice_raises(write_xlsx, options):
    with pytest.raises(ReaderOptionError, match="'2025', '2026'"):
        load_dataset(write_xlsx(TWO_SHEETS), **options)


@pytest.mark.parametrize("read", [load_dataset, describe_source])
@pytest.mark.parametrize(
    "options, message",
    [
        ({"table_name": ""}, "non-blank string"),
        ({"table_name": "   "}, "non-blank string"),
        ({"table_name": 42}, "non-blank string"),
        ({"table_name": "", "sheet_id": 0}, "only one"),
        ({"table_name": "Sales", "sheet_id": 1}, "only one"),
        ({"table_name": "Sales", "sheet_name": "2025"}, "only one"),
        ({"sheet_name": "2025", "sheet_id": 1}, "only one"),
    ],
)
def test_invalid_workbook_selectors_raise(write_xlsx, read, options, message):
    with pytest.raises(ReaderOptionError, match=message):
        read(write_xlsx(TWO_SHEETS), **options)


def test_excel_reader_must_return_a_single_frame(write_xlsx):
    path = write_xlsx(TWO_SHEETS)
    with patch.object(pl, "read_excel", autospec=True, return_value={"2025": pl.DataFrame()}):
        with pytest.raises(ReaderOptionError, match="DataFrame"):
            load_dataset(path, sheet_name="2025")


def test_late_text_in_an_excel_column_is_not_lost(write_xlsx):
    rows = [["invoice"], *([n] for n in range(2000)), ["C2000"]]
    frame = load_dataset(write_xlsx({"Sales": rows}))
    assert frame["invoice"].null_count() == 0
    assert frame["invoice"][-1] == "C2000"


def test_empty_excel_rows_are_kept_unless_asked(write_xlsx):
    path = write_xlsx({"Orders": [["order_id", "quantity"], [1001, 2], [None, None], [1002, 1]]})
    assert load_dataset(path).height == 3
    assert load_dataset(path, drop_empty_rows=True).height == 2


def test_lazy_excel_raises(write_xlsx):
    with pytest.raises(ReaderOptionError, match="lazily"):
        load_dataset(write_xlsx(TWO_SHEETS), sheet_name="2025", lazy=True)


# Errors common to all formats


@pytest.mark.parametrize("name", ["orders.xlsx", "orders.parquet"])
def test_file_with_the_wrong_content_raises(csv, name):
    with pytest.raises(DatasetReadError):
        load_dataset(csv(ORDERS, name))


def test_missing_and_unsupported_files(tmp_path, csv):
    with pytest.raises(FileNotFoundError, match="nope.csv"):
        load_dataset(tmp_path / "nope.csv")
    with pytest.raises(UnsupportedFormatError, match="file_format"):
        load_dataset(csv(ORDERS, "orders.txt"))


def test_unknown_reader_options(csv):
    with pytest.raises(ReaderOptionError, match="delimiter"):
        load_dataset(csv(ORDERS), delimiter=";")
    with pytest.raises(ReaderOptionError, match="scan_csv"):
        load_dataset(csv(ORDERS), lazy=True, columns=["product"])  # eager only


# describe_source


def test_describe_source_records_the_sheet(write_xlsx):
    path = write_xlsx(TWO_SHEETS)
    undecided = describe_source(path)
    assert undecided["sheet_name"] is None
    assert undecided["sheet_names"] == ["2025", "2026"]
    assert describe_source(path, sheet_id=2)["sheet_name"] == "2026"


def test_describe_source_is_json_safe(csv):
    path = csv(ORDERS)
    result = describe_source(path, schema_overrides={"order_id": pl.String}, separator=",")
    assert_json_safe(result)
    assert result["file_format"] == "csv"
    assert result["file_size_bytes"] == path.stat().st_size
    assert result["reader_options"] == {
        "schema_overrides": {"order_id": "String"},
        "separator": ",",
    }


# Project datasets


@needs(SYNTHETIC)
def test_every_synthetic_file_loads():
    paths = sorted(SYNTHETIC.glob("*.csv"))
    assert paths
    for path in paths:
        frame = load_dataset(path)
        assert frame.height > 0
        assert not frame.columns[0].startswith("\ufeff")


@needs(BANK)
def test_bank_needs_its_semicolon():
    assert load_dataset(BANK).width == 1
    frame = load_dataset(BANK, separator=";")
    assert frame.shape == (45211, 17)
    assert frame["pdays"].min() == -1
    assert "unknown" in frame["job"]


@needs(ADULT_TRAIN)
def test_adult_train_needs_an_explicit_format():
    with pytest.raises(UnsupportedFormatError):
        load_dataset(ADULT_TRAIN)
    frame = load_dataset(ADULT_TRAIN, **ADULT)
    # 32,561 records plus the blank line that ends the file.
    assert frame.shape == (32562, 15)
    assert frame.row(-1) == (None,) * 15


@needs(ADULT_TEST)
@pytest.mark.parametrize("lazy", [False, True])
def test_adult_test_control_line_is_skipped_on_request(lazy):
    frame = load_dataset(ADULT_TEST, lazy=lazy, skip_rows=1, **ADULT).lazy().collect()
    assert frame.shape == (16282, 15)
    assert set(frame[frame.columns[-1]].drop_nulls()) == {" <=50K.", " >50K."}


@needs(RETAIL)
@pytest.mark.parametrize(
    "sheet, rows, cancelled",
    [("Year 2009-2010", 525461, 10206), ("Year 2010-2011", 541910, 9288)],
)
def test_retail_keeps_cancelled_invoices(sheet, rows, cancelled):
    frame = load_dataset(RETAIL, sheet_name=sheet)
    assert frame.shape == (rows, 8)
    assert frame["Invoice"].null_count() == 0
    assert frame["Invoice"].str.starts_with("C").sum() == cancelled


@needs(RETAIL)
def test_retail_invoice_override_uses_the_real_header():
    options = {"sheet_name": "Year 2009-2010"}
    frame = load_dataset(RETAIL, schema_overrides={"Invoice": pl.String}, **options)
    assert frame.schema["Invoice"] == pl.String
    assert frame["Invoice"].null_count() == 0
    with pytest.raises(ReaderOptionError, match="InvoiceNo"):
        load_dataset(RETAIL, schema_overrides={"InvoiceNo": pl.String}, **options)
