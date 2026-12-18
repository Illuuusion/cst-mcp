from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class CSTParameter:
    position: int
    name: str
    expression: str | None
    value: float | int | str | None
    description: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CSTParameterError(RuntimeError):
    pass


class CSTParameterService:
    def __init__(self, model3d: Any):
        self._model3d = model3d

    def list_parameters(self) -> list[CSTParameter]:
        count = int(self._model3d.GetNumberOfParameters())
        result: list[CSTParameter] = []
        for position in range(count):
            name = str(self._model3d.GetParameterName(position))
            result.append(CSTParameter(
                position=position,
                name=name,
                expression=self._normalize_string(self._model3d.GetParameterSValue(position)),
                value=self._model3d.GetParameterNValue(position),
                description=self._get_description(name),
            ))
        return result

    def get_parameter(self, name: str) -> CSTParameter:
        self._validate_name(name)
        for item in self.list_parameters():
            if item.name == name:
                return item
        raise CSTParameterError(f"CST parameter does not exist: {name}")

    def exists(self, name: str) -> bool:
        self._validate_name(name)
        return bool(self._model3d.DoesParameterExist(name))

    def set_parameter(self, name: str, expression: str, description: str | None = None) -> CSTParameter:
        self._validate_parameter(name, expression)
        self._model3d.StoreParameter(name, expression)
        if description is not None:
            self._model3d.SetParameterDescription(name, description)
        return self.get_parameter(name)

    def set_parameters(self, parameters: dict[str, str]) -> list[CSTParameter]:
        if not parameters:
            raise CSTParameterError("At least one parameter must be provided.")
        for name, expression in parameters.items():
            self._validate_parameter(name, expression)
        for name, expression in parameters.items():
            self._model3d.StoreParameter(name, expression)
        return [self.get_parameter(name) for name in parameters]

    def delete(self, name: str) -> None:
        self._validate_name(name)
        if not self.exists(name):
            raise CSTParameterError(f"CST parameter does not exist: {name}")
        self._model3d.DeleteParameter(name)

    def rename(self, old_name: str, new_name: str) -> CSTParameter:
        self._validate_name(old_name)
        self._validate_name(new_name)
        if not self.exists(old_name):
            raise CSTParameterError(f"CST parameter does not exist: {old_name}")
        if old_name != new_name and self.exists(new_name):
            raise CSTParameterError(f"Target parameter already exists: {new_name}")
        self._model3d.RenameParameter(old_name, new_name)
        return self.get_parameter(new_name)

    def set_description(self, name: str, description: str) -> CSTParameter:
        self._validate_name(name)
        self._model3d.SetParameterDescription(name, description)
        return self.get_parameter(name)

    def rebuild(self) -> None:
        self._model3d.Rebuild()

    def _get_description(self, name: str) -> str | None:
        try:
            value = self._model3d.GetParameterDescription(name)
        except Exception:
            return None
        return self._normalize_string(value)

    @staticmethod
    def _validate_name(name: str) -> None:
        if not isinstance(name, str) or not name.strip():
            raise CSTParameterError("Parameter name cannot be empty.")

    @classmethod
    def _validate_parameter(cls, name: str, expression: str) -> None:
        cls._validate_name(name)
        if not isinstance(expression, str) or not expression.strip():
            raise CSTParameterError(f"Expression for parameter {name!r} cannot be empty.")

    @staticmethod
    def _normalize_string(value: Any) -> str | None:
        if value is None:
            return None
        text = str(value)
        return text if text else None
