from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .analysis import CSTAnalysisService
from .automation import CSTAutomationService
from .config import load_settings
from .debug import CSTDebugService
from .environment import CSTEnvironmentService
from .excitations import CSTExcitationService
from .geometry import CSTGeometryService
from .history import CSTHistoryService
from .locator import CSTInstallation, find_cst_installation
from .materials import CSTMaterialService
from .mesh import CSTMeshService
from .monitors import CSTMonitorService
from .parameters import CSTParameterService
from .ports import CSTPortService
from .project import CSTProjectService
from .results import CSTResultService
from .rf_math import microstrip_impedance, synthesize_microstrip_width, guided_wavelength, resonator_length
from .specs import CSTSpecService
from .studies import CSTStudyService
from .solver import CSTSolverService
from .units import CSTUnitsService
from .workflow import CSTWorkflowService


class CSTBackendError(RuntimeError):
    pass


class CSTConnectionError(CSTBackendError):
    pass


@dataclass(slots=True)
class CSTBackend:
    installation: CSTInstallation
    _design_environment: Any | None = None

    @classmethod
    def create(cls) -> "CSTBackend":
        return cls(installation=find_cst_installation(load_settings()))

    def configure_python_path(self) -> None:
        path = str(self.installation.python_libraries)
        if path not in sys.path:
            sys.path.insert(0, path)

    def import_cst(self):
        self.configure_python_path()
        try:
            import cst
            import cst.interface
        except Exception as exc:
            raise CSTBackendError(f"Failed to import CST Python API: {exc}") from exc
        return cst

    def status(self) -> dict[str, Any]:
        cst = self.import_cst()
        return {
            "available": True,
            "installation_root": str(self.installation.root),
            "python_libraries": str(self.installation.python_libraries),
            "cst_module": str(Path(cst.__file__).resolve()),
            "python_executable": sys.executable,
            "python_version": sys.version,
        }

    def connect(self):
        if self._design_environment is not None:
            try:
                if bool(self._get_attr_value(self._design_environment, "is_connected")):
                    return self._design_environment
            except Exception:
                self._design_environment = None
        self.configure_python_path()
        try:
            import cst.interface
            self._design_environment = cst.interface.DesignEnvironment.connect_to_any_or_new()
        except Exception as exc:
            raise CSTConnectionError(f"Could not connect to CST: {exc}") from exc
        return self._design_environment

    def list_open_projects(self) -> list[str]:
        return [str(x) for x in self.connect().list_open_projects()]

    def has_active_project(self) -> bool:
        return bool(self._get_attr_value(self.connect(), "has_active_project"))

    def active_project(self):
        project = self._get_attr_value(self.connect(), "active_project")
        if project is None:
            raise CSTBackendError("CST has no active project.")
        return project

    def active_project_info(self) -> dict[str, Any]:
        project = self.active_project()
        info: dict[str, Any] = {"object_type": str(type(project))}
        for name in ("filename", "folder", "project_type"):
            if not hasattr(project, name):
                continue
            try:
                value = self._get_attr_value(project, name)
            except Exception:
                continue
            if value is not None:
                info[name] = self._json_scalar(value)
        try:
            info["solver_name"] = self.solver().active_solver_name()
        except Exception:
            info["solver_name"] = None
        try:
            info["parameter_count"] = len(self.parameters().list_parameters())
        except Exception:
            info["parameter_count"] = None
        return info

    def model3d(self):
        project = self.active_project()
        model3d = project.model3d
        return model3d() if callable(model3d) else model3d

    def history(self) -> CSTHistoryService:
        return CSTHistoryService(self.model3d())

    def project(self) -> CSTProjectService:
        return CSTProjectService(self.connect(), self)

    def units(self) -> CSTUnitsService:
        model3d = self.model3d()
        return CSTUnitsService(model3d, CSTHistoryService(model3d))

    def parameters(self) -> CSTParameterService:
        return CSTParameterService(self.model3d())

    def environment(self) -> CSTEnvironmentService:
        model3d = self.model3d()
        return CSTEnvironmentService(model3d, CSTHistoryService(model3d))

    def boundaries(self) -> CSTEnvironmentService:
        return self.environment()

    def materials(self) -> CSTMaterialService:
        model3d = self.model3d()
        return CSTMaterialService(model3d, CSTHistoryService(model3d))

    def geometry(self) -> CSTGeometryService:
        model3d = self.model3d()
        return CSTGeometryService(model3d, CSTHistoryService(model3d))

    def ports(self) -> CSTPortService:
        model3d = self.model3d()
        return CSTPortService(model3d, CSTHistoryService(model3d))

    def mesh(self) -> CSTMeshService:
        model3d = self.model3d()
        return CSTMeshService(model3d, CSTHistoryService(model3d))

    def monitors(self) -> CSTMonitorService:
        model3d = self.model3d()
        return CSTMonitorService(model3d, CSTHistoryService(model3d))

    def excitations(self) -> CSTExcitationService:
        model3d = self.model3d()
        return CSTExcitationService(model3d, CSTHistoryService(model3d))

    def solver(self) -> CSTSolverService:
        model3d = self.model3d()
        return CSTSolverService(model3d, CSTHistoryService(model3d))

    def results(self) -> CSTResultService:
        return CSTResultService(self.model3d())

    def analysis(self) -> CSTAnalysisService:
        return CSTAnalysisService()

    def automation(self) -> CSTAutomationService:
        model3d = self.model3d()
        return CSTAutomationService(model3d, CSTHistoryService(model3d))

    def specs(self) -> CSTSpecService:
        return CSTSpecService(self.results())

    def studies(self) -> CSTStudyService:
        return CSTStudyService(self)

    def workflow(self) -> CSTWorkflowService:
        return CSTWorkflowService(self)

    def debug(self) -> CSTDebugService:
        return CSTDebugService(self.model3d())

    @staticmethod
    def _get_attr_value(obj: Any, name: str) -> Any:
        value = getattr(obj, name)
        return value() if callable(value) else value

    @staticmethod
    def _json_scalar(value: Any) -> Any:
        return value if isinstance(value, (str, int, float, bool, type(None))) else str(value)
