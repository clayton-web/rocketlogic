"""Resolve scenario folders without leaving the configured scenario directory."""

from __future__ import annotations

import re
from pathlib import Path

from rfi_demo.errors import DemoInputError
from rfi_verify.loaders import REQUIRED_FILES, load_scenario

SCENARIO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_]{0,80}$")
RUN_ID_RE = re.compile(r"^[a-f0-9]{32}$")
DOWNLOAD_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")

ALLOWED_DOWNLOADS = {
    "verification_run_summary.json",
    "owner_verification_results.json",
    "owner_verification_results.csv",
    "verification_report.md",
    "verification_report.html",
    "trace_log.jsonl",
}


def default_repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_scenarios_root() -> Path:
    return default_repo_root() / "fixtures" / "scenarios"


def default_output_root() -> Path:
    return default_repo_root() / "output" / "demo-runs"


def validate_scenario_id(scenario_id: object) -> str:
    if not isinstance(scenario_id, str) or not scenario_id.strip():
        raise DemoInputError("A scenario identifier is required.")
    value = scenario_id.strip()
    if not SCENARIO_ID_RE.fullmatch(value):
        raise DemoInputError("Unknown or invalid scenario.")
    return value


def resolve_under(root: Path, *parts: str) -> Path:
    resolved_root = root.resolve()
    candidate = resolved_root.joinpath(*parts).resolve()
    if not candidate.is_relative_to(resolved_root):
        raise DemoInputError("Requested path is outside the permitted directory.")
    return candidate


def resolve_scenario_dir(scenario_id: object, scenarios_root: Path) -> Path:
    value = validate_scenario_id(scenario_id)
    candidate = resolve_under(scenarios_root, value)
    if not candidate.is_dir():
        raise DemoInputError("Unknown scenario.", status=404)
    missing = [name for name in REQUIRED_FILES if not (candidate / name).is_file()]
    if missing:
        raise DemoInputError(
            "Scenario folder is incomplete or malformed.",
            details=[f"missing {name}" for name in missing],
        )
    loaded = load_scenario(candidate)
    if loaded.load_errors:
        raise DemoInputError(
            "Scenario files are incomplete or malformed and cannot be verified.",
            details=[_plain_load_error(item) for item in loaded.load_errors],
        )
    return candidate


def _plain_load_error(message: str) -> str:
    lowered = message.lower()
    if "missing required file" in lowered:
        return "A required scenario file is missing."
    if "policy.json" in lowered:
        return "The policy file is missing, unreadable, or does not match the required format."
    if "bmo_export_meta.json" in lowered:
        return "The bank export header is missing, unreadable, or does not match the required format."
    if "binary float" in lowered:
        return "A scenario file contains a numeric value that is not an exact decimal."
    return "A scenario file could not be read in the required format."


def list_scenario_ids(scenarios_root: Path) -> list[str]:
    root = scenarios_root.resolve()
    if not root.is_dir():
        return []
    ids: list[str] = []
    for path in sorted(root.iterdir()):
        if path.is_dir() and SCENARIO_ID_RE.fullmatch(path.name):
            ids.append(path.name)
    return ids


def validate_run_id(run_id: object) -> str:
    if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
        raise DemoInputError("Unknown verification run.", status=404)
    return run_id


def validate_download_name(name: object) -> str:
    if not isinstance(name, str) or not DOWNLOAD_NAME_RE.fullmatch(name):
        raise DemoInputError("Unknown report file.", status=404)
    if name not in ALLOWED_DOWNLOADS:
        raise DemoInputError("Unknown report file.", status=404)
    return name
