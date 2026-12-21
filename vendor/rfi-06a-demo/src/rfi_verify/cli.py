"""Command-line entrypoint for the synthetic verification prototype."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rfi_verify.controls import run_verification
from rfi_verify.reporting import write_outputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify synthetic owner disbursements for Rocket Financial Integrity."
    )
    parser.add_argument("--scenario", required=True, help="Scenario folder containing the canonical input files")
    parser.add_argument("--output", required=True, help="Output directory for verification artifacts")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    scenario = Path(args.scenario)
    output = Path(args.output)
    if not scenario.is_dir():
        print(f"scenario folder not found: {scenario}", file=sys.stderr)
        return 2
    result = run_verification(scenario)
    paths = write_outputs(result, output)
    summary = {
        "owners": [
            {
                "owner_id": row["owner_id"],
                "property_id": row["property_id"],
                "eligibility": row["eligibility"],
                "independent_eligible_disbursement": row["independent_eligible_disbursement"],
                "buildium_proposed_amount": row["buildium_proposed_amount"],
            }
            for row in result["owners"]
        ],
        "outputs": paths,
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
