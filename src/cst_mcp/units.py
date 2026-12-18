from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .history import CSTHistoryService
from .vba import vb_string


class CSTUnitsError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTUnits:
    geometry: str
    frequency: str
    time: str
    voltage: str = "V"
    current: str = "A"
    resistance: str = "Ohm"
    conductance: str = "S"
    capacitance: str = "pF"
    inductance: str = "nH"
    temperature: str = "degC"

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


class CSTUnitsService:
    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    def set_units(
        self,
        geometry: str = "mm",
        frequency: str = "GHz",
        time: str = "ns",
        voltage: str = "V",
        current: str = "A",
        resistance: str = "Ohm",
        conductance: str = "S",
        capacitance: str = "pF",
        inductance: str = "nH",
        temperature: str = "degC",
    ) -> CSTUnits:
        values = CSTUnits(
            geometry=self._required(geometry, "geometry"),
            frequency=self._required(frequency, "frequency"),
            time=self._required(time, "time"),
            voltage=self._required(voltage, "voltage"),
            current=self._required(current, "current"),
            resistance=self._required(resistance, "resistance"),
            conductance=self._required(conductance, "conductance"),
            capacitance=self._required(capacitance, "capacitance"),
            inductance=self._required(inductance, "inductance"),
            temperature=self._required(temperature, "temperature"),
        )
        code = f'''With Units
    .SetUnit "Length", {vb_string(values.geometry)}
    .SetUnit "Frequency", {vb_string(values.frequency)}
    .SetUnit "Voltage", {vb_string(values.voltage)}
    .SetUnit "Resistance", {vb_string(values.resistance)}
    .SetUnit "Inductance", {vb_string(values.inductance)}
    .SetUnit "Temperature", {vb_string(values.temperature)}
    .SetUnit "Time", {vb_string(values.time)}
    .SetUnit "Current", {vb_string(values.current)}
    .SetUnit "Conductance", {vb_string(values.conductance)}
    .SetUnit "Capacitance", {vb_string(values.capacitance)}
End With'''
        self._history.add("Set project units", code)
        return values

    def get_units(self) -> dict[str, str | None]:
        u = self._model3d.Units
        mapping = {
            "geometry": "Length",
            "frequency": "Frequency",
            "time": "Time",
            "voltage": "Voltage",
            "current": "Current",
            "resistance": "Resistance",
            "conductance": "Conductance",
            "capacitance": "Capacitance",
            "inductance": "Inductance",
            "temperature": "Temperature",
        }
        out: dict[str, str | None] = {}
        for key, dimension in mapping.items():
            try:
                value = u.GetUnit(dimension)
                out[key] = None if value is None else str(value)
            except Exception:
                out[key] = None
        return out

    @staticmethod
    def _required(value: str, label: str) -> str:
        if not value or not value.strip():
            raise CSTUnitsError(f"{label} unit cannot be empty.")
        return value.strip()
