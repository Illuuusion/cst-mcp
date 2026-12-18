from __future__ import annotations

from typing import Any

from .history import CSTHistoryService
from .vba import expr, vb_string


class CSTExcitationError(RuntimeError):
    pass


class CSTExcitationService:
    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    def create_plane_wave(
        self,
        *,
        normal_x: object,
        normal_y: object,
        normal_z: object,
        e_x: object,
        e_y: object,
        e_z: object,
        reference_frequency: object,
        polarization: str = "Linear",
    ) -> dict[str, Any]:
        n = [expr(v) for v in (normal_x, normal_y, normal_z)]
        e = [expr(v) for v in (e_x, e_y, e_z)]
        f = expr(reference_frequency, "reference_frequency")
        if not polarization or not polarization.strip():
            raise CSTExcitationError("polarization cannot be empty.")
        code = f'''With PlaneWave
    .Reset
    .Normal {vb_string(n[0])}, {vb_string(n[1])}, {vb_string(n[2])}
    .EVector {vb_string(e[0])}, {vb_string(e[1])}, {vb_string(e[2])}
    .Polarization {vb_string(polarization.strip())}
    .ReferenceFrequency {vb_string(f)}
    .PhaseDifference "-90.0"
    .CircularDirection "Left"
    .AxialRatio "0.0"
    .SetUserDecouplingPlane "False"
    .Store
End With'''
        self._history.add("Define plane-wave excitation", code)
        return {"normal": n, "e_vector": e, "reference_frequency": f, "polarization": polarization.strip()}
