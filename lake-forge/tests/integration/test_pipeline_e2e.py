"""End-to-end integration tests for inspect, validate, audit-pii, run, and CLI."""

from __future__ import annotations

import shutil
from pathlib import Path

from typer.testing import CliRunner

from lake_forge.application.inspect_workspace import inspect_workspace
from lake_forge.application.run_workspace import run_workspace
from lake_forge.application.validate_workspace import audit_pii_workspace, validate_workspace
from lake_forge.cli import app
from lake_forge.domain.pipeline import NotificationConfig, SinkConfig
from lake_forge.domain.reports import NotificationEvent
from lake_forge.infrastructure.catalog.markdown_catalog import MarkdownCatalogWriter
from lake_forge.infrastructure.engine.duckdb_runner import DuckDBEngine
from lake_forge.infrastructure.sinks.parquet_sink import ParquetSink
from lake_forge.infrastructure.sources.file_source import FileSource


class _MemoryNotifier:
    def __init__(self) -> None:
        self.events: list[NotificationEvent] = []

    def send(self, event: NotificationEvent) -> None:
        self.events.append(event)


def _setup_workspace(tmp_path: Path) -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    ws_dir = tmp_path / "workspaces" / "demo"
    shutil.copytree(repo_root / "workspaces" / "_template", ws_dir)
    return ws_dir


def test_full_pipeline_end_to_end(tmp_path: Path, monkeypatch) -> None:
    ws_dir = _setup_workspace(tmp_path)
    monkeypatch.setenv("LAKE_FORGE_PII_SALT", "test-salt-123456")

    source = FileSource(ws_dir / "data" / "raw")
    catalog_path = inspect_workspace(ws_dir, source=source, catalog_writer=MarkdownCatalogWriter())
    assert catalog_path.exists()
    assert "ana.perez@example.com" not in catalog_path.read_text(encoding="utf-8")

    report = validate_workspace(ws_dir, require_catalog=True)
    assert report.valid is True
    assert audit_pii_workspace(ws_dir).valid is True

    engine = DuckDBEngine(
        duckdb_path=ws_dir / "data" / "lake.duckdb",
        bronze_dir=ws_dir / "data" / "bronze",
        silver_dir=ws_dir / "data" / "silver",
        gold_dir=ws_dir / "data" / "gold",
    )
    notifier = _MemoryNotifier()
    summary = run_workspace(
        workspace_dir=ws_dir,
        source=source,
        engine=engine,
        sinks=[(SinkConfig(type="parquet", enabled=True, publish_layers=["silver", "gold"]), ParquetSink(ws_dir / "data" / "published"))],
        notifiers=[(NotificationConfig(type="stdout", enabled=True, notify_on=["summary", "quality_breach"]), notifier)],
        dry_run=False,
    )

    assert summary.datasets_processed == ["example_users"]
    assert summary.models_executed == ["gold/example_summary.sql"]
    assert summary.has_quality_breaches is False
    assert (ws_dir / "data" / "published" / "gold" / "gold_users_by_country.parquet").exists()
    assert any(e.kind == "summary" for e in notifier.events)


def test_quality_breach_triggers_notification(tmp_path: Path, monkeypatch) -> None:
    ws_dir = _setup_workspace(tmp_path)
    monkeypatch.setenv("LAKE_FORGE_PII_SALT", "test-salt-123456")

    # Inject duplicate user_id and invalid country_code
    (ws_dir / "data" / "raw" / "example_users.csv").write_text(
        "user_id,email,age,country_code,internal_notes\n"
        "u-1,a@example.com,25,PE,ok\n"
        "u-1,b@example.com,30,ZZ,ok\n",
        encoding="utf-8",
    )

    notifier = _MemoryNotifier()
    summary = run_workspace(
        workspace_dir=ws_dir,
        source=FileSource(ws_dir / "data" / "raw"),
        engine=DuckDBEngine(
            duckdb_path=ws_dir / "data" / "lake.duckdb",
            bronze_dir=ws_dir / "data" / "bronze",
            silver_dir=ws_dir / "data" / "silver",
            gold_dir=ws_dir / "data" / "gold",
        ),
        sinks=[],
        notifiers=[(NotificationConfig(type="stdout", enabled=True, notify_on=["quality_breach"]), notifier)],
        dry_run=False,
    )

    assert summary.has_quality_breaches is True
    assert len(notifier.events) == 1
    assert notifier.events[0].kind == "quality_breach"


def test_cli_validate_and_dry_run(tmp_path: Path, monkeypatch) -> None:
    ws_dir = _setup_workspace(tmp_path)
    monkeypatch.chdir(Path(__file__).resolve().parents[2])
    runner = CliRunner()

    res_val = runner.invoke(app, ["validate", str(ws_dir), "--json"])
    assert res_val.exit_code == 0

    res_dry = runner.invoke(app, ["run", str(ws_dir), "--dry-run", "--json"])
    assert res_dry.exit_code == 0
    assert "example_users" in res_dry.stdout
