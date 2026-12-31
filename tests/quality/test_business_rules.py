import polars as pl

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
