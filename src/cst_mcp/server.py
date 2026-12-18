from __future__ import annotations

import sys
from typing import Any

from mcp.server import MCPServer

from .backend import CSTBackend
from .config import load_settings
from .rf_math import guided_wavelength, microstrip_impedance, resonator_length, synthesize_microstrip_width


mcp = MCPServer(
    "CST Studio Suite",
    instructions=(
        "Engineering-oriented CST tool layer. Inspect/preflight the active project before mutation. "
        "Prefer parameterized geometry and CST Material Library materials. Model-building changes are "
        "written to CST History so projects remain rebuildable. Prefer batch parameter updates, then "
        "rebuild once. Configure ports, mesh, solver and monitors explicitly before simulation. Prefer "
        "cst_start_solver plus cst_solver_status for long runs. Use compact analysis tools before raw "
        "arrays. Prefer dedicated tools; when a CST feature is missing, inspect the live object and use the "
        "structured History-safe generic bridge. Use specification evaluators for factual acceptance decisions. "
        "For optimization, diagnose center frequency, bandwidth, matching and dissipative loss separately; avoid blind grids. "
        "When a best design is selected, use cst_finalize_bandpass_design so the final CST file and Touchstone come from "
        "the same confirmed solver result. Never assume a device is a filter, antenna, coupler or resonator unless the user says so."
    ),
)

_backend: CSTBackend | None = None


def get_backend() -> CSTBackend:
    global _backend
    if _backend is None:
        _backend = CSTBackend.create()
    return _backend


def error_response(exc: Exception) -> dict[str, Any]:
    return {"status": "error", "error_type": type(exc).__name__, "error": str(exc)}


def ok(**kwargs: Any) -> dict[str, Any]:
    return {"status": "ok", **kwargs}


# System / project -------------------------------------------------------
@mcp.tool()
def ping() -> dict:
    """Check whether the MCP process is alive."""
    return ok(server="cst-mcp", python=sys.version, executable=sys.executable)


@mcp.tool()
def cst_status() -> dict:
    """Locate CST and verify its Python API."""
    try:
        return ok(**get_backend().status())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_connect() -> dict:
    """Connect to a CST Design Environment, creating one if required."""
    try:
        de = get_backend().connect()
        result: dict[str, Any] = {"connected": True}
        for name in ("pid", "version", "is_connected"):
            if hasattr(de, name):
                value = getattr(de, name)
                value = value() if callable(value) else value
                result[name] = value if isinstance(value, (str, int, float, bool, type(None))) else str(value)
        return ok(**result)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_preflight() -> dict:
    """Return a compact engineering preflight snapshot of the active project."""
    try:
        return ok(**get_backend().workflow().preflight())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_new_mws_project() -> dict:
    """Create a new empty Microwave Studio project."""
    try:
        return ok(project=get_backend().project().new_mws())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_open_project(path: str) -> dict:
    """Open a .cst project from disk and activate it."""
    try:
        return ok(project=get_backend().project().open(path))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_save_project() -> dict:
    """Save the active project."""
    try:
        return ok(project=get_backend().project().save())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_save_project_as(path: str, overwrite: bool = False) -> dict:
    """Save the active project under a new .cst path."""
    try:
        return ok(project=get_backend().project().save_as(path, overwrite=overwrite))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_close_project(save: bool = False) -> dict:
    """Close the active project, optionally saving first."""
    try:
        return ok(project=get_backend().project().close(save=save))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_list_projects() -> dict:
    """List projects currently open in CST."""
    try:
        projects = get_backend().list_open_projects()
        return ok(count=len(projects), projects=projects)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_get_active_project() -> dict:
    """Return active-project information."""
    try:
        backend = get_backend()
        has_project = backend.has_active_project()
        return ok(has_active_project=has_project, project=backend.active_project_info() if has_project else None)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_initialize_frequency_domain_project(
    f_min: str,
    f_max: str,
    geometry_unit: str = "mm",
    frequency_unit: str = "GHz",
    time_unit: str = "ns",
    boundary_x_min: str = "open add space",
    boundary_x_max: str = "open add space",
    boundary_y_min: str = "open add space",
    boundary_y_max: str = "open add space",
    boundary_z_min: str = "open add space",
    boundary_z_max: str = "open add space",
    background_space: str = "0",
    configure_mesh: bool = True,
    configure_solver: bool = True,
) -> dict:
    """Initialize common high-frequency frequency-domain project settings explicitly."""
    try:
        result = get_backend().workflow().initialize_frequency_domain_project(
            f_min=f_min, f_max=f_max,
            geometry_unit=geometry_unit, frequency_unit=frequency_unit, time_unit=time_unit,
            boundary_x_min=boundary_x_min, boundary_x_max=boundary_x_max,
            boundary_y_min=boundary_y_min, boundary_y_max=boundary_y_max,
            boundary_z_min=boundary_z_min, boundary_z_max=boundary_z_max,
            background_space=background_space,
            configure_mesh=configure_mesh, configure_solver=configure_solver,
        )
        return ok(initialization=result)
    except Exception as exc:
        return error_response(exc)


