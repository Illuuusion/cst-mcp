from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .history import CSTHistoryService
from .vba import vb_string


class CSTMeshError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTMeshSettings:
    mesh_type: str
    settings: dict[str, float | int | str | bool]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CSTMeshService:
    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    def configure_tetrahedral(
        self,
        steps_per_wave_near: int = 6,
        steps_per_box_near: int = 10,
        normal_tolerance_deg: float = 60,
        surface_gradation: float = 1.5,
        volume_gradation: float = 1.5,
    ) -> CSTMeshSettings:
        if steps_per_wave_near < 1 or steps_per_box_near < 1:
            raise CSTMeshError("Mesh step counts must be >= 1.")
        code = f'''With Mesh
    .MeshType "Tetrahedral"
    .SetCreator "High Frequency"
End With
With MeshSettings
    .SetMeshType "Tet"
    .Set "Version", 1%
    .Set "StepsPerWaveNear", {vb_string(steps_per_wave_near)}
    .Set "StepsPerBoxNear", {vb_string(steps_per_box_near)}
    .Set "CellsPerWavelengthPolicy", "automatic"
    .Set "CurvatureOrder", "2"
    .Set "CurvatureOrderPolicy", "automatic"
    .Set "CurvRefinementControl", "NormalTolerance"
    .Set "NormalTolerance", {vb_string(normal_tolerance_deg)}
    .Set "SrfMeshGradation", {vb_string(surface_gradation)}
    .Set "UseAnisoCurveRefinement", "1"
    .Set "UseSameSrfAndVolMeshGradation", "1"
    .Set "VolMeshGradation", {vb_string(volume_gradation)}
End With
With MeshSettings
    .SetMeshType "Unstr"
    .Set "MoveMesh", "1"
End With'''
        self._history.add("Configure tetrahedral mesh", code)
        return CSTMeshSettings("Tetrahedral", {
            "steps_per_wave_near": steps_per_wave_near,
            "steps_per_box_near": steps_per_box_near,
            "normal_tolerance_deg": normal_tolerance_deg,
            "surface_gradation": surface_gradation,
            "volume_gradation": volume_gradation,
        })

    def configure_hexahedral(
        self,
        lines_per_wavelength: int = 20,
        minimum_step_number: int = 10,
        ratio_limit: float = 50,
        pec_edge_refinement: int = 4,
    ) -> CSTMeshSettings:
        code = f'''With Mesh
    .MeshType "PBA"
    .SetCreator "High Frequency"
    .AutomeshRefineAtPecLines "True", {vb_string(pec_edge_refinement)}
    .UseRatioLimit "True"
    .RatioLimit {vb_string(ratio_limit)}
    .LinesPerWavelength {vb_string(lines_per_wavelength)}
    .MinimumStepNumber {vb_string(minimum_step_number)}
    .Automesh "True"
End With
With MeshSettings
    .SetMeshType "Hex"
    .Set "RatioLimitGeometry", {vb_string(ratio_limit)}
    .Set "StepsPerWaveNear", {vb_string(lines_per_wavelength)}
    .Set "EdgeRefinementOn", "1"
    .Set "EdgeRefinementRatio", {vb_string(pec_edge_refinement)}
End With'''
        self._history.add("Configure hexahedral mesh", code)
        return CSTMeshSettings("Hexahedral", {
            "lines_per_wavelength": lines_per_wavelength,
            "minimum_step_number": minimum_step_number,
            "ratio_limit": ratio_limit,
            "pec_edge_refinement": pec_edge_refinement,
        })

    def configure_adaptation(self, strategy: str = "Energy", min_passes: int = 3, max_passes: int = 10) -> dict[str, Any]:
        if min_passes < 0 or max_passes < min_passes:
            raise CSTMeshError("Require 0 <= min_passes <= max_passes.")
        code = f'''With MeshAdaption3D
    .SetType "HighFrequencyTet"
    .SetAdaptionStrategy {vb_string(strategy)}
    .MinPasses {vb_string(min_passes)}
    .MaxPasses {vb_string(max_passes)}
End With'''
        self._history.add("Configure adaptive mesh", code)
        return {"strategy": strategy, "min_passes": min_passes, "max_passes": max_passes}
