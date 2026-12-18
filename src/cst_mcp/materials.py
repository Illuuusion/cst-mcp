from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .history import CSTHistoryService
from .vba import expr, vb_bool, vb_flag, vb_number, vb_string


class CSTMaterialError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTMaterialDefinition:
    name: str
    kind: str
    properties: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CSTMaterialService:
    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    def list_library(self, limit: int = 500) -> list[str]:
        if limit < 1:
            raise CSTMaterialError("limit must be >= 1.")
        try:
            raw = self._model3d.MaterialLibrary.GetMaterialListFromLibrary()
        except Exception as exc:
            raise CSTMaterialError(f"Could not read CST material library: {exc}") from exc
        return self._normalize_library_result(raw)[:limit]

    def search_library(self, query: str, max_results: int = 100) -> list[str]:
        query = query.strip()
        if not query:
            raise CSTMaterialError("Material-library search query cannot be empty.")
        if max_results < 1:
            raise CSTMaterialError("max_results must be >= 1.")
        try:
            raw = self._model3d.MaterialLibrary.GetAllMaterialsContainingString(query)
        except Exception as exc:
            raise CSTMaterialError(f"Could not search CST material library for {query!r}: {exc}") from exc
        return self._normalize_library_result(raw)[:max_results]

    def find_exact_library_material(self, name: str) -> dict[str, Any]:
        requested = name.strip()
        if not requested:
            raise CSTMaterialError("Material name cannot be empty.")
        candidates = self.search_library(requested)
        exact_matches = [x for x in candidates if x.casefold() == requested.casefold()]
        return {
            "requested": requested,
            "exact_match": exact_matches[0] if len(exact_matches) == 1 else None,
            "exact_match_count": len(exact_matches),
            "candidate_count": len(candidates),
            "candidates": candidates,
        }

    def import_from_library(self, *, name: str, folder_name: str = "", flag: bool = False) -> dict[str, Any]:
        name = name.strip()
        folder_name = folder_name.strip()
        if not name:
            raise CSTMaterialError("Material name cannot be empty.")
        code = (
            "MaterialLibrary.LoadMaterialFromLibrary "
            f"{vb_string(name)}, {vb_string(folder_name)}, {vb_bool(flag)}"
        )
        self._history.add(f"Load material from library: {name}", code)
        return {"name": name, "folder_name": folder_name, "flag": flag, "loaded_via_history": True}

    def update_all_from_library(self) -> None:
        self._history.add("Update all materials from CST library", "MaterialLibrary.UpdateAllMaterialsFromLibrary")

    def create_dielectric(
        self,
        name: str,
        epsilon_r: float,
        mu_r: float = 1.0,
        loss_tangent: float | None = None,
        loss_tangent_frequency: float | None = None,
        frequency_unit: str = "GHz",
        geometry_unit: str = "mm",
    ) -> CSTMaterialDefinition:
        name = self._name(name)
        if epsilon_r <= 0 or mu_r <= 0:
            raise CSTMaterialError("epsilon_r and mu_r must be > 0.")
        if loss_tangent is not None and loss_tangent < 0:
            raise CSTMaterialError("loss_tangent cannot be negative.")
        if loss_tangent_frequency is not None and loss_tangent_frequency < 0:
            raise CSTMaterialError("loss_tangent_frequency cannot be negative.")
        td = 0.0 if loss_tangent is None else loss_tangent
        tdf = 0.0 if loss_tangent_frequency is None else loss_tangent_frequency
        code = f'''With Material
    .Reset
    .Name {vb_string(name)}
    .Folder ""
    .FrqType "all"
    .Type "Normal"
    .SetMaterialUnit {vb_string(frequency_unit)}, {vb_string(geometry_unit)}
    .Epsilon {vb_string(vb_number(epsilon_r))}
    .Mu {vb_string(vb_number(mu_r))}
    .Kappa "0.0"
    .TanD {vb_string(vb_number(td))}
    .TanDFreq {vb_string(vb_number(tdf))}
    .TanDGiven {vb_flag(loss_tangent is not None and loss_tangent > 0)}
    .TanDModel "ConstTanD"
    .DispModelEps "None"
    .DispModelMu "None"
    .UseGeneralDispersionEps "False"
    .UseGeneralDispersionMu "False"
    .SetActiveMaterial "all"
    .Create
End With'''
        self._history.add(f"Create dielectric material: {name}", code)
        return CSTMaterialDefinition(name=name, kind="dielectric", properties={
            "epsilon_r": epsilon_r, "mu_r": mu_r, "loss_tangent": loss_tangent,
            "loss_tangent_frequency": loss_tangent_frequency,
        })

    def create_conductor(
        self,
        name: str,
        conductivity_s_per_m: float,
        mu_r: float = 1.0,
        density_kg_m3: float | None = None,
        thermal_conductivity_w_mk: float | None = None,
    ) -> CSTMaterialDefinition:
        name = self._name(name)
        if conductivity_s_per_m <= 0 or mu_r <= 0:
            raise CSTMaterialError("conductivity and mu_r must be > 0.")
        optional = ""
        if density_kg_m3 is not None:
            optional += f"\n    .Rho {vb_string(vb_number(density_kg_m3))}"
        if thermal_conductivity_w_mk is not None:
            optional += f"\n    .ThermalType \"Normal\"\n    .ThermalConductivity {vb_string(vb_number(thermal_conductivity_w_mk))}"
        code = f'''With Material
    .Reset
    .Name {vb_string(name)}
    .Folder ""
    .FrqType "all"
    .Type "Lossy metal"
    .SetMaterialUnit "GHz", "mm"
    .Mu {vb_string(vb_number(mu_r))}
    .Kappa {vb_string(vb_number(conductivity_s_per_m))}{optional}
    .SetActiveMaterial "all"
    .Create
End With'''
        self._history.add(f"Create conductor material: {name}", code)
        return CSTMaterialDefinition(name=name, kind="lossy_metal", properties={
            "conductivity_s_per_m": conductivity_s_per_m, "mu_r": mu_r,
            "density_kg_m3": density_kg_m3,
            "thermal_conductivity_w_mk": thermal_conductivity_w_mk,
        })

    def change_solid_material(self, solid_name: str, material: str) -> dict[str, str]:
        solid_name = self._name(solid_name)
        material = self._name(material)
        self._history.add(
            f"Change material: {solid_name} -> {material}",
            f"Solid.ChangeMaterial {vb_string(solid_name)}, {vb_string(material)}",
        )
        return {"solid": solid_name, "material": material}

    @staticmethod
    def _name(value: str) -> str:
        if not value or not value.strip():
            raise CSTMaterialError("Name cannot be empty.")
        return value.strip()

    @staticmethod
    def _normalize_library_result(raw: Any) -> list[str]:
        if raw is None:
            return []
        if isinstance(raw, str):
            text = raw.strip()
            if not text:
                return []
            if "," in text:
                items = text.split(",")
            elif "\n" in text or "\r" in text:
                items = text.replace("\r", "\n").split("\n")
            elif ";" in text:
                items = text.split(";")
            else:
                items = [text]
            return [x.strip() for x in items if x.strip()]
        if isinstance(raw, (list, tuple, set)):
            return [str(x).strip() for x in raw if str(x).strip()]
        try:
            return [str(x).strip() for x in raw if str(x).strip()]
        except TypeError:
            text = str(raw).strip()
            return [text] if text else []
