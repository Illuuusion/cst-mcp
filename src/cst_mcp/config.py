from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    cst_root: Path | None
    cst_python_libs: Path | None
    enable_expert_history: bool


def _env_path(name: str) -> Path | None:
    value = os.getenv(name)
    if not value:
        return None
    return Path(value).expanduser()


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_settings() -> Settings:
    return Settings(
        cst_root=_env_path("CST_ROOT"),
        cst_python_libs=_env_path("CST_PYTHON_LIBS"),
        enable_expert_history=_env_bool("CST_MCP_ENABLE_EXPERT_HISTORY"),
    )
