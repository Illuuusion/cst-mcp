from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .history import CSTHistoryService
from .vba import expr, vb_flag, vb_string


class CSTPortError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTWaveguidePort:
    port_number: int
    orientation: str
    x_min: str
    x_max: str
    y_min: str
    y_max: str
    z_min: str
    z_max: str
    modes: int
    reference_plane_distance: str
    port_on_bound: bool
    shield: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CSTDiscretePort:
    port_number: int
    impedance: str
    p1: tuple[str, str, str]
    p2: tuple[str, str, str]
    invert_direction: bool
    monitor: bool

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["p1"] = list(self.p1)
        data["p2"] = list(self.p2)
        return data


class CSTPortService:
    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    def create_waveguide_port(
        self,
        *,
        port_number: int,
        orientation: str,
        x_min: object,
        x_max: object,
        y_min: object,
        y_max: object,
        z_min: object,
        z_max: object,
        modes: int = 1,
        reference_plane_distance: object = "0",
        port_on_bound: bool = True,
        shield: str = "none",
        waveguide_monitor: bool = False,
        label: str = "",
        coordinate_mode: str = "Free",
    ) -> CSTWaveguidePort:
        self._validate_port_number(port_number)
        if modes < 1:
            raise CSTPortError("modes must be >= 1.")
        orientation = orientation.strip()
        if not orientation:
            raise CSTPortError("orientation cannot be empty.")
        coordinate_mode = coordinate_mode.strip().title()
        if coordinate_mode not in {"Free", "Picks"}:
            raise CSTPortError("coordinate_mode must be 'Free' or 'Picks'.")
        p = {k: expr(v, k) for k, v in {
            "x_min": x_min, "x_max": x_max,
            "y_min": y_min, "y_max": y_max,
            "z_min": z_min, "z_max": z_max,
            "reference_plane_distance": reference_plane_distance,
        }.items()}
        code = f'''With Port
    .Reset
    .PortNumber {vb_string(port_number)}
    .Label {vb_string(label)}
    .Folder ""
    .NumberOfModes {vb_string(modes)}
    .AdjustPolarization "False"
    .PolarizationAngle "0.0"
    .ReferencePlaneDistance {vb_string(p["reference_plane_distance"])}
    .TextSize "50"
    .TextMaxLimit "0"
    .Coordinates {vb_string(coordinate_mode)}
    .Orientation {vb_string(orientation)}
    .PortOnBound {vb_flag(port_on_bound)}
    .ClipPickedPortToBound "False"
    .Xrange {vb_string(p["x_min"])}, {vb_string(p["x_max"])}
    .Yrange {vb_string(p["y_min"])}, {vb_string(p["y_max"])}
    .Zrange {vb_string(p["z_min"])}, {vb_string(p["z_max"])}
    .XrangeAdd "0.0", "0.0"
    .YrangeAdd "0.0", "0.0"
    .ZrangeAdd "0.0", "0.0"
    .SingleEnded "False"
    .Shield {vb_string(shield)}
    .WaveguideMonitor {vb_flag(waveguide_monitor)}
    .Create
End With'''
        self._history.add(f"Create waveguide port: {port_number}", code)
        return CSTWaveguidePort(
            port_number=port_number,
            orientation=orientation,
            x_min=p["x_min"], x_max=p["x_max"],
            y_min=p["y_min"], y_max=p["y_max"],
            z_min=p["z_min"], z_max=p["z_max"],
            modes=modes,
            reference_plane_distance=p["reference_plane_distance"],
            port_on_bound=port_on_bound,
            shield=shield,
        )

    def modify_waveguide_port(self, **kwargs: Any) -> CSTWaveguidePort:
        # Generate the same validated definition but replace Create by Load/Modify.
        # We cannot call create_waveguide_port because that would already mutate CST.
        port_number = int(kwargs["port_number"])
        self._validate_port_number(port_number)
        modes = int(kwargs.get("modes", 1))
        orientation = str(kwargs["orientation"]).strip()
        p = {k: expr(kwargs.get(k, default), k) for k, default in {
            "x_min": None, "x_max": None, "y_min": None, "y_max": None,
            "z_min": None, "z_max": None, "reference_plane_distance": "0",
        }.items()}
        if any(v == "None" for k, v in p.items() if k != "reference_plane_distance"):
            raise CSTPortError("All coordinate ranges are required when modifying a waveguide port.")
        port_on_bound = bool(kwargs.get("port_on_bound", True))
        shield = str(kwargs.get("shield", "none"))
        waveguide_monitor = bool(kwargs.get("waveguide_monitor", False))
        label = str(kwargs.get("label", ""))
        code = f'''With Port
    .Reset
    .LoadContentForModify {vb_string(port_number)}
    .Label {vb_string(label)}
    .Folder ""
    .NumberOfModes {vb_string(modes)}
    .AdjustPolarization "False"
    .PolarizationAngle "0.0"
    .ReferencePlaneDistance {vb_string(p["reference_plane_distance"])}
    .TextSize "50"
    .TextMaxLimit "0"
    .Coordinates "Free"
    .Orientation {vb_string(orientation)}
    .PortOnBound {vb_flag(port_on_bound)}
    .ClipPickedPortToBound "False"
    .Xrange {vb_string(p["x_min"])}, {vb_string(p["x_max"])}
    .Yrange {vb_string(p["y_min"])}, {vb_string(p["y_max"])}
    .Zrange {vb_string(p["z_min"])}, {vb_string(p["z_max"])}
    .XrangeAdd "0.0", "0.0"
    .YrangeAdd "0.0", "0.0"
    .ZrangeAdd "0.0", "0.0"
    .SingleEnded "False"
    .Shield {vb_string(shield)}
    .WaveguideMonitor {vb_flag(waveguide_monitor)}
    .Modify
End With'''
        self._history.add(f"Modify waveguide port: {port_number}", code)
        return CSTWaveguidePort(
            port_number, orientation,
            p["x_min"], p["x_max"], p["y_min"], p["y_max"], p["z_min"], p["z_max"],
            modes, p["reference_plane_distance"], port_on_bound, shield,
        )

    def create_discrete_port(
        self,
        *,
        port_number: int,
        p1_x: object, p1_y: object, p1_z: object,
        p2_x: object, p2_y: object, p2_z: object,
        impedance: object = "50",
        monitor: bool = True,
        invert_direction: bool = False,
        label: str = "",
    ) -> CSTDiscretePort:
        self._validate_port_number(port_number)
        p1 = tuple(expr(v) for v in (p1_x, p1_y, p1_z))
        p2 = tuple(expr(v) for v in (p2_x, p2_y, p2_z))
        z0 = expr(impedance, "impedance")
        code = f'''With DiscretePort
    .Reset
    .PortNumber {vb_string(port_number)}
    .Type "SParameter"
    .Label {vb_string(label)}
    .Folder ""
    .Impedance {vb_string(z0)}
    .Voltage "1.0"
    .Current "1.0"
    .Monitor {vb_flag(monitor)}
    .Radius "0.0"
    .SetP1 "True", {vb_string(p1[0])}, {vb_string(p1[1])}, {vb_string(p1[2])}
    .SetP2 "True", {vb_string(p2[0])}, {vb_string(p2[1])}, {vb_string(p2[2])}
    .InvertDirection {vb_flag(invert_direction)}
    .LocalCoordinates "False"
    .Wire ""
    .Position "end1"
    .Create
End With'''
        self._history.add(f"Create discrete port: {port_number}", code)
        return CSTDiscretePort(port_number, z0, p1, p2, invert_direction, monitor)

    def delete_port(self, port_number: int) -> None:
        self._validate_port_number(port_number)
        self._history.add(f"Delete port: {port_number}", f"Port.Delete {vb_string(port_number)}")

    @staticmethod
    def _validate_port_number(value: int) -> None:
        if int(value) < 1:
            raise CSTPortError("port_number must be >= 1.")
