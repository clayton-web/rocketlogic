"""CSV/JSON loaders and Stage A controls C-01 through C-04."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from rfi_verify.calendar_bc import (
    elapsed_business_hours,
    parse_holidays,
    parse_vancouver_timestamp,
)
from rfi_verify.models import (
    BmoExportMeta,
    BmoTransaction,
    Lease,
    LedgerEntry,
    LoadedScenario,
    OwnerProperty,
    Policy,
    PrincipalBalance,
    ProposedDraw,
    ReconcilingItemEvidence,
    RestrictedLiability,
    TrustAccount,
    TrustRegisterSummary,
    VendorBill,
)
from rfi_verify.money import ZERO, money_str
from rfi_verify.trace import TraceLog

REQUIRED_FILES = [
    "policy.json",
    "trust_accounts.csv",
    "bmo_export_meta.json",
    "bmo_transactions.csv",
    "buildium_trust_register_summary.csv",
    "buildium_principal_balances.csv",
    "owners_properties.csv",
    "leases.csv",
    "buildium_ledger.csv",
    "vendor_bills.csv",
    "restricted_liabilities.csv",
    "buildium_proposed_draws.csv",
]
OPTIONAL_FILES = [
    "reconciling_item_evidence.csv",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_csv(path: Path) -> list[tuple[int, dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path.name} has no header row")
        rows: list[tuple[int, dict[str, str]]] = []
        for index, row in enumerate(reader, start=2):
            cleaned = {key: (value if value is not None else "") for key, value in row.items()}
            rows.append((index, cleaned))
        return rows


def _load_models(path: Path, model_cls: type, errors: list[str]) -> list[Any]:
    loaded: list[Any] = []
    try:
        rows = _read_csv(path)
    except Exception as exc:  # noqa: BLE001 - ingestion must fail closed
        errors.append(f"C-01 {path.name}: {exc}")
        return loaded
    for row_number, row in rows:
        payload = dict(row)
        payload["source_row"] = row_number
        try:
            loaded.append(model_cls.model_validate(payload))
        except (ValidationError, ValueError) as exc:
            errors.append(f"C-01 {path.name} row {row_number}: {exc}")
    return loaded


def load_scenario(scenario_dir: Path) -> LoadedScenario:
    errors: list[str] = []
    hashes: dict[str, str] = {}
    for name in REQUIRED_FILES:
        path = scenario_dir / name
        if not path.is_file():
            errors.append(f"C-01 missing required file {name}")
        else:
            hashes[name] = sha256_file(path)
    for name in OPTIONAL_FILES:
        path = scenario_dir / name
        if path.is_file():
            hashes[name] = sha256_file(path)

    policy: Policy | None = None
    exports: list[BmoExportMeta] = []
    if (scenario_dir / "policy.json").is_file():
        try:
            raw_policy = json.loads((scenario_dir / "policy.json").read_text(encoding="utf-8"))
            _reject_json_floats(raw_policy, "policy.json", errors)
            policy = Policy.model_validate(raw_policy)
        except (ValidationError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"C-01 policy.json: {exc}")

    if (scenario_dir / "bmo_export_meta.json").is_file():
        try:
            raw_meta = json.loads((scenario_dir / "bmo_export_meta.json").read_text(encoding="utf-8"))
            _reject_json_floats(raw_meta, "bmo_export_meta.json", errors)
            records = raw_meta if isinstance(raw_meta, list) else [raw_meta]
            for index, record in enumerate(records, start=1):
                try:
                    exports.append(BmoExportMeta.model_validate(record))
                except (ValidationError, ValueError) as exc:
                    errors.append(f"C-01 bmo_export_meta.json record {index}: {exc}")
        except (ValueError, json.JSONDecodeError) as exc:
            errors.append(f"C-01 bmo_export_meta.json: {exc}")

    def csv_or_empty(name: str, model_cls: type) -> list[Any]:
        path = scenario_dir / name
        if not path.is_file():
            return []
        return _load_models(path, model_cls, errors)

    scenario = LoadedScenario(
        scenario_dir=str(scenario_dir),
        policy=policy
        or Policy(
            verification_cutoff_date=date(1970, 1, 1),
            period_start=date(1970, 1, 1),
            period_end=date(1970, 1, 1),
            as_of_timestamp="1970-01-01T00:00:00-08:00",
            bank_freshness_max_business_hours=0,
            settlement_window_business_days={
                "E_TRANSFER": 1,
                "EFT_PAD": 5,
                "CHEQUE": 6,
                "WIRE": 1,
            },
            match_date_window_business_days=0,
            gst_rate="0.05",
            variance_tolerance="0.00",
            outstanding_item_max_age_days=180,
            bc_statutory_holidays=[],
        ),
        trust_accounts=csv_or_empty("trust_accounts.csv", TrustAccount),
        bmo_exports=exports,
        bmo_transactions=csv_or_empty("bmo_transactions.csv", BmoTransaction),
        register_summaries=csv_or_empty("buildium_trust_register_summary.csv", TrustRegisterSummary),
        principal_balances=csv_or_empty("buildium_principal_balances.csv", PrincipalBalance),
        owners=csv_or_empty("owners_properties.csv", OwnerProperty),
        leases=csv_or_empty("leases.csv", Lease),
        ledger=csv_or_empty("buildium_ledger.csv", LedgerEntry),
        vendor_bills=csv_or_empty("vendor_bills.csv", VendorBill),
        restricted_liabilities=csv_or_empty("restricted_liabilities.csv", RestrictedLiability),
        proposed_draws=csv_or_empty("buildium_proposed_draws.csv", ProposedDraw),
        reconciling_evidence=csv_or_empty("reconciling_item_evidence.csv", ReconcilingItemEvidence),
        file_hashes=hashes,
        load_errors=errors,
    )
    return scenario


def _reject_json_floats(value: Any, label: str, errors: list[str]) -> None:
    if isinstance(value, float):
        errors.append(f"C-01 {label}: binary float values are rejected")
    elif isinstance(value, dict):
        for key, item in value.items():
            _reject_json_floats(item, f"{label}.{key}", errors)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _reject_json_floats(item, f"{label}[{index}]", errors)


def evaluate_stage_a(scenario: LoadedScenario, trace: TraceLog) -> dict[str, Any]:
    """Run C-01..C-04. Account failures block every draw on that account."""
    failures: list[dict[str, Any]] = []
    account_blocks: dict[str, list[str]] = {}

    def fail(control: str, message: str, account_id: str | None = None) -> None:
        failures.append({"control_id": control, "message": message, "account_id": account_id})
        if account_id:
            account_blocks.setdefault(account_id, []).append(control)
        trace.add(
            rule_id=control,
            figure="control_failure",
            value=message,
            source_filename="scenario",
            source_row=None,
            record_id=account_id or "GLOBAL",
            detail=message,
        )

    if scenario.load_errors:
        for message in scenario.load_errors:
            fail("C-01", message)

    for name, digest in sorted(scenario.file_hashes.items()):
        trace.add(
            rule_id="C-01",
            figure="input_sha256",
            value=digest,
            source_filename=name,
            source_row=None,
            record_id=name,
        )

    # C-02 duplicate bank rows and duplicate export hashes.
    seen_keys: dict[tuple[str, ...], int] = {}
    for tx in scenario.bmo_transactions:
        key = (
            tx.account_id,
            tx.posted_date.isoformat(),
            tx.direction,
            money_str(tx.amount),
            tx.reference,
            tx.bank_tx_id,
        )
        if key in seen_keys:
            fail(
                "C-02",
                f"duplicate bank row {tx.bank_tx_id} also at row {seen_keys[key]}",
                tx.account_id,
            )
        else:
            seen_keys[key] = tx.source_row

    seen_export_hashes: dict[tuple[str, str], str] = {}
    seen_export_ids: dict[str, str] = {}
    tx_hash = scenario.file_hashes.get("bmo_transactions.csv", "")
    for export in scenario.bmo_exports:
        hash_key = (export.account_id, export.file_sha256)
        if hash_key in seen_export_hashes:
            fail(
                "C-02",
                f"duplicate bank export hash for {export.account_id}",
                export.account_id,
            )
        else:
            seen_export_hashes[hash_key] = export.export_id
        if export.export_id in seen_export_ids:
            fail("C-02", f"duplicate export_id {export.export_id}", export.account_id)
        else:
            seen_export_ids[export.export_id] = export.account_id
        if tx_hash and export.file_sha256 != tx_hash:
            fail(
                "C-02",
                f"export {export.export_id} file_sha256 does not match bmo_transactions.csv",
                export.account_id,
            )

    accounts = {account.account_id: account for account in scenario.trust_accounts}
    holidays = set(scenario.policy.bc_statutory_holidays)
    try:
        as_of = parse_vancouver_timestamp(scenario.policy.as_of_timestamp)
    except ValueError as exc:
        fail("C-01", f"invalid as_of_timestamp: {exc}")
        as_of = None

    exports_by_account: dict[str, list[BmoExportMeta]] = {}
    for export in scenario.bmo_exports:
        exports_by_account.setdefault(export.account_id, []).append(export)

    trust_ids = [
        account.account_id
        for account in scenario.trust_accounts
        if account.trust_designated and account.account_type != "CORPORATE"
    ]

    bank_status: dict[str, Any] = {}
    for account_id in trust_ids:
        account = accounts[account_id]
        # C-03 identity
        if account.bank_name != "BMO" or account.currency != "CAD" or not account.trust_designated:
            fail("C-03", f"{account_id} is not a CAD BMO designated trust account", account_id)
        if account.account_type == "CORPORATE":
            fail("C-03", f"{account_id} is a corporate operating account", account_id)

        account_exports = exports_by_account.get(account_id, [])
        if len(account_exports) != 1:
            fail("C-03", f"{account_id} must have exactly one BMO export header", account_id)
            bank_status[account_id] = {"ok": False}
            continue
        export = account_exports[0]
        if export.account_id not in accounts:
            fail("C-03", f"export account {export.account_id} is not registered", export.account_id)

        rows = [tx for tx in scenario.bmo_transactions if tx.account_id == account_id]
        credits = sum((tx.amount for tx in rows if tx.direction == "CREDIT"), ZERO)
        debits = sum((tx.amount for tx in rows if tx.direction == "DEBIT"), ZERO)
        computed_close = export.opening_balance + credits - debits
        math_ok = computed_close == export.closing_balance
        running_ok = True
        running = export.opening_balance
        for tx in rows:
            running = running + tx.amount if tx.direction == "CREDIT" else running - tx.amount
            if running != tx.running_balance:
                running_ok = False
                fail(
                    "C-04",
                    f"running balance break at {tx.bank_tx_id}: expected {money_str(running)} "
                    f"reported {money_str(tx.running_balance)}",
                    account_id,
                )
                break
        if rows and rows[-1].running_balance != export.closing_balance:
            running_ok = False
            fail("C-04", f"{account_id} final running balance does not equal closing_balance", account_id)
        if not math_ok:
            fail(
                "C-04",
                f"{account_id} completeness failed: opening + credits - debits = "
                f"{money_str(computed_close)} closing {money_str(export.closing_balance)}",
                account_id,
            )

        coverage_ok = export.period_start <= scenario.policy.period_start
        if not coverage_ok:
            fail(
                "C-04",
                f"{account_id} evidence coverage starts {export.period_start} after policy period_start",
                account_id,
            )
        for tx in rows:
            if tx.posted_date < export.period_start or tx.posted_date > export.period_end:
                coverage_ok = False
                fail(
                    "C-04",
                    f"{tx.bank_tx_id} posted {tx.posted_date} outside export coverage",
                    account_id,
                )

        cutoff = scenario.policy.verification_cutoff_date
        if scenario.policy.period_end != cutoff:
            fail(
                "C-04",
                f"policy period_end {scenario.policy.period_end} != verification cutoff {cutoff}",
                account_id,
            )
        cutoff_ok = export.period_end == cutoff
        if export.period_end < cutoff:
            fail(
                "C-04",
                f"{account_id} reporting cutoff {export.period_end} is before verification cutoff {cutoff}",
                account_id,
            )
        elif export.period_end > cutoff:
            fail(
                "C-04",
                f"{account_id} reporting cutoff {export.period_end} is after verification cutoff {cutoff}",
                account_id,
            )
        for tx in rows:
            if tx.posted_date > cutoff:
                cutoff_ok = False
                fail(
                    "C-04",
                    f"{tx.bank_tx_id} posted {tx.posted_date} after verification cutoff {cutoff}",
                    account_id,
                )
        for entry in scenario.ledger:
            if entry.trust_account_id == account_id and entry.posted_date > cutoff:
                cutoff_ok = False
                fail(
                    "C-04",
                    f"ledger {entry.entry_id} posted {entry.posted_date} after verification cutoff {cutoff}",
                    account_id,
                )
        for bill in scenario.vendor_bills:
            if bill.trust_account_id == account_id and bill.invoice_date > cutoff:
                cutoff_ok = False
                fail(
                    "C-04",
                    f"bill {bill.bill_id} invoice_date {bill.invoice_date} after verification cutoff {cutoff}",
                    account_id,
                )
        for liability in scenario.restricted_liabilities:
            if liability.trust_account_id == account_id and liability.as_of_date != cutoff:
                cutoff_ok = False
                fail(
                    "C-04",
                    f"{liability.liability_id} restricted liability as_of_date {liability.as_of_date} != verification cutoff {cutoff}",
                    account_id,
                )
        for draw in scenario.proposed_draws:
            if draw.trust_account_id == account_id and draw.as_of_date != cutoff:
                cutoff_ok = False
                fail(
                    "C-04",
                    f"{draw.draw_proposal_id} proposed draw as_of_date {draw.as_of_date} != verification cutoff {cutoff}",
                    account_id,
                )
        pending_credits = sum(
            (tx.amount for tx in rows if tx.is_pending and tx.direction == "CREDIT"),
            ZERO,
        )
        if (
            export.available_balance is not None
            and pending_credits > ZERO
            and export.available_balance > export.closing_balance - pending_credits
        ):
            fail(
                "C-04",
                f"{account_id} available_balance {money_str(export.available_balance)} includes "
                f"pending credits {money_str(pending_credits)} that are not yet available",
                account_id,
            )

        freshness_ok = False
        elapsed = None
        if as_of is not None:
            try:
                generated = parse_vancouver_timestamp(export.generated_at)
                elapsed = elapsed_business_hours(generated, as_of, holidays)
                freshness_ok = Decimal("0") <= elapsed <= Decimal(scenario.policy.bank_freshness_max_business_hours)
            except ValueError as exc:
                fail("C-04", f"{account_id} invalid generated_at: {exc}", account_id)
        if not freshness_ok:
            fail(
                "C-04",
                f"{account_id} stale or invalid bank evidence; elapsed business hours {elapsed}",
                account_id,
            )

        available_ok = export.available_balance is not None
        if not available_ok:
            fail("C-04", f"{account_id} available_balance is missing", account_id)
        elif export.available_balance < ZERO:
            available_ok = False
            fail(
                "C-04",
                f"{account_id} available_balance {money_str(export.available_balance)} is negative",
                account_id,
            )
        elif export.available_balance > export.closing_balance:
            available_ok = False
            fail(
                "C-04",
                f"{account_id} available_balance {money_str(export.available_balance)} exceeds "
                f"closing_balance {money_str(export.closing_balance)}; overdraft facilities, "
                f"borrowed funds, and unexplained available balances are excluded",
                account_id,
            )

        if export.opening_balance != account.expected_opening_balance:
            fail(
                "C-04",
                f"{account_id} export opening {money_str(export.opening_balance)} != registered opening "
                f"{money_str(account.expected_opening_balance)}",
                account_id,
            )

        # Register and principal reports must use the same verification cutoff.
        registers = [row for row in scenario.register_summaries if row.trust_account_id == account_id]
        if len(registers) != 1:
            fail("C-04", f"{account_id} requires exactly one trust register summary", account_id)
        elif registers[0].as_of_date != scenario.policy.verification_cutoff_date:
            fail(
                "C-04",
                f"{account_id} register as_of_date {registers[0].as_of_date} != verification cutoff",
                account_id,
            )
        principals = [row for row in scenario.principal_balances if row.trust_account_id == account_id]
        if not principals:
            fail("C-04", f"{account_id} has no principal balance rows", account_id)
        for principal in principals:
            if principal.as_of_date != scenario.policy.verification_cutoff_date:
                fail(
                    "C-04",
                    f"{principal.principal_id} principal as_of_date != verification cutoff",
                    account_id,
                )

        ok = account_id not in account_blocks
        bank_status[account_id] = {
            "ok": ok,
            "opening_balance": money_str(export.opening_balance),
            "closing_balance": money_str(export.closing_balance),
            "available_balance": None if export.available_balance is None else money_str(export.available_balance),
            "credits": money_str(credits),
            "debits": money_str(debits),
            "math_ok": math_ok and running_ok,
            "coverage_ok": coverage_ok,
            "cutoff_ok": cutoff_ok,
            "freshness_ok": freshness_ok,
            "elapsed_business_hours": None if elapsed is None else str(elapsed),
            "available_balance_present": available_ok,
            "period_start": export.period_start.isoformat(),
            "period_end": export.period_end.isoformat(),
            "generated_at": export.generated_at,
        }
        trace.add(
            rule_id="C-04",
            figure="bank_closing_balance",
            value=export.closing_balance,
            source_filename="bmo_export_meta.json",
            source_row=None,
            record_id=export.export_id,
            detail=f"cutoff {scenario.policy.verification_cutoff_date.isoformat()}",
        )

    # Corporate accounts appearing in bank evidence are rejected.
    for export in scenario.bmo_exports:
        account = accounts.get(export.account_id)
        if account is None:
            fail("C-03", f"bank export references unknown account {export.account_id}", export.account_id)
        elif account.account_type == "CORPORATE" or not account.trust_designated:
            fail("C-03", f"bank export references non-trust account {export.account_id}", export.account_id)

    global_block = any(item["account_id"] is None for item in failures) or bool(scenario.load_errors)
    return {
        "failures": failures,
        "account_blocks": account_blocks,
        "global_block": global_block,
        "bank_status": bank_status,
    }
