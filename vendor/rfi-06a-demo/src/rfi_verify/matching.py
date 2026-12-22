"""Stage B: 1-to-1 and grouped batch matching, settlement aging, e-transfer triage."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from rfi_verify.calendar_bc import is_settled, within_match_window
from rfi_verify.models import BmoTransaction, Lease, LedgerEntry, LoadedScenario, RECEIPT_TYPES
from rfi_verify.money import ZERO, money_str
from rfi_verify.trace import TraceLog

PAYMENT_TYPES = {
    "VENDOR_PAYMENT",
    "MGMT_FEE",
    "PLACEMENT_FEE",
    "OWNER_DISBURSEMENT",
    "NSF_REVERSAL",
}


def _norm(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _lease_for_entry(scenario: LoadedScenario, entry: LedgerEntry) -> Lease | None:
    for lease in scenario.leases:
        if lease.tenant_id == entry.tenant_id and lease.property_id == entry.property_id:
            return lease
    return None


def _identity_match(tx: BmoTransaction, entry: LedgerEntry, scenario: LoadedScenario) -> bool:
    if tx.reference and entry.reference and _norm(tx.reference) == _norm(entry.reference):
        return True
    lease = _lease_for_entry(scenario, entry)
    haystack = f"{tx.counterparty_name} {tx.memo} {tx.reference}".lower()
    if lease and any(name and name in haystack for name in lease.payer_names()):
        return True
    if entry.owner_id and _norm(entry.owner_id) and _norm(entry.owner_id) in haystack:
        return True
    if entry.bill_id and _norm(entry.bill_id) in haystack:
        return True
    return False


def _direction_for_entry(entry: LedgerEntry) -> str | None:
    if entry.entry_type in RECEIPT_TYPES:
        return "CREDIT"
    if entry.entry_type in PAYMENT_TYPES:
        return "DEBIT"
    if entry.entry_type == "ADJUSTMENT":
        return None
    return None


def match_transactions(scenario: LoadedScenario, trace: TraceLog) -> dict[str, Any]:
    policy = scenario.policy
    holidays = set(policy.bc_statutory_holidays)
    window = policy.match_date_window_business_days

    matched_bmo: set[str] = set()
    matched_buildium: set[str] = set()
    matches: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    batch_variances: list[dict[str, Any]] = []

    receipts = [
        entry
        for entry in scenario.ledger
        if entry.entry_type in RECEIPT_TYPES and entry.status != "RETURNED"
    ]
    payments = [
        entry
        for entry in scenario.ledger
        if entry.entry_type in PAYMENT_TYPES and entry.status != "RETURNED"
    ]
    credits = [
        tx
        for tx in scenario.bmo_transactions
        if tx.direction == "CREDIT" and tx.instrument != "NSF_RETURN"
    ]
    debits = [
        tx
        for tx in scenario.bmo_transactions
        if tx.direction == "DEBIT" and tx.instrument != "NSF_RETURN"
    ]

    # Grouped settlement batches first so a batch credit is not consumed 1-to-1.
    batches: dict[str, list[LedgerEntry]] = defaultdict(list)
    for entry in receipts:
        if entry.deposit_batch_id:
            batches[entry.deposit_batch_id].append(entry)

    batch_candidates: dict[str, list[BmoTransaction]] = {}
    for batch_id, entries in batches.items():
        batch_total = sum((entry.amount for entry in entries), ZERO)
        account_id = entries[0].trust_account_id
        batch_date = max(entry.posted_date for entry in entries)
        candidates = []
        referenced = []
        for tx in credits:
            if tx.bank_tx_id in matched_bmo:
                continue
            if tx.account_id != account_id:
                continue
            if not within_match_window(tx.posted_date, batch_date, window, holidays):
                continue
            ref_hit = _norm(tx.reference) == _norm(batch_id) or (
                bool(_norm(batch_id)) and _norm(batch_id) in _norm(tx.memo)
            )
            amount_hit = tx.amount == batch_total
            if ref_hit:
                referenced.append(tx)
            # Amount and date alone cannot establish a grouped-batch identity.
            if ref_hit and amount_hit:
                candidates.append(tx)
            elif amount_hit and not ref_hit:
                ambiguous.append(
                    {
                        "reason": "uncertain grouped batch: identity not established",
                        "batch_id": batch_id,
                        "bank_tx_ids": [tx.bank_tx_id],
                        "owner_ids": sorted({entry.owner_id for entry in entries}),
                        "entry_ids": [entry.entry_id for entry in entries],
                    }
                )
        exact = [tx for tx in candidates if tx.amount == batch_total]
        if referenced and all(tx.amount != batch_total for tx in referenced):
            batch_variances.append(
                {
                    "batch_id": batch_id,
                    "batch_total": money_str(batch_total),
                    "bank_tx_ids": [tx.bank_tx_id for tx in referenced],
                    "bank_amounts": [money_str(tx.amount) for tx in referenced],
                    "owner_ids": sorted({entry.owner_id for entry in entries}),
                    "entry_ids": [entry.entry_id for entry in entries],
                }
            )
            continue
        batch_candidates[batch_id] = exact

    # A BMO credit claimed by more than one exact batch is ambiguous.
    credit_to_batches: dict[str, list[str]] = defaultdict(list)
    for batch_id, candidates in batch_candidates.items():
        for tx in candidates:
            credit_to_batches[tx.bank_tx_id].append(batch_id)

    for batch_id, candidates in batch_candidates.items():
        entries = batches[batch_id]
        unique_candidates = [
            tx
            for tx in candidates
            if len(credit_to_batches[tx.bank_tx_id]) == 1 and len(candidates) == 1
        ]
        if len(candidates) == 1 and len(credit_to_batches[candidates[0].bank_tx_id]) == 1:
            tx = candidates[0]
            if tx.bank_tx_id in matched_bmo or any(entry.entry_id in matched_buildium for entry in entries):
                ambiguous.append(
                    {
                        "reason": "batch reuse prevented",
                        "batch_id": batch_id,
                        "bank_tx_id": tx.bank_tx_id,
                    }
                )
                continue
            matched_bmo.add(tx.bank_tx_id)
            for entry in entries:
                matched_buildium.add(entry.entry_id)
            matches.append(
                {
                    "mode": "BATCH",
                    "bank_tx_id": tx.bank_tx_id,
                    "entry_ids": [entry.entry_id for entry in entries],
                    "batch_id": batch_id,
                    "amount": money_str(tx.amount),
                    "account_id": tx.account_id,
                }
            )
            trace.add(
                rule_id="C-05A",
                figure="batch_match",
                value=tx.amount,
                source_filename="bmo_transactions.csv",
                source_row=tx.source_row,
                record_id=tx.bank_tx_id,
                detail=f"batch {batch_id} entries {','.join(entry.entry_id for entry in entries)}",
            )
        elif len(candidates) > 1 or any(len(credit_to_batches[tx.bank_tx_id]) > 1 for tx in candidates):
            ambiguous.append(
                {
                    "reason": "ambiguous grouped batch",
                    "batch_id": batch_id,
                    "bank_tx_ids": [tx.bank_tx_id for tx in candidates],
                    "owner_ids": sorted({entry.owner_id for entry in entries}),
                    "entry_ids": [entry.entry_id for entry in entries],
                }
            )
        elif not candidates and entries:
            # Leave for unbacked / 1-to-1; a named batch with no bank total is a variance if a
            # same-reference credit exists and was already handled. Otherwise unmatched.
            pass
        _ = unique_candidates

    def one_to_one(entries: list[LedgerEntry], bank_rows: list[BmoTransaction], direction: str) -> None:
        remaining_entries = [entry for entry in entries if entry.entry_id not in matched_buildium]
        remaining_bank = [tx for tx in bank_rows if tx.bank_tx_id not in matched_bmo]
        entry_candidates: dict[str, list[BmoTransaction]] = {}
        for entry in remaining_entries:
            identity_found: list[BmoTransaction] = []
            amount_date_found: list[BmoTransaction] = []
            for tx in remaining_bank:
                if tx.account_id != entry.trust_account_id:
                    continue
                if tx.direction != direction:
                    continue
                if tx.amount != entry.amount:
                    continue
                if not within_match_window(tx.posted_date, entry.posted_date, window, holidays):
                    continue
                amount_date_found.append(tx)
                if _identity_match(tx, entry, scenario):
                    identity_found.append(tx)
            if identity_found:
                entry_candidates[entry.entry_id] = identity_found
            else:
                entry_candidates[entry.entry_id] = []
                if amount_date_found:
                    # Amount and date alone cannot establish identity. Leave unmatched
                    # and require investigation rather than guessing.
                    ambiguous.append(
                        {
                            "reason": "uncertain match: identity not established",
                            "entry_id": entry.entry_id,
                            "owner_id": entry.owner_id,
                            "owner_ids": [entry.owner_id] if entry.owner_id else [],
                            "bank_tx_ids": [tx.bank_tx_id for tx in amount_date_found],
                            "amount": money_str(entry.amount),
                        }
                    )

        bank_candidates: dict[str, list[str]] = defaultdict(list)
        for entry_id, found in entry_candidates.items():
            for tx in found:
                bank_candidates[tx.bank_tx_id].append(entry_id)

        for entry in remaining_entries:
            found = entry_candidates.get(entry.entry_id, [])
            if len(found) == 1 and len(bank_candidates[found[0].bank_tx_id]) == 1:
                tx = found[0]
                if tx.bank_tx_id in matched_bmo or entry.entry_id in matched_buildium:
                    continue
                matched_bmo.add(tx.bank_tx_id)
                matched_buildium.add(entry.entry_id)
                matches.append(
                    {
                        "mode": "ONE_TO_ONE",
                        "bank_tx_id": tx.bank_tx_id,
                        "entry_ids": [entry.entry_id],
                        "batch_id": entry.deposit_batch_id,
                        "amount": money_str(tx.amount),
                        "account_id": tx.account_id,
                    }
                )
                trace.add(
                    rule_id="C-05A",
                    figure="one_to_one_match",
                    value=tx.amount,
                    source_filename="buildium_ledger.csv",
                    source_row=entry.source_row,
                    record_id=entry.entry_id,
                    detail=f"matched {tx.bank_tx_id}",
                )
            elif len(found) > 1 or (len(found) == 1 and len(bank_candidates[found[0].bank_tx_id]) > 1):
                ambiguous.append(
                    {
                        "reason": "ambiguous one-to-one match",
                        "entry_id": entry.entry_id,
                        "owner_id": entry.owner_id,
                        "bank_tx_ids": [tx.bank_tx_id for tx in found],
                        "amount": money_str(entry.amount),
                    }
                )

    one_to_one(receipts, credits, "CREDIT")
    one_to_one(payments, debits, "DEBIT")

    # Settlement, pending, and NSF checks for matched credits.
    tx_by_id = {tx.bank_tx_id: tx for tx in scenario.bmo_transactions}
    entry_by_id = {entry.entry_id: entry for entry in scenario.ledger}
    nsf_returns = [
        tx
        for tx in scenario.bmo_transactions
        if tx.instrument == "NSF_RETURN" and tx.direction == "DEBIT"
    ]

    settled_entry_ids: set[str] = set()
    unsettled_entry_ids: set[str] = set()
    nsf_entry_ids: set[str] = set()
    settlement_rows: list[dict[str, Any]] = []

    for match in matches:
        tx = tx_by_id[match["bank_tx_id"]]
        if tx.direction != "CREDIT":
            continue
        nsf_hit = _find_nsf(tx, nsf_returns)
        window_days = policy.settlement_window_business_days.get(tx.instrument, 0)
        aged = is_settled(tx.posted_date, policy.verification_cutoff_date, window_days, holidays)
        settled = (not tx.is_pending) and aged and nsf_hit is None
        for entry_id in match["entry_ids"]:
            if nsf_hit is not None:
                nsf_entry_ids.add(entry_id)
            elif settled:
                settled_entry_ids.add(entry_id)
            else:
                unsettled_entry_ids.add(entry_id)
        settlement_rows.append(
            {
                "bank_tx_id": tx.bank_tx_id,
                "entry_ids": match["entry_ids"],
                "settled": settled,
                "pending": tx.is_pending,
                "aged": aged,
                "nsf_bank_tx_id": None if nsf_hit is None else nsf_hit.bank_tx_id,
                "instrument": tx.instrument,
            }
        )
        trace.add(
            rule_id="C-05B",
            figure="settlement",
            value="SETTLED" if settled else "UNSETTLED",
            source_filename="bmo_transactions.csv",
            source_row=tx.source_row,
            record_id=tx.bank_tx_id,
            detail=f"aged={aged} pending={tx.is_pending} nsf={None if nsf_hit is None else nsf_hit.bank_tx_id}",
        )

    # C-06 unbacked cleared receipts.
    unbacked: list[dict[str, Any]] = []
    for entry in receipts:
        if entry.status != "CLEARED":
            continue
        if entry.entry_id in matched_buildium and entry.entry_id not in nsf_entry_ids:
            continue
        if entry.entry_id in nsf_entry_ids or entry.entry_id not in matched_buildium:
            # Ambiguous entries are investigation items, not automatically unbacked,
            # unless they are cleared and have no unique bank support.
            if any(entry.entry_id == item.get("entry_id") or entry.entry_id in item.get("entry_ids", []) for item in ambiguous):
                continue
            unbacked.append(
                {
                    "entry_id": entry.entry_id,
                    "owner_id": entry.owner_id,
                    "amount": money_str(entry.amount),
                    "reason": "NSF_RETURN" if entry.entry_id in nsf_entry_ids else "NO_BMO_CREDIT",
                }
            )
            trace.add(
                rule_id="C-06",
                figure="unbacked_receipt",
                value=entry.amount,
                source_filename="buildium_ledger.csv",
                source_row=entry.source_row,
                record_id=entry.entry_id,
            )

    triage = triage_etransfers(
        scenario,
        matches,
        matched_bmo,
        matched_buildium,
        ambiguous,
        trace,
    )

    return {
        "matches": matches,
        "matched_bmo_tx_ids": sorted(matched_bmo),
        "matched_buildium_entry_ids": sorted(matched_buildium),
        "ambiguous": ambiguous,
        "batch_variances": batch_variances,
        "settled_entry_ids": sorted(settled_entry_ids),
        "unsettled_entry_ids": sorted(unsettled_entry_ids),
        "nsf_entry_ids": sorted(nsf_entry_ids),
        "settlement": settlement_rows,
        "unbacked": unbacked,
        "etransfer_triage": triage,
    }


def _find_nsf(credit: BmoTransaction, nsf_returns: list[BmoTransaction]) -> BmoTransaction | None:
    for nsf in nsf_returns:
        if nsf.account_id != credit.account_id:
            continue
        if nsf.amount != credit.amount:
            continue
        if nsf.posted_date < credit.posted_date:
            continue
        if credit.reference and nsf.reference and _norm(credit.reference) == _norm(nsf.reference):
            return nsf
        if _norm(credit.counterparty_name) and _norm(credit.counterparty_name) == _norm(nsf.counterparty_name):
            return nsf
    return None


def triage_etransfers(
    scenario: LoadedScenario,
    matches: list[dict[str, Any]],
    matched_bmo: set[str],
    matched_buildium: set[str],
    ambiguous: list[dict[str, Any]],
    trace: TraceLog,
) -> list[dict[str, Any]]:
    entry_by_id = {entry.entry_id: entry for entry in scenario.ledger}
    match_by_bank = {match["bank_tx_id"]: match for match in matches}
    results: list[dict[str, Any]] = []

    receipts_by_amount: dict[tuple[str, Decimal], list[LedgerEntry]] = defaultdict(list)
    for entry in scenario.ledger:
        if entry.entry_type in RECEIPT_TYPES:
            receipts_by_amount[(entry.trust_account_id, entry.amount)].append(entry)

    for tx in scenario.bmo_transactions:
        if tx.direction != "CREDIT" or tx.instrument != "E_TRANSFER":
            continue
        state = "UNIDENTIFIED_PAYMENT"
        detail = ""
        owner_ids: list[str] = []
        proposed_entry = None
        matched_entry_ids: list[str] = []

        if any(tx.bank_tx_id in item.get("bank_tx_ids", []) or tx.bank_tx_id == item.get("bank_tx_id") for item in ambiguous):
            state = "UNIDENTIFIED_PAYMENT"
            detail = "ambiguous match left unmatched"
        elif tx.bank_tx_id in match_by_bank:
            match = match_by_bank[tx.bank_tx_id]
            matched_entry_ids = list(match["entry_ids"])
            entries = [entry_by_id[entry_id] for entry_id in matched_entry_ids]
            owner_ids = sorted({entry.owner_id for entry in entries if entry.owner_id})
            duplicate_siblings = [
                entry
                for entry in receipts_by_amount[(tx.account_id, tx.amount)]
                if entry.entry_id not in matched_entry_ids
                and entry.status == "CLEARED"
                and (
                    (entry.reference and tx.reference and _norm(entry.reference) == _norm(tx.reference))
                    or any(entry.tenant_id == matched.tenant_id and entry.owner_id == matched.owner_id for matched in entries)
                )
            ]
            allocation_conflict = False
            conflict_owners: set[str] = set()
            sender = _norm(tx.counterparty_name)
            suspense_match = any(entry.owner_id == "SUSPENSE" or entry.tenant_id == "SUSPENSE" for entry in entries)
            for entry in entries:
                lease = _lease_for_entry(scenario, entry)
                if sender and lease and sender not in lease.payer_names():
                    # Sender does not belong to the credited lease.
                    allocation_conflict = True
                    conflict_owners.add(entry.owner_id)
                    for other in scenario.leases:
                        if sender in other.payer_names():
                            owner = _owner_for_property(scenario, other.property_id)
                            if owner:
                                conflict_owners.add(owner)
                elif sender and not lease and entry.entry_type == "RENT_RECEIPT" and entry.owner_id != "SUSPENSE":
                    allocation_conflict = True
                    conflict_owners.add(entry.owner_id)
            if suspense_match:
                state = "UNIDENTIFIED_PAYMENT"
                detail = "recorded in Buildium suspense"
                owner_ids = []
            elif duplicate_siblings:
                state = "POTENTIAL_DUPLICATE_RECEIPT"
                owner_ids = sorted(set(owner_ids) | {entry.owner_id for entry in duplicate_siblings})
                detail = "second Buildium receipt for one BMO e-transfer"
            elif allocation_conflict:
                state = "INCORRECT_ALLOCATION"
                owner_ids = sorted(owner for owner in conflict_owners if owner)
                detail = "BMO sender conflicts with Buildium credited tenant/property"
            else:
                state = "ALREADY_RECORDED_MATCHED"
                detail = "matched to Buildium"
        else:
            lease_hits = _unique_lease_hits(scenario, tx)
            if len(lease_hits) == 1:
                lease = lease_hits[0]
                owner_id = _owner_for_property(scenario, lease.property_id)
                state = "UNRECORDED_HIGH_CONFIDENCE"
                owner_ids = [owner_id] if owner_id else []
                proposed_entry = {
                    "tenant_id": lease.tenant_id,
                    "property_id": lease.property_id,
                    "owner_id": owner_id,
                    "amount": money_str(tx.amount),
                    "bank_tx_id": tx.bank_tx_id,
                }
                detail = "unique active lease match; proposed entry only, never disbursed"
            else:
                suspense = _suspense_recorded(scenario, tx)
                state = "UNIDENTIFIED_PAYMENT"
                detail = (
                    "recorded in Buildium suspense"
                    if suspense
                    else "unrecorded unidentified receipt"
                )
                owner_ids = []

        row = {
            "bank_tx_id": tx.bank_tx_id,
            "amount": money_str(tx.amount),
            "counterparty_name": tx.counterparty_name,
            "memo": tx.memo,
            "state": state,
            "detail": detail,
            "owner_ids": owner_ids,
            "matched_entry_ids": matched_entry_ids,
            "proposed_entry": proposed_entry,
            "recorded_in_suspense": state == "UNIDENTIFIED_PAYMENT" and "suspense" in detail,
        }
        results.append(row)
        trace.add(
            rule_id="C-07",
            figure="etransfer_state",
            value=state,
            source_filename="bmo_transactions.csv",
            source_row=tx.source_row,
            record_id=tx.bank_tx_id,
            detail=detail,
        )
    return results


def _unique_lease_hits(scenario: LoadedScenario, tx: BmoTransaction) -> list[Lease]:
    sender = _norm(tx.counterparty_name)
    memo = _norm(tx.memo)
    if not sender and not memo:
        return []
    hits: list[Lease] = []
    for lease in scenario.leases:
        names = lease.payer_names()
        name_hit = any(name and (name == sender or name in memo) for name in names)
        amount_hit = lease.monthly_rent == tx.amount
        if name_hit and amount_hit:
            hits.append(lease)
    return hits


def _owner_for_property(scenario: LoadedScenario, property_id: str) -> str | None:
    for owner in scenario.owners:
        if owner.property_id == property_id:
            return owner.owner_id
    return None


def _suspense_recorded(scenario: LoadedScenario, tx: BmoTransaction) -> bool:
    for entry in scenario.ledger:
        if entry.entry_type not in RECEIPT_TYPES and entry.entry_type != "ADJUSTMENT":
            continue
        if entry.amount != tx.amount:
            continue
        if entry.owner_id == "SUSPENSE" or entry.tenant_id == "SUSPENSE" or "SUSPENSE" in entry.reference.upper():
            return True
    for principal in scenario.principal_balances:
        if principal.principal_type == "SUSPENSE" and principal.reported_closing_balance >= tx.amount:
            # Require a ledger row as well so a stale suspense balance is not treated as this receipt.
            for entry in scenario.ledger:
                if entry.amount == tx.amount and (
                    entry.owner_id == principal.principal_id or entry.reference == tx.reference
                ):
                    return True
    return False
