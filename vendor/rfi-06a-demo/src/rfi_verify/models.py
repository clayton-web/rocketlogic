"""Pydantic v2 schemas for the 12 canonical input files and verification outputs."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from rfi_verify.money import MoneyError, parse_money, parse_rate, reject_float


class Eligibility(str, Enum):
    BLOCKED = "BLOCKED"
    NEEDS_INVESTIGATION = "NEEDS_INVESTIGATION"
    NO_DISBURSEMENT_REQUIRED = "NO_DISBURSEMENT_REQUIRED"
    ELIGIBLE_FOR_HUMAN_REVIEW = "ELIGIBLE_FOR_HUMAN_REVIEW"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _money_field(value: Any) -> Decimal:
    return parse_money(value)


def _optional_money(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    return parse_money(value)


def _rate_field(value: Any) -> Decimal:
    return parse_rate(value)


def _bool_field(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes"}:
            return True
        if lowered in {"false", "0", "no"}:
            return False
    raise ValueError(f"invalid boolean: {value!r}")


def _date_field(value: Any) -> date:
    if isinstance(value, date) and not hasattr(value, "hour"):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value)
    raise ValueError(f"invalid date: {value!r}")


class Policy(StrictModel):
    verification_cutoff_date: date
    period_start: date
    period_end: date
    as_of_timestamp: str
    bank_freshness_max_business_hours: int
    settlement_window_business_days: dict[str, int]
    match_date_window_business_days: int
    gst_rate: Decimal
    variance_tolerance: Decimal
    outstanding_item_max_age_days: int
    bc_statutory_holidays: list[date]

    @field_validator("verification_cutoff_date", "period_start", "period_end", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("gst_rate", mode="before")
    @classmethod
    def _gst(cls, value: Any) -> Decimal:
        return _rate_field(value)

    @field_validator("variance_tolerance", mode="before")
    @classmethod
    def _tol(cls, value: Any) -> Decimal:
        return parse_money(value, "variance_tolerance")

    @field_validator("bc_statutory_holidays", mode="before")
    @classmethod
    def _holidays(cls, value: Any) -> list[date]:
        if not isinstance(value, list):
            raise ValueError("bc_statutory_holidays must be a list")
        return [_date_field(item) for item in value]

    @field_validator("settlement_window_business_days", mode="before")
    @classmethod
    def _windows(cls, value: Any) -> dict[str, int]:
        if not isinstance(value, dict):
            raise ValueError("settlement_window_business_days must be an object")
        required = {"E_TRANSFER", "EFT_PAD", "CHEQUE", "WIRE"}
        missing = required - set(value)
        if missing:
            raise ValueError(f"settlement windows missing {sorted(missing)}")
        return {str(key): int(item) for key, item in value.items()}

    @model_validator(mode="after")
    def _period_order(self) -> Policy:
        if self.period_end < self.period_start:
            raise ValueError("period_end precedes period_start")
        if self.verification_cutoff_date < self.period_start:
            raise ValueError("verification_cutoff_date precedes period_start")
        return self


class TrustAccount(StrictModel):
    account_id: str
    bank_name: str
    account_mask: str
    account_type: Literal["TRUST_OPERATING", "TRUST_RTA_DEPOSITS", "CORPORATE"]
    currency: str
    trust_designated: bool
    expected_opening_balance: Decimal
    source_row: int = 0

    @field_validator("trust_designated", mode="before")
    @classmethod
    def _bool(cls, value: Any) -> bool:
        return _bool_field(value)

    @field_validator("expected_opening_balance", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)


class BmoExportMeta(StrictModel):
    export_id: str
    account_id: str
    period_start: date
    period_end: date
    generated_at: str
    opening_balance: Decimal
    closing_balance: Decimal
    available_balance: Decimal | None
    source_filename: str
    file_sha256: str

    @field_validator("period_start", "period_end", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("opening_balance", "closing_balance", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        reject_float(value)
        return parse_money(value)

    @field_validator("available_balance", mode="before")
    @classmethod
    def _available(cls, value: Any) -> Decimal | None:
        if value is None or value == "":
            return None
        reject_float(value, "available_balance")
        return parse_money(value, "available_balance")


class BmoTransaction(StrictModel):
    bank_tx_id: str
    account_id: str
    posted_date: date
    direction: Literal["CREDIT", "DEBIT"]
    amount: Decimal
    instrument: Literal["E_TRANSFER", "EFT_PAD", "CHEQUE", "WIRE", "NSF_RETURN", "BANK_FEE"]
    reference: str
    counterparty_name: str
    memo: str
    running_balance: Decimal
    is_pending: bool
    source_row: int = 0

    @field_validator("posted_date", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("amount", "running_balance", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)

    @field_validator("is_pending", mode="before")
    @classmethod
    def _bool(cls, value: Any) -> bool:
        return _bool_field(value)


class TrustRegisterSummary(StrictModel):
    trust_account_id: str
    as_of_date: date
    reported_register_opening_balance: Decimal
    reported_register_closing_balance: Decimal
    source_report_ref: str
    source_row: int = 0

    @field_validator("as_of_date", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("reported_register_opening_balance", "reported_register_closing_balance", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)


class PrincipalBalance(StrictModel):
    trust_account_id: str
    as_of_date: date
    principal_type: Literal["OWNER", "TENANT_DEPOSIT", "SUSPENSE"]
    principal_id: str
    property_id: str
    reported_opening_balance: Decimal
    reported_closing_balance: Decimal
    source_report_ref: str
    source_row: int = 0

    @field_validator("as_of_date", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("reported_opening_balance", "reported_closing_balance", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)


class OwnerProperty(StrictModel):
    owner_id: str
    property_id: str
    unit_id: str
    operating_trust_account_id: str
    deposit_trust_account_id: str
    agreement_id: str
    agreement_status: Literal["ACTIVE", "EXPIRED", "MISSING"]
    mgmt_fee_type: Literal["PERCENT_COLLECTED", "FLAT", "MIN_OR_PERCENT"]
    mgmt_fee_rate: Decimal
    mgmt_fee_min: Decimal
    placement_fee_type: str
    placement_fee_value: Decimal
    gst_applicable: bool
    required_reserve: Decimal
    opening_unrestricted_owner_balance: Decimal
    source_row: int = 0

    @field_validator("gst_applicable", mode="before")
    @classmethod
    def _bool(cls, value: Any) -> bool:
        return _bool_field(value)

    @field_validator("mgmt_fee_rate", mode="before")
    @classmethod
    def _rate(cls, value: Any) -> Decimal:
        return _rate_field(value)

    @field_validator(
        "mgmt_fee_min",
        "placement_fee_value",
        "required_reserve",
        "opening_unrestricted_owner_balance",
        mode="before",
    )
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)


class Lease(StrictModel):
    lease_id: str
    property_id: str
    unit_id: str
    tenant_id: str
    tenant_name: str
    alternate_payers: str
    monthly_rent: Decimal
    lease_start: date
    lease_end: date
    is_new_placement_this_period: bool
    prior_placement_billed: bool
    source_row: int = 0

    @field_validator("monthly_rent", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)

    @field_validator("lease_start", "lease_end", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("is_new_placement_this_period", "prior_placement_billed", mode="before")
    @classmethod
    def _bool(cls, value: Any) -> bool:
        return _bool_field(value)

    def payer_names(self) -> set[str]:
        names = {self.tenant_name.strip().lower()}
        if self.alternate_payers.strip():
            names.update(part.strip().lower() for part in self.alternate_payers.split("|") if part.strip())
        return names


class LedgerEntry(StrictModel):
    entry_id: str
    trust_account_id: str
    posted_date: date
    entry_type: Literal[
        "RENT_RECEIPT",
        "OWNER_CONTRIBUTION",
        "DEPOSIT_RECEIPT",
        "VENDOR_PAYMENT",
        "MGMT_FEE",
        "PLACEMENT_FEE",
        "OWNER_DISBURSEMENT",
        "NSF_REVERSAL",
        "ADJUSTMENT",
    ]
    owner_id: str
    property_id: str
    unit_id: str
    tenant_id: str
    bill_id: str
    deposit_batch_id: str
    amount: Decimal
    instrument: str
    reference: str
    status: Literal["CLEARED", "PENDING", "IN_TRANSIT", "OUTSTANDING", "RETURNED"]
    source_doc_ref: str
    source_row: int = 0

    @field_validator("posted_date", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("amount", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)


class VendorBill(StrictModel):
    bill_id: str
    trust_account_id: str
    property_id: str
    owner_id: str
    vendor_name: str
    invoice_number: str
    invoice_date: date
    subtotal: Decimal
    gst: Decimal
    pst: Decimal
    total: Decimal
    status: Literal["PAID", "APPROVED_UNPAID", "DRAFT"]
    allocation_group_id: str
    allocation_pct: Decimal
    invoice_doc_present: bool
    source_doc_ref: str
    source_row: int = 0

    @field_validator("invoice_date", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("subtotal", "gst", "pst", "total", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)

    @field_validator("allocation_pct", mode="before")
    @classmethod
    def _pct(cls, value: Any) -> Decimal:
        reject_float(value, "allocation_pct")
        if not isinstance(value, str):
            raise MoneyError("allocation_pct must be an exact decimal string")
        return Decimal(value.strip())

    @field_validator("invoice_doc_present", mode="before")
    @classmethod
    def _bool(cls, value: Any) -> bool:
        return _bool_field(value)


class RestrictedLiability(StrictModel):
    liability_id: str
    trust_account_id: str
    owner_id: str
    property_id: str
    unit_id: str
    tenant_id: str
    liability_type: Literal["SECURITY_DEPOSIT", "PET_DEPOSIT", "RTA_INTEREST", "PREPAID_RENT"]
    funding_source: Literal["SEPARATE_DEPOSIT", "OWNER_CARVEOUT"]
    opening_amount: Decimal
    period_change: Decimal
    closing_amount: Decimal
    as_of_date: date
    source_row: int = 0

    @field_validator("as_of_date", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("opening_amount", "period_change", "closing_amount", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)


class ProposedDraw(StrictModel):
    draw_proposal_id: str
    trust_account_id: str
    owner_id: str
    property_id: str
    proposed_amount: Decimal
    buildium_mgmt_fee: Decimal
    buildium_placement_fee: Decimal
    buildium_fee_gst: Decimal
    fees_already_posted_to_ledger: bool
    as_of_date: date
    source_row: int = 0

    @field_validator("as_of_date", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator(
        "proposed_amount",
        "buildium_mgmt_fee",
        "buildium_placement_fee",
        "buildium_fee_gst",
        mode="before",
    )
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)

    @field_validator("fees_already_posted_to_ledger", mode="before")
    @classmethod
    def _bool(cls, value: Any) -> bool:
        return _bool_field(value)


class ReconcilingItemEvidence(StrictModel):
    evidence_id: str
    entry_id: str
    trust_account_id: str
    amount: Decimal
    evidence_date: date
    evidence_type: Literal["DEPOSIT_IN_TRANSIT", "OUTSTANDING_PAYMENT"]
    reference: str
    source_doc_ref: str
    source_row: int = 0

    @field_validator("evidence_date", mode="before")
    @classmethod
    def _dates(cls, value: Any) -> date:
        return _date_field(value)

    @field_validator("amount", mode="before")
    @classmethod
    def _money(cls, value: Any) -> Decimal:
        return _money_field(value)


class LoadedScenario(StrictModel):
    scenario_dir: str
    policy: Policy
    trust_accounts: list[TrustAccount]
    bmo_exports: list[BmoExportMeta]
    bmo_transactions: list[BmoTransaction]
    register_summaries: list[TrustRegisterSummary]
    principal_balances: list[PrincipalBalance]
    owners: list[OwnerProperty]
    leases: list[Lease]
    ledger: list[LedgerEntry]
    vendor_bills: list[VendorBill]
    restricted_liabilities: list[RestrictedLiability]
    proposed_draws: list[ProposedDraw]
    reconciling_evidence: list[ReconcilingItemEvidence] = Field(default_factory=list)
    file_hashes: dict[str, str]
    load_errors: list[str] = Field(default_factory=list)


RECEIPT_TYPES = {"RENT_RECEIPT", "OWNER_CONTRIBUTION", "DEPOSIT_RECEIPT"}
DISBURSEMENT_TYPES = {
    "VENDOR_PAYMENT",
    "MGMT_FEE",
    "PLACEMENT_FEE",
    "OWNER_DISBURSEMENT",
    "NSF_REVERSAL",
}
