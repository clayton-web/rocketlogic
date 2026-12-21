"""Plain-language labels for engine outcomes. Does not recompute any figure."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

STATUS_LABELS = {
    "ELIGIBLE_FOR_HUMAN_REVIEW": "Ready for human review",
    "BLOCKED": "Blocked",
    "NEEDS_INVESTIGATION": "Needs investigation",
    "NO_DISBURSEMENT_REQUIRED": "No disbursement required",
}

STATUS_SUMMARIES = {
    "ELIGIBLE_FOR_HUMAN_REVIEW": (
        "The proposed disbursement matches the independent calculation and the required checks passed. "
        "A person may now review this package. This is not approval to pay."
    ),
    "BLOCKED": (
        "This disbursement is blocked. It is not eligible for human review until the issues below are resolved. "
        "Nothing in this demonstration can approve or pay it."
    ),
    "NEEDS_INVESTIGATION": (
        "This disbursement needs investigation before anyone can treat it as ready for review. "
        "It is not eligible, and it is not approved."
    ),
    "NO_DISBURSEMENT_REQUIRED": (
        "No owner disbursement is required for this period. This is not a payment approval."
    ),
}

APPROVAL_BOUNDARY = (
    "Eligibility for human review is not financial approval. "
    "This demonstration cannot approve, release, or pay a disbursement."
)

GENERIC_FINDING = (
    "The verification engine reported a finding that prevents this disbursement from proceeding. "
    "The original engine message is in the audit details."
)

# Lower rank is a more specific cause. Consequences such as reserve breaches rank last.
# Each pattern maps an engine message to plain language. Unmapped messages use GENERIC_FINDING.
_PATTERNS: list[tuple[int, re.Pattern[str], str]] = [
    (10, re.compile(r"proposed draw includes restricted tenant deposits or RTA interest", re.I),
     "The proposed disbursement includes restricted tenant deposits or deposit interest, which are not owner income."),
    (10, re.compile(r"deposit receipt .+ recorded as rent", re.I),
     "A tenant deposit was recorded as rent, so restricted funds were treated as owner income."),
    (12, re.compile(r"duplicate obligation", re.I),
     "The same vendor invoice appears more than once."),
    (12, re.compile(r"both PAID and APPROVED_UNPAID", re.I),
     "The same vendor bill is recorded as both paid and still unpaid."),
    (12, re.compile(r"paid twice|paid more than once|multiple vendor payments", re.I),
     "A vendor bill was paid more than once."),
    (12, re.compile(r"missing supporting invoice", re.I),
     "A vendor expense has no supporting invoice on file."),
    (12, re.compile(r"still APPROVED_UNPAID", re.I),
     "A vendor payment refers to a bill that is still recorded as unpaid."),
    (12, re.compile(r"no current-period vendor payment", re.I),
     "A bill marked paid has no matching vendor payment in this period."),
    (14, re.compile(r"deducted again in the draw proposal", re.I),
     "Fees already taken were deducted again in the proposed disbursement."),
    (14, re.compile(r"fees_already_posted_to_ledger false", re.I),
     "Fees were posted to the books, but the proposal treats them as not yet posted."),
    (14, re.compile(r"placement fee charged without a qualifying new placement", re.I),
     "A placement fee was charged even though no new placement qualifies this period."),
    (14, re.compile(r"placement fee claimed on inactive agreement", re.I),
     "A placement fee was claimed under a management agreement that is not active."),
    (20, re.compile(r"Buildium management fee", re.I),
     "The proposed management fee does not match the independently recalculated fee."),
    (20, re.compile(r"Buildium placement fee", re.I),
     "The proposed placement fee does not match the independently recalculated fee."),
    (20, re.compile(r"Buildium fee GST", re.I),
     "The proposed GST on fees does not match the independently recalculated GST."),
    (21, re.compile(r"posted ledger fees do not equal", re.I),
     "Fees posted to the books do not match the independently recalculated fees."),
    (16, re.compile(r"agreement .+ status is", re.I),
     "The management agreement is not active, so fees and the draw cannot be accepted."),
    (8, re.compile(r"reversed by NSF_RETURN|NSF_RETURN", re.I),
     "A receipt was reversed because the payment was returned."),
    (9, re.compile(r"unbacked cleared receipt", re.I),
     "A receipt recorded as cleared has no matching bank credit."),
    (8, re.compile(r"unrecorded high-confidence e-transfer", re.I),
     "A bank e-transfer is missing from the books and is excluded from the disbursement."),
    (8, re.compile(r"unrecorded unidentified e-transfer", re.I),
     "An unidentified bank credit is missing from the books."),
    (26, re.compile(r"unidentified e-transfer", re.I),
     "An unidentified bank receipt is sitting in suspense and must be investigated."),
    (9, re.compile(r"potential duplicate e-transfer", re.I),
     "An e-transfer may have been recorded twice."),
    (8, re.compile(r"incorrect allocation on e-transfer", re.I),
     "An e-transfer was booked to the wrong owner or property."),
    (9, re.compile(r"rent receipt .+ != lease rent", re.I),
     "A recorded rent receipt does not match the lease rent."),
    (9, re.compile(r"allocation does not match lease/owner|unit does not match lease", re.I),
     "A receipt or payment is allocated to the wrong lease, owner, or unit."),
    (9, re.compile(r"uncleared receipt was disbursed", re.I),
     "Cash that has not finished clearing was included in the proposed disbursement."),
    (26, re.compile(r"receipt held within settlement window", re.I),
     "A receipt has not finished clearing. The proposal holds that cash back until it settles."),
    (9, re.compile(r"ambiguous one-to-one match", re.I),
     "A bank receipt matches more than one book entry, so the receipt was recorded more than once."),
    (18, re.compile(r"uncertain match: identity not established", re.I),
     "A bank receipt could not be tied to a book entry because the identifying details do not establish a unique match."),
    (18, re.compile(r"uncertain grouped batch: identity not established", re.I),
     "A grouped bank deposit could not be tied to the recorded receipts because the identifying details do not establish a unique match."),
    (18, re.compile(r"ambiguous grouped batch|batch reuse prevented", re.I),
     "A grouped bank deposit could not be matched safely and was left for review."),
    (8, re.compile(r"grouped batch .+ does not equal the BMO credit", re.I),
     "A grouped bank deposit does not equal the receipts recorded against it."),
    (18, re.compile(r"matched credit .+ amount does not equal", re.I),
     "A matched bank credit does not equal the receipts recorded against it."),
    (20, re.compile(r"stale or invalid bank evidence", re.I),
     "The bank export is too old to rely on for this verification."),
    (20, re.compile(r"reporting cutoff .+ is before", re.I),
     "The bank export ends before the verification date, so the evidence is incomplete."),
    (20, re.compile(r"reporting cutoff .+ is after", re.I),
     "The bank export runs past the verification date."),
    (20, re.compile(r"register as_of_date|principal as_of_date|as_of_date .+ verification cutoff", re.I),
     "A books report is dated differently from the verification date."),
    (20, re.compile(r"posted .+ after verification cutoff|invoice_date .+ after verification cutoff", re.I),
     "A bank, book, or bill entry is dated after the verification cutoff."),
    (20, re.compile(r"outside export coverage|evidence coverage starts", re.I),
     "The bank export does not cover the full verification period."),
    (22, re.compile(r"final running balance does not equal closing_balance", re.I),
     "The bank export's running balance does not finish at the stated closing balance."),
    (22, re.compile(r"completeness failed", re.I),
     "The bank export does not add up: the opening balance, credits, and debits do not equal the closing balance."),
    (22, re.compile(r"running balance break", re.I),
     "A bank transaction's running balance does not follow from the previous balance."),
    (7, re.compile(r"duplicate bank row", re.I),
     "The bank export contains the same transaction more than once."),
    (7, re.compile(r"duplicate bank export hash|duplicate export_id", re.I),
     "The same bank export was presented more than once."),
    (22, re.compile(r"file_sha256 does not match", re.I),
     "The bank export header does not match the transaction file."),
    (22, re.compile(r"exactly one BMO export header", re.I),
     "The trust account does not have exactly one bank export for this period."),
    (22, re.compile(r"available_balance .+ exceeds closing_balance|available_balance .+ exceeds", re.I),
     "The bank reports more available cash than the closing balance, so that available balance cannot be used."),
    (22, re.compile(r"includes pending credits", re.I),
     "The reported available bank balance still includes credits that have not cleared."),
    (22, re.compile(r"available_balance is missing|available_balance .+ is negative", re.I),
     "The bank available balance is missing or negative."),
    (22, re.compile(r"export opening .+ != registered opening", re.I),
     "The bank export opening balance does not match the registered trust-account opening balance."),
    (22, re.compile(r"invalid generated_at", re.I),
     "The bank export timestamp cannot be read."),
    (24, re.compile(r"not a CAD BMO designated trust account|corporate operating account|non-trust account|unknown account|not registered", re.I),
     "The bank evidence does not identify a registered Canadian-dollar BMO trust account."),
    (16, re.compile(r"three-way recon failed", re.I),
     "The adjusted bank balance, the trust register, and the client balances do not agree."),
    (24, re.compile(r"recomputed .+ != reported|recomputed principal sum", re.I),
     "A reported client balance does not match the balance independently rebuilt from the books."),
    (8, re.compile(r"suspense principal .+ is negative|SUSPENSE negative principal balance", re.I),
     "The suspense balance is negative."),
    (24, re.compile(r"negative principal balance", re.I),
     "A client balance on the trust account is negative."),
    (24, re.compile(r"deposit in transit|outstanding payment", re.I),
     "A deposit in transit or outstanding payment lacks acceptable supporting evidence, or is too old to include."),
    (24, re.compile(r"pooled available surplus .+ is negative", re.I),
     "After restricted funds, unpaid bills, and proposed draws, the trust account does not have enough unrestricted cash."),
    (26, re.compile(r"missing required file|C-01|schema or file integrity|binary float|no header row", re.I),
     "The scenario files are incomplete or failed integrity checks."),
    (26, re.compile(r"subtotal \+ gst \+ pst != total", re.I),
     "A vendor bill's subtotal, GST, and PST do not equal the bill total."),
    (26, re.compile(r"allocation group", re.I),
     "A shared vendor bill is not allocated correctly across the owners."),
    (26, re.compile(r"missing Buildium proposed draw", re.I),
     "No proposed disbursement was provided for this owner."),
    (26, re.compile(r"owner principal balance is missing", re.I),
     "The owner's principal balance is missing from the books."),
    (26, re.compile(r"requires exactly one trust register summary|has no principal balance rows", re.I),
     "The trust register or client-balance report is missing or duplicated."),
    (26, re.compile(r"policy period_end", re.I),
     "The verification period does not end on the verification date."),
    (40, re.compile(r"draw variance", re.I),
     "The proposed disbursement does not match the independently calculated amount."),
    (50, re.compile(r"post-draw unrestricted cash", re.I),
     "Paying the proposed amount would leave this owner below the required reserve, or negative."),
    (50, re.compile(r"post-draw principal", re.I),
     "Paying the proposed amount would leave this client's principal negative."),
    (50, re.compile(r"raw distributable surplus", re.I),
     "This owner does not have enough unrestricted cash, after the required reserve, to support the disbursement."),
    (50, re.compile(r"pre-draw principal", re.I),
     "This client's ledger balance is already negative before any disbursement."),
]


def status_label(eligibility: str) -> str:
    return STATUS_LABELS.get(eligibility, eligibility)


def status_summary(eligibility: str) -> str:
    return STATUS_SUMMARIES.get(
        eligibility,
        "The verification engine returned this status. Review the supporting findings.",
    )


def classify_message(engine_message: str) -> tuple[int, str]:
    for rank, pattern, sentence in _PATTERNS:
        if pattern.search(engine_message):
            return rank, sentence
    return 30, GENERIC_FINDING


def plain_message(engine_message: str) -> str:
    return classify_message(engine_message)[1]


def explain_stage_failure(failure: dict[str, Any]) -> dict[str, Any]:
    message = str(failure.get("message") or "")
    rank, plain = classify_message(message)
    return {
        "control_id": failure.get("control_id"),
        "account_id": failure.get("account_id"),
        "engine_message": message,
        "plain": plain,
        "rank": rank,
    }


def _money(value: object) -> Decimal | None:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _label_restricted(item: dict[str, Any]) -> str:
    kind = str(item.get("liability_type") or "")
    if kind == "RTA_INTEREST":
        label = "RTA interest"
    elif kind == "SECURITY_DEPOSIT":
        label = "security deposit"
    else:
        label = kind.replace("_", " ").lower()
    return f"{item.get('liability_id')} {label} {item.get('closing_amount')}"


def evidence_causes(row: dict[str, Any], evidence: dict[str, Any] | None) -> list[dict[str, str]]:
    """State a specific cause only when engine-recorded amounts or held balances support it.

    Amount coincidence alone is not treated as a confirmed cause. Does not change status or amounts.
    """
    if not evidence:
        return []
    variance = _money(row.get("variance"))
    if variance is None or variance == 0:
        return []
    owner_id = row.get("owner_id")
    property_id = row.get("property_id")
    causes: list[dict[str, str]] = []
    engine_messages = " ".join(row.get("discrepancies") or [])

    # The engine itself records this condition only when the proposal equals the
    # independent amount plus every restricted deposit and RTA interest line for the owner.
    if "proposed draw includes restricted tenant deposits or RTA interest" in engine_messages:
        return causes

    tenant_hold = _held_tenant_principal_match(row, evidence, variance)
    if tenant_hold:
        parts = ", ".join(_label_restricted(item) for item in tenant_hold["items"])
        causes.append(
            {
                "kind": "cause",
                "plain": (
                    "The proposed disbursement includes restricted tenant funds that are not owner income: "
                    f"{parts}. The books still hold that tenant balance, and it equals the difference "
                    "between the proposal and the independent calculation."
                ),
                "engine_message": (
                    "Presentation note: tenant "
                    f"{tenant_hold['tenant_id']} restricted principal {tenant_hold['total']} "
                    "equals the engine-reported difference."
                ),
                "presentation_note": (
                    "Presentation note: tenant "
                    f"{tenant_hold['tenant_id']} restricted principal {tenant_hold['total']} "
                    "equals the engine-reported difference."
                ),
                "rank": "5",
            }
        )

    unpaid_total = _money(row.get("outstanding_unpaid_obligations"))
    unpaid_ids = list(row.get("unpaid_bill_ids") or [])
    if variance > 0 and unpaid_ids and unpaid_total == variance:
        causes.append(
            {
                "kind": "cause",
                "plain": (
                    "The engine held back approved unpaid vendor bills "
                    f"({', '.join(unpaid_ids)}, {unpaid_total:.2f}). "
                    "That engine-recorded unpaid amount equals the difference from the independent calculation, "
                    "so the proposal left those unpaid bills out."
                ),
                "engine_message": (
                    "Presentation note: engine unpaid obligations "
                    f"{unpaid_total:.2f} equal the engine-reported difference."
                ),
                "presentation_note": (
                    "Presentation note: engine unpaid obligations "
                    f"{unpaid_total:.2f} equal the engine-reported difference."
                ),
                "rank": "6",
            }
        )

    prior_total = _money(row.get("current_period_prior_disbursements"))
    prior_ids = list(row.get("prior_disbursement_ids") or [])
    if variance > 0 and prior_ids and prior_total == variance:
        causes.append(
            {
                "kind": "cause",
                "plain": (
                    "The engine recorded a disbursement already paid this period "
                    f"({', '.join(prior_ids)}, {prior_total:.2f}). "
                    "That engine-recorded prior payment equals the difference from the independent calculation, "
                    "so the proposal omitted it."
                ),
                "engine_message": (
                    "Presentation note: engine prior disbursements "
                    f"{prior_total:.2f} equal the engine-reported difference."
                ),
                "presentation_note": (
                    "Presentation note: engine prior disbursements "
                    f"{prior_total:.2f} equal the engine-reported difference."
                ),
                "rank": "6",
            }
        )
    return causes


def _held_tenant_principal_match(
    row: dict[str, Any],
    evidence: dict[str, Any],
    variance: Decimal,
) -> dict[str, Any] | None:
    """Confirm a restricted-fund cause from the tenant balance still held on the books.

    A match requires one tenant's security deposit and RTA interest, still recorded as
    restricted liabilities, to equal both that tenant's principal closing balance and
    the engine-reported difference. A single liability amount is not enough.
    """
    if variance <= 0:
        return None
    owner_id = row.get("owner_id")
    property_id = row.get("property_id")
    by_tenant: dict[str, list[dict[str, Any]]] = {}
    for item in evidence.get("restricted_liabilities") or []:
        if item.get("owner_id") != owner_id or item.get("property_id") != property_id:
            continue
        if item.get("liability_type") not in {"SECURITY_DEPOSIT", "RTA_INTEREST"}:
            continue
        tenant_id = item.get("tenant_id")
        if not tenant_id:
            continue
        by_tenant.setdefault(str(tenant_id), []).append(item)

    principals = {
        str(item.get("principal_id")): item
        for item in evidence.get("principal_balances") or []
        if item.get("principal_type") == "TENANT_DEPOSIT"
    }
    for tenant_id, items in by_tenant.items():
        kinds = {item.get("liability_type") for item in items}
        if "SECURITY_DEPOSIT" not in kinds or "RTA_INTEREST" not in kinds:
            continue
        total = sum((_money(item.get("closing_amount")) or Decimal("0")) for item in items)
        if total != variance:
            continue
        principals_provided = bool(evidence.get("principal_balances"))
        principal = principals.get(tenant_id)
        if principals_provided and (
            principal is None or _money(principal.get("reported_closing_balance")) != total
        ):
            continue
        return {"tenant_id": tenant_id, "items": items, "total": f"{total:.2f}"}
    return None


def _duplicate_receipt_finding(row: dict[str, Any], evidence: dict[str, Any] | None) -> dict[str, str] | None:
    """Use the engine matching record when one bank receipt was left matched to multiple book entries."""
    if not evidence:
        return None
    owner_id = row.get("owner_id")
    by_bank: dict[str, set[str]] = {}
    messages: list[str] = []
    for item in evidence.get("ambiguous") or []:
        if item.get("owner_id") not in {owner_id, None} and owner_id not in (item.get("owner_ids") or []):
            continue
        entry_id = item.get("entry_id")
        bank_ids = item.get("bank_tx_ids") or ([item["bank_tx_id"]] if item.get("bank_tx_id") else [])
        if not entry_id:
            continue
        for bank_id in bank_ids:
            by_bank.setdefault(str(bank_id), set()).add(str(entry_id))
        if item.get("reason"):
            messages.append(str(item["reason"]))
    if not any(len(entries) > 1 for entries in by_bank.values()):
        return None
    engine_message = messages[0] if messages else "ambiguous one-to-one match"
    return {
        "kind": "blocked",
        "plain": "A bank receipt matches more than one book entry, so the receipt was recorded more than once.",
        "engine_message": engine_message,
        "rank": "6",
    }


def explain_owner(row: dict[str, Any], evidence: dict[str, Any] | None = None) -> dict[str, Any]:
    eligibility = row["eligibility"]
    reasons: list[dict[str, Any]] = []
    for cause in evidence_causes(row, evidence):
        reasons.append(cause)
    duplicate = _duplicate_receipt_finding(row, evidence)
    if duplicate:
        reasons.append(duplicate)
    for message in row.get("discrepancies") or []:
        rank, plain = classify_message(message)
        reasons.append(
            {
                "kind": "blocked",
                "plain": plain,
                "engine_message": message,
                "rank": rank,
            }
        )
    for message in row.get("investigation_items") or []:
        rank, plain = classify_message(message)
        reasons.append(
            {
                "kind": "investigation",
                "plain": plain,
                "engine_message": message,
                "rank": rank,
            }
        )
    for message in row.get("missing_evidence") or []:
        if message not in (row.get("discrepancies") or []):
            rank, plain = classify_message(message)
            reasons.append(
                {
                    "kind": "missing_evidence",
                    "plain": plain,
                    "engine_message": message,
                    "rank": rank,
                }
            )
    reasons.sort(
        key=lambda item: (
            1 if item.get("kind") == "investigation" else 0,
            int(item.get("rank", 30)),
        )
    )
    if not reasons and eligibility == "ELIGIBLE_FOR_HUMAN_REVIEW":
        headline = "Proposed and independently calculated amounts agree."
    elif not reasons and eligibility == "NO_DISBURSEMENT_REQUIRED":
        headline = "No disbursement is due, and the required checks passed."
    elif reasons:
        headline = reasons[0]["plain"]
    else:
        headline = status_summary(eligibility)
    return {
        "eligibility": eligibility,
        "status_label": status_label(eligibility),
        "status_summary": status_summary(eligibility),
        "headline": headline,
        "reasons": reasons,
        "failed_control_ids": list(row.get("failed_control_ids") or []),
        "approval_boundary": APPROVAL_BOUNDARY,
        "eligible_for_human_review": eligibility == "ELIGIBLE_FOR_HUMAN_REVIEW",
        "financially_approved": False,
    }


def run_headline(owners: list[dict[str, Any]], explanations: list[dict[str, Any]] | None = None) -> str:
    labels = {row["eligibility"] for row in owners}
    if not owners:
        return "The verification engine returned no owner results."
    if labels == {"ELIGIBLE_FOR_HUMAN_REVIEW"}:
        return "Every proposed disbursement matches the independent calculation and is ready for human review."
    if labels == {"NO_DISBURSEMENT_REQUIRED"}:
        return "No owner disbursement is required for this period."
    if explanations:
        focus = next(
            (
                item
                for item in explanations
                if item["eligibility"] in {"BLOCKED", "NEEDS_INVESTIGATION"}
            ),
            None,
        )
        if focus and focus.get("headline"):
            prefix = (
                "One or more disbursements are blocked. "
                if "BLOCKED" in labels
                else "One or more disbursements need investigation. "
            )
            return prefix + focus["headline"]
    if "BLOCKED" in labels and "NEEDS_INVESTIGATION" in labels:
        return "Some disbursements are blocked, and others need investigation."
    if "BLOCKED" in labels:
        return "One or more disbursements are blocked and cannot proceed to review."
    if "NEEDS_INVESTIGATION" in labels:
        return "One or more disbursements need investigation before review."
    return "Verification finished. Review each owner result below."
