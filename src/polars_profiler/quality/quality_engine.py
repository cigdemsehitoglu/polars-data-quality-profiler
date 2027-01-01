"""Orchestrate profiling-independent validation checks into one result."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

import polars as pl

from ._frame import as_dataframe
from .business_rules import check_business_rules
from .date_checks import check_date_values
from .duplicate_checks import check_duplicates
from .missing_checks import check_missing_values

_SUPPORTED_RULE_FAMILIES = frozenset({"missing", "duplicates", "dates", "business"})


def run_quality_checks(
    frame: pl.DataFrame | pl.LazyFrame,
    *,
    rules: Mapping[str, Any] | None = None,
    profile: Mapping[str, Any] | None = None,
    dataset_metadata: Mapping[str, Any] | None = None,
    include_passes: bool = True,
    tool_version: str = "0.1.0",
) -> dict[str, Any]:
    """Run configured checks and return a stable JSON-ready payload.

    Supported rule keys are missing, duplicates, dates, and business. Missing
    keys mean the check family is disabled. Unknown family names raise
    ValueError instead of silently skipping validation. A LazyFrame is
    collected once at this orchestration boundary and the input is never
    modified.
    """
    df = as_dataframe(frame)
    config = dict(rules or {})
    unknown_families = [key for key in config if key not in _SUPPORTED_RULE_FAMILIES]
    if unknown_families:
        raise ValueError(
            "Unknown quality rule family/families: "
            f"{unknown_families!r}. Supported families are {sorted(_SUPPORTED_RULE_FAMILIES)}."
        )

    findings: list[dict[str, Any]] = []

    if "missing" in config:
        findings.extend(check_missing_values(df, **dict(config["missing"])))
    if "duplicates" in config:
        findings.append(check_duplicates(df, **dict(config["duplicates"])))
    if "dates" in config:
        findings.extend(check_date_values(df, **dict(config["dates"])))
    if "business" in config:
        findings.extend(check_business_rules(df, rules=config["business"]))

    if not include_passes:
        findings = [item for item in findings if item.get("status") != "pass"]

    fail_count = sum(item.get("status") == "fail" for item in findings)
    warning_count = sum(item.get("status") == "warning" for item in findings)
    pass_count = sum(item.get("status") == "pass" for item in findings)
    overall_status = "fail" if fail_count else "warning" if warning_count else "pass"
    return {
        "dataset": {
            "row_count": df.height,
            "column_count": df.width,
            "metadata": dict(dataset_metadata or {}),
        },
        "profile": dict(profile) if profile is not None else None,
        "findings": findings,
        "summary": {
            "status": overall_status,
            "finding_count": len(findings),
            "pass_count": pass_count,
            "warning_count": warning_count,
            "fail_count": fail_count,
        },
        "status": overall_status,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tool_version": tool_version,
    }
