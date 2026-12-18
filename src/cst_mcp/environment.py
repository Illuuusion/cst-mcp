from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .history import CSTHistoryService
from .vba import expr, vb_string


class CSTEnvironmentError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTBackground:
    epsilon_r: str
    mu_r: str
    x_min_space: str
    x_max_space: str
    y_min_space: str
    y_max_space: str
    z_min_space: str
    z_max_space: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CSTBoundaries:
    x_min: str
    x_max: str
    y_min: str
    y_max: str
    z_min: str
    z_max: str

    def to_dict(self) -> dict:
        return asdict(self)


class CSTEnvironmentService:
    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    def set_background(
        self,
        epsilon_r: object = "1.0",
        mu_r: object = "1.0",
        x_min_space: object = "0",
        x_max_space: object = "0",
        y_min_space: object = "0",
        y_max_space: object = "0",
        z_min_space: object = "0",
        z_max_space: object = "0",
    ) -> CSTBackground:
        values = CSTBackground(*[
            expr(v) for v in (
                epsilon_r, mu_r, x_min_space, x_max_space,
                y_min_space, y_max_space, z_min_space, z_max_space,
            )
        ])
        code = f'''With Background
    .Type "Normal"
    .Epsilon {vb_string(values.epsilon_r)}
    .Mu {vb_string(values.mu_r)}
    .XminSpace {vb_string(values.x_min_space)}
    .XmaxSpace {vb_string(values.x_max_space)}
    .YminSpace {vb_string(values.y_min_space)}
    .YmaxSpace {vb_string(values.y_max_space)}
    .ZminSpace {vb_string(values.z_min_space)}
    .ZmaxSpace {vb_string(values.z_max_space)}
End With'''
        self._history.add("Set background", code)
        return values

    def set_boundaries(self, *, x_min: str, x_max: str, y_min: str, y_max: str, z_min: str, z_max: str) -> CSTBoundaries:
        values = CSTBoundaries(*[self._boundary(v) for v in (x_min, x_max, y_min, y_max, z_min, z_max)])
        code = f'''With Boundary
    .Xmin {vb_string(values.x_min)}
    .Xmax {vb_string(values.x_max)}
    .Ymin {vb_string(values.y_min)}
    .Ymax {vb_string(values.y_max)}
    .Zmin {vb_string(values.z_min)}
    .Zmax {vb_string(values.z_max)}
End With'''
        self._history.add("Set electromagnetic boundaries", code)
        return values

    def set_symmetry(self, x: str = "none", y: str = "none", z: str = "none") -> dict[str, str]:
        x, y, z = (self._boundary(v) for v in (x, y, z))
        code = f'''With Boundary
    .Xsymmetry {vb_string(x)}
    .Ysymmetry {vb_string(y)}
    .Zsymmetry {vb_string(z)}
End With'''
        self._history.add("Set symmetry planes", code)
        return {"x": x, "y": y, "z": z}

    @staticmethod
    def _boundary(value: str) -> str:
        if not value or not value.strip():
            raise CSTEnvironmentError("Boundary value cannot be empty.")
        if "\r" in value or "\n" in value:
            raise CSTEnvironmentError("Boundary value cannot contain line breaks.")
        return value.strip()
