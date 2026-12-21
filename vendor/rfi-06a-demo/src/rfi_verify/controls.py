"""Control orchestration and C-16 four-state eligibility precedence."""

from __future__ import annotations

from typing import Any

from rfi_verify.calculations import calculate_owners
from rfi_verify.loaders import evaluate_stage_a, load_scenario
from rfi_verify.matching import match_transactions
from rfi_verify.models import Eligibility, LoadedScenario
from rfi_verify.money import ZERO, money_str
from rfi_verify.reconciliation import pooled_available_funds, reconcile_accounts
from rfi_verify.trace import TraceLog

from pathlib import Path


def run_verification(scenario_dir: Path) -> dict[str, Any]:
    trace = TraceLog()
    scenario = load_scenario(scenario_dir)
    stage_a = evaluate_stage_a(scenario, trace)
    matching = match_transactions(scenario, trace)
    recon = reconcile_accounts(scenario, matching, trace)
    pooled = pooled_available_funds(scenario, matching, trace)
    calcs = calculate_owners(scenario, matching, trace)
    owners = classify_owners(scenario, stage_a, matching, recon, pooled, calcs, trace)
    return {
        "scenario": scenario,
        "stage_a": stage_a,
        "matching": matching,
        "reconciliation": recon,
        "pooled": pooled,
        "calculations": calcs,
        "owners": owners,
        "trace": trace,
    }


def classify_owners(
    scenario: LoadedScenario,
    stage_a: dict[str, Any],
    matching: dict[str, Any],
    recon: dict[str, Any],
    pooled: dict[str, Any],
    calcs: dict[str, Any],
    trace: TraceLog,
) -> list[dict[str, Any]]:
    calc_by_key = {(row["owner_id"], row["property_id"]): row for row in calcs["owners"]}
    classified: list[dict[str, Any]] = []

    account_level_failures = _account_level_failures(stage_a, recon, pooled)

    for owner in scenario.owners:
        calc = calc_by_key[(owner.owner_id, owner.property_id)]
        mandatory: list[dict[str, str]] = []
        investigations: list[dict[str, str]] = []
        missing: list[str] = []

        account_id = owner.operating_trust_account_id
        if stage_a["global_block"]:
            mandatory.append({"control_id": "C-01", "message": "scenario failed schema or file integrity"})
        for failure in account_level_failures.get(account_id, []):
            mandatory.append(failure)
        # Deposit account recon failure also blocks owners whose deposits sit there.
        deposit_account = owner.deposit_trust_account_id
        if deposit_account != account_id:
            for failure in account_level_failures.get(deposit_account, []):
                mandatory.append(failure)

        for failure in calcs["failures"]:
            if failure.get("owner_id") == owner.owner_id and failure.get("property_id") in {owner.property_id, None, ""}:
                mandatory.append({"control_id": failure["control_id"], "message": failure["message"]})
            elif failure.get("owner_id") == owner.owner_id and not failure.get("property_id"):
                mandatory.append({"control_id": failure["control_id"], "message": failure["message"]})

        for failure in recon["failures"]:
            owner_ids = failure.get("owner_ids") or []
            if owner.owner_id in owner_ids and failure.get("control_id") == "C-08B":
                mandatory.append({"control_id": "C-08B", "message": failure["message"]})

        for item in matching["unbacked"]:
            if item["owner_id"] == owner.owner_id:
                mandatory.append(
                    {
                        "control_id": "C-06",
                        "message": f"unbacked cleared receipt {item['entry_id']} ({item['reason']})",
                    }
                )

        for item in matching["batch_variances"]:
            if owner.owner_id in item.get("owner_ids", []):
                mandatory.append(
                    {
                        "control_id": "C-05A",
                        "message": f"grouped batch {item['batch_id']} does not equal the BMO credit",
                    }
                )

        for item in matching["etransfer_triage"]:
            state = item["state"]
            if state == "POTENTIAL_DUPLICATE_RECEIPT" and owner.owner_id in item["owner_ids"]:
                mandatory.append(
                    {
                        "control_id": "C-07",
                        "message": f"potential duplicate e-transfer {item['bank_tx_id']}",
                    }
                )
            if state == "INCORRECT_ALLOCATION" and owner.owner_id in item["owner_ids"]:
                mandatory.append(
                    {
                        "control_id": "C-07",
                        "message": f"incorrect allocation on e-transfer {item['bank_tx_id']}",
                    }
                )
            if state == "UNRECORDED_HIGH_CONFIDENCE":
                # Excluded from distributable cash. Recon failure is account-level.
                # The uniquely matched owner is held even if other controls were somehow clean.
                proposed = item.get("proposed_entry") or {}
                if proposed.get("owner_id") == owner.owner_id:
                    mandatory.append(
                        {
                            "control_id": "C-07",
                            "message": f"unrecorded high-confidence e-transfer {item['bank_tx_id']} excluded from disbursement",
                        }
                    )
            if state == "UNIDENTIFIED_PAYMENT" and item.get("recorded_in_suspense"):
                investigations.append(
                    {
                        "control_id": "C-07",
                        "message": f"unidentified e-transfer {item['bank_tx_id']} recorded in suspense",
                    }
                )
            if state == "UNIDENTIFIED_PAYMENT" and not item.get("recorded_in_suspense"):
                # Unrecorded unidentified cash causes recon failure, handled at account level.
                # If recon somehow still agreed, fail closed.
                if not any(f["control_id"] == "C-08A" for f in mandatory):
                    mandatory.append(
                        {
                            "control_id": "C-07",
                            "message": f"unrecorded unidentified e-transfer {item['bank_tx_id']}",
                        }
                    )

        for item in matching["ambiguous"]:
            owner_ids = item.get("owner_ids") or ([item["owner_id"]] if item.get("owner_id") else [])
            if owner.owner_id in owner_ids or not owner_ids:
                investigations.append(
                    {
                        "control_id": "C-05A",
                        "message": item.get("reason", "ambiguous match"),
                    }
                )

        # Uncleared settled-window receipts held back from distributable cash.
        unsettled = set(matching.get("unsettled_entry_ids", []))
        owner_unsettled = [
            entry
            for entry in scenario.ledger
            if entry.entry_id in unsettled and entry.owner_id == owner.owner_id
        ]
        proposed = _dec(calc["buildium_proposed_amount"])
        eligible = _dec(calc["independent_eligible_disbursement"])
        if owner_unsettled:
            if proposed != eligible:
                mandatory.append(
                    {
                        "control_id": "C-05B",
                        "message": "uncleared receipt was disbursed or draw does not hold it back",
                    }
                )
            else:
                investigations.append(
                    {
                        "control_id": "C-05B",
                        "message": "receipt held within settlement window",
                    }
                )

        # NSF matched receipts are mandatory even when books were reversed.
        nsf_ids = set(matching.get("nsf_entry_ids", []))
        for entry in scenario.ledger:
            if entry.entry_id in nsf_ids and entry.owner_id == owner.owner_id:
                mandatory.append(
                    {
                        "control_id": "C-05B",
                        "message": f"receipt {entry.entry_id} reversed by NSF_RETURN",
                    }
                )

        # Missing invoice evidence already recorded as C-12A failures.
        for failure in mandatory:
            if "missing supporting invoice" in failure["message"]:
                missing.append(failure["message"])

        outcome = _precedence(
            mandatory=mandatory,
            investigations=investigations,
            raw_surplus=_dec(calc["raw_distributable_surplus"]),
            eligible=eligible,
            proposed=proposed,
            post_draw=_dec(calc["post_draw_unrestricted"]),
            reserve=_dec(calc["required_reserve"]),
            principal=calc["pre_draw_principal"],
        )
        trace.add(
            rule_id="C-16",
            figure="eligibility",
            value=outcome.value,
            source_filename="buildium_proposed_draws.csv",
            source_row=None,
            record_id=f"{owner.owner_id}:{owner.property_id}",
        )
        classified.append(
            {
                **calc,
                "eligibility": outcome.value,
                "failed_control_ids": sorted({item["control_id"] for item in mandatory}),
                "discrepancies": [item["message"] for item in mandatory],
                "investigation_items": [item["message"] for item in investigations],
                "missing_evidence": missing,
                "trace_refs": [
                    entry["trace_id"]
                    for entry in trace.entries
                    if entry["record_id"] in {owner.owner_id, f"{owner.owner_id}:{owner.property_id}", owner.agreement_id}
                ],
            }
        )
    return classified


def _precedence(
    *,
    mandatory: list[dict[str, str]],
    investigations: list[dict[str, str]],
    raw_surplus,
    eligible,
    proposed,
    post_draw,
    reserve,
    principal: str | None,
) -> Eligibility:
    if mandatory:
        return Eligibility.BLOCKED
    if investigations:
        return Eligibility.NEEDS_INVESTIGATION
    principal_ok = principal is not None and _dec(principal) >= ZERO
    if (
        eligible == ZERO
        and proposed == ZERO
        and raw_surplus == ZERO
        and post_draw >= reserve
        and post_draw >= ZERO
        and principal_ok
    ):
        return Eligibility.NO_DISBURSEMENT_REQUIRED
    if (
        eligible > ZERO
        and proposed == eligible
        and post_draw >= reserve
        and post_draw >= ZERO
        and principal_ok
    ):
        return Eligibility.ELIGIBLE_FOR_HUMAN_REVIEW
    return Eligibility.BLOCKED


def _account_level_failures(
    stage_a: dict[str, Any],
    recon: dict[str, Any],
    pooled: dict[str, Any],
) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for failure in stage_a["failures"]:
        account_id = failure.get("account_id")
        if account_id:
            grouped.setdefault(account_id, []).append(
                {"control_id": failure["control_id"], "message": failure["message"]}
            )
    for failure in recon["failures"]:
        if failure.get("control_id") == "C-08A":
            grouped.setdefault(failure["account_id"], []).append(
                {"control_id": "C-08A", "message": failure["message"]}
            )
        elif failure.get("control_id") == "C-08B" and not failure.get("owner_ids"):
            grouped.setdefault(failure["account_id"], []).append(
                {"control_id": "C-08B", "message": failure["message"]}
            )
    for failure in pooled["failures"]:
        grouped.setdefault(failure["account_id"], []).append(
            {"control_id": failure["control_id"], "message": failure["message"]}
        )
    return grouped


def _dec(value: str):
    from decimal import Decimal

    return Decimal(value)
