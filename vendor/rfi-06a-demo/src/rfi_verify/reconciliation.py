"""Stage C: independent three-way reconciliation, recomputation, available funds."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from rfi_verify.calendar_bc import is_settled
from rfi_verify.models import LoadedScenario, PrincipalBalance, RECEIPT_TYPES
from rfi_verify.money import ZERO, money_str
from rfi_verify.trace import TraceLog

OWNER_CREDIT_TYPES = {"RENT_RECEIPT", "OWNER_CONTRIBUTION"}
OWNER_DEBIT_TYPES = {
    "VENDOR_PAYMENT",
    "MGMT_FEE",
    "PLACEMENT_FEE",
    "OWNER_DISBURSEMENT",
    "NSF_REVERSAL",
}


def reconcile_accounts(
    scenario: LoadedScenario,
    matching: dict[str, Any],
    trace: TraceLog,
) -> dict[str, Any]:
    cutoff = scenario.policy.verification_cutoff_date
    results: dict[str, Any] = {}
    failures: list[dict[str, Any]] = []

    exports = {export.account_id: export for export in scenario.bmo_exports}
    registers = {row.trust_account_id: row for row in scenario.register_summaries}

    for account in scenario.trust_accounts:
        if not account.trust_designated or account.account_type == "CORPORATE":
            continue
        account_id = account.account_id
        export = exports.get(account_id)
        register = registers.get(account_id)
        principals = [row for row in scenario.principal_balances if row.trust_account_id == account_id]
        if export is None or register is None:
            failures.append(
                {
                    "control_id": "C-08A",
                    "account_id": account_id,
                    "message": "missing independent bank or register source",
                }
            )
            continue

        dit_items, dit_total, dit_failures = _deposits_in_transit(scenario, account_id, matching)
        outstanding_items, outstanding_total, outstanding_failures = _outstanding_payments(
            scenario, account_id, matching
        )
        failures.extend(dit_failures)
        failures.extend(outstanding_failures)

        # Leg 1 reads the BMO reported closing balance, then applies only substantiated items.
        leg1 = export.closing_balance + dit_total - outstanding_total
        # Leg 2 reads the Buildium register summary only.
        leg2 = register.reported_register_closing_balance
        # Leg 3 sums the Buildium principal report only. No suspense plug is inserted.
        leg3 = sum((row.reported_closing_balance for row in principals), ZERO)

        legs_agree = leg1 == leg2 == leg3
        trace.add(
            rule_id="C-08A",
            figure="leg1_adjusted_bank",
            value=leg1,
            source_filename="bmo_export_meta.json",
            source_row=None,
            record_id=export.export_id,
            detail=f"closing {money_str(export.closing_balance)} + DIT {money_str(dit_total)} - outstanding {money_str(outstanding_total)}",
        )
        trace.add(
            rule_id="C-08A",
            figure="leg2_register",
            value=leg2,
            source_filename="buildium_trust_register_summary.csv",
            source_row=register.source_row,
            record_id=register.source_report_ref,
        )
        trace.add(
            rule_id="C-08A",
            figure="leg3_principal_sum",
            value=leg3,
            source_filename="buildium_principal_balances.csv",
            source_row=None,
            record_id=account_id,
            detail=f"{len(principals)} principal rows",
        )

        recomputation = _recompute_principals(scenario, account_id, principals, trace)
        allocation_issues = _allocation_integrity(scenario, account_id, matching)

        if not legs_agree:
            failures.append(
                {
                    "control_id": "C-08A",
                    "account_id": account_id,
                    "message": (
                        f"three-way recon failed: leg1 {money_str(leg1)} "
                        f"leg2 {money_str(leg2)} leg3 {money_str(leg3)}"
                    ),
                }
            )
        if not recomputation["ok"]:
            failures.append(
                {
                    "control_id": "C-08B",
                    "account_id": account_id,
                    "message": recomputation["message"],
                    "owner_ids": recomputation["owner_ids"],
                }
            )
        for issue in allocation_issues:
            failures.append(issue)

        results[account_id] = {
            "account_id": account_id,
            "cutoff": cutoff.isoformat(),
            "leg1_adjusted_bank": money_str(leg1),
            "leg1_components": {
                "bmo_closing_balance": money_str(export.closing_balance),
                "deposits_in_transit": money_str(dit_total),
                "outstanding_payments": money_str(outstanding_total),
                "dit_items": dit_items,
                "outstanding_items": outstanding_items,
                "source": "bmo_export_meta.json closing_balance plus substantiated Buildium in-transit/outstanding entries",
            },
            "leg2_register": money_str(leg2),
            "leg2_source": "buildium_trust_register_summary.csv",
            "leg3_principal_sum": money_str(leg3),
            "leg3_source": "buildium_principal_balances.csv",
            "legs_agree": legs_agree,
            "recomputation": recomputation,
            "allocation_issues": allocation_issues,
        }

    return {"accounts": results, "failures": failures}


def _matched_entry_ids(matching: dict[str, Any]) -> set[str]:
    return set(matching.get("matched_buildium_entry_ids", []))


def _source_doc_counts(scenario: LoadedScenario) -> dict[str, int]:
    counts: dict[str, int] = {}
    for entry in scenario.ledger:
        key = entry.source_doc_ref.strip()
        if not key:
            continue
        counts[key] = counts.get(key, 0) + 1
    return counts


def _instrument_window(scenario: LoadedScenario, instrument: str) -> int | None:
    windows = scenario.policy.settlement_window_business_days
    if instrument in windows:
        return windows[instrument]
    return None


def _validate_reconciling_item(
    scenario: LoadedScenario,
    entry,
    *,
    kind: str,
    source_docs: dict[str, int],
) -> str | None:
    cutoff = scenario.policy.verification_cutoff_date
    period_start = scenario.policy.period_start
    holidays = set(scenario.policy.bc_statutory_holidays)
    issues: list[str] = []
    if entry.posted_date > cutoff:
        issues.append(f"{kind} {entry.entry_id} posted {entry.posted_date} after verification cutoff")
    if not entry.source_doc_ref.strip():
        issues.append(f"{kind} {entry.entry_id} has no supporting source document")
    elif source_docs.get(entry.source_doc_ref.strip(), 0) > 1:
        issues.append(f"{kind} {entry.entry_id} supporting document {entry.source_doc_ref} is reused")
    window = _instrument_window(scenario, entry.instrument)
    if window is None:
        issues.append(f"{kind} {entry.entry_id} has no recognized instrument for aging")
    elif kind == "deposit in transit":
        if entry.posted_date < period_start:
            issues.append(
                f"deposit in transit {entry.entry_id} dated {entry.posted_date} "
                f"is before period start {period_start}"
            )
        if is_settled(entry.posted_date, cutoff, window, holidays):
            issues.append(
                f"deposit in transit {entry.entry_id} dated {entry.posted_date} "
                f"is stale after the {entry.instrument} settlement window"
            )
    else:
        # Outstanding payments may originate in a prior period, but not beyond the policy limit.
        age_days = (cutoff - entry.posted_date).days
        max_age = scenario.policy.outstanding_item_max_age_days
        if age_days > max_age:
            issues.append(
                f"outstanding payment {entry.entry_id} dated {entry.posted_date} "
                f"exceeds the {max_age}-day aging limit"
            )
    evidence_issue = _evidence_issue(scenario, entry, kind=kind)
    if evidence_issue:
        issues.append(evidence_issue)
    return "; ".join(issues) if issues else None


def _evidence_issue(scenario: LoadedScenario, entry, *, kind: str) -> str | None:
    expected_type = "DEPOSIT_IN_TRANSIT" if kind == "deposit in transit" else "OUTSTANDING_PAYMENT"
    matches = [row for row in scenario.reconciling_evidence if row.entry_id == entry.entry_id]
    if not matches:
        return (
            f"{kind} {entry.entry_id} has no verifiable supporting evidence "
            f"tied to the transaction, account, amount and period"
        )
    if len(matches) > 1:
        return f"{kind} {entry.entry_id} has ambiguous supporting evidence"
    evidence = matches[0]
    if evidence.trust_account_id != entry.trust_account_id:
        return f"{kind} {entry.entry_id} evidence account {evidence.trust_account_id} does not match"
    if evidence.amount != entry.amount:
        return f"{kind} {entry.entry_id} evidence amount does not match the ledger amount"
    if evidence.evidence_date != entry.posted_date:
        return f"{kind} {entry.entry_id} evidence date does not match the ledger date"
    if evidence.evidence_date > scenario.policy.verification_cutoff_date:
        return f"{kind} {entry.entry_id} evidence date is after the verification cutoff"
    if kind == "deposit in transit" and evidence.evidence_date < scenario.policy.period_start:
        return f"{kind} {entry.entry_id} evidence date is before the accounting period"
    if evidence.evidence_type != expected_type:
        return f"{kind} {entry.entry_id} evidence type {evidence.evidence_type} does not match"
    if evidence.source_doc_ref.strip() != entry.source_doc_ref.strip():
        return f"{kind} {entry.entry_id} evidence document does not match the ledger document"
    if entry.reference and evidence.reference and evidence.reference != entry.reference:
        return f"{kind} {entry.entry_id} evidence reference does not match the ledger reference"
    return None


def _deposits_in_transit(
    scenario: LoadedScenario, account_id: str, matching: dict[str, Any]
) -> tuple[list[dict[str, str]], Decimal, list[dict[str, Any]]]:
    matched = _matched_entry_ids(matching)
    items: list[dict[str, str]] = []
    failures: list[dict[str, Any]] = []
    total = ZERO
    source_docs = _source_doc_counts(scenario)
    for entry in scenario.ledger:
        if entry.trust_account_id != account_id:
            continue
        if entry.entry_type not in RECEIPT_TYPES:
            continue
        if entry.status != "IN_TRANSIT":
            continue
        if entry.entry_id in matched:
            continue
        issue = _validate_reconciling_item(
            scenario, entry, kind="deposit in transit", source_docs=source_docs
        )
        if issue:
            failures.append(
                {
                    "control_id": "C-08A",
                    "account_id": account_id,
                    "message": issue,
                }
            )
            continue
        items.append({"entry_id": entry.entry_id, "amount": money_str(entry.amount), "posted_date": entry.posted_date.isoformat()})
        total += entry.amount
    return items, total, failures


def _outstanding_payments(
    scenario: LoadedScenario, account_id: str, matching: dict[str, Any]
) -> tuple[list[dict[str, str]], Decimal, list[dict[str, Any]]]:
    matched = _matched_entry_ids(matching)
    items: list[dict[str, str]] = []
    failures: list[dict[str, Any]] = []
    total = ZERO
    source_docs = _source_doc_counts(scenario)
    payment_types = {
        "VENDOR_PAYMENT",
        "MGMT_FEE",
        "PLACEMENT_FEE",
        "OWNER_DISBURSEMENT",
    }
    for entry in scenario.ledger:
        if entry.trust_account_id != account_id:
            continue
        if entry.entry_type not in payment_types:
            continue
        if entry.status != "OUTSTANDING":
            continue
        if entry.entry_id in matched:
            continue
        issue = _validate_reconciling_item(
            scenario, entry, kind="outstanding payment", source_docs=source_docs
        )
        if issue:
            failures.append(
                {
                    "control_id": "C-08A",
                    "account_id": account_id,
                    "message": issue,
                }
            )
            continue
        items.append({"entry_id": entry.entry_id, "amount": money_str(entry.amount), "posted_date": entry.posted_date.isoformat()})
        total += entry.amount
    return items, total, failures


def _recompute_principals(
    scenario: LoadedScenario,
    account_id: str,
    principals: list[PrincipalBalance],
    trace: TraceLog,
) -> dict[str, Any]:
    cutoff = scenario.policy.verification_cutoff_date
    period_start = scenario.policy.period_start
    rows: list[dict[str, Any]] = []
    ok = True
    owner_ids: list[str] = []
    messages: list[str] = []
    recomputed_sum = ZERO

    owners_by_id = {owner.owner_id: owner for owner in scenario.owners}

    for principal in principals:
        opening = principal.reported_opening_balance
        movement = ZERO
        for entry in scenario.ledger:
            if entry.trust_account_id != account_id:
                continue
            if entry.posted_date < period_start or entry.posted_date > cutoff:
                continue
            movement += _principal_movement(entry, principal)
        recomputed = opening + movement
        recomputed_sum += recomputed
        reported = principal.reported_closing_balance
        row_ok = recomputed == reported
        if not row_ok:
            messages.append(
                f"{principal.principal_id} recomputed {money_str(recomputed)} != reported {money_str(reported)}"
            )
        if principal.principal_type == "OWNER":
            owner = owners_by_id.get(principal.principal_id)
            if owner and owner.opening_unrestricted_owner_balance != opening:
                row_ok = False
                messages.append(
                    f"{principal.principal_id} opening unrestricted "
                    f"{money_str(owner.opening_unrestricted_owner_balance)} != principal opening {money_str(opening)}"
                )
        if recomputed < ZERO or reported < ZERO or opening < ZERO:
            row_ok = False
            messages.append(f"{principal.principal_id} negative principal balance")
        if not row_ok:
            ok = False
            if principal.principal_type == "OWNER":
                owner_ids.append(principal.principal_id)
        rows.append(
            {
                "principal_id": principal.principal_id,
                "principal_type": principal.principal_type,
                "opening": money_str(opening),
                "movement": money_str(movement),
                "recomputed_closing": money_str(recomputed),
                "reported_closing": money_str(reported),
                "agrees": recomputed == reported,
            }
        )
        trace.add(
            rule_id="C-08B",
            figure="recomputed_principal",
            value=recomputed,
            source_filename="buildium_principal_balances.csv",
            source_row=principal.source_row,
            record_id=principal.principal_id,
        )

    register = next(
        (row for row in scenario.register_summaries if row.trust_account_id == account_id),
        None,
    )
    register_ok = register is not None and recomputed_sum == register.reported_register_closing_balance
    if not register_ok:
        ok = False
        messages.append(
            f"recomputed principal sum {money_str(recomputed_sum)} != reported register "
            f"{money_str(register.reported_register_closing_balance) if register else 'missing'}"
        )

    return {
        "ok": ok and register_ok,
        "rows": rows,
        "recomputed_sum": money_str(recomputed_sum),
        "register_agrees": register_ok,
        "owner_ids": sorted(set(owner_ids)),
        "message": "; ".join(messages) if messages else "recomputation agrees",
    }


def _principal_movement(entry, principal: PrincipalBalance) -> Decimal:
    if principal.principal_type == "OWNER":
        if entry.owner_id != principal.principal_id:
            return ZERO
        if entry.entry_type in OWNER_CREDIT_TYPES:
            return entry.amount
        if entry.entry_type in OWNER_DEBIT_TYPES:
            return -entry.amount
        if entry.entry_type == "ADJUSTMENT":
            return entry.amount
        return ZERO
    if principal.principal_type == "TENANT_DEPOSIT":
        if entry.tenant_id != principal.principal_id and entry.owner_id != principal.principal_id:
            # Deposit principals are keyed by tenant_id in this prototype.
            if principal.principal_id not in {entry.tenant_id, entry.reference}:
                return ZERO
        if entry.entry_type == "DEPOSIT_RECEIPT" and entry.tenant_id == principal.principal_id:
            return entry.amount
        if entry.entry_type == "ADJUSTMENT" and entry.tenant_id == principal.principal_id:
            return entry.amount
        # Rent NSF reversals reduce the owner principal, not the tenant deposit principal.
        if (
            entry.entry_type == "NSF_REVERSAL"
            and entry.tenant_id == principal.principal_id
            and entry.reference.startswith("DEP-")
        ):
            return -entry.amount
        return ZERO
    if principal.principal_type == "SUSPENSE":
        if entry.owner_id == principal.principal_id or entry.tenant_id == "SUSPENSE" or entry.owner_id == "SUSPENSE":
            if entry.entry_type in RECEIPT_TYPES or entry.entry_type == "ADJUSTMENT":
                return entry.amount
            if entry.entry_type in OWNER_DEBIT_TYPES:
                return -entry.amount
        return ZERO
    return ZERO


def _allocation_integrity(
    scenario: LoadedScenario, account_id: str, matching: dict[str, Any]
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    leases = {(lease.property_id, lease.tenant_id): lease for lease in scenario.leases}
    owners = {(owner.owner_id, owner.property_id): owner for owner in scenario.owners}
    properties = {owner.property_id: owner for owner in scenario.owners}

    for entry in scenario.ledger:
        if entry.trust_account_id != account_id:
            continue
        if entry.entry_type == "RENT_RECEIPT" and entry.owner_id != "SUSPENSE" and entry.status != "RETURNED":
            lease = leases.get((entry.property_id, entry.tenant_id))
            owner = properties.get(entry.property_id)
            if lease is None or owner is None or owner.owner_id != entry.owner_id:
                issues.append(
                    {
                        "control_id": "C-08B",
                        "account_id": account_id,
                        "owner_ids": [entry.owner_id] if entry.owner_id else [],
                        "message": f"rent receipt {entry.entry_id} allocation does not match lease/owner",
                    }
                )
            elif entry.unit_id and lease.unit_id and entry.unit_id != lease.unit_id:
                issues.append(
                    {
                        "control_id": "C-08B",
                        "account_id": account_id,
                        "owner_ids": [entry.owner_id],
                        "message": f"rent receipt {entry.entry_id} unit does not match lease",
                    }
                )
        if entry.entry_type == "VENDOR_PAYMENT" and entry.bill_id:
            bills = [bill for bill in scenario.vendor_bills if bill.bill_id == entry.bill_id]
            if not bills:
                issues.append(
                    {
                        "control_id": "C-08B",
                        "account_id": account_id,
                        "owner_ids": [entry.owner_id] if entry.owner_id else [],
                        "message": f"vendor payment {entry.entry_id} references unknown bill {entry.bill_id}",
                    }
                )
            else:
                bill = bills[0]
                if bill.owner_id != entry.owner_id or bill.property_id != entry.property_id:
                    issues.append(
                        {
                            "control_id": "C-08B",
                            "account_id": account_id,
                            "owner_ids": sorted({entry.owner_id, bill.owner_id}),
                            "message": f"vendor payment {entry.entry_id} allocation conflicts with bill {entry.bill_id}",
                        }
                    )
        if entry.entry_type == "ADJUSTMENT" and entry.owner_id and entry.property_id:
            if (entry.owner_id, entry.property_id) not in owners and entry.owner_id not in {"SUSPENSE"}:
                # Interest carve-outs use owner_id with the owner principal; require the owner to exist.
                if not any(owner.owner_id == entry.owner_id for owner in scenario.owners):
                    issues.append(
                        {
                            "control_id": "C-08B",
                            "account_id": account_id,
                            "owner_ids": [entry.owner_id],
                            "message": f"adjustment {entry.entry_id} references unknown owner",
                        }
                    )

    # Offsetting cross-client receipt amounts: matched bank amount must equal credited rent,
    # and a receipt that does not equal the lease rent is an allocation exception when the
    # period receipt is the monthly rent collection.
    tx_by_id = {tx.bank_tx_id: tx for tx in scenario.bmo_transactions}
    entry_by_id = {entry.entry_id: entry for entry in scenario.ledger}
    for match in matching.get("matches", []):
        tx = tx_by_id.get(match["bank_tx_id"])
        if tx is None or tx.direction != "CREDIT":
            continue
        entries = [entry_by_id[entry_id] for entry_id in match["entry_ids"] if entry_id in entry_by_id]
        credited = sum((entry.amount for entry in entries), ZERO)
        if credited != tx.amount:
            issues.append(
                {
                    "control_id": "C-08B",
                    "account_id": account_id,
                    "owner_ids": sorted({entry.owner_id for entry in entries}),
                    "message": f"matched credit {tx.bank_tx_id} amount does not equal credited receipts",
                }
            )
        for entry in entries:
            if entry.entry_type != "RENT_RECEIPT" or entry.owner_id == "SUSPENSE":
                continue
            lease = leases.get((entry.property_id, entry.tenant_id))
            if lease and entry.amount != lease.monthly_rent:
                issues.append(
                    {
                        "control_id": "C-08B",
                        "account_id": account_id,
                        "owner_ids": [entry.owner_id],
                        "message": (
                            f"rent receipt {entry.entry_id} amount {money_str(entry.amount)} "
                            f"!= lease rent {money_str(lease.monthly_rent)}"
                        ),
                    }
                )

    # Cross-client offsetting principal errors are already caught by per-principal recomputation.
    return issues


def pooled_available_funds(
    scenario: LoadedScenario,
    matching: dict[str, Any],
    trace: TraceLog,
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    failures: list[dict[str, Any]] = []
    exports = {export.account_id: export for export in scenario.bmo_exports}

    for account in scenario.trust_accounts:
        if not account.trust_designated or account.account_type == "CORPORATE":
            continue
        export = exports.get(account.account_id)
        if export is None or export.available_balance is None:
            failures.append(
                {
                    "control_id": "C-09B",
                    "account_id": account.account_id,
                    "message": "available_balance missing for pooled funds check",
                }
            )
            continue

        restricted = sum(
            (
                row.closing_amount
                for row in scenario.restricted_liabilities
                if row.trust_account_id == account.account_id
            ),
            ZERO,
        )
        _, outstanding, _outstanding_failures = _outstanding_payments(
            scenario, account.account_id, matching
        )
        from rfi_verify.calculations import invoice_duplicate_bill_ids

        paid_ids = {
            bill.bill_id
            for bill in scenario.vendor_bills
            if bill.trust_account_id == account.account_id and bill.status == "PAID"
        }
        paid_ids.update(
            entry.bill_id
            for entry in scenario.ledger
            if entry.trust_account_id == account.account_id
            and entry.entry_type == "VENDOR_PAYMENT"
            and entry.bill_id
            and entry.posted_date <= scenario.policy.verification_cutoff_date
        )
        duplicate_unpaid_ids = invoice_duplicate_bill_ids(scenario)
        # Deduplicate unpaid bills and skip obligations already reflected as paid
        # or re-entered under a different bill id for the same vendor invoice.
        unpaid_ids: set[str] = set()
        unpaid = ZERO
        for bill in scenario.vendor_bills:
            if bill.trust_account_id != account.account_id or bill.status != "APPROVED_UNPAID":
                continue
            if bill.bill_id in unpaid_ids or bill.bill_id in paid_ids or bill.bill_id in duplicate_unpaid_ids:
                continue
            unpaid_ids.add(bill.bill_id)
            unpaid += bill.total

        suspense = sum(
            (
                row.reported_closing_balance
                for row in scenario.principal_balances
                if row.trust_account_id == account.account_id and row.principal_type == "SUSPENSE"
            ),
            ZERO,
        )
        if suspense < ZERO:
            failures.append(
                {
                    "control_id": "C-09B",
                    "account_id": account.account_id,
                    "message": f"suspense principal {money_str(suspense)} is negative",
                }
            )
            suspense = ZERO

        proposed = sum(
            (
                draw.proposed_amount
                for draw in scenario.proposed_draws
                if draw.trust_account_id == account.account_id
            ),
            ZERO,
        )
        pending_credits = sum(
            (
                tx.amount
                for tx in scenario.bmo_transactions
                if tx.account_id == account.account_id and tx.is_pending and tx.direction == "CREDIT"
            ),
            ZERO,
        )
        pending_debits = sum(
            (
                tx.amount
                for tx in scenario.bmo_transactions
                if tx.account_id == account.account_id and tx.is_pending and tx.direction == "DEBIT"
            ),
            ZERO,
        )
        cleared_ceiling = export.closing_balance - pending_credits
        usable_available = export.available_balance
        if usable_available > export.closing_balance:
            failures.append(
                {
                    "control_id": "C-09B",
                    "account_id": account.account_id,
                    "message": (
                        f"available_balance {money_str(usable_available)} exceeds closing_balance "
                        f"{money_str(export.closing_balance)}"
                    ),
                }
            )
            usable_available = export.closing_balance
        if pending_credits > ZERO and usable_available > cleared_ceiling:
            failures.append(
                {
                    "control_id": "C-09B",
                    "account_id": account.account_id,
                    "message": (
                        f"available_balance {money_str(export.available_balance)} includes pending credits "
                        f"{money_str(pending_credits)} that are not yet available"
                    ),
                }
            )
            # Subtract pending credits once. Do not also subtract a hold already reflected
            # in a lower available balance.
            usable_available = usable_available - pending_credits
        surplus = usable_available - restricted - suspense - outstanding - unpaid - proposed
        ok = surplus >= ZERO
        results[account.account_id] = {
            "available_balance": money_str(export.available_balance),
            "closing_balance": money_str(export.closing_balance),
            "pending_credits": money_str(pending_credits),
            "pending_debits": money_str(pending_debits),
            "distributable_available": money_str(usable_available),
            "restricted_deposits_held": money_str(restricted),
            "unidentified_suspense_held": money_str(suspense),
            "outstanding_unpaid_cheques_and_efts": money_str(outstanding),
            "approved_unpaid_vendor_bills": money_str(unpaid),
            "proposed_owner_draws": money_str(proposed),
            "pooled_available_surplus": money_str(surplus),
            "ok": ok,
            "cutoff": scenario.policy.verification_cutoff_date.isoformat(),
        }
        trace.add(
            rule_id="C-09B",
            figure="pooled_available_surplus",
            value=surplus,
            source_filename="bmo_export_meta.json",
            source_row=None,
            record_id=account.account_id,
            detail=(
                f"available {money_str(export.available_balance)} - restricted {money_str(restricted)} "
                f"- suspense {money_str(suspense)} - outstanding {money_str(outstanding)} "
                f"- unpaid {money_str(unpaid)} - draws {money_str(proposed)}"
            ),
        )
        if not ok:
            failures.append(
                {
                    "control_id": "C-09B",
                    "account_id": account.account_id,
                    "message": f"pooled available surplus {money_str(surplus)} is negative",
                }
            )
    return {"accounts": results, "failures": failures}
