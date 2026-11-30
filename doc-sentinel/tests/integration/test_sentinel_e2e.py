"""End-to-end integration tests for scan, audit, sync-calendar, and Typer CLI."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

from typer.testing import CliRunner

from doc_sentinel.application.audit_workspace import audit_workspace
from doc_sentinel.application.scan_workspace import scan_workspace
from doc_sentinel.application.sync_calendar import sync_calendar_workspace
from doc_sentinel.cli import app
from doc_sentinel.infrastructure.calendar.ics_calendar import IcsCalendarAdapter
from doc_sentinel.infrastructure.catalog.markdown_catalog import MarkdownDocCatalogWriter
from doc_sentinel.infrastructure.parsers.local_document_source import LocalDocumentSource
from doc_sentinel.infrastructure.storage.sqlite_store import SqliteDocumentStore


def _setup_workspace(tmp_path: Path) -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    ws_dir = tmp_path / "workspaces" / "demo"
    shutil.copytree(repo_root / "workspaces" / "_template", ws_dir)
    return ws_dir


def test_scan_audit_and_ics_calendar_e2e(tmp_path: Path) -> None:
    ws_dir = _setup_workspace(tmp_path)
    source = LocalDocumentSource()
    store = SqliteDocumentStore(ws_dir / ".sentinel.db")

    catalog_path = scan_workspace(ws_dir, source=source, catalog_writer=MarkdownDocCatalogWriter())
    assert catalog_path.exists()
    catalog_text = catalog_path.read_text(encoding="utf-8")
    assert "privacy@example.com" not in catalog_text
    assert "[REDACTED_EMAIL]" in catalog_text

    report = audit_workspace(ws_dir, source=source, state_store=store, today=date(2026, 11, 28))
    assert report.passed is True
    assert report.documents[0].changed_since_last_scan is True

    # Second scan with no edits reports changed_since_last_scan == False
    report2 = audit_workspace(ws_dir, source=source, state_store=store, today=date(2026, 11, 28))
    assert report2.documents[0].changed_since_last_scan is False

    synced = sync_calendar_workspace(
        ws_dir,
        calendar=IcsCalendarAdapter(ws_dir / "calendar_exports"),
        dry_run=False,
    )
    assert len(synced) == 3
    assert Path(synced[0][1]).exists()


def test_cli_audit_fails_with_exit_3_on_missing_clause(tmp_path: Path, monkeypatch) -> None:
    ws_dir = _setup_workspace(tmp_path)
    (ws_dir / "documents" / "privacy_policy.md").write_text(
        "# Incomplete Policy\n\n[TODO] fill later.",
        encoding="utf-8",
    )
    monkeypatch.chdir(Path(__file__).resolve().parents[2])
    runner = CliRunner()

    res_audit = runner.invoke(app, ["audit", str(ws_dir), "--as-of", "2026-11-28"])
    assert res_audit.exit_code == 3

    res_cal = runner.invoke(app, ["sync-calendar", str(ws_dir), "--dry-run", "--json"])
    assert res_cal.exit_code == 0
    assert "ds" in res_cal.stdout

    res_notion = runner.invoke(app, ["sync-notion", str(ws_dir), "--dry-run", "--json"])
    assert res_notion.exit_code == 0
    assert "Non-Compliant" in res_notion.stdout
