"""Workspace path, config, and environment loaders."""

from __future__ import annotations

import json
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

from lake_forge.domain.contracts import DataContract
from lake_forge.domain.pipeline import PipelineSpec
from lake_forge.domain.reports import TableSchema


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


def require_env(var_name: str) -> str:
    """Return required environment variable or raise RuntimeError."""
    value = os.getenv(var_name, "").strip()
    if not value:
        raise RuntimeError(
            f"Missing required environment variable '{var_name}'. Set it in workspace .env."
        )
    return value


def load_pipeline_spec(workspace_dir: Path) -> PipelineSpec:
    pipeline_path = workspace_dir / "pipeline.yaml"
    if not pipeline_path.exists():
        raise FileNotFoundError(f"Missing pipeline.yaml in {workspace_dir}")
    raw = yaml.safe_load(pipeline_path.read_text(encoding="utf-8")) or {}
    return PipelineSpec.model_validate(raw)


def load_contract(workspace_dir: Path, relative_path: str) -> DataContract:
    contract_path = (workspace_dir / relative_path).resolve()
    if not contract_path.exists():
        raise FileNotFoundError(f"Missing contract file: {contract_path}")
    raw = yaml.safe_load(contract_path.read_text(encoding="utf-8")) or {}
    return DataContract.model_validate(raw)


def load_catalog_tables(workspace_dir: Path) -> dict[str, TableSchema]:
    catalog_path = workspace_dir / ".lake_catalog.json"
    if not catalog_path.exists():
        return {}
    raw_items = json.loads(catalog_path.read_text(encoding="utf-8"))
    return {t.name.lower(): t for t in (TableSchema.model_validate(item) for item in raw_items)}
