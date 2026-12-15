"""Workspace config, access roster, and environment loaders."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

from ops_sentinel.domain.specs import AccessRoster, OpsSpec


def resolve_workspace_path(root_dir: Path, workspace_name_or_path: str) -> Path:
    candidate = Path(workspace_name_or_path)
    if candidate.exists():
        return candidate.resolve()
    return (root_dir / "workspaces" / workspace_name_or_path).resolve()


def load_workspace_env(project_root: Path, workspace_dir: Path) -> None:
    for env_path in (workspace_dir / ".env", project_root / ".env"):
        if env_path.exists():
            load_dotenv(env_path, override=False)


def require_env(var_name: str) -> str:
    value = os.getenv(var_name, "").strip()
    if not value:
        raise RuntimeError(
            f"Missing required environment variable '{var_name}'. Set it in workspace .env."
        )
    return value


def load_ops_spec(workspace_dir: Path) -> OpsSpec:
    spec_path = workspace_dir / "ops.yaml"
    if not spec_path.exists():
        raise FileNotFoundError(f"Missing ops.yaml in {workspace_dir}")
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}
    return OpsSpec.model_validate(raw)


def load_access_roster(workspace_dir: Path, relative_path: str) -> AccessRoster:
    roster_path = (workspace_dir / relative_path).resolve()
    if not roster_path.exists():
        raise FileNotFoundError(f"Missing access roster file: {roster_path}")
    raw = yaml.safe_load(roster_path.read_text(encoding="utf-8")) or {}
    return AccessRoster.model_validate(raw)
