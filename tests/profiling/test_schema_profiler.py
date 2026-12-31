from datetime import date

import polars as pl
from conftest import BANK, assert_json_safe, needs

from polars_profiler import load_dataset, profile_schema


def test_columns_keep_their_order_and_types():
    frame = pl.DataFrame(
        {
            "order_id": [1001, 1002],
            "customer": ["Ada", None],
            "ordered_on": [date(2026, 1, 1), None],
            "is_paid": [True, False],
            "items": [["Mug", "Bowl"], ["Plate"]],
            "notes": [None, None],
        }
    )
    result = profile_schema(frame)
    assert_json_safe(result)
    assert result["dataset"] == {"row_count": 2, "column_count": 6}
    assert result["column_names"] == frame.columns
    assert [(c["dtype"], c["category"]) for c in result["columns"]] == [
        ("Int64", "numeric"),
        ("String", "text"),
        ("Date", "temporal"),
        ("Boolean", "boolean"),
        ("List(String)", "nested"),
        ("Null", "null"),
    ]


def test_lazy_matches_eager():
    frame = pl.DataFrame({"order_id": [1001, 1002], "product": ["Mug", "Plate"]})
    assert profile_schema(frame) == profile_schema(frame.lazy())


@needs(BANK)
def test_bank_schema():
    result = profile_schema(load_dataset(BANK, separator=";", lazy=True))
    assert result["dataset"] == {"row_count": 45211, "column_count": 17}
    assert result["column_names"][0] == "age"
    assert result["column_names"][-1] == "y"
