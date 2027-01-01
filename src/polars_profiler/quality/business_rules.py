"""Explicit, user-supplied business-rule predicates."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import polars as pl

from ._frame import as_dataframe, require_columns, status_for, validate_severity

_ALLOWED_RULE_KEYS = frozenset({"id", "description", "columns", "predicate", "severity"})


def check_business_rules(
    frame: pl.DataFrame | pl.LazyFrame,
    *,
    rules: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Evaluate configured violation predicates.

    Each rule must provide id, description, columns, and predicate. The
    predicate receives an eager Polars DataFrame and returns a Boolean
    expression, Series, or iterable where True means a row violates the rule.
    Arbitrary expression strings and eval are not supported. Unknown keys
    raise ValueError so misspelled settings cannot silently fall back to
    defaults.
    """
    df = as_dataframe(frame)
    results: list[dict[str, Any]] = []
    for index, rule in enumerate(rules):
        unknown_keys = [key for key in rule if key not in _ALLOWED_RULE_KEYS]
        if unknown_keys:
            rule_name = str(rule.get("id", "")).strip() or f"at index {index}"
            raise ValueError(
                f"Business rule {rule_name!r} has unknown key(s): {unknown_keys!r}. "
                f"Supported keys are {sorted(_ALLOWED_RULE_KEYS)}."
            )

        rule_id = str(rule.get("id", "")).strip()
        description = str(rule.get("description", "")).strip()
        columns = list(rule.get("columns", []))
        predicate = rule.get("predicate")
        severity = validate_severity(str(rule.get("severity", "warning")))
        if not rule_id:
            raise ValueError(f"Business rule at index {index} is missing a non-empty 'id'")
        if not description:
            raise ValueError(f"Business rule {rule_id!r} is missing a non-empty 'description'")
        if not callable(predicate) and not isinstance(predicate, pl.Expr):
            raise TypeError(f"Business rule {rule_id!r} must provide a callable or Polars expression predicate")
        require_columns(df, columns)

        candidate = predicate(df) if callable(predicate) else predicate
        if isinstance(candidate, pl.Expr):
            mask = df.select(candidate.alias("__violation_mask")).to_series()
        elif isinstance(candidate, pl.Series):
            mask = candidate
        else:
            mask = pl.Series("__violation_mask", list(candidate))
        if len(mask) != df.height:
            raise ValueError(f"Business rule {rule_id!r} returned {len(mask)} mask values for {df.height} rows")
        violation_count = int(mask.fill_null(False).sum()) if df.height else 0
        results.append({
            "rule_id": rule_id,
            "column": columns[0] if len(columns) == 1 else None,
            "columns": columns,
            "status": status_for(violation_count > 0, severity),
            "severity": severity,
            "count": violation_count,
            "row_count": df.height,
            "details": {"predicate_semantics": "True means row violates the rule"},
            "message": description,
        })
    return results
