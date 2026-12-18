from __future__ import annotations

from pathlib import Path
from typing import Any


class CSTProjectError(RuntimeError):
    """Raised when a CST project operation fails."""


class CSTProjectService:
    def __init__(self, design_environment: Any, backend: Any):
        self._de = design_environment
        self._backend = backend

    def new_mws(self) -> dict[str, Any]:
        try:
            project = self._de.new_mws()
        except Exception as exc:
            raise CSTProjectError(f"Could not create MWS project: {exc}") from exc
        if project is None:
            project = self._backend.active_project()
        self._activate(project)
        return self._project_info(project)

    def open(self, path: str) -> dict[str, Any]:
        target = Path(path).expanduser().resolve()
        if not target.is_file():
            raise CSTProjectError(f"CST project does not exist: {target}")
        try:
            project = self._de.open_project(str(target))
        except Exception as exc:
            raise CSTProjectError(f"Could not open CST project {target}: {exc}") from exc
        self._activate(project)
        return self._project_info(project)

    def save(self) -> dict[str, Any]:
        project = self._backend.active_project()
        try:
            project.save()
        except Exception as exc:
            raise CSTProjectError(f"Could not save active project: {exc}") from exc
        return self._project_info(project)

    def save_as(self, path: str, overwrite: bool = False) -> dict[str, Any]:
        if not path or not path.strip():
            raise CSTProjectError("path cannot be empty.")
        target = Path(path.strip()).expanduser()
        if target.suffix.lower() != ".cst":
            target = target.with_suffix(".cst")
        if target.exists() and not overwrite:
            raise CSTProjectError(f"Target CST project already exists: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        project = self._backend.active_project()
        try:
            project.save(str(target))
        except Exception as exc:
            raise CSTProjectError(f"Could not save CST project as {target}: {exc}") from exc
        return self._project_info(project)

    def close(self, save: bool = False) -> dict[str, Any]:
        project = self._backend.active_project()
        info = self._project_info(project)
        try:
            if save:
                project.save()
            project.close()
        except Exception as exc:
            raise CSTProjectError(f"Could not close active project: {exc}") from exc
        return {**info, "closed": True, "saved": save}

    @staticmethod
    def _activate(project: Any) -> None:
        try:
            project.activate()
        except Exception:
            pass

    @staticmethod
    def _project_info(project: Any) -> dict[str, Any]:
        info: dict[str, Any] = {"object_type": str(type(project))}
        for name in ("filename", "folder", "project_type"):
            if not hasattr(project, name):
                continue
            try:
                value = getattr(project, name)
                value = value() if callable(value) else value
            except Exception:
                continue
            if value is not None:
                info[name] = value if isinstance(value, (str, int, float, bool)) else str(value)
        return info
