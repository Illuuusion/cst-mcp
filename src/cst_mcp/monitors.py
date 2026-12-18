from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .history import CSTHistoryService
from .vba import expr, vb_flag, vb_string


class CSTMonitorError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTMonitorDefinition:
    name: str
    domain: str
    field_type: str
    frequency: str | None
    dimension: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CSTMonitorService:
    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    def create_field_monitor(
        self,
        *,
        name: str,
        frequency: object,
        field_type: str = "Efield",
        dimension: str = "Volume",
        use_subvolume: bool = False,
        x_min: object | None = None,
        x_max: object | None = None,
        y_min: object | None = None,
        y_max: object | None = None,
        z_min: object | None = None,
        z_max: object | None = None,
    ) -> CSTMonitorDefinition:
        name = self._required(name, "name")
        field_type = self._required(field_type, "field_type")
        dimension = self._required(dimension, "dimension")
        frequency_text = expr(frequency, "frequency")
        subvolume = ""
        if use_subvolume:
            values = [x_min, x_max, y_min, y_max, z_min, z_max]
            if any(v is None for v in values):
                raise CSTMonitorError("All six subvolume coordinates are required when use_subvolume=True.")
            vals = [expr(v) for v in values]
            subvolume = (
                f'\n    .SetSubVolume {vb_string(vals[0])}, {vb_string(vals[1])}, '
                f'{vb_string(vals[2])}, {vb_string(vals[3])}, {vb_string(vals[4])}, {vb_string(vals[5])}'
            )
        code = f'''With Monitor
    .Reset
    .Name {vb_string(name)}
    .Dimension {vb_string(dimension)}
    .Domain "Frequency"
    .FieldType {vb_string(field_type)}
    .Frequency {vb_string(frequency_text)}
    .UseSubVolume {vb_flag(use_subvolume)}{subvolume}
    .Create
End With'''
        self._history.add(f"Create field monitor: {name}", code)
        return CSTMonitorDefinition(name, "Frequency", field_type, frequency_text, dimension)

    def create_farfield_monitor(self, *, name: str, frequency: object) -> CSTMonitorDefinition:
        name = self._required(name, "name")
        frequency_text = expr(frequency, "frequency")
        code = f'''With Monitor
    .Reset
    .Name {vb_string(name)}
    .Domain "Frequency"
    .FieldType "Farfield"
    .Frequency {vb_string(frequency_text)}
    .Create
End With'''
        self._history.add(f"Create farfield monitor: {name}", code)
        return CSTMonitorDefinition(name, "Frequency", "Farfield", frequency_text, None)

    def delete(self, name: str) -> None:
        name = self._required(name, "name")
        self._history.add(f"Delete monitor: {name}", f"Monitor.Delete {vb_string(name)}")

    @staticmethod
    def _required(value: str, label: str) -> str:
        if not value or not value.strip():
            raise CSTMonitorError(f"{label} cannot be empty.")
        return value.strip()
