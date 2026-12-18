from __future__ import annotations

import inspect
from typing import Any


class CSTDebugError(RuntimeError):
    """Raised when CST API introspection cannot be completed."""


class CSTDebugService:
    """Small development-only helper for live CST API introspection."""

    def __init__(self, model3d: Any):
        self._model3d = model3d

    def list_model3d_members(self) -> list[str]:
        return sorted(
            name
            for name in dir(self._model3d)
            if not name.startswith("_")
        )

    def inspect_object(self, object_name: str) -> dict[str, Any]:
        if not object_name or not object_name.strip():
            raise CSTDebugError("object_name cannot be empty.")

        object_name = object_name.strip()

        if not hasattr(self._model3d, object_name):
            candidates = [
                name
                for name in self.list_model3d_members()
                if object_name.lower() in name.lower()
            ]
            raise CSTDebugError(
                f"Model3D has no member {object_name!r}. "
                f"Similar members: {candidates[:25]}"
            )

        obj = getattr(self._model3d, object_name)

        result: dict[str, Any] = {
            "name": object_name,
            "type": str(type(obj)),
            "callable": callable(obj),
            "signature": self._signature(obj),
            "doc": getattr(obj, "__doc__", None),
            "members": {},
        }

        # RemoteObject instances expose the actual CST automation methods via dir().
        # RemoteCommandMethod/RemoteObjectMethod objects usually do not need to be
        # invoked merely to inspect their signature.
        members: dict[str, Any] = {}
        try:
            names = dir(obj)
        except Exception as exc:
            result["dir_error"] = {
                "type": type(exc).__name__,
                "message": str(exc),
            }
            return result

        for name in sorted(names):
            if name.startswith("_"):
                continue

            try:
                member = getattr(obj, name)
            except Exception as exc:
                members[name] = {
                    "error": type(exc).__name__,
                    "message": str(exc),
                }
                continue

            members[name] = {
                "type": str(type(member)),
                "callable": callable(member),
                "signature": self._signature(member),
                "doc": getattr(member, "__doc__", None),
            }

        result["members"] = members
        return result

    @staticmethod
    def _signature(obj: Any) -> str | None:
        try:
            return str(inspect.signature(obj))
        except (TypeError, ValueError):
            return None
