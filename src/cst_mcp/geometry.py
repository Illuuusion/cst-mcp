from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .history import CSTHistoryService
from .vba import expr, vb_flag, vb_string


class CSTGeometryError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTSolid:
    primitive: str
    name: str
    component: str
    material: str
    properties: dict[str, str]

    @property
    def full_name(self) -> str:
        return f"{self.component}:{self.name}"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["full_name"] = self.full_name
        return data


class CSTGeometryService:
    def __init__(self, model3d: Any, history: CSTHistoryService):
        self._model3d = model3d
        self._history = history

    # Components ---------------------------------------------------------
    def component_exists(self, name: str) -> bool:
        name = self._required(name, "component")
        return bool(self._model3d.Component.DoesExist(name))

    def ensure_component(self, name: str) -> dict[str, Any]:
        name = self._required(name, "component")
        exists = self.component_exists(name)
        if not exists:
            self._history.add(f"Create component: {name}", f"Component.New {vb_string(name)}")
        return {"name": name, "created": not exists}

    def rename_component(self, old_name: str, new_name: str) -> dict[str, str]:
        old_name = self._required(old_name, "old component")
        new_name = self._required(new_name, "new component")
        self._history.add(
            f"Rename component: {old_name} -> {new_name}",
            f"Component.Rename {vb_string(old_name)}, {vb_string(new_name)}",
        )
        return {"old_name": old_name, "new_name": new_name}

    def delete_component(self, name: str) -> None:
        name = self._required(name, "component")
        self._history.add(f"Delete component: {name}", f"Component.Delete {vb_string(name)}")

    # Primitive solids ---------------------------------------------------
    def create_brick(self, *, name: str, component: str, material: str,
                     x_min: object, x_max: object, y_min: object, y_max: object,
                     z_min: object, z_max: object) -> CSTSolid:
        name, component, material = self._solid_header(name, component, material)
        p = {k: expr(v, k) for k, v in {
            "x_min": x_min, "x_max": x_max, "y_min": y_min, "y_max": y_max,
            "z_min": z_min, "z_max": z_max,
        }.items()}
        self.ensure_component(component)
        code = f'''With Brick
    .Reset
    .Name {vb_string(name)}
    .Component {vb_string(component)}
    .Material {vb_string(material)}
    .Xrange {vb_string(p["x_min"])}, {vb_string(p["x_max"])}
    .Yrange {vb_string(p["y_min"])}, {vb_string(p["y_max"])}
    .Zrange {vb_string(p["z_min"])}, {vb_string(p["z_max"])}
    .Create
End With'''
        self._history.add(f"Create brick: {component}:{name}", code)
        return CSTSolid("brick", name, component, material, p)

    def create_cylinder(self, *, name: str, component: str, material: str,
                        outer_radius: object, axis: str,
                        axis_min: object, axis_max: object,
                        center_1: object = "0", center_2: object = "0",
                        inner_radius: object = "0", segments: int = 0) -> CSTSolid:
        name, component, material = self._solid_header(name, component, material)
        axis = axis.strip().lower()
        if axis not in {"x", "y", "z"}:
            raise CSTGeometryError("axis must be x, y, or z.")
        if segments < 0:
            raise CSTGeometryError("segments must be >= 0.")
        vals = {
            "outer_radius": expr(outer_radius, "outer_radius"),
            "inner_radius": expr(inner_radius, "inner_radius"),
            "axis_min": expr(axis_min, "axis_min"),
            "axis_max": expr(axis_max, "axis_max"),
            "center_1": expr(center_1, "center_1"),
            "center_2": expr(center_2, "center_2"),
        }
        if axis == "z":
            range_line = f'.Zrange {vb_string(vals["axis_min"])}, {vb_string(vals["axis_max"])}'
            center_lines = f'.Xcenter {vb_string(vals["center_1"])}\n    .Ycenter {vb_string(vals["center_2"])}'
        elif axis == "x":
            range_line = f'.Xrange {vb_string(vals["axis_min"])}, {vb_string(vals["axis_max"])}'
            center_lines = f'.Ycenter {vb_string(vals["center_1"])}\n    .Zcenter {vb_string(vals["center_2"])}'
        else:
            range_line = f'.Yrange {vb_string(vals["axis_min"])}, {vb_string(vals["axis_max"])}'
            center_lines = f'.Xcenter {vb_string(vals["center_1"])}\n    .Zcenter {vb_string(vals["center_2"])}'
        self.ensure_component(component)
        code = f'''With Cylinder
    .Reset
    .Name {vb_string(name)}
    .Component {vb_string(component)}
    .Material {vb_string(material)}
    .OuterRadius {vb_string(vals["outer_radius"])}
    .InnerRadius {vb_string(vals["inner_radius"])}
    .Axis {vb_string(axis)}
    {range_line}
    {center_lines}
    .Segments {vb_string(segments)}
    .Create
End With'''
        self._history.add(f"Create cylinder: {component}:{name}", code)
        return CSTSolid("cylinder", name, component, material, {**vals, "axis": axis, "segments": str(segments)})

    def create_sphere(self, *, name: str, component: str, material: str,
                      x_radius: object, y_radius: object, z_radius: object,
                      x_center: object = "0", y_center: object = "0", z_center: object = "0",
                      segments: int = 0) -> CSTSolid:
        name, component, material = self._solid_header(name, component, material)
        p = {k: expr(v, k) for k, v in {
            "x_radius": x_radius, "y_radius": y_radius, "z_radius": z_radius,
            "x_center": x_center, "y_center": y_center, "z_center": z_center,
        }.items()}
        self.ensure_component(component)
        code = f'''With Sphere
    .Reset
    .Name {vb_string(name)}
    .Component {vb_string(component)}
    .Material {vb_string(material)}
    .Xradius {vb_string(p["x_radius"])}
    .Yradius {vb_string(p["y_radius"])}
    .Zradius {vb_string(p["z_radius"])}
    .Xcenter {vb_string(p["x_center"])}
    .Ycenter {vb_string(p["y_center"])}
    .Zcenter {vb_string(p["z_center"])}
    .Segments {vb_string(segments)}
    .Create
End With'''
        self._history.add(f"Create sphere: {component}:{name}", code)
        return CSTSolid("sphere", name, component, material, {**p, "segments": str(segments)})

    def create_cone(self, *, name: str, component: str, material: str,
                    bottom_radius: object, top_radius: object,
                    axis: str, axis_min: object, axis_max: object,
                    center_1: object = "0", center_2: object = "0", segments: int = 0) -> CSTSolid:
        name, component, material = self._solid_header(name, component, material)
        axis = axis.strip().lower()
        if axis not in {"x", "y", "z"}:
            raise CSTGeometryError("axis must be x, y, or z.")
        p = {k: expr(v, k) for k, v in {
            "bottom_radius": bottom_radius, "top_radius": top_radius,
            "axis_min": axis_min, "axis_max": axis_max,
            "center_1": center_1, "center_2": center_2,
        }.items()}
        if axis == "z":
            range_line = f'.Zrange {vb_string(p["axis_min"])}, {vb_string(p["axis_max"])}'
            centers = f'.Xcenter {vb_string(p["center_1"])}\n    .Ycenter {vb_string(p["center_2"])}'
        elif axis == "x":
            range_line = f'.Xrange {vb_string(p["axis_min"])}, {vb_string(p["axis_max"])}'
            centers = f'.Ycenter {vb_string(p["center_1"])}\n    .Zcenter {vb_string(p["center_2"])}'
        else:
            range_line = f'.Yrange {vb_string(p["axis_min"])}, {vb_string(p["axis_max"])}'
            centers = f'.Xcenter {vb_string(p["center_1"])}\n    .Zcenter {vb_string(p["center_2"])}'
        self.ensure_component(component)
        code = f'''With Cone
    .Reset
    .Name {vb_string(name)}
    .Component {vb_string(component)}
    .Material {vb_string(material)}
    .Xradius {vb_string(p["bottom_radius"])}
    .Yradius {vb_string(p["bottom_radius"])}
    .XradiusTop {vb_string(p["top_radius"])}
    .YradiusTop {vb_string(p["top_radius"])}
    .Axis {vb_string(axis)}
    {range_line}
    {centers}
    .Segments {vb_string(segments)}
    .Create
End With'''
        self._history.add(f"Create cone: {component}:{name}", code)
        return CSTSolid("cone", name, component, material, {**p, "axis": axis, "segments": str(segments)})

    def create_torus(self, *, name: str, component: str, material: str,
                     outer_radius: object, inner_radius: object, axis: str = "z",
                     x_center: object = "0", y_center: object = "0", z_center: object = "0",
                     segments: int = 0) -> CSTSolid:
        name, component, material = self._solid_header(name, component, material)
        axis = axis.strip().lower()
        if axis not in {"x", "y", "z"}:
            raise CSTGeometryError("axis must be x, y, or z.")
        p = {k: expr(v, k) for k, v in {
            "outer_radius": outer_radius, "inner_radius": inner_radius,
            "x_center": x_center, "y_center": y_center, "z_center": z_center,
        }.items()}
        self.ensure_component(component)
        code = f'''With Torus
    .Reset
    .Name {vb_string(name)}
    .Component {vb_string(component)}
    .Material {vb_string(material)}
    .Outerradius {vb_string(p["outer_radius"])}
    .Innerradius {vb_string(p["inner_radius"])}
    .Axis {vb_string(axis)}
    .Xcenter {vb_string(p["x_center"])}
    .Ycenter {vb_string(p["y_center"])}
    .Zcenter {vb_string(p["z_center"])}
    .Segments {vb_string(segments)}
    .Create
End With'''
        self._history.add(f"Create torus: {component}:{name}", code)
        return CSTSolid("torus", name, component, material, {**p, "axis": axis, "segments": str(segments)})

    # Solid management / booleans ---------------------------------------
    def rename_solid(self, solid_name: str, new_name: str) -> dict[str, str]:
        solid_name = self._required(solid_name, "solid_name")
        new_name = self._required(new_name, "new_name")
        self._history.add(f"Rename solid: {solid_name} -> {new_name}", f"Solid.Rename {vb_string(solid_name)}, {vb_string(new_name)}")
        return {"old_name": solid_name, "new_name": new_name}

    def delete_solid(self, solid_name: str) -> None:
        solid_name = self._required(solid_name, "solid_name")
        self._history.add(f"Delete solid: {solid_name}", f"Solid.Delete {vb_string(solid_name)}")

    def change_component(self, solid_name: str, component: str) -> dict[str, str]:
        solid_name = self._required(solid_name, "solid_name")
        component = self._required(component, "component")
        self.ensure_component(component)
        self._history.add(f"Move solid: {solid_name} -> {component}", f"Solid.ChangeComponent {vb_string(solid_name)}, {vb_string(component)}")
        return {"solid": solid_name, "component": component}

    def boolean(self, operation: str, target: str, tool: str) -> dict[str, str]:
        op_map = {"add": "Add", "subtract": "Subtract", "intersect": "Intersect", "insert": "Insert"}
        op = operation.strip().lower()
        if op not in op_map:
            raise CSTGeometryError(f"Unsupported boolean operation: {operation}")
        target = self._required(target, "target")
        tool = self._required(tool, "tool")
        method = op_map[op]
        self._history.add(f"Boolean {op}: {target}, {tool}", f"Solid.{method} {vb_string(target)}, {vb_string(tool)}")
        return {"operation": op, "target": target, "tool": tool}

    # Transforms ---------------------------------------------------------
    def translate(self, solid_name: str, dx: object, dy: object, dz: object,
                  copy: bool = False, repetitions: int = 1,
                  destination: str = "", material: str = "") -> dict[str, Any]:
        solid_name = self._required(solid_name, "solid_name")
        if repetitions < 1:
            raise CSTGeometryError("repetitions must be >= 1.")
        x, y, z = expr(dx, "dx"), expr(dy, "dy"), expr(dz, "dz")
        code = f'''With Transform
    .Reset
    .Name {vb_string(solid_name)}
    .Vector {vb_string(x)}, {vb_string(y)}, {vb_string(z)}
    .UsePickedPoints "False"
    .InvertPickedPoints "False"
    .MultipleObjects {vb_flag(copy)}
    .GroupObjects "False"
    .Repetitions {vb_string(repetitions)}
    .MultipleSelection "False"
    .Destination {vb_string(destination)}
    .Material {vb_string(material)}
    .AutoDestination "True"
    .Transform "Shape", "Translate"
End With'''
        self._history.add(f"Translate solid: {solid_name}", code)
        return {"solid": solid_name, "vector": [x, y, z], "copy": copy, "repetitions": repetitions}

    def rotate(self, solid_name: str, ax: object, ay: object, az: object,
               cx: object = "0", cy: object = "0", cz: object = "0",
               copy: bool = False, repetitions: int = 1) -> dict[str, Any]:
        solid_name = self._required(solid_name, "solid_name")
        a = [expr(v) for v in (ax, ay, az)]
        c = [expr(v) for v in (cx, cy, cz)]
        code = f'''With Transform
    .Reset
    .Name {vb_string(solid_name)}
    .Origin "Free"
    .Center {vb_string(c[0])}, {vb_string(c[1])}, {vb_string(c[2])}
    .Angle {vb_string(a[0])}, {vb_string(a[1])}, {vb_string(a[2])}
    .MultipleObjects {vb_flag(copy)}
    .GroupObjects "False"
    .Repetitions {vb_string(repetitions)}
    .MultipleSelection "False"
    .AutoDestination "True"
    .Transform "Shape", "Rotate"
End With'''
        self._history.add(f"Rotate solid: {solid_name}", code)
        return {"solid": solid_name, "angles_deg": a, "center": c, "copy": copy, "repetitions": repetitions}

    def mirror(self, solid_name: str, nx: object, ny: object, nz: object,
               cx: object = "0", cy: object = "0", cz: object = "0",
               copy: bool = True) -> dict[str, Any]:
        solid_name = self._required(solid_name, "solid_name")
        n = [expr(v) for v in (nx, ny, nz)]
        c = [expr(v) for v in (cx, cy, cz)]
        code = f'''With Transform
    .Reset
    .Name {vb_string(solid_name)}
    .Origin "Free"
    .Center {vb_string(c[0])}, {vb_string(c[1])}, {vb_string(c[2])}
    .PlaneNormal {vb_string(n[0])}, {vb_string(n[1])}, {vb_string(n[2])}
    .MultipleObjects {vb_flag(copy)}
    .GroupObjects "False"
    .Repetitions "1"
    .MultipleSelection "False"
    .Destination ""
    .Material ""
    .AutoDestination "True"
    .Transform "Shape", "Mirror"
End With'''
        self._history.add(f"Mirror solid: {solid_name}", code)
        return {"solid": solid_name, "plane_normal": n, "center": c, "copy": copy}

    def scale(self, solid_name: str, sx: object, sy: object, sz: object,
              cx: object = "0", cy: object = "0", cz: object = "0",
              copy: bool = False) -> dict[str, Any]:
        solid_name = self._required(solid_name, "solid_name")
        s = [expr(v) for v in (sx, sy, sz)]
        c = [expr(v) for v in (cx, cy, cz)]
        code = f'''With Transform
    .Reset
    .Name {vb_string(solid_name)}
    .Origin "Free"
    .Center {vb_string(c[0])}, {vb_string(c[1])}, {vb_string(c[2])}
    .ScaleFactor {vb_string(s[0])}, {vb_string(s[1])}, {vb_string(s[2])}
    .MultipleObjects {vb_flag(copy)}
    .GroupObjects "False"
    .Repetitions "1"
    .MultipleSelection "False"
    .AutoDestination "True"
    .Transform "Shape", "Scale"
End With'''
        self._history.add(f"Scale solid: {solid_name}", code)
        return {"solid": solid_name, "scale": s, "center": c, "copy": copy}

    # Picks / WCS --------------------------------------------------------
    def pick_face(self, solid_name: str, face_id: int) -> None:
        self._history.add("Pick face", f"Pick.PickFaceFromId {vb_string(solid_name)}, {vb_string(face_id)}")

    def pick_edge(self, solid_name: str, edge_id: int, point_id: int) -> None:
        self._history.add("Pick edge", f"Pick.PickEdgeFromId {vb_string(solid_name)}, {vb_string(edge_id)}, {vb_string(point_id)}")

    def pick_point(self, x: object, y: object, z: object) -> None:
        self._history.add("Pick point", f"Pick.PickPointFromCoordinates {vb_string(expr(x))}, {vb_string(expr(y))}, {vb_string(expr(z))}")

    def clear_picks(self) -> None:
        self._history.add("Clear picks", "Pick.ClearAllPicks")

    def blend_picked_edges(self, radius: object) -> dict[str, str]:
        value = expr(radius, "radius")
        self._history.add("Blend picked edges", f"Solid.BlendEdge {vb_string(value)}")
        return {"radius": value}

    def activate_global_wcs(self) -> None:
        self._history.add("Activate global WCS", 'WCS.ActivateWCS "global"')

    def align_wcs_with_selected(self, entity_type: str = "Face") -> dict[str, str]:
        entity_type = self._required(entity_type, "entity_type")
        self._history.add(
            f"Align WCS with selected {entity_type}",
            f"WCS.AlignWCSWithSelected {vb_string(entity_type)}",
        )
        return {"entity_type": entity_type}

    @staticmethod
    def _required(value: str, label: str) -> str:
        if not value or not str(value).strip():
            raise CSTGeometryError(f"{label} cannot be empty.")
        return str(value).strip()

    def _solid_header(self, name: str, component: str, material: str) -> tuple[str, str, str]:
        return self._required(name, "name"), self._required(component, "component"), self._required(material, "material")
