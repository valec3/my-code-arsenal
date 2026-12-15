"""Local backup freshness and minimum-size probe."""

from __future__ import annotations

import glob
from datetime import UTC, datetime
from pathlib import Path

from ops_sentinel.domain.results import ProbeResult
from ops_sentinel.domain.specs import BackupTarget


class BackupProbe:
    def __init__(self, workspace_dir: Path) -> None:
        self._workspace_dir = workspace_dir.resolve()

    def check(self, target: BackupTarget) -> ProbeResult:
        pattern = str(self._workspace_dir / target.path_glob)
        matches = [Path(p) for p in glob.glob(pattern) if Path(p).is_file()]
        if not matches:
            return ProbeResult(
                target_id=target.id,
                kind="backup",
                name=target.name,
                status="critical",
                detail=f"No backup files matched '{target.path_glob}'.",
            )

        latest = max(matches, key=lambda p: p.stat().st_mtime)
        stat = latest.stat()
        age_hours = (datetime.now(tz=UTC).timestamp() - stat.st_mtime) / 3600.0

        if stat.st_size < target.min_size_bytes:
            return ProbeResult(
                target_id=target.id,
                kind="backup",
                name=target.name,
                status="critical",
                detail=(
                    f"{latest.name} too small ({stat.st_size} B < {target.min_size_bytes} B)."
                ),
            )

        if age_hours > target.max_age_hours:
            return ProbeResult(
                target_id=target.id,
                kind="backup",
                name=target.name,
                status="critical",
                detail=f"{latest.name} stale ({age_hours:.1f}h > {target.max_age_hours}h).",
            )

        return ProbeResult(
            target_id=target.id,
            kind="backup",
            name=target.name,
            status="ok",
            detail=f"{latest.name} ({stat.st_size} B, {age_hours:.1f}h old).",
        )
