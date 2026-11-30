"""Workspace configuration, ruleset, and environment loaders."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

from doc_sentinel.domain.specs import RulePack, SentinelSpec


def resolve_workspace_path(root_dir: Path, workspace_name_or_path: str) -> Path:
    """Resolve an explicit workspace directory or workspaces/<name>."""
    candidate = Path(workspace_name_or_path)
    if candidate.exists():
        return candidate.resolve()
    return (root_dir / "workspaces" / workspace_name_or_path).resolve()


def load_workspace_env(project_root: Path, workspace_dir: Path) -> None:
    """Load workspace .env first, then fallback to project root .env."""
    for env_path in (workspace_dir / ".env", project_root / ".env"):
        if env_path.exists():
            load_dotenv(env_path, override=False)


def get_env_optional(var_name: str, default: str = "") -> str:
    return os.getenv(var_name, default).strip()


def require_env(var_name: str) -> str:
    value = os.getenv(var_name, "").strip()
    if not value:
        raise RuntimeError(
            f"Missing required environment variable '{var_name}'. Set it in workspace .env."
        )
    return value


def load_sentinel_spec(workspace_dir: Path) -> SentinelSpec:
    spec_path = workspace_dir / "sentinel.yaml"
    if not spec_path.exists():
        raise FileNotFoundError(f"Missing sentinel.yaml in {workspace_dir}")
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}
    return SentinelSpec.model_validate(raw)


def load_rule_pack(workspace_dir: Path, relative_path: str) -> RulePack:
    rule_path = (workspace_dir / relative_path).resolve()
    if not rule_path.exists():
        raise FileNotFoundError(f"Missing ruleset file: {rule_path}")
    raw = yaml.safe_load(rule_path.read_text(encoding="utf-8")) or {}
    return RulePack.model_validate(raw)
