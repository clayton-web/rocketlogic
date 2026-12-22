"""Stage D/E: fee recalculation, vendor checks, and the independent roll-forward."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from rfi_verify.models import LoadedScenario, OwnerProperty
from rfi_verify.money import ZERO, money_str, q2
from rfi_verify.trace import TraceLog


def calculate_owners(
    scenario: LoadedScenario,
    matching: dict[str, Any],
    trace: TraceLog,
) -> dict[str, Any]:
    settled = set(matching.get("settled_entry_ids", []))
    results: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    vendor_failures = _vendor_controls(scenario, trace)
    failures.extend(vendor_failures)

    for owner in scenario.owners:
        row, row_failures = _calculate_one(scenario, owner, settled, matching, trace)
        results.append(row)
        failures.extend(row_failures)

    return {"owners": results, "failures": failures, "vendor_failures": vendor_failures}


def _calculate_one(
    scenario: LoadedScenario,
    owner: OwnerProperty,
    settled: set[str],
    matching: dict[str, Any],
    trace: TraceLog,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    failures: list[dict[str, Any]] = []
    policy = scenario.policy
    cutoff = policy.verification_cutoff_date

    def fail(control: str, message: str) -> None:
        failures.append(
            {
                "control_id": control,
                "owner_id": owner.owner_id,
                "property_id": owner.property_id,
                "account_id": owner.operating_trust_account_id,
                "message": message,
            }
        )

    if owner.agreement_status != "ACTIVE":
        fail("C-10", f"agreement {owner.agreement_id} status is {owner.agreement_status}")

    settled_rent = ZERO
    settled_contributions = ZERO
    for entry in scenario.ledger:
        if entry.owner_id != owner.owner_id or entry.property_id != owner.property_id:
            continue
        if entry.posted_date < policy.period_start or entry.posted_date > cutoff:
            continue
        if entry.entry_id not in settled:
            continue
        if entry.entry_type == "RENT_RECEIPT":
            settled_rent += entry.amount
        elif entry.entry_type == "OWNER_CONTRIBUTION":
            settled_contributions += entry.amount
        # DEPOSIT_RECEIPT is intentionally excluded from owner income.

    verified_receipts = settled_rent + settled_contributions

    mgmt_fee = _management_fee(owner, settled_rent)
    placement_fee, placement_notes = _placement_fee(scenario, owner)
    for note in placement_notes:
        fail("C-11", note)

    fee_base = mgmt_fee + placement_fee
    gst = q2(fee_base * policy.gst_rate) if owner.gst_applicable else ZERO
    fees_and_gst = fee_base + gst

    carveouts = ZERO
    carveout_rows: list[dict[str, str]] = []
    for liability in scenario.restricted_liabilities:
        if liability.owner_id != owner.owner_id or liability.property_id != owner.property_id:
            continue
        if liability.funding_source != "OWNER_CARVEOUT":
            continue
        if liability.period_change > ZERO:
            carveouts += liability.period_change
            carveout_rows.append(
                {
                    "liability_id": liability.liability_id,
                    "amount": money_str(liability.period_change),
                    "type": liability.liability_type,
                }
            )

    paid_expenses, paid_ids, paid_notes = _paid_expenses(scenario, owner)
    for note in paid_notes:
        fail("C-12B", note)
    unpaid_obligations, unpaid_ids = _unpaid_obligations(scenario, owner, paid_ids)

    prior_draws, prior_ids = _prior_disbursements(scenario, owner)
    other_deductions = ZERO

    unrestricted = (
        owner.opening_unrestricted_owner_balance
        + verified_receipts
        - carveouts
        - fees_and_gst
        - paid_expenses
        - unpaid_obligations
        - other_deductions
        - prior_draws
    )
    raw_surplus = unrestricted - owner.required_reserve
    eligible = raw_surplus if raw_surplus > ZERO else ZERO

    draw = _draw_for(scenario, owner)
    proposed = draw.proposed_amount if draw else ZERO
    variance = proposed - eligible

    # Fee cross-check against Buildium proposal and posted ledger fees.
    posted_mgmt = _ledger_sum(scenario, owner, "MGMT_FEE")
    posted_placement = _ledger_sum(scenario, owner, "PLACEMENT_FEE")
    if draw:
        if draw.buildium_mgmt_fee != mgmt_fee:
            fail(
                "C-10",
                f"Buildium management fee {money_str(draw.buildium_mgmt_fee)} != independent {money_str(mgmt_fee)}",
            )
        if draw.buildium_placement_fee != placement_fee:
            fail(
                "C-11",
                f"Buildium placement fee {money_str(draw.buildium_placement_fee)} != independent {money_str(placement_fee)}",
            )
        expected_gst = gst
        if draw.buildium_fee_gst != expected_gst:
            fail(
                "C-10",
                f"Buildium fee GST {money_str(draw.buildium_fee_gst)} != independent {money_str(expected_gst)}",
            )
        if draw.fees_already_posted_to_ledger:
            mgmt_gst = q2(mgmt_fee * policy.gst_rate) if owner.gst_applicable else ZERO
            placement_gst = q2(placement_fee * policy.gst_rate) if owner.gst_applicable else ZERO
            # Posted fee rows are GST-inclusive cash transfers; compare them with fee + GST.
            if posted_mgmt != mgmt_fee + mgmt_gst or posted_placement != placement_fee + placement_gst:
                fail(
                    "C-10",
                    "posted ledger fees do not equal independently recalculated fees",
                )
            # Double deduction: proposal subtracts posted fees again. Identify the fee
            # portion even when a residual variance remains. Other identified duplicate
            # obligations are removed from the gap first so a bill duplicate is not
            # mislabelled as a fee double deduction. Unexplained residuals stay on C-15.
            fee_inclusive_gap = eligible - proposed
            posted_fee_cash = posted_mgmt + posted_placement
            proposal_fee_cash = draw.buildium_mgmt_fee + draw.buildium_placement_fee + draw.buildium_fee_gst
            explained_elsewhere = invoice_duplicate_unpaid_total(scenario, owner)
            unexplained_gap = fee_inclusive_gap - explained_elsewhere
            fee_totals = {fees_and_gst, posted_fee_cash, proposal_fee_cash}
            proposal_fees_match = (
                draw.buildium_mgmt_fee == mgmt_fee
                and draw.buildium_placement_fee == placement_fee
                and draw.buildium_fee_gst == gst
            )
            if (
                proposed < eligible
                and proposal_fees_match
                and any(total > ZERO and unexplained_gap >= total for total in fee_totals)
            ):
                fail("C-10", "management/placement fees deducted again in the draw proposal")
        else:
            if posted_mgmt != ZERO or posted_placement != ZERO:
                fail("C-10", "fees posted to ledger but proposal marks fees_already_posted_to_ledger false")
    else:
        fail("C-15", "missing Buildium proposed draw")

    if abs(variance) > policy.variance_tolerance:
        fail(
            "C-15",
            f"draw variance {money_str(variance)} exceeds tolerance {money_str(policy.variance_tolerance)}",
        )

    # Reserve and post-draw cash use the proposed draw, which is what would leave the account.
    post_draw = unrestricted - proposed
    if post_draw < owner.required_reserve or post_draw < ZERO:
        fail(
            "C-14",
            f"post-draw unrestricted cash {money_str(post_draw)} breaches reserve "
            f"{money_str(owner.required_reserve)} or is negative",
        )
    if raw_surplus < ZERO:
        fail("C-09A", f"raw distributable surplus {money_str(raw_surplus)} is negative")

    principal = _owner_principal(scenario, owner)
    pre_draw_ledger = principal.reported_closing_balance if principal else None
    if principal is None:
        fail("C-09A", "owner principal balance is missing")
    elif principal.reported_closing_balance < ZERO:
        fail("C-09A", f"pre-draw principal {money_str(principal.reported_closing_balance)} is negative")
    else:
        post_draw_ledger = principal.reported_closing_balance - proposed
        if post_draw_ledger < ZERO:
            fail("C-09A", f"post-draw principal {money_str(post_draw_ledger)} is negative")

    # Restricted deposits must not be treated as owner income: SEPARATE_DEPOSIT period changes
    # are excluded from verified receipts by construction. Flag if a deposit receipt was credited
    # to the owner as rent.
    for entry in scenario.ledger:
        if entry.owner_id == owner.owner_id and entry.entry_type == "DEPOSIT_RECEIPT":
            # Allowed on the deposit ledger; not owner income. No failure by itself.
            pass
        if (
            entry.owner_id == owner.owner_id
            and entry.entry_type == "RENT_RECEIPT"
            and entry.reference.startswith("DEPOSIT")
        ):
            fail("C-14", f"deposit receipt {entry.entry_id} recorded as rent")

    # If Buildium proposal equals independent eligible plus a restricted deposit closing amount,
    # the deposit was treated as distributable income.
    restricted_deposit_total = sum(
        (
            liability.closing_amount
            for liability in scenario.restricted_liabilities
            if liability.owner_id == owner.owner_id
            and liability.property_id == owner.property_id
            and liability.funding_source == "SEPARATE_DEPOSIT"
        ),
        ZERO,
    )
    interest_total = sum(
        (
            liability.closing_amount
            for liability in scenario.restricted_liabilities
            if liability.owner_id == owner.owner_id
            and liability.property_id == owner.property_id
            and liability.liability_type == "RTA_INTEREST"
        ),
        ZERO,
    )
    if draw and proposed == eligible + restricted_deposit_total + interest_total and (
        restricted_deposit_total + interest_total
    ) > ZERO:
        fail("C-14", "proposed draw includes restricted tenant deposits or RTA interest")

    trace.add(
        rule_id="C-14",
        figure="independent_eligible_disbursement",
        value=eligible,
        source_filename="owners_properties.csv",
        source_row=owner.source_row,
        record_id=f"{owner.owner_id}:{owner.property_id}",
        detail=(
            f"opening {money_str(owner.opening_unrestricted_owner_balance)} + receipts {money_str(verified_receipts)} "
            f"- carveouts {money_str(carveouts)} - fees {money_str(fees_and_gst)} - paid {money_str(paid_expenses)} "
            f"- unpaid {money_str(unpaid_obligations)} - prior {money_str(prior_draws)} - reserve {money_str(owner.required_reserve)}"
        ),
    )
    trace.add(
        rule_id="C-10",
        figure="management_fee",
        value=mgmt_fee,
        source_filename="owners_properties.csv",
        source_row=owner.source_row,
        record_id=owner.agreement_id,
    )
    trace.add(
        rule_id="C-10",
        figure="fee_gst",
        value=gst,
        source_filename="policy.json",
        source_row=None,
        record_id=owner.owner_id,
    )

    result = {
        "owner_id": owner.owner_id,
        "property_id": owner.property_id,
        "trust_account_id": owner.operating_trust_account_id,
        "opening_unrestricted_owner_balance": money_str(owner.opening_unrestricted_owner_balance),
        "verified_settled_owner_receipts": money_str(verified_receipts),
        "verified_settled_rent": money_str(settled_rent),
        "owner_borne_restricted_carveouts": money_str(carveouts),
        "carveout_rows": carveout_rows,
        "management_fee": money_str(mgmt_fee),
        "placement_fee": money_str(placement_fee),
        "fee_gst": money_str(gst),
        "independently_calculated_fees_and_gst": money_str(fees_and_gst),
        "verified_paid_vendor_expenses": money_str(paid_expenses),
        "paid_bill_ids": paid_ids,
        "outstanding_unpaid_obligations": money_str(unpaid_obligations),
        "unpaid_bill_ids": unpaid_ids,
        "other_authorized_deductions": money_str(other_deductions),
        "current_period_prior_disbursements": money_str(prior_draws),
        "prior_disbursement_ids": prior_ids,
        "unrestricted_available_before_reserve": money_str(unrestricted),
        "required_reserve": money_str(owner.required_reserve),
        "raw_distributable_surplus": money_str(raw_surplus),
        "independent_eligible_disbursement": money_str(eligible),
        "buildium_proposed_amount": money_str(proposed),
        "variance": money_str(variance),
        "pre_draw_principal": None if pre_draw_ledger is None else money_str(pre_draw_ledger),
        "post_draw_unrestricted": money_str(post_draw),
        "fees_already_posted_to_ledger": None if draw is None else draw.fees_already_posted_to_ledger,
        "buildium_mgmt_fee": None if draw is None else money_str(draw.buildium_mgmt_fee),
        "buildium_placement_fee": None if draw is None else money_str(draw.buildium_placement_fee),
        "buildium_fee_gst": None if draw is None else money_str(draw.buildium_fee_gst),
    }
    return result, failures


def _management_fee(owner: OwnerProperty, settled_rent: Decimal) -> Decimal:
    if owner.agreement_status != "ACTIVE":
        return ZERO
    if owner.mgmt_fee_type == "PERCENT_COLLECTED":
        return q2(settled_rent * owner.mgmt_fee_rate)
    if owner.mgmt_fee_type == "FLAT":
        return q2(owner.mgmt_fee_min)
    # MIN_OR_PERCENT
    percent = q2(settled_rent * owner.mgmt_fee_rate)
    return percent if percent >= owner.mgmt_fee_min else q2(owner.mgmt_fee_min)


def _placement_fee(scenario: LoadedScenario, owner: OwnerProperty) -> tuple[Decimal, list[str]]:
    notes: list[str] = []
    fee = ZERO
    leases = [lease for lease in scenario.leases if lease.property_id == owner.property_id]
    for lease in leases:
        if not lease.is_new_placement_this_period:
            continue
        if owner.agreement_status != "ACTIVE":
            notes.append(f"placement fee claimed on inactive agreement for lease {lease.lease_id}")
            continue
        if lease.prior_placement_billed:
            # A previously billed placement is not charged again. C-11 fires only if
            # Buildium still charges a placement fee, which is checked below.
            continue
        fee += owner.placement_fee_value
    # If Buildium charged a placement fee but no qualifying lease exists, the cross-check catches it.
    # Still flag unauthorized placement when proposal/ledger shows a fee and no lease qualifies.
    draw = _draw_for(scenario, owner)
    posted = _ledger_sum(scenario, owner, "PLACEMENT_FEE")
    charged = (draw.buildium_placement_fee if draw else ZERO) + posted
    if fee == ZERO and charged > ZERO:
        notes.append("placement fee charged without a qualifying new placement")
    return q2(fee), notes


def _paid_expenses(
    scenario: LoadedScenario, owner: OwnerProperty
) -> tuple[Decimal, list[str], list[str]]:
    notes: list[str] = []
    total = ZERO
    ids: list[str] = []
    seen: set[str] = set()
    for bill in scenario.vendor_bills:
        if bill.owner_id != owner.owner_id or bill.property_id != owner.property_id:
            continue
        if bill.status != "PAID":
            continue
        if bill.bill_id in seen:
            notes.append(f"bill {bill.bill_id} paid more than once")
            continue
        seen.add(bill.bill_id)
        linked = [
            entry
            for entry in scenario.ledger
            if entry.bill_id == bill.bill_id
            and entry.entry_type == "VENDOR_PAYMENT"
            and scenario.policy.period_start <= entry.posted_date <= scenario.policy.verification_cutoff_date
        ]
        if not linked:
            notes.append(f"paid bill {bill.bill_id} has no current-period vendor payment")
        ids.append(bill.bill_id)
        total += bill.total
    return total, ids, notes


def _unpaid_obligations(
    scenario: LoadedScenario, owner: OwnerProperty, paid_ids: list[str]
) -> tuple[Decimal, list[str]]:
    total = ZERO
    ids: list[str] = []
    seen: set[str] = set()
    paid = set(paid_ids)
    for bill in scenario.vendor_bills:
        if bill.owner_id != owner.owner_id or bill.property_id != owner.property_id:
            continue
        if bill.status != "APPROVED_UNPAID":
            continue
        if bill.bill_id in seen or bill.bill_id in paid:
            # A bill already counted as paid is not deducted again. C-12B still blocks the conflict.
            continue
        if bill.bill_id in invoice_duplicate_bill_ids(scenario):
            # Same vendor invoice re-entered under a new bill id. Do not deduct it again.
            continue
        seen.add(bill.bill_id)
        ids.append(bill.bill_id)
        total += bill.total
    return total, ids


def _invoice_key(bill) -> tuple[str, str]:
    return (bill.vendor_name.strip().lower(), bill.invoice_number.strip().upper())


def classify_invoice_groups(scenario: LoadedScenario) -> dict[tuple[str, str], str]:
    """Classify vendor-invoice groups as allocation, partial, duplicate, or ambiguous."""
    groups: dict[tuple[str, str], list] = {}
    for bill in scenario.vendor_bills:
        if not bill.invoice_number.strip():
            continue
        groups.setdefault(_invoice_key(bill), []).append(bill)

    classified: dict[tuple[str, str], str] = {}
    for key, bills in groups.items():
        if len(bills) == 1:
            classified[key] = "single"
            continue
        allocation_ids = {bill.allocation_group_id for bill in bills}
        pct = sum((bill.allocation_pct for bill in bills), Decimal("0"))
        same_date = len({bill.invoice_date for bill in bills}) == 1
        if (
            len(allocation_ids) == 1
            and next(iter(allocation_ids))
            and pct in {Decimal("100.00"), Decimal("100")}
            and same_date
        ):
            classified[key] = "allocation"
            continue
        statuses = {bill.status for bill in bills}
        totals = {bill.total for bill in bills}
        owners = {(bill.owner_id, bill.property_id) for bill in bills}
        if (
            statuses == {"PAID", "APPROVED_UNPAID"}
            and len(totals) > 1
            and len(owners) == 1
            and same_date
            and not any(bill.allocation_group_id for bill in bills)
        ):
            classified[key] = "partial"
            continue
        if len(owners) == 1 and (len(totals) == 1 or "PAID" in statuses and "APPROVED_UNPAID" in statuses):
            classified[key] = "duplicate"
            continue
        classified[key] = "ambiguous"
    return classified


def invoice_duplicate_bill_ids(scenario: LoadedScenario) -> set[str]:
    classified = classify_invoice_groups(scenario)
    duplicate_ids: set[str] = set()
    groups: dict[tuple[str, str], list] = {}
    for bill in scenario.vendor_bills:
        groups.setdefault(_invoice_key(bill), []).append(bill)
    for key, kind in classified.items():
        if kind != "duplicate":
            continue
        bills = groups[key]
        paid_present = any(bill.status == "PAID" for bill in bills)
        for bill in bills:
            if bill.status == "APPROVED_UNPAID" and paid_present:
                duplicate_ids.add(bill.bill_id)
    return duplicate_ids


def invoice_duplicate_unpaid_total(scenario: LoadedScenario, owner: OwnerProperty) -> Decimal:
    duplicate_ids = invoice_duplicate_bill_ids(scenario)
    total = ZERO
    seen: set[str] = set()
    for bill in scenario.vendor_bills:
        if bill.owner_id != owner.owner_id or bill.property_id != owner.property_id:
            continue
        if bill.bill_id not in duplicate_ids or bill.bill_id in seen:
            continue
        seen.add(bill.bill_id)
        total += bill.total
    return total


def _prior_disbursements(scenario: LoadedScenario, owner: OwnerProperty) -> tuple[Decimal, list[str]]:
    total = ZERO
    ids: list[str] = []
    seen: set[str] = set()
    for entry in scenario.ledger:
        if entry.owner_id != owner.owner_id or entry.property_id != owner.property_id:
            continue
        if entry.entry_type != "OWNER_DISBURSEMENT":
            continue
        if entry.posted_date < scenario.policy.period_start or entry.posted_date > scenario.policy.period_end:
            continue
        if entry.posted_date > scenario.policy.verification_cutoff_date:
            continue
        if entry.entry_id in seen:
            continue
        seen.add(entry.entry_id)
        ids.append(entry.entry_id)
        total += entry.amount
    return total, ids


def _ledger_sum(scenario: LoadedScenario, owner: OwnerProperty, entry_type: str) -> Decimal:
    total = ZERO
    for entry in scenario.ledger:
        if entry.owner_id != owner.owner_id or entry.property_id != owner.property_id:
            continue
        if entry.entry_type != entry_type:
            continue
        if entry.posted_date < scenario.policy.period_start or entry.posted_date > scenario.policy.verification_cutoff_date:
            continue
        total += entry.amount
    return total


def _draw_for(scenario: LoadedScenario, owner: OwnerProperty):
    matches = [
        draw
        for draw in scenario.proposed_draws
        if draw.owner_id == owner.owner_id and draw.property_id == owner.property_id
    ]
    if len(matches) == 1:
        return matches[0]
    return None


def _owner_principal(scenario: LoadedScenario, owner: OwnerProperty):
    for principal in scenario.principal_balances:
        if (
            principal.principal_type == "OWNER"
            and principal.principal_id == owner.owner_id
            and principal.trust_account_id == owner.operating_trust_account_id
        ):
            return principal
    return None


def _vendor_controls(scenario: LoadedScenario, trace: TraceLog) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    by_bill: dict[str, list] = {}
    for bill in scenario.vendor_bills:
        by_bill.setdefault(bill.bill_id, []).append(bill)
        math_total = bill.subtotal + bill.gst + bill.pst
        if math_total != bill.total:
            failures.append(
                {
                    "control_id": "C-12A",
                    "owner_id": bill.owner_id,
                    "property_id": bill.property_id,
                    "account_id": bill.trust_account_id,
                    "message": f"bill {bill.bill_id} subtotal + gst + pst != total",
                }
            )
        if bill.status in {"PAID", "APPROVED_UNPAID"} and not bill.invoice_doc_present:
            failures.append(
                {
                    "control_id": "C-12A",
                    "owner_id": bill.owner_id,
                    "property_id": bill.property_id,
                    "account_id": bill.trust_account_id,
                    "message": f"bill {bill.bill_id} missing supporting invoice",
                }
            )
        trace.add(
            rule_id="C-12A",
            figure="vendor_bill_total",
            value=bill.total,
            source_filename="vendor_bills.csv",
            source_row=bill.source_row,
            record_id=bill.bill_id,
        )

    # Allocation groups must sum to 100.00.
    groups: dict[str, list] = {}
    for bill in scenario.vendor_bills:
        if bill.allocation_group_id:
            groups.setdefault(bill.allocation_group_id, []).append(bill)
    owner_keys = {(owner.owner_id, owner.property_id) for owner in scenario.owners}
    for group_id, bills in groups.items():
        pct = sum((bill.allocation_pct for bill in bills), Decimal("0"))
        if pct != Decimal("100.00") and pct != Decimal("100"):
            for bill in bills:
                failures.append(
                    {
                        "control_id": "C-12A",
                        "owner_id": bill.owner_id,
                        "property_id": bill.property_id,
                        "account_id": bill.trust_account_id,
                        "message": f"allocation group {group_id} sums to {pct}, not 100.00",
                    }
                )
        for bill in bills:
            if (bill.owner_id, bill.property_id) not in owner_keys:
                failures.append(
                    {
                        "control_id": "C-12A",
                        "owner_id": bill.owner_id,
                        "property_id": bill.property_id,
                        "account_id": bill.trust_account_id,
                        "message": f"allocation group {group_id} references unknown owner/property",
                    }
                )

    classified = classify_invoice_groups(scenario)
    grouped_invoices: dict[tuple[str, str], list] = {}
    for bill in scenario.vendor_bills:
        grouped_invoices.setdefault(_invoice_key(bill), []).append(bill)
    for key, kind in classified.items():
        if kind not in {"duplicate", "ambiguous"}:
            continue
        for bill in grouped_invoices[key]:
            label = "duplicate" if kind == "duplicate" else "ambiguous"
            failures.append(
                {
                    "control_id": "C-12B",
                    "owner_id": bill.owner_id,
                    "property_id": bill.property_id,
                    "account_id": bill.trust_account_id,
                    "message": (
                        f"invoice {bill.invoice_number} from {bill.vendor_name} is a {label} "
                        f"obligation under bill {bill.bill_id}"
                    ),
                }
            )

    for bill_id, bills in by_bill.items():
        statuses = {bill.status for bill in bills}
        if "PAID" in statuses and "APPROVED_UNPAID" in statuses:
            for bill in bills:
                failures.append(
                    {
                        "control_id": "C-12B",
                        "owner_id": bill.owner_id,
                        "property_id": bill.property_id,
                        "account_id": bill.trust_account_id,
                        "message": f"bill {bill_id} is both PAID and APPROVED_UNPAID",
                    }
                )
        paid_rows = [bill for bill in bills if bill.status == "PAID"]
        if len(paid_rows) > 1 and len({(bill.owner_id, bill.property_id) for bill in paid_rows}) == 1:
            failures.append(
                {
                    "control_id": "C-12B",
                    "owner_id": paid_rows[0].owner_id,
                    "property_id": paid_rows[0].property_id,
                    "account_id": paid_rows[0].trust_account_id,
                    "message": f"bill {bill_id} paid twice",
                }
            )

    for entry in scenario.ledger:
        if entry.entry_type != "VENDOR_PAYMENT" or not entry.bill_id:
            continue
        bills = by_bill.get(entry.bill_id, [])
        if any(bill.status == "APPROVED_UNPAID" for bill in bills) and not any(
            bill.status == "PAID" for bill in bills
        ):
            failures.append(
                {
                    "control_id": "C-12B",
                    "owner_id": entry.owner_id,
                    "property_id": entry.property_id,
                    "account_id": entry.trust_account_id,
                    "message": f"vendor payment {entry.entry_id} references bill {entry.bill_id} still APPROVED_UNPAID",
                }
            )
        payments = [
            item
            for item in scenario.ledger
            if item.entry_type == "VENDOR_PAYMENT" and item.bill_id == entry.bill_id
        ]
        if len(payments) > 1:
            failures.append(
                {
                    "control_id": "C-12B",
                    "owner_id": entry.owner_id,
                    "property_id": entry.property_id,
                    "account_id": entry.trust_account_id,
                    "message": f"bill {entry.bill_id} has multiple vendor payments",
                }
            )
    # Deduplicate repeated multi-payment failures.
    unique: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for failure in failures:
        key = (failure["control_id"], failure["message"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(failure)
    return unique
