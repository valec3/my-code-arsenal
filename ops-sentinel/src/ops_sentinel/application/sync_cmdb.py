"""CMDB synchronization use case."""

from __future__ import annotations

from pathlib import Path

from ops_sentinel.application.run_watchdog import run_watchdog_workspace
from ops_sentinel.application.workspace_config import load_ops_spec
from ops_sentinel.domain.results import CmdbSyncRecord
from ops_sentinel.ports.interfaces import (
    BackupProbePort,
    CmdbSyncPort,
    HttpProbePort,
    SslProbePort,
)


def sync_cmdb_workspace(
    workspace_dir: Path,
    http_probe: HttpProbePort,
    ssl_probe: SslProbePort,
    backup_probe: BackupProbePort,
    cmdb: CmdbSyncPort | None,
    dry_run: bool = False,
) -> list[CmdbSyncRecord]:
    """Run watchdog probes and upsert service statuses into Notion CMDB."""
    spec = load_ops_spec(workspace_dir)
    report = run_watchdog_workspace(
        workspace_dir=workspace_dir,
        http_probe=http_probe,
        ssl_probe=ssl_probe,
        backup_probe=backup_probe,
    )

    records: list[CmdbSyncRecord] = []
    for res in report.results:
        if dry_run:
            records.append(
                CmdbSyncRecord(
                    target_id=res.target_id,
                    action="dry-run",
                    page_id="dry-run",
                    status=res.status,
                )
            )
            continue
        if cmdb is None:
            raise RuntimeError("CmdbSyncPort adapter is required when dry_run=False.")
        action, page_id = cmdb.upsert_service_status(spec.workspace, res)
        records.append(
            CmdbSyncRecord(
                target_id=res.target_id,
                action=action,
                page_id=page_id,
                status=res.status,
            )
        )
    return records
