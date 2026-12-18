from __future__ import annotations

from typing import Any


class CSTWorkflowService:
    """High-level orchestration built only from the structured service layer."""

    def __init__(self, backend: Any):
        self._backend = backend

    def preflight(self) -> dict[str, Any]:
        backend = self._backend
        has_project = backend.has_active_project()
        if not has_project:
            return {
                "has_active_project": False,
                "ready_for_modeling": False,
                "ready_for_simulation": False,
                "checks": ["No active CST project."],
            }

        project = backend.active_project_info()
        units = backend.units().get_units()
        parameters = backend.parameters().list_parameters()
        solver = backend.solver().status().to_dict()
        try:
            sparams = backend.results().list_sparameters()
        except Exception:
            sparams = []

        checks: list[str] = []
        if not units.get("geometry"):
            checks.append("Geometry unit could not be read.")
        if not units.get("frequency"):
            checks.append("Frequency unit could not be read.")
        if not solver.get("solver_name"):
            checks.append("No active solver name could be read.")

        return {
            "has_active_project": True,
            "project": project,
            "units": units,
            "parameter_count": len(parameters),
            "parameter_names": [p.name for p in parameters],
            "solver": solver,
            "available_sparameters": sparams,
            "ready_for_modeling": not any("unit" in c.lower() for c in checks),
            "ready_for_simulation": not solver.get("running", False),
            "checks": checks,
        }

    def initialize_frequency_domain_project(
        self,
        *,
        f_min: object,
        f_max: object,
        geometry_unit: str = "mm",
        frequency_unit: str = "GHz",
        time_unit: str = "ns",
        boundary_x_min: str = "open add space",
        boundary_x_max: str = "open add space",
        boundary_y_min: str = "open add space",
        boundary_y_max: str = "open add space",
        boundary_z_min: str = "open add space",
        boundary_z_max: str = "open add space",
        background_epsilon_r: object = "1.0",
        background_mu_r: object = "1.0",
        background_space: object = "0",
        configure_mesh: bool = True,
        configure_solver: bool = True,
    ) -> dict[str, Any]:
        backend = self._backend
        units = backend.units().set_units(
            geometry=geometry_unit,
            frequency=frequency_unit,
            time=time_unit,
        ).to_dict()
        frequency_range = backend.solver().set_frequency_range(f_min, f_max)
        background = backend.environment().set_background(
            epsilon_r=background_epsilon_r,
            mu_r=background_mu_r,
            x_min_space=background_space,
            x_max_space=background_space,
            y_min_space=background_space,
            y_max_space=background_space,
            z_min_space=background_space,
            z_max_space=background_space,
        ).to_dict()
        boundaries = backend.environment().set_boundaries(
            x_min=boundary_x_min, x_max=boundary_x_max,
            y_min=boundary_y_min, y_max=boundary_y_max,
            z_min=boundary_z_min, z_max=boundary_z_max,
        ).to_dict()
        solver_type = backend.solver().change_solver_type("HF Frequency Domain")
        mesh = backend.mesh().configure_tetrahedral().to_dict() if configure_mesh else None
        solver = backend.solver().configure_frequency_domain() if configure_solver else None
        return {
            "units": units,
            "frequency_range": frequency_range,
            "background": background,
            "boundaries": boundaries,
            "solver_type": solver_type,
            "mesh": mesh,
            "solver_configuration": solver,
        }
