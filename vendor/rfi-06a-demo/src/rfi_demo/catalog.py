"""Human-readable labels for existing synthetic scenarios. No financial figures."""

from __future__ import annotations

from typing import Any

FEATURED_ORDER = [
    "S00_clean_baseline",
    "S07_insufficient_client_funds",
    "S21_double_deduction",
    "S09_wrong_management_fee_rate",
    "S11_missing_vendor_invoice",
    "S08_restricted_deposit_as_income",
    "S15_stale_bank_evidence",
    "S03_suspense_unidentified",
    "S17_uncleared_held",
]

SCENARIO_COPY: dict[str, dict[str, str]] = {
    "S00_clean_baseline": {
        "title": "Successful verification",
        "summary": "Bank, books, and proposed owner disbursements agree. Each owner is ready for human review.",
        "theme": "success",
    },
    "S07_insufficient_client_funds": {
        "title": "Insufficient client funds",
        "summary": "One owner’s proposed disbursement exceeds the cash independently available for that client.",
        "theme": "blocked",
    },
    "S21_double_deduction": {
        "title": "Duplicate expenses",
        "summary": "A vendor invoice is entered twice, and a fee already posted is deducted again in a draw proposal.",
        "theme": "blocked",
    },
    "S09_wrong_management_fee_rate": {
        "title": "Incorrect fees",
        "summary": "The proposed management fee and GST do not match the independently recalculated amounts.",
        "theme": "blocked",
    },
    "S11_missing_vendor_invoice": {
        "title": "Missing receipts",
        "summary": "A paid vendor bill has no supporting invoice, so the related disbursement cannot proceed.",
        "theme": "blocked",
    },
    "S08_restricted_deposit_as_income": {
        "title": "Restricted deposits",
        "summary": "A tenant security deposit is treated as owner income and inflates the proposed disbursement.",
        "theme": "blocked",
    },
    "S15_stale_bank_evidence": {
        "title": "Outdated banking evidence",
        "summary": "The bank export is too old for the verification cutoff, so every draw on the account is blocked.",
        "theme": "blocked",
    },
    "S03_suspense_unidentified": {
        "title": "Unidentified receipt in suspense",
        "summary": "An unidentified e-transfer is held in suspense. The books can still balance, but review is not yet appropriate.",
        "theme": "investigation",
    },
    "S17_uncleared_held": {
        "title": "Receipt still settling",
        "summary": "A receipt is inside the settlement window and is correctly held back from the proposed disbursement.",
        "theme": "investigation",
    },
    "S01_duplicate_receipt": {
        "title": "Duplicate receipt",
        "summary": "The same receipt is recorded twice.",
        "theme": "blocked",
    },
    "S02_unrecorded_etransfer": {
        "title": "Unrecorded e-transfer",
        "summary": "A bank credit is missing from the books.",
        "theme": "blocked",
    },
    "S03_unrecorded_unidentified": {
        "title": "Unrecorded unidentified receipt",
        "summary": "An unidentified bank credit is not recorded.",
        "theme": "blocked",
    },
    "S04_wrong_property_allocation": {
        "title": "Wrong property allocation",
        "summary": "An e-transfer is booked to the wrong property.",
        "theme": "blocked",
    },
    "S05_offsetting_principals": {
        "title": "Offsetting principal errors",
        "summary": "Client balances are wrong even though the account total still agrees.",
        "theme": "blocked",
    },
    "S06_negative_client_ledger": {
        "title": "Negative client ledger",
        "summary": "One client ledger is negative.",
        "theme": "blocked",
    },
    "S09_omitted_gst": {
        "title": "Omitted GST",
        "summary": "GST on fees is missing from the proposal.",
        "theme": "blocked",
    },
    "S10_prior_placement_billed": {
        "title": "Placement fee billed again",
        "summary": "A placement fee already charged is billed a second time.",
        "theme": "blocked",
    },
    "S10_expired_agreement": {
        "title": "Expired management agreement",
        "summary": "Fees are proposed under an agreement that is no longer active.",
        "theme": "blocked",
    },
    "S12_unpaid_bill_omitted": {
        "title": "Unpaid bill omitted",
        "summary": "An approved unpaid bill is left out of the draw calculation.",
        "theme": "blocked",
    },
    "S13_reserve_not_held": {
        "title": "Reserve not held",
        "summary": "The proposed disbursement would leave the owner below the required reserve.",
        "theme": "blocked",
    },
    "S14_prior_draw_omitted": {
        "title": "Prior disbursement omitted",
        "summary": "A disbursement already paid this period is ignored.",
        "theme": "blocked",
    },
    "S16_duplicate_bank_rows": {
        "title": "Duplicate bank rows",
        "summary": "The bank export contains duplicate transactions.",
        "theme": "blocked",
    },
    "S16_duplicate_export_hash": {
        "title": "Duplicate bank export",
        "summary": "The same bank export is presented twice.",
        "theme": "blocked",
    },
    "S17_uncleared_disbursed": {
        "title": "Uncleared receipt disbursed",
        "summary": "Cash that has not finished clearing is included in a proposed disbursement.",
        "theme": "blocked",
    },
    "S18_variance_one_cent": {
        "title": "One-cent variance",
        "summary": "The proposal differs from the independent calculation by one cent.",
        "theme": "blocked",
    },
    "S18_variance_twenty_five": {
        "title": "Twenty-five dollar variance",
        "summary": "The proposal differs from the independent calculation by twenty-five dollars.",
        "theme": "blocked",
    },
    "S19_corrupted_bank_math": {
        "title": "Corrupted bank math",
        "summary": "The bank export does not add up.",
        "theme": "blocked",
    },
    "S20_nsf_reversal": {
        "title": "NSF reversal",
        "summary": "A receipt was reversed by a returned payment.",
        "theme": "blocked",
    },
    "S22a_clean_grouped_batch": {
        "title": "Clean grouped deposit",
        "summary": "A grouped bank deposit matches the recorded receipts.",
        "theme": "success",
    },
    "S22b_ambiguous_batch": {
        "title": "Ambiguous grouped deposit",
        "summary": "A grouped deposit cannot be matched with confidence.",
        "theme": "blocked",
    },
    "S22b_batch_variance": {
        "title": "Grouped deposit variance",
        "summary": "A grouped bank deposit does not equal the recorded receipts.",
        "theme": "blocked",
    },
    "S23_insufficient_pooled_funds": {
        "title": "Insufficient pooled funds",
        "summary": "After restricted funds and unpaid bills, the trust account cannot cover the proposed draws.",
        "theme": "blocked",
    },
    "S24_fresh_but_outdated_cutoff": {
        "title": "Bank cutoff before verification date",
        "summary": "The bank export ends before the verification cutoff.",
        "theme": "blocked",
    },
    "S25a_clean_zero_draw": {
        "title": "No disbursement required",
        "summary": "Independent calculation and proposal both show that no owner draw is due.",
        "theme": "success",
    },
    "S25b_zero_draw_with_failure": {
        "title": "Zero draw with a failed check",
        "summary": "A zero proposal is still blocked because an independent check failed.",
        "theme": "blocked",
    },
    "S26_separate_rta_account": {
        "title": "Separate deposit account",
        "summary": "Operating and deposit trust accounts both reconcile, and draws are ready for review.",
        "theme": "success",
    },
}


def describe_scenario(scenario_id: str) -> dict[str, Any]:
    copy = SCENARIO_COPY.get(scenario_id)
    if copy is None:
        title = scenario_id.replace("_", " ")
        return {
            "scenario_id": scenario_id,
            "title": title,
            "summary": "Existing synthetic accounting scenario.",
            "theme": "other",
            "featured": False,
        }
    return {
        "scenario_id": scenario_id,
        "title": copy["title"],
        "summary": copy["summary"],
        "theme": copy["theme"],
        "featured": scenario_id in FEATURED_ORDER,
    }


def catalog_payload(scenario_ids: list[str]) -> dict[str, Any]:
    featured = [describe_scenario(sid) for sid in FEATURED_ORDER if sid in scenario_ids]
    remaining = [describe_scenario(sid) for sid in scenario_ids if sid not in FEATURED_ORDER]
    return {
        "synthetic_data": True,
        "featured": featured,
        "scenarios": featured + remaining,
    }
