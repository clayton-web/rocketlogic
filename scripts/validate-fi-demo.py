#!/usr/bin/env python3
"""Compare precomputed RocketFI demo outputs with the engine CLI."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VENDOR_ROOT = REPO_ROOT / "vendor" / "rfi-06a-demo"
SCENARIOS_ROOT = VENDOR_ROOT / "fixtures" / "scenarios"
RUNS_ROOT = REPO_ROOT / "lib" / "fi" / "generated" / "runs"
REPORTS_ROOT = REPO_ROOT / "public" / "recon" / "reports"
CATALOG_PATH = REPO_ROOT / "lib" / "fi" / "generated" / "catalog.json"

REPORT_FILES = [
    "verification_run_summary.json",
    "owner_verification_results.json",
    "owner_verification_results.csv",
    "verification_report.md",
    "verification_report.html",
    "trace_log.jsonl",
]


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> int:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    scenario_ids = [item["scenario_id"] for item in catalog["scenarios"]]
    disk_ids = sorted(path.name for path in SCENARIOS_ROOT.iterdir() if path.is_dir())
    if scenario_ids != disk_ids and set(scenario_ids) != set(disk_ids):
        fail("catalog scenario identifiers do not match bundled fixtures")
    if len(scenario_ids) != 36:
        fail(f"expected 36 scenarios, found {len(scenario_ids)}")

    env = dict(**{k: v for k, v in __import__("os").environ.items()})
    env["PYTHONPATH"] = str(VENDOR_ROOT / "src")

    for scenario_id in disk_ids:
        run_path = RUNS_ROOT / f"{scenario_id}.json"
        if not run_path.is_file():
            fail(f"missing generated run for {scenario_id}")
        payload = json.loads(run_path.read_text(encoding="utf-8"))
        if payload.get("scenario_id") != scenario_id:
            fail(f"{scenario_id} payload scenario_id mismatch")
        if payload.get("synthetic_data") is not True:
            fail(f"{scenario_id} payload is not marked synthetic")

        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "cli"
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "rfi_verify",
                    "--scenario",
                    str(SCENARIOS_ROOT / scenario_id),
                    "--output",
                    str(output_dir),
                ],
                check=False,
                capture_output=True,
                text=True,
                env=env,
                cwd=str(VENDOR_ROOT),
            )
            if completed.returncode != 0:
                fail(f"CLI failed for {scenario_id}: {completed.stderr}")
            cli_summary = json.loads(completed.stdout)
            cli_owners = {
                (row["owner_id"], row["property_id"]): row for row in cli_summary["owners"]
            }
            payload_owners = payload["owners"]
            if len(payload_owners) != len(cli_owners):
                fail(f"{scenario_id} owner count mismatch")
            for owner in payload_owners:
                key = (owner["owner_id"], owner["property_id"])
                cli_row = cli_owners.get(key)
                if cli_row is None:
                    fail(f"{scenario_id} missing CLI owner {key}")
                for field in (
                    "eligibility",
                    "independent_eligible_disbursement",
                    "buildium_proposed_amount",
                ):
                    if owner[field] != cli_row[field]:
                        fail(
                            f"{scenario_id} {owner['owner_id']} {field} "
                            f"{owner[field]!r} != CLI {cli_row[field]!r}"
                        )
                if owner["eligibility"] in {"BLOCKED", "NEEDS_INVESTIGATION"}:
                    if owner.get("explanation", {}).get("eligible_for_human_review"):
                        fail(f"{scenario_id} {owner['owner_id']} blocked/investigation shown as eligible")
                    if owner.get("explanation", {}).get("financially_approved"):
                        fail(f"{scenario_id} {owner['owner_id']} marked financially approved")

            for name in REPORT_FILES:
                generated = REPORTS_ROOT / scenario_id / name
                cli_file = output_dir / name
                if not generated.is_file():
                    fail(f"missing generated report {scenario_id}/{name}")
                if name == "verification_run_summary.json":
                    served = json.loads(generated.read_text(encoding="utf-8"))
                    cli_report = json.loads(cli_file.read_text(encoding="utf-8"))
                    expected_dir = f"fixtures/scenarios/{scenario_id}"
                    if served.get("scenario_dir") != expected_dir:
                        fail(
                            f"{scenario_id} scenario_dir {served.get('scenario_dir')!r} "
                            f"!= {expected_dir!r}"
                        )
                    served.pop("scenario_dir", None)
                    cli_report.pop("scenario_dir", None)
                    if served != cli_report:
                        fail(f"report mismatch {scenario_id}/{name} beyond scenario_dir")
                elif generated.read_bytes() != cli_file.read_bytes():
                    fail(f"report mismatch {scenario_id}/{name}")

        print(f"ok {scenario_id}")

    print("all scenarios match engine CLI output")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
