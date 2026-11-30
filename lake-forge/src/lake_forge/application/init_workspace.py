"""Workspace initialization from template."""

from __future__ import annotations

import shutil
from pathlib import Path

import yaml


def init_workspace(project_root: Path, name: str) -> Path:
    """Initialize a workspace from workspaces/_template idempotently."""
    clean_name = name.strip()
    if not clean_name or clean_name == "_template" or "/" in clean_name or "\\" in clean_name:
        raise ValueError(f"Invalid workspace name: '{name}'")

    template_dir = project_root / "workspaces" / "_template"
    if not template_dir.exists():
        raise FileNotFoundError(f"Template directory missing: {template_dir}")

    target_dir = project_root / "workspaces" / clean_name
    target_dir.mkdir(parents=True, exist_ok=True)

    for item in template_dir.rglob("*"):
        dest = target_dir / item.relative_to(template_dir)
        if item.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        elif not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dest)

    pipeline_path = target_dir / "pipeline.yaml"
    if pipeline_path.exists():
        raw = yaml.safe_load(pipeline_path.read_text(encoding="utf-8")) or {}
        if raw.get("workspace") == "template":
            raw["workspace"] = clean_name
            pipeline_path.write_text(
                yaml.safe_dump(raw, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )

    return target_dir
