from __future__ import annotations

from typing import Any, Iterable


class CSTHistoryError(RuntimeError):
    """Raised when a command cannot be committed to the CST History List."""


class CSTHistoryService:
    """Gateway for model-building changes that must remain in CST History."""

    def __init__(self, model3d: Any):
        self._model3d = model3d

    def add(self, title: str, code: str) -> None:
        title = title.strip()
        code = code.strip()
        if not title:
            raise CSTHistoryError("History item title cannot be empty.")
        if not code:
            raise CSTHistoryError("History command cannot be empty.")
        try:
            self._model3d.add_to_history(title, code)
        except Exception as exc:
            raise CSTHistoryError(
                f"Could not add CST history item {title!r}: {exc}"
            ) from exc

    def add_block(self, title: str, lines: Iterable[str]) -> None:
        self.add(title, "\n".join(lines))
