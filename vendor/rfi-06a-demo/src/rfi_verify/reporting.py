"""JSON, CSV, Markdown, and optional HTML report writers."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from rfi_verify.models import Eligibility


OWNER_CSV_FIELDS = [
    "owner_id",
    "property_id",
    "trust_account_id",
    "buildium_proposed_amount",
    "independent_eligible_disbursement",
    "raw_distributable_surplus",
    "variance",
    "opening_unrestricted_owner_balance",
    "verified_settled_owner_receipts",
    "owner_borne_restricted_carveouts",
    "independently_calculated_fees_and_gst",
    "verified_paid_vendor_expenses",
    "outstanding_unpaid_obligations",
    "other_authorized_deductions",
    "current_period_prior_disbursements",
    "required_reserve",
    "unrestricted_available_before_reserve",
    "pre_draw_principal",
    "post_draw_unrestricted",
    "eligibility",
    "failed_control_ids",
    "discrepancies",
    "missing_evidence",
    "trace_refs",
]


def write_outputs(result: dict[str, Any], output_dir: Path) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    scenario = result["scenario"]
    summary = build_summary(result)
    paths = {
        "verification_run_summary.json": output_dir / "verification_run_summary.json",
        "owner_verification_results.json": output_dir / "owner_verification_results.json",
        "owner_verification_results.csv": output_dir / "owner_verification_results.csv",
        "verification_report.md": output_dir / "verification_report.md",
        "verification_report.html": output_dir / "verification_report.html",
        "trace_log.jsonl": output_dir / "trace_log.jsonl",
    }
    paths["verification_run_summary.json"].write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    paths["owner_verification_results.json"].write_text(
        json.dumps(result["owners"], indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    _write_csv(paths["owner_verification_results.csv"], result["owners"])
    markdown = render_markdown(result, summary)
    paths["verification_report.md"].write_text(markdown, encoding="utf-8")
    paths["verification_report.html"].write_text(render_html(markdown), encoding="utf-8")
    result["trace"].write(paths["trace_log.jsonl"])
    _ = scenario
    return {name: str(path) for name, path in paths.items()}


def build_summary(result: dict[str, Any]) -> dict[str, Any]:
    scenario = result["scenario"]
    counts = Counter(row["eligibility"] for row in result["owners"])
    return {
        "prototype": "RFI-04",
        "specification": "RFI-03 v1.1",
        "scenario_dir": scenario.scenario_dir,
        "verification_cutoff_date": scenario.policy.verification_cutoff_date.isoformat(),
        "period_start": scenario.policy.period_start.isoformat(),
        "period_end": scenario.policy.period_end.isoformat(),
        "as_of_timestamp": scenario.policy.as_of_timestamp,
        "policy_snapshot": json.loads(scenario.policy.model_dump_json()),
        "input_sha256": scenario.file_hashes,
        "banking_status": result["stage_a"]["bank_status"],
        "stage_a_failures": result["stage_a"]["failures"],
        "three_way_reconciliation": result["reconciliation"]["accounts"],
        "pooled_available_funds": result["pooled"]["accounts"],
        "etransfer_triage": result["matching"]["etransfer_triage"],
        "matching": {
            "matches": result["matching"]["matches"],
            "ambiguous": result["matching"]["ambiguous"],
            "batch_variances": result["matching"]["batch_variances"],
            "unbacked": result["matching"]["unbacked"],
        },
        "eligibility_counts": {
            outcome.value: counts.get(outcome.value, 0) for outcome in Eligibility
        },
    }


def _write_csv(path: Path, owners: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OWNER_CSV_FIELDS)
        writer.writeheader()
        for row in owners:
            writer.writerow(
                {
                    field: _csv_value(row.get(field))
                    for field in OWNER_CSV_FIELDS
                }
            )


def _csv_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "|".join(str(item) for item in value)
    return str(value)


def render_markdown(result: dict[str, Any], summary: dict[str, Any]) -> str:
    scenario = result["scenario"]
    lines = [
        "# Consolidated Owner Disbursement Review",
        "",
        f"Specification: RFI-03 v1.1 / RFI-04 prototype",
        f"Verification cutoff: {scenario.policy.verification_cutoff_date.isoformat()}",
        f"Period: {scenario.policy.period_start.isoformat()} to {scenario.policy.period_end.isoformat()}",
        f"As of: {scenario.policy.as_of_timestamp}",
        "",
        "Human action only. This package does not initiate payment.",
        "",
    ]
    queues = [
        (Eligibility.ELIGIBLE_FOR_HUMAN_REVIEW.value, "1. Eligible for Human Review"),
        (Eligibility.NO_DISBURSEMENT_REQUIRED.value, "2. No Disbursement Required"),
        (Eligibility.NEEDS_INVESTIGATION.value, "3. Needs Investigation"),
        (Eligibility.BLOCKED.value, "4. Blocked"),
    ]
    for outcome, title in queues:
        lines.append(f"## {title}")
        lines.append("")
        rows = [row for row in result["owners"] if row["eligibility"] == outcome]
        if not rows:
            lines.append("None.")
            lines.append("")
            continue
        lines.append("| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |")
        lines.append("| --- | --- | ---: | ---: | ---: | --- |")
        for row in rows:
            controls = ", ".join(row["failed_control_ids"]) if row["failed_control_ids"] else "—"
            lines.append(
                f"| {row['owner_id']} | {row['property_id']} | {row['buildium_proposed_amount']} | "
                f"{row['independent_eligible_disbursement']} | {row['variance']} | {controls} |"
            )
        lines.append("")
        for row in rows:
            if row["discrepancies"] or row["investigation_items"]:
                lines.append(f"- {row['owner_id']} / {row['property_id']}:")
                for message in row["discrepancies"]:
                    lines.append(f"  - {message}")
                for message in row["investigation_items"]:
                    lines.append(f"  - Investigation: {message}")
        lines.append("")

    lines.append("## Three-Way Reconciliation Proofs")
    lines.append("")
    for account_id, proof in sorted(summary["three_way_reconciliation"].items()):
        lines.append(f"### {account_id}")
        lines.append("")
        lines.append(f"- Cutoff: {proof['cutoff']}")
        lines.append(
            f"- Leg 1 adjusted bank (BMO closing + deposits in transit − outstanding payments): {proof['leg1_adjusted_bank']}"
        )
        lines.append(f"- Leg 2 reported trust-register balance: {proof['leg2_register']}")
        lines.append(f"- Leg 3 sum of reported principal balances: {proof['leg3_principal_sum']}")
        lines.append(f"- Legs agree: {'yes' if proof['legs_agree'] else 'no'}")
        recomputed = proof["recomputation"]
        lines.append(
            f"- Fourth check recomputed principal sum: {recomputed['recomputed_sum']} "
            f"(register {'agrees' if recomputed['register_agrees'] else 'does not agree'}; "
            f"recomputation {'passed' if recomputed['ok'] else 'failed'})"
        )
        if not recomputed["ok"]:
            lines.append(f"- Fourth check detail: {recomputed['message']}")
        lines.append("")

    lines.append("## Pooled Available Funds Proofs")
    lines.append("")
    for account_id, proof in sorted(summary["pooled_available_funds"].items()):
        lines.append(f"### {account_id}")
        lines.append("")
        lines.append(f"- BMO available balance: {proof['available_balance']}")
        lines.append(f"- Restricted deposits held in account: {proof['restricted_deposits_held']}")
        lines.append(f"- Unidentified suspense held: {proof.get('unidentified_suspense_held', '0.00')}")
        lines.append(f"- Outstanding unpaid cheques and EFTs: {proof['outstanding_unpaid_cheques_and_efts']}")
        lines.append(f"- Approved unpaid vendor bills: {proof['approved_unpaid_vendor_bills']}")
        lines.append(f"- Proposed owner draws: {proof['proposed_owner_draws']}")
        lines.append(f"- Pooled available surplus: {proof['pooled_available_surplus']}")
        lines.append("")

    lines.append("## E-Transfer Triage Queue")
    lines.append("")
    triage = summary["etransfer_triage"]
    if not triage:
        lines.append("No Interac e-transfer credits.")
    else:
        lines.append("| Bank transaction | Amount | Sender | State | Detail |")
        lines.append("| --- | ---: | --- | --- | --- |")
        for item in triage:
            lines.append(
                f"| {item['bank_tx_id']} | {item['amount']} | {item['counterparty_name'] or '—'} | "
                f"{item['state']} | {item['detail']} |"
            )
    lines.append("")
    lines.append("## Banking Evidence")
    lines.append("")
    for account_id, status in sorted(summary["banking_status"].items()):
        lines.append(
            f"- {account_id}: coverage {'ok' if status.get('coverage_ok') else 'fail'}, "
            f"cutoff {'ok' if status.get('cutoff_ok') else 'fail'}, "
            f"freshness {'ok' if status.get('freshness_ok') else 'fail'}, "
            f"closing {status.get('closing_balance')}, available {status.get('available_balance')}"
        )
    lines.append("")
    return "\n".join(lines)


def render_html(markdown: str) -> str:
    escaped = (
        markdown.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    body = "<br>\n".join(escaped.splitlines())
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<title>Consolidated Owner Disbursement Review</title></head><body>\n"
        f"{body}\n</body></html>\n"
    )
