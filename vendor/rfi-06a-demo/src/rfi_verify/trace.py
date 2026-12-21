"""Line-level trace log builder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class TraceLog:
    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def add(
        self,
        *,
        rule_id: str,
        figure: str,
        value: Any,
        source_filename: str,
        source_row: int | None,
        record_id: str,
        detail: str = "",
    ) -> str:
        trace_id = f"T{len(self.entries) + 1:05d}"
        self.entries.append(
            {
                "trace_id": trace_id,
                "rule_id": rule_id,
                "figure": figure,
                "value": value if not hasattr(value, "as_tuple") else f"{value:.2f}",
                "source_filename": source_filename,
                "source_row": source_row,
                "record_id": record_id,
                "detail": detail,
            }
        )
        return trace_id

    def write(self, path: Path) -> None:
        with path.open("w", encoding="utf-8") as handle:
            for entry in self.entries:
                handle.write(json.dumps(entry, sort_keys=True) + "\n")
