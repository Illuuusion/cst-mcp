from __future__ import annotations

import math
from dataclasses import dataclass, asdict


class RFMathError(RuntimeError):
    pass


C0 = 299_792_458.0


@dataclass(frozen=True, slots=True)
class MicrostripEstimate:
    epsilon_r: float
    substrate_height: float
    strip_width: float
    effective_epsilon_r: float
    impedance_ohm: float

    def to_dict(self):
        return asdict(self)


def microstrip_effective_epsilon(epsilon_r: float, width: float, height: float) -> float:
    _positive(epsilon_r, "epsilon_r")
    _positive(width, "width")
    _positive(height, "height")
    if epsilon_r < 1:
        raise RFMathError("epsilon_r must be >= 1.")
    u = width / height
    ee = (epsilon_r + 1.0) / 2.0 + (epsilon_r - 1.0) / 2.0 / math.sqrt(1.0 + 12.0 / u)
    if u < 1.0:
        ee += 0.04 * (1.0 - u) ** 2
    return ee


def microstrip_impedance(epsilon_r: float, width: float, height: float) -> MicrostripEstimate:
    ee = microstrip_effective_epsilon(epsilon_r, width, height)
    u = width / height
    if u <= 1.0:
        z0 = 60.0 / math.sqrt(ee) * math.log(8.0 / u + 0.25 * u)
    else:
        z0 = 120.0 * math.pi / (
            math.sqrt(ee) * (u + 1.393 + 0.667 * math.log(u + 1.444))
        )
    return MicrostripEstimate(epsilon_r, height, width, ee, z0)


def synthesize_microstrip_width(epsilon_r: float, height: float, impedance_ohm: float = 50.0) -> MicrostripEstimate:
    _positive(height, "height")
    _positive(impedance_ohm, "impedance_ohm")
    if epsilon_r < 1:
        raise RFMathError("epsilon_r must be >= 1.")
    lo = height * 1e-4
    hi = height * 1e3
    for _ in range(100):
        mid = (lo + hi) / 2.0
        z = microstrip_impedance(epsilon_r, mid, height).impedance_ohm
        if z > impedance_ohm:
            lo = mid
        else:
            hi = mid
    return microstrip_impedance(epsilon_r, (lo + hi) / 2.0, height)


def guided_wavelength(frequency_hz: float, effective_epsilon_r: float) -> float:
    _positive(frequency_hz, "frequency_hz")
    _positive(effective_epsilon_r, "effective_epsilon_r")
    return C0 / (frequency_hz * math.sqrt(effective_epsilon_r))


def resonator_length(frequency_hz: float, effective_epsilon_r: float, electrical_fraction: float = 0.25) -> float:
    if not 0 < electrical_fraction <= 1:
        raise RFMathError("electrical_fraction must be in (0, 1].")
    return guided_wavelength(frequency_hz, effective_epsilon_r) * electrical_fraction


def _positive(value: float, label: str) -> None:
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise RFMathError(f"{label} must be a finite value > 0.")
