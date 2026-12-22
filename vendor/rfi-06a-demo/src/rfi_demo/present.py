"""Serialize a verification-engine result for the demonstration. No recalculation."""

from __future__ import annotations

from typing import Any

from rfi_demo.catalog import describe_scenario
from rfi_demo.explain import (
    APPROVAL_BOUNDARY,
    explain_owner,
    explain_stage_failure,
    run_headline,
    status_label,
)
from rfi_verify.reporting import build_summary


def _dump_models(rows: list[Any]) -> list[dict[str, Any]]:
    dumped: list[dict[str, Any]] = []
    for row in rows:
        if hasattr(row, "model_dump"):
            dumped.append(row.model_dump(mode="json"))
        elif isinstance(row, dict):
            dumped.append(row)
    return dumped


def present_run(
    *,
    run_id: str,
    scenario_id: str,
    result: dict[str, Any],
    output_files: dict[str, str],
) -> dict[str, Any]:
    summary = build_summary(result)
    scenario = result["scenario"]
    evidence = {
        "input_sha256": dict(scenario.file_hashes),
        "load_errors": list(scenario.load_errors),
        "vendor_bills": _dump_models(scenario.vendor_bills),
        "restricted_liabilities": _dump_models(scenario.restricted_liabilities),
        "proposed_draws": _dump_models(scenario.proposed_draws),
        "ledger": _dump_models(scenario.ledger),
        "owners_properties": _dump_models(scenario.owners),
        "principal_balances": _dump_models(scenario.principal_balances),
        "ambiguous": list(result["matching"].get("ambiguous") or []),
    }
    owners = []
    explanations = []
    for row in result["owners"]:
        presented = dict(row)
        presented["explanation"] = explain_owner(row, evidence)
        owners.append(presented)
        explanations.append(presented["explanation"])

    downloads = [
        {
            "name": name,
            "label": _download_label(name),
            "href": f"/api/runs/{run_id}/files/{name}",
        }
        for name in output_files
    ]

    return {
        "run_id": run_id,
        "scenario_id": scenario_id,
        "scenario": describe_scenario(scenario_id),
        "synthetic_data": True,
        "approval_boundary": APPROVAL_BOUNDARY,
        "headline": run_headline(result["owners"], explanations),
        "verification_cutoff_date": summary["verification_cutoff_date"],
        "period_start": summary["period_start"],
        "period_end": summary["period_end"],
        "as_of_timestamp": summary["as_of_timestamp"],
        "eligibility_counts": summary["eligibility_counts"],
        "owners": owners,
        "three_way_reconciliation": summary["three_way_reconciliation"],
        "pooled_available_funds": summary["pooled_available_funds"],
        "banking_status": summary["banking_status"],
        "stage_a_failures": [explain_stage_failure(item) for item in summary["stage_a_failures"]],
        "matching": summary["matching"],
        "etransfer_triage": summary["etransfer_triage"],
        "evidence": evidence,
        "downloads": downloads,
        "engine_owner_results": result["owners"],
        "status_labels": {row["owner_id"]: status_label(row["eligibility"]) for row in result["owners"]},
    }


def _download_label(name: str) -> str:
    labels = {
        "verification_report.md": "Verification report (Markdown)",
        "verification_report.html": "Verification report (HTML)",
        "verification_run_summary.json": "Run summary (JSON)",
        "owner_verification_results.json": "Owner results (JSON)",
        "owner_verification_results.csv": "Owner results (CSV)",
        "trace_log.jsonl": "Audit trace log",
    }
    return labels.get(name, name)
