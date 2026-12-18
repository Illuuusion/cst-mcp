from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .config import Settings


class CSTNotFoundError(RuntimeError):
    """Raised when CST Python libraries cannot be located."""


@dataclass(frozen=True, slots=True)
class CSTInstallation:
    root: Path
    python_libraries: Path


def _is_python_library_dir(path: Path) -> bool:
    return (
        path.is_dir()
        and (path / "cst").is_dir()
        and (path / "cst" / "__init__.py").is_file()
    )


def _from_python_libs(path: Path) -> CSTInstallation | None:
    path = path.resolve()

    if not _is_python_library_dir(path):
        return None

    # ...\CST Studio Suite XXXX\AMD64\python_cst_libraries
    try:
        root = path.parent.parent
    except IndexError:
        root = path.parent

    return CSTInstallation(
        root=root,
        python_libraries=path,
    )


def _from_root(root: Path) -> CSTInstallation | None:
    root = root.resolve()

    python_libraries = (
        root
        / "AMD64"
        / "python_cst_libraries"
    )

    if not _is_python_library_dir(python_libraries):
        return None

    return CSTInstallation(
        root=root,
        python_libraries=python_libraries,
    )


def _standard_install_roots() -> list[Path]:
    roots: list[Path] = []

    for env_name in ("ProgramFiles", "ProgramFiles(x86)"):
        value = os.getenv(env_name)

        if not value:
            continue

        base = Path(value)

        if not base.is_dir():
            continue

        try:
            matches = list(base.glob("CST Studio Suite *"))
        except OSError:
            continue

        roots.extend(matches)

    return roots


def find_cst_installation(
    settings: Settings,
) -> CSTInstallation:

    # 1. Explicit python library path has highest priority.
    if settings.cst_python_libs is not None:
        installation = _from_python_libs(
            settings.cst_python_libs
        )

        if installation is None:
            raise CSTNotFoundError(
                "CST_PYTHON_LIBS is set, but it does not point "
                "to a valid CST python_cst_libraries directory:\n"
                f"{settings.cst_python_libs}"
            )

        return installation

    # 2. Explicit CST installation root.
    if settings.cst_root is not None:
        installation = _from_root(settings.cst_root)

        if installation is None:
            raise CSTNotFoundError(
                "CST_ROOT is set, but CST Python libraries "
                "were not found below it:\n"
                f"{settings.cst_root}"
            )

        return installation

    # 3. Standard Windows installation locations.
    installations: list[CSTInstallation] = []

    for root in _standard_install_roots():
        installation = _from_root(root)

        if installation is not None:
            installations.append(installation)

    if installations:
        # CST names contain a year, so descending alphabetical
        # order normally selects the newest installation.
        installations.sort(
            key=lambda item: item.root.name,
            reverse=True,
        )

        return installations[0]

    raise CSTNotFoundError(
        "CST Studio Suite could not be located.\n\n"
        "Set either:\n"
        "  CST_ROOT=<CST installation directory>\n"
        "or:\n"
        "  CST_PYTHON_LIBS=<python_cst_libraries directory>"
    )