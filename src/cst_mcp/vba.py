from __future__ import annotations

from numbers import Real


class CSTVBAError(ValueError):
    """Raised when a value cannot safely be represented in CST VBA."""


def vb_string(value: object) -> str:
    text = str(value)
    if "\r" in text or "\n" in text:
        raise CSTVBAError("VBA string values cannot contain line breaks.")
    return f'"{text.replace(chr(34), chr(34) * 2)}"'


def vb_number(value: Real) -> str:
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        raise CSTVBAError("VBA numeric values must be finite.")
    return format(number, ".17g")


def vb_bool(value: bool) -> str:
    """VBA boolean literal, not a quoted CST property string."""
    return "True" if value else "False"


def vb_flag(value: bool) -> str:
    """Quoted True/False used by many CST History property setters."""
    return vb_string("True" if value else "False")


def expr(value: object, label: str = "expression") -> str:
    text = str(value).strip()
    if not text:
        raise CSTVBAError(f"{label} cannot be empty.")
    if "\r" in text or "\n" in text:
        raise CSTVBAError(f"{label} cannot contain line breaks.")
    return text
