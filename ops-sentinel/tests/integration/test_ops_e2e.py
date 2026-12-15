"""End-to-end integration tests for ops-sentinel watchdog, access audit, and CLI."""

from __future__ import annotations

import shutil
from pathlib import Path

from typer.testing import CliRunner

from ops_sentinel.application.audit_access import audit_access_workspace
from ops_sentinel.application.run_watchdog import run_watchdog_workspace
from ops_sentinel.cli import app
from ops_sentinel.domain.results import ProbeResult
from ops_sentinel.domain.specs import NotificationConfig
from ops_sentinel.infrastructure.storage.sqlite_store import SqliteOpsStore


class _OkProbe:
    def check(self, target) -> ProbeResult:
        return ProbeResult(target_id=target.id, kind="http", name=target.name, status="ok")


class _FailBackupProbe:
    def check(self, target) -> ProbeResult:
        return ProbeResult(
            target_id=target.id,
            kind="backup",
            name=target.name,
            status="critical",
            detail="Missing",
        )


def _setup_workspace(tmp_path: Path) -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    ws_dir = tmp_path / "workspaces" / "demo"
    shutil.copytree(repo_root / "workspaces" / "_template", ws_dir)
    return ws_dir


def test_watchdog_and_sqlite_history_e2e(tmp_path: Path) -> None:
    ws_dir = _setup_workspace(tmp_path)
    store = SqliteOpsStore(ws_dir / ".ops.db")
    events = []

    class _MemNotifier:
        def send(self, event) -> None:
            events.append(event)

    report = run_watchdog_workspace(
        workspace_dir=ws_dir,
        http_probe=_OkProbe(),
        ssl_probe=_OkProbe(),
        backup_probe=_FailBackupProbe(),
        state_store=store,
        notifiers=[
            (NotificationConfig(type="stdout", enabled=True, notify_on=["summary"]), _MemNotifier())
        ],
    )
    assert report.healthy is True
    assert len(report.results) == 2
    assert len(events) == 1
    assert (ws_dir / ".ops.db").exists()


def test_cli_audit_access_and_sync_cmdb_dry_run(tmp_path: Path, monkeypatch) -> None:
    ws_dir = _setup_workspace(tmp_path)
    (ws_dir / "ops.yaml").write_text(
        "version: 1\nworkspace: demo\naccess_roster: ./access_roster.yaml\n"
        "backup_targets:\n  - id: db\n    name: DB\n    path_glob: backups/*.sql\n",
        encoding="utf-8",
    )
    bdir = ws_dir / "backups"
    bdir.mkdir()
    (bdir / "latest.sql").write_bytes(b"x" * 2048)

    monkeypatch.chdir(Path(__file__).resolve().parents[2])
    runner = CliRunner()

    res_access = runner.invoke(app, ["audit-access", str(ws_dir), "--as-of", "2026-12-14"])
    assert res_access.exit_code == 0

    res_cmdb = runner.invoke(app, ["sync-cmdb", str(ws_dir), "--dry-run", "--json"])
    assert res_cmdb.exit_code == 0
    assert "dry-run" in res_cmdb.stdout
    assert audit_access_workspace(ws_dir).passed is True