# Units / parameters -----------------------------------------------------
@mcp.tool()
def cst_get_units() -> dict:
    """Read configured project units where available."""
    try:
        return ok(units=get_backend().units().get_units())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_set_units(geometry: str = "mm", frequency: str = "GHz", time: str = "ns") -> dict:
    """Set primary geometry, frequency and time units, preserving standard electrical units."""
    try:
        units = get_backend().units().set_units(geometry=geometry, frequency=frequency, time=time)
        return ok(units=units.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_set_frequency_range(f_min: str, f_max: str) -> dict:
    """Set the solver frequency range in the current frequency unit."""
    try:
        return ok(frequency_range=get_backend().solver().set_frequency_range(f_min, f_max))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_list_parameters() -> dict:
    """List project parameters with expressions and evaluated values."""
    try:
        items = get_backend().parameters().list_parameters()
        return ok(count=len(items), parameters=[x.to_dict() for x in items])
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_get_parameter(name: str) -> dict:
    """Get one project parameter by stable name."""
    try:
        return ok(parameter=get_backend().parameters().get_parameter(name).to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_set_parameter(name: str, expression: str, description: str | None = None) -> dict:
    """Create/update one parameter without rebuilding."""
    try:
        svc = get_backend().parameters()
        existed = svc.exists(name)
        p = svc.set_parameter(name, expression, description=description)
        return ok(created=not existed, parameter=p.to_dict(), rebuild_required=True)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_set_parameters(parameters: dict[str, str], rebuild: bool = False) -> dict:
    """Batch-create/update parameters, optionally rebuilding once at the end."""
    try:
        svc = get_backend().parameters()
        changed = svc.set_parameters(parameters)
        if rebuild:
            svc.rebuild()
        return ok(count=len(changed), parameters=[x.to_dict() for x in changed], rebuilt=rebuild, rebuild_required=not rebuild)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_delete_parameter(name: str, rebuild: bool = False) -> dict:
    """Delete a project parameter."""
    try:
        svc = get_backend().parameters()
        svc.delete(name)
        if rebuild:
            svc.rebuild()
        return ok(deleted=name, rebuilt=rebuild)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_rename_parameter(old_name: str, new_name: str) -> dict:
    """Rename a project parameter."""
    try:
        return ok(parameter=get_backend().parameters().rename(old_name, new_name).to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_set_parameter_description(name: str, description: str) -> dict:
    """Set a human-readable description on a project parameter."""
    try:
        return ok(parameter=get_backend().parameters().set_description(name, description).to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_rebuild() -> dict:
    """Rebuild the active model after parameter/model changes."""
    try:
        get_backend().parameters().rebuild()
        return ok(rebuilt=True)
    except Exception as exc:
        return error_response(exc)


# Materials --------------------------------------------------------------
@mcp.tool()
def cst_list_material_library(limit: int = 500) -> dict:
    """List CST Material Library entries, bounded by limit."""
    try:
        items = get_backend().materials().list_library(limit=limit)
        return ok(count=len(items), materials=items)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_search_material_library(query: str, max_results: int = 100) -> dict:
    """Search CST Material Library by substring."""
    try:
        items = get_backend().materials().search_library(query, max_results=max_results)
        return ok(query=query, count=len(items), materials=items)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_find_exact_material(name: str) -> dict:
    """Find an exact case-insensitive material-library match."""
    try:
        return ok(**get_backend().materials().find_exact_library_material(name))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_import_material_from_library(name: str, folder_name: str = "", flag: bool = False) -> dict:
    """Load one CST Material Library material into the active project."""
    try:
        return ok(material=get_backend().materials().import_from_library(name=name, folder_name=folder_name, flag=flag))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_update_materials_from_library() -> dict:
    """Refresh project materials from library definitions."""
    try:
        get_backend().materials().update_all_from_library()
        return ok(updated=True)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_dielectric(name: str, epsilon_r: float, mu_r: float = 1.0,
                          loss_tangent: float | None = None,
                          loss_tangent_frequency: float | None = None) -> dict:
    """Create a custom isotropic dielectric as a fallback to the material library."""
    try:
        m = get_backend().materials().create_dielectric(name, epsilon_r, mu_r, loss_tangent, loss_tangent_frequency)
        return ok(material=m.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_conductor(name: str, conductivity_s_per_m: float, mu_r: float = 1.0,
                         density_kg_m3: float | None = None,
                         thermal_conductivity_w_mk: float | None = None) -> dict:
    """Create a lossy-metal material."""
    try:
        m = get_backend().materials().create_conductor(name, conductivity_s_per_m, mu_r, density_kg_m3, thermal_conductivity_w_mk)
        return ok(material=m.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_change_solid_material(solid_name: str, material: str) -> dict:
    """Assign another material to an existing solid."""
    try:
        return ok(change=get_backend().materials().change_solid_material(solid_name, material))
    except Exception as exc:
        return error_response(exc)


# Environment ------------------------------------------------------------
@mcp.tool()
def cst_set_background(epsilon_r: str = "1.0", mu_r: str = "1.0",
                       x_min_space: str = "0", x_max_space: str = "0",
                       y_min_space: str = "0", y_max_space: str = "0",
                       z_min_space: str = "0", z_max_space: str = "0") -> dict:
    """Set electromagnetic background medium and extra space."""
    try:
        b = get_backend().environment().set_background(epsilon_r, mu_r, x_min_space, x_max_space, y_min_space, y_max_space, z_min_space, z_max_space)
        return ok(background=b.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_set_boundaries(x_min: str, x_max: str, y_min: str, y_max: str, z_min: str, z_max: str) -> dict:
    """Set all six electromagnetic boundary types."""
    try:
        b = get_backend().environment().set_boundaries(x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max)
        return ok(boundaries=b.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_set_symmetry(x: str = "none", y: str = "none", z: str = "none") -> dict:
    """Set X/Y/Z symmetry planes."""
    try:
        return ok(symmetry=get_backend().environment().set_symmetry(x, y, z))
    except Exception as exc:
        return error_response(exc)


# Geometry ---------------------------------------------------------------
@mcp.tool()
def cst_create_component(name: str) -> dict:
    """Ensure a geometry component exists."""
    try:
        return ok(component=get_backend().geometry().ensure_component(name))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_rename_component(old_name: str, new_name: str) -> dict:
    try:
        return ok(component=get_backend().geometry().rename_component(old_name, new_name))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_delete_component(name: str) -> dict:
    try:
        get_backend().geometry().delete_component(name)
        return ok(deleted=name)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_brick(name: str, component: str, material: str,
                     x_min: str, x_max: str, y_min: str, y_max: str, z_min: str, z_max: str) -> dict:
    """Create a parameter-compatible brick."""
    try:
        s = get_backend().geometry().create_brick(name=name, component=component, material=material,
            x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max)
        return ok(solid=s.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_cylinder(name: str, component: str, material: str,
                        outer_radius: str, axis: str, axis_min: str, axis_max: str,
                        center_1: str = "0", center_2: str = "0",
                        inner_radius: str = "0", segments: int = 0) -> dict:
    """Create a solid/hollow cylinder. center_1/2 are transverse-axis coordinates."""
    try:
        s = get_backend().geometry().create_cylinder(name=name, component=component, material=material,
            outer_radius=outer_radius, inner_radius=inner_radius, axis=axis,
            axis_min=axis_min, axis_max=axis_max, center_1=center_1, center_2=center_2, segments=segments)
        return ok(solid=s.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_sphere(name: str, component: str, material: str,
                      x_radius: str, y_radius: str, z_radius: str,
                      x_center: str = "0", y_center: str = "0", z_center: str = "0", segments: int = 0) -> dict:
    try:
        s = get_backend().geometry().create_sphere(name=name, component=component, material=material,
            x_radius=x_radius, y_radius=y_radius, z_radius=z_radius,
            x_center=x_center, y_center=y_center, z_center=z_center, segments=segments)
        return ok(solid=s.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_cone(name: str, component: str, material: str,
                    bottom_radius: str, top_radius: str, axis: str,
                    axis_min: str, axis_max: str, center_1: str = "0", center_2: str = "0", segments: int = 0) -> dict:
    try:
        s = get_backend().geometry().create_cone(name=name, component=component, material=material,
            bottom_radius=bottom_radius, top_radius=top_radius, axis=axis,
            axis_min=axis_min, axis_max=axis_max, center_1=center_1, center_2=center_2, segments=segments)
        return ok(solid=s.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_torus(name: str, component: str, material: str,
                     outer_radius: str, inner_radius: str, axis: str = "z",
                     x_center: str = "0", y_center: str = "0", z_center: str = "0", segments: int = 0) -> dict:
    try:
        s = get_backend().geometry().create_torus(name=name, component=component, material=material,
            outer_radius=outer_radius, inner_radius=inner_radius, axis=axis,
            x_center=x_center, y_center=y_center, z_center=z_center, segments=segments)
        return ok(solid=s.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_rename_solid(solid_name: str, new_name: str) -> dict:
    try:
        return ok(solid=get_backend().geometry().rename_solid(solid_name, new_name))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_delete_solid(solid_name: str) -> dict:
    try:
        get_backend().geometry().delete_solid(solid_name)
        return ok(deleted=solid_name)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_move_solid_to_component(solid_name: str, component: str) -> dict:
    try:
        return ok(change=get_backend().geometry().change_component(solid_name, component))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_boolean(operation: str, target: str, tool: str) -> dict:
    """Boolean add/subtract/intersect/insert two named solids."""
    try:
        return ok(boolean=get_backend().geometry().boolean(operation, target, tool))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_translate(solid_name: str, dx: str, dy: str, dz: str,
                  copy: bool = False, repetitions: int = 1,
                  destination: str = "", material: str = "") -> dict:
    try:
        return ok(transform=get_backend().geometry().translate(solid_name, dx, dy, dz, copy, repetitions, destination, material))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_rotate(solid_name: str, ax: str, ay: str, az: str,
               cx: str = "0", cy: str = "0", cz: str = "0",
               copy: bool = False, repetitions: int = 1) -> dict:
    try:
        return ok(transform=get_backend().geometry().rotate(solid_name, ax, ay, az, cx, cy, cz, copy, repetitions))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_mirror(solid_name: str, nx: str, ny: str, nz: str,
               cx: str = "0", cy: str = "0", cz: str = "0", copy: bool = True) -> dict:
    try:
        return ok(transform=get_backend().geometry().mirror(solid_name, nx, ny, nz, cx, cy, cz, copy))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_scale(solid_name: str, sx: str, sy: str, sz: str,
              cx: str = "0", cy: str = "0", cz: str = "0", copy: bool = False) -> dict:
    try:
        return ok(transform=get_backend().geometry().scale(solid_name, sx, sy, sz, cx, cy, cz, copy))
    except Exception as exc:
        return error_response(exc)


# Selection / local-coordinate tools -------------------------------------
@mcp.tool()
def cst_pick_face(solid_name: str, face_id: int) -> dict:
    """Pick a face by CST face id for pick-based operations."""
    try:
        get_backend().geometry().pick_face(solid_name, face_id)
        return ok(picked=True, entity="face", solid=solid_name, face_id=face_id)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_pick_edge(solid_name: str, edge_id: int, point_id: int) -> dict:
    """Pick an edge by CST edge/point ids."""
    try:
        get_backend().geometry().pick_edge(solid_name, edge_id, point_id)
        return ok(picked=True, entity="edge", solid=solid_name, edge_id=edge_id, point_id=point_id)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_pick_point(x: str, y: str, z: str) -> dict:
    """Pick a point by coordinates or parameter expressions."""
    try:
        get_backend().geometry().pick_point(x, y, z)
        return ok(picked=True, entity="point", coordinates=[x, y, z])
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_clear_picks() -> dict:
    """Clear all CST picks."""
    try:
        get_backend().geometry().clear_picks()
        return ok(cleared=True)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_blend_picked_edges(radius: str) -> dict:
    """Blend currently picked solid edges with a parameter-compatible radius."""
    try:
        return ok(blend=get_backend().geometry().blend_picked_edges(radius))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_activate_global_wcs() -> dict:
    """Activate the global working coordinate system."""
    try:
        get_backend().geometry().activate_global_wcs()
        return ok(active_wcs="global")
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_align_wcs_with_selected(entity_type: str = "Face") -> dict:
    """Align the WCS with the currently selected face/edge/other entity."""
    try:
        return ok(wcs=get_backend().geometry().align_wcs_with_selected(entity_type))
    except Exception as exc:
        return error_response(exc)


# Ports / excitations ----------------------------------------------------
@mcp.tool()
def cst_create_waveguide_port(port_number: int, orientation: str,
                              x_min: str, x_max: str, y_min: str, y_max: str, z_min: str, z_max: str,
                              modes: int = 1, reference_plane_distance: str = "0",
                              port_on_bound: bool = True, shield: str = "none",
                              waveguide_monitor: bool = False, coordinate_mode: str = "Free") -> dict:
    """Create a waveguide port using free coordinates or the current CST picks."""
    try:
        p = get_backend().ports().create_waveguide_port(
            port_number=port_number, orientation=orientation,
            x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
            modes=modes, reference_plane_distance=reference_plane_distance,
            port_on_bound=port_on_bound, shield=shield, waveguide_monitor=waveguide_monitor,
            coordinate_mode=coordinate_mode,
        )
        return ok(port=p.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_modify_waveguide_port(port_number: int, orientation: str,
                              x_min: str, x_max: str, y_min: str, y_max: str, z_min: str, z_max: str,
                              modes: int = 1, reference_plane_distance: str = "0",
                              port_on_bound: bool = True, shield: str = "none",
                              waveguide_monitor: bool = False) -> dict:
    """Modify an existing free-coordinate waveguide port."""
    try:
        p = get_backend().ports().modify_waveguide_port(
            port_number=port_number, orientation=orientation,
            x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
            modes=modes, reference_plane_distance=reference_plane_distance,
            port_on_bound=port_on_bound, shield=shield, waveguide_monitor=waveguide_monitor,
        )
        return ok(port=p.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_discrete_port(port_number: int,
                             p1_x: str, p1_y: str, p1_z: str,
                             p2_x: str, p2_y: str, p2_z: str,
                             impedance: str = "50", monitor: bool = True,
                             invert_direction: bool = False) -> dict:
    try:
        p = get_backend().ports().create_discrete_port(port_number=port_number,
            p1_x=p1_x, p1_y=p1_y, p1_z=p1_z, p2_x=p2_x, p2_y=p2_y, p2_z=p2_z,
            impedance=impedance, monitor=monitor, invert_direction=invert_direction)
        return ok(port=p.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_delete_port(port_number: int) -> dict:
    try:
        get_backend().ports().delete_port(port_number)
        return ok(deleted_port=port_number)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_plane_wave(normal_x: str, normal_y: str, normal_z: str,
                          e_x: str, e_y: str, e_z: str,
                          reference_frequency: str,
                          polarization: str = "Linear") -> dict:
    try:
        x = get_backend().excitations().create_plane_wave(
            normal_x=normal_x, normal_y=normal_y, normal_z=normal_z,
            e_x=e_x, e_y=e_y, e_z=e_z,
            reference_frequency=reference_frequency, polarization=polarization)
        return ok(excitation=x)
    except Exception as exc:
        return error_response(exc)


# Mesh / monitors --------------------------------------------------------
@mcp.tool()
def cst_configure_tetrahedral_mesh(steps_per_wave_near: int = 6,
                                   steps_per_box_near: int = 10,
                                   normal_tolerance_deg: float = 60,
                                   surface_gradation: float = 1.5,
                                   volume_gradation: float = 1.5) -> dict:
    try:
        m = get_backend().mesh().configure_tetrahedral(steps_per_wave_near, steps_per_box_near,
            normal_tolerance_deg, surface_gradation, volume_gradation)
        return ok(mesh=m.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_configure_hexahedral_mesh(lines_per_wavelength: int = 20,
                                  minimum_step_number: int = 10,
                                  ratio_limit: float = 50,
                                  pec_edge_refinement: int = 4) -> dict:
    try:
        m = get_backend().mesh().configure_hexahedral(lines_per_wavelength, minimum_step_number, ratio_limit, pec_edge_refinement)
        return ok(mesh=m.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_configure_adaptive_mesh(strategy: str = "Energy", min_passes: int = 3, max_passes: int = 10) -> dict:
    try:
        return ok(adaptation=get_backend().mesh().configure_adaptation(strategy, min_passes, max_passes))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_field_monitor(name: str, frequency: str, field_type: str = "Efield", dimension: str = "Volume") -> dict:
    try:
        m = get_backend().monitors().create_field_monitor(name=name, frequency=frequency, field_type=field_type, dimension=dimension)
        return ok(monitor=m.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_create_farfield_monitor(name: str, frequency: str) -> dict:
    try:
        m = get_backend().monitors().create_farfield_monitor(name=name, frequency=frequency)
        return ok(monitor=m.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_delete_monitor(name: str) -> dict:
    try:
        get_backend().monitors().delete(name)
        return ok(deleted_monitor=name)
    except Exception as exc:
        return error_response(exc)


# Solver -----------------------------------------------------------------
@mcp.tool()
def cst_get_active_solver() -> dict:
    try:
        return ok(solver_name=get_backend().solver().active_solver_name())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_change_solver_type(solver_type: str) -> dict:
    """Change CST solver type by its CST display string."""
    try:
        return ok(solver_type=get_backend().solver().change_solver_type(solver_type))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_configure_frequency_domain_solver(norm_impedance: str = "50", accuracy_tet: str = "1e-5",
                                          adaptive_mesh: bool = True, result_samples: int = 5001,
                                          calculate_power_loss: bool = True, shield_all_ports: bool = True) -> dict:
    try:
        cfg = get_backend().solver().configure_frequency_domain(norm_impedance=norm_impedance, accuracy_tet=accuracy_tet,
            adaptive_mesh=adaptive_mesh, result_samples=result_samples,
            calculate_power_loss=calculate_power_loss, shield_all_ports=shield_all_ports)
        return ok(configuration=cfg)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_configure_time_domain_solver(steady_state_limit_db: str = "-40", mesh_adaption: bool = False,
                                     stimulation_port: int = 1, stimulation_mode: int = 1,
                                     use_arfilter: bool = True) -> dict:
    try:
        cfg = get_backend().solver().configure_time_domain(steady_state_limit_db=steady_state_limit_db,
            mesh_adaption=mesh_adaption, stimulation_port=stimulation_port,
            stimulation_mode=stimulation_mode, use_arfilter=use_arfilter)
        return ok(configuration=cfg)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_solver_status() -> dict:
    try:
        return ok(solver=get_backend().solver().status().to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_start_solver() -> dict:
    """Start solver asynchronously; poll cst_solver_status afterwards."""
    try:
        svc = get_backend().solver()
        name = svc.active_solver_name()
        svc.start()
        return ok(started=True, solver_name=name, running=svc.is_running())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_run_solver() -> dict:
    """Run solver synchronously until completion."""
    try:
        svc = get_backend().solver()
        name = svc.active_solver_name()
        svc.run_blocking()
        return ok(completed=True, solver_name=name, run_info=svc.run_info())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_abort_solver() -> dict:
    try:
        get_backend().solver().abort()
        return ok(aborted=True)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_pause_solver() -> dict:
    try:
        get_backend().solver().pause()
        return ok(paused=True)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_resume_solver() -> dict:
    try:
        get_backend().solver().resume()
        return ok(resumed=True)
    except Exception as exc:
        return error_response(exc)


# Results / RF analysis --------------------------------------------------
@mcp.tool()
def cst_list_result_tree(prefix: str | None = None, max_items: int = 1000) -> dict:
    try:
        items = get_backend().results().list_tree_items(prefix=prefix, max_items=max_items)
        return ok(count=len(items), items=items)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_get_complex_result(
    tree_path: str,
    max_points: int = 500,
    result_id: str | None = None,
) -> dict:
    """Read a complex 1D result; optionally pin to an exact CST result id."""
    try:
        r = get_backend().results().get_complex_result(tree_path, result_id=result_id)
        return ok(result=r.to_dict(max_points=max_points))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_list_sparameters() -> dict:
    try:
        items = get_backend().results().list_sparameters()
        return ok(count=len(items), sparameters=items)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_get_sparameter(
    port_out: int,
    port_in: int,
    max_points: int = 500,
    result_id: str | None = None,
) -> dict:
    """Read S(out,in); optionally select a historical CST solver result id."""
    try:
        r = get_backend().results().get_sparameter(port_out, port_in, result_id=result_id)
        return ok(result=r.to_dict(max_points=max_points))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_export_touchstone(
    path: str,
    z0: float = 50.0,
    data_format: str = "RI",
    result_id: str | None = None,
) -> dict:
    """Export an S-matrix to Touchstone; optionally pin export to an exact CST result/run id."""
    try:
        return ok(export=get_backend().results().export_touchstone(
            path, z0=z0, data_format=data_format, result_id=result_id
        ))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_analyze_sparameter(port_out: int, port_in: int) -> dict:
    try:
        b = get_backend()
        r = b.results().get_sparameter(port_out, port_in)
        s = b.analysis().summarize_sparameter(f"S{port_out},{port_in}", r)
        return ok(analysis=s.to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_sparameter_at_frequency(port_out: int, port_in: int, frequency: float) -> dict:
    try:
        b = get_backend()
        r = b.results().get_sparameter(port_out, port_in)
        return ok(x_unit=r.x_unit, value=b.analysis().value_at_frequency(r, frequency))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_threshold_crossings(port_out: int, port_in: int, threshold_db: float) -> dict:
    try:
        b = get_backend(); r = b.results().get_sparameter(port_out, port_in)
        xs = b.analysis().threshold_crossings(r, threshold_db)
        return ok(x_unit=r.x_unit, threshold_db=threshold_db, count=len(xs), frequencies=xs)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_sparameter_bands(port_out: int, port_in: int, threshold_db: float, relation: str = "below") -> dict:
    try:
        b = get_backend(); r = b.results().get_sparameter(port_out, port_in)
        bands = b.analysis().bands(r, threshold_db, relation)
        return ok(x_unit=r.x_unit, threshold_db=threshold_db, relation=relation, count=len(bands), bands=bands)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_find_resonances(port_out: int, port_in: int, max_count: int = 10, min_prominence_db: float = 0.0) -> dict:
    try:
        b = get_backend(); r = b.results().get_sparameter(port_out, port_in)
        items = b.analysis().resonances(r, max_count=max_count, min_prominence_db=min_prominence_db)
        return ok(x_unit=r.x_unit, count=len(items), resonances=items)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_group_delay(port_out: int, port_in: int, max_points: int = 500) -> dict:
    try:
        b = get_backend(); r = b.results().get_sparameter(port_out, port_in)
        return ok(group_delay=b.analysis().group_delay(r, max_points=max_points))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_reflection_metrics(port: int, frequency: float, z0: float = 50.0) -> dict:
    """Return Sii, return loss, VSWR and impedance at a frequency."""
    try:
        b = get_backend(); r = b.results().get_sparameter(port, port)
        return ok(x_unit=r.x_unit, metrics=b.analysis().reflection_metrics(r, frequency, z0))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_two_port_metrics(frequency: float, input_port: int = 1, output_port: int = 2, z0: float = 50.0) -> dict:
    """Return factual two-port metrics at one frequency: reflection, VSWR, impedance and insertion loss."""
    try:
        b = get_backend()
        s11 = b.results().get_sparameter(input_port, input_port)
        s21 = b.results().get_sparameter(output_port, input_port)
        return ok(x_unit=s11.x_unit, metrics=b.analysis().two_port_metrics(s11, s21, frequency, z0))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_get_sparameter_run_ids(port_out: int = 2, port_in: int = 1) -> dict:
    """List available CST result ids for one S-parameter, useful for comparing solver runs."""
    try:
        ids = get_backend().results().get_sparameter_run_ids(port_out, port_in)
        return ok(count=len(ids), result_ids=ids, latest_result_id=(ids[-1] if ids else None))
    except Exception as exc:
        return error_response(exc)


# RF design utilities / specifications ----------------------------------
@mcp.tool()
def rf_microstrip_impedance(epsilon_r: float, width: float, height: float) -> dict:
    """Quasi-static microstrip impedance/effective-permittivity estimate for initial synthesis."""
    try:
        return ok(estimate=microstrip_impedance(epsilon_r, width, height).to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def rf_synthesize_microstrip_width(epsilon_r: float, height: float, impedance_ohm: float = 50.0) -> dict:
    """Estimate strip width required for a target microstrip impedance."""
    try:
        return ok(estimate=synthesize_microstrip_width(epsilon_r, height, impedance_ohm).to_dict())
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def rf_guided_wavelength(frequency_hz: float, effective_epsilon_r: float) -> dict:
    """Return guided wavelength from frequency and effective relative permittivity."""
    try:
        value = guided_wavelength(frequency_hz, effective_epsilon_r)
        return ok(guided_wavelength_m=value, quarter_wave_m=value / 4.0, half_wave_m=value / 2.0)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def rf_resonator_length(frequency_hz: float, effective_epsilon_r: float, electrical_fraction: float = 0.25) -> dict:
    """Initial electrical resonator-length estimate; EM optimization is still required."""
    try:
        return ok(length_m=resonator_length(frequency_hz, effective_epsilon_r, electrical_fraction))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_characterize_bandpass(
    center_frequency: float,
    bandwidth: float,
    frequency_unit: str = "GHz",
    input_port: int = 1,
    output_port: int = 2,
    result_id: str | None = None,
) -> dict:
    """Characterize the target band and nearby transmission peak, including both relative and absolute 3 dB bandwidths."""
    try:
        result = get_backend().specs().characterize_bandpass(
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            input_port=input_port,
            output_port=output_port,
            result_id=result_id,
        )
        return ok(characterization=result)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_evaluate_bandpass_spec(
    center_frequency: float,
    bandwidth: float,
    max_insertion_loss_db: float,
    frequency_unit: str = "GHz",
    input_port: int = 1,
    output_port: int = 2,
    min_return_loss_db: float | None = None,
    max_passband_ripple_db: float | None = None,
    stopbands: list[dict[str, float]] | None = None,
    result_id: str | None = None,
    max_center_error: float | None = None,
    max_bandwidth_error: float | None = None,
    bandwidth_measurement: str = "relative_3db",
) -> dict:
    """Evaluate exact passband loss plus optional center-frequency and bandwidth tolerances."""
    try:
        result = get_backend().specs().evaluate_bandpass(
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            max_insertion_loss_db=max_insertion_loss_db,
            input_port=input_port,
            output_port=output_port,
            min_return_loss_db=min_return_loss_db,
            max_passband_ripple_db=max_passband_ripple_db,
            stopbands=stopbands,
            result_id=result_id,
            max_center_error=max_center_error,
            max_bandwidth_error=max_bandwidth_error,
            bandwidth_measurement=bandwidth_measurement,
        )
        return ok(evaluation=result)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_compare_bandpass_runs(
    run_a_id: str,
    run_b_id: str,
    center_frequency: float,
    bandwidth: float,
    frequency_unit: str = "GHz",
    input_port: int = 1,
    output_port: int = 2,
) -> dict:
    """Compare two already-computed solver runs without rerunning CST; useful for lossy vs loss-free diagnostics."""
    try:
        result = get_backend().specs().compare_bandpass_runs(
            run_a_id=run_a_id,
            run_b_id=run_b_id,
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            input_port=input_port,
            output_port=output_port,
        )
        return ok(comparison=result)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_run_bandpass_parameter_cases(
    cases: list[dict[str, str]],
    center_frequency: float,
    bandwidth: float,
    max_insertion_loss_db: float,
    frequency_unit: str = "GHz",
    input_port: int = 1,
    output_port: int = 2,
    min_return_loss_db: float | None = None,
    max_passband_ripple_db: float | None = None,
    stopbands: list[dict[str, float]] | None = None,
    max_center_error: float | None = None,
    max_bandwidth_error: float | None = None,
    bandwidth_measurement: str = "relative_3db",
    restore_parameters: bool = True,
    stop_on_pass: bool = False,
    keep_best: bool = False,
    confirm_best: bool = False,
) -> dict:
    """Run up to 25 parametric cases, rank by center/BW/loss, and optionally restore+re-solve the best case."""
    try:
        study = get_backend().studies().run_bandpass_cases(
            cases=cases,
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            max_insertion_loss_db=max_insertion_loss_db,
            input_port=input_port,
            output_port=output_port,
            min_return_loss_db=min_return_loss_db,
            max_passband_ripple_db=max_passband_ripple_db,
            stopbands=stopbands,
            max_center_error=max_center_error,
            max_bandwidth_error=max_bandwidth_error,
            bandwidth_measurement=bandwidth_measurement,
            restore_parameters=restore_parameters,
            stop_on_pass=stop_on_pass,
            keep_best=keep_best,
            confirm_best=confirm_best,
        )
        return ok(study=study)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_run_bandpass_scenarios(
    scenarios: list[dict[str, Any]],
    center_frequency: float,
    bandwidth: float,
    max_insertion_loss_db: float,
    frequency_unit: str = "GHz",
    input_port: int = 1,
    output_port: int = 2,
    restore_parameters: bool = True,
    restore_solid_materials: dict[str, str] | None = None,
) -> dict:
    """Run 1..4 explicit engineering A/B scenarios with parameter and material changes, e.g. lossy vs loss-free."""
    try:
        study = get_backend().studies().run_bandpass_scenarios(
            scenarios=scenarios,
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            max_insertion_loss_db=max_insertion_loss_db,
            input_port=input_port,
            output_port=output_port,
            restore_parameters=restore_parameters,
            restore_solid_materials=restore_solid_materials,
        )
        return ok(study=study)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_finalize_bandpass_design(
    center_frequency: float,
    bandwidth: float,
    max_insertion_loss_db: float,
    project_path: str,
    touchstone_path: str,
    parameters: dict[str, str] | None = None,
    frequency_unit: str = "GHz",
    input_port: int = 1,
    output_port: int = 2,
    min_return_loss_db: float | None = None,
    max_passband_ripple_db: float | None = None,
    stopbands: list[dict[str, float]] | None = None,
    max_center_error: float | None = None,
    max_bandwidth_error: float | None = None,
    bandwidth_measurement: str = "relative_3db",
    require_pass: bool = False,
    overwrite_project: bool = False,
    touchstone_format: str = "RI",
    z0: float = 50.0,
) -> dict:
    """Mandatory finalization path: apply final parameters, rebuild, solve, evaluate, then save CST and Touchstone from the same result id."""
    try:
        result = get_backend().studies().finalize_bandpass_design(
            parameters=parameters,
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            max_insertion_loss_db=max_insertion_loss_db,
            project_path=project_path,
            touchstone_path=touchstone_path,
            frequency_unit=frequency_unit,
            input_port=input_port,
            output_port=output_port,
            min_return_loss_db=min_return_loss_db,
            max_passband_ripple_db=max_passband_ripple_db,
            stopbands=stopbands,
            max_center_error=max_center_error,
            max_bandwidth_error=max_bandwidth_error,
            bandwidth_measurement=bandwidth_measurement,
            require_pass=require_pass,
            overwrite_project=overwrite_project,
            touchstone_format=touchstone_format,
            z0=z0,
        )
        return ok(finalization=result)
    except Exception as exc:
        return error_response(exc)


# Generic CST macro surface ---------------------------------------------
@mcp.tool()
def cst_history_preview_with_block(object_name: str, calls: list[dict[str, Any]]) -> dict:
    """Preview a structured CST `With Object ... End With` History macro without executing it."""
    try:
        code = get_backend().automation().preview_with_block(object_name, calls)
        return ok(vba_code=code)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_history_with_block(title: str, object_name: str, calls: list[dict[str, Any]]) -> dict:
    """History-safe generic bridge for CST macro objects not yet covered by a dedicated tool."""
    try:
        return ok(history=get_backend().automation().add_with_block(title, object_name, calls))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_history_preview_commands(commands: list[dict[str, Any]]) -> dict:
    """Preview a structured sequence of one-line CST History commands."""
    try:
        return ok(vba_code=get_backend().automation().preview_commands(commands))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_history_commands(title: str, commands: list[dict[str, Any]]) -> dict:
    """Commit a structured sequence of CST object-method commands as one History item."""
    try:
        return ok(history=get_backend().automation().add_commands(title, commands))
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_readonly_call(object_name: str, method_name: str, args: list[Any] | None = None) -> dict:
    """Generic read-only call for getter/query-like methods on a CST Model3D object."""
    try:
        return ok(call=get_backend().automation().readonly_call(object_name, method_name, args))
    except Exception as exc:
        return error_response(exc)


# Development / expert ---------------------------------------------------
@mcp.tool()
def cst_debug_list_model3d_members() -> dict:
    try:
        members = get_backend().debug().list_model3d_members()
        return ok(count=len(members), members=members)
    except Exception as exc:
        return error_response(exc)


@mcp.tool()
def cst_debug_inspect_object(object_name: str) -> dict:
    try:
        return ok(result=get_backend().debug().inspect_object(object_name))
    except Exception as exc:
        return error_response(exc)


if load_settings().enable_expert_history:
    @mcp.tool()
    def cst_expert_add_history(title: str, vba_code: str) -> dict:
        """EXPERT/OPT-IN: add raw VBA to CST History. Disabled unless CST_MCP_ENABLE_EXPERT_HISTORY=1."""
        try:
            get_backend().history().add(title, vba_code)
            return ok(added=True, title=title)
        except Exception as exc:
            return error_response(exc)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
