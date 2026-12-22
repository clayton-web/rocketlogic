"""Safe input errors for the demonstration server."""

from __future__ import annotations


class DemoInputError(Exception):
    """Raised when a request cannot be served without guessing or leaving the scenario root."""

    def __init__(self, message: str, *, status: int = 400, details: list[str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.details = details or []
