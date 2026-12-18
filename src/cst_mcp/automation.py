from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Iterable

from .history import CSTHistoryService
from .vba import vb_string


class CSTAutomationError(RuntimeError):
    pass


_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_READ_PREFIXES = (
    "get", "is", "does", "has", "list", "find", "query", "count", "number", "version",
)


def _identifier(value: str, label: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value.strip()):
        raise CSTAutomationError(f"Invalid {label}: {value!r}")
    return value.strip()


def _vba_arg(value: Any) -> str:
    if value is None:
        return "Empty"
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CSTAutomationError("VBA numeric arguments must be finite.")
        return format(value, ".17g")
    if isinstance(value, str):
        return vb_string(value)
    raise CSTAutomationError(f"Unsupported VBA argument type: {type(value).__name__}")


def _jsonable(value: Any, depth: int = 0) -> Any:
    if depth > 5:
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _jsonable(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v, depth + 1) for v in value]
    try:
        return [_jsonable(v, depth + 1) for v in value]
    except Exception:
        return str(value)


@dataclass(frozen=True, slots=True)
class HistoryCall:
    method: str
    args: tuple[Any, ...]


class CSTAutomationService:
    """
    Generic bridge to the broad CST macro surface.

    Mutations are serialized into CST History rather than executed directly.
    Read-only remote calls are allowed only for getter/query-like method names.
    """

    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    def preview_with_block(self, object_name: str, calls: Iterable[dict[str, Any]]) -> str:
        obj = _identifier(object_name, "CST object name")
        normalized = self._normalize_calls(calls)
        lines = [f"With {obj}"]
        for call in normalized:
            suffix = ""
            if call.args:
                suffix = " " + ", ".join(_vba_arg(v) for v in call.args)
            lines.append(f"    .{call.method}{suffix}")
        lines.append("End With")
        return "\n".join(lines)

    def add_with_block(self, title: str, object_name: str, calls: Iterable[dict[str, Any]]) -> dict[str, Any]:
        code = self.preview_with_block(object_name, calls)
        self._history.add(title, code)
        return {"title": title, "object": object_name, "vba_code": code}

    def preview_commands(self, commands: Iterable[dict[str, Any]]) -> str:
        lines: list[str] = []
        items = list(commands)
        if not items:
            raise CSTAutomationError("At least one command is required.")
        if len(items) > 500:
            raise CSTAutomationError("A history transaction is limited to 500 commands.")
        for item in items:
            obj = _identifier(str(item.get("object", "")), "CST object name")
            method = _identifier(str(item.get("method", "")), "CST method name")
            args = item.get("args", [])
            if not isinstance(args, (list, tuple)):
                raise CSTAutomationError("command args must be an array.")
            suffix = ""
            if args:
                suffix = " " + ", ".join(_vba_arg(v) for v in args)
            lines.append(f"{obj}.{method}{suffix}")
        return "\n".join(lines)

    def add_commands(self, title: str, commands: Iterable[dict[str, Any]]) -> dict[str, Any]:
        code = self.preview_commands(commands)
        self._history.add(title, code)
        return {"title": title, "vba_code": code}

    def readonly_call(self, object_name: str, method_name: str, args: list[Any] | None = None) -> dict[str, Any]:
        obj_name = _identifier(object_name, "CST object name")
        method = _identifier(method_name, "CST method name")
        if not method.lower().startswith(_READ_PREFIXES):
            raise CSTAutomationError(
                "Generic direct calls are restricted to read/query methods. "
                "Use cst_history_with_block/cst_history_commands for mutations."
            )
        if not hasattr(self._model3d, obj_name):
            raise CSTAutomationError(f"Model3D has no object named {obj_name!r}.")
        obj = getattr(self._model3d, obj_name)
        obj = obj() if callable(obj) and not hasattr(obj, method) else obj
        if not hasattr(obj, method):
            raise CSTAutomationError(f"CST object {obj_name!r} has no method {method!r}.")
        member = getattr(obj, method)
        if not callable(member):
            if args:
                raise CSTAutomationError(f"{obj_name}.{method} is not callable.")
            value = member
        else:
            value = member(*(args or []))
        return {
            "object": obj_name,
            "method": method,
            "args": list(args or []),
            "result": _jsonable(value),
        }

    @staticmethod
    def _normalize_calls(calls: Iterable[dict[str, Any]]) -> list[HistoryCall]:
        items = list(calls)
        if not items:
            raise CSTAutomationError("At least one method call is required.")
        if len(items) > 500:
            raise CSTAutomationError("A With block is limited to 500 method calls.")
        result: list[HistoryCall] = []
        for item in items:
            method = _identifier(str(item.get("method", "")), "CST method name")
            args = item.get("args", [])
            if not isinstance(args, (list, tuple)):
                raise CSTAutomationError("call args must be an array.")
            result.append(HistoryCall(method=method, args=tuple(args)))
        return result
