"""Access roster audit use case."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from ops_sentinel.application.workspace_config import load_access_roster, load_ops_spec
from ops_sentinel.domain.access_auditor import evaluate_access_roster
from ops_sentinel.domain.results import AccessAuditReport


def audit_access_workspace(
    workspace_dir: Path,
    today: date | None = None,
) -> AccessAuditReport:
    """Audit employment_status vs active grants and review deadlines offline."""
    spec = load_ops_spec(workspace_dir)
    roster = load_access_roster(workspace_dir, spec.access_roster)
    return evaluate_access_roster(workspace=spec.workspace, roster=roster, today=today)
