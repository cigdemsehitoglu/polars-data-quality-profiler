import polars as pl
import pytest

from polars_profiler.quality.business_rules import check_business_rules


def test_business_rule_predicate_counts_violating_rows():
    frame = pl.DataFrame({"quantity": [2, 0, -1]})
    results = check_business_rules(
        frame,
        rules=[{
            "id": "positive_quantity",
            "description": "Quantity must be greater than zero.",
            "columns": ["quantity"],
            "severity": "error",
            "predicate": pl.col("quantity") <= 0,
        }],
    )
    assert results[0]["count"] == 2
    assert results[0]["status"] == "fail"


def test_misspelled_business_rule_key_is_rejected():
    frame = pl.DataFrame({"quantity": [-1]})
    rule = {
        "id": "positive_quantity",
        "description": "Quantity must be greater than zero.",
        "columns": ["quantity"],
        "severty": "error",
        "predicate": pl.col("quantity") <= 0,
    }

    with pytest.raises(ValueError, match="unknown key.*severty"):
        check_business_rules(frame, rules=[rule])
