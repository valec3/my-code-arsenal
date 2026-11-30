"""Adapter wiring and terminal rendering helpers for lake-forge CLI."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.table import Table

from lake_forge.application.workspace_config import require_env
from lake_forge.domain.pipeline import NotificationConfig, PipelineSpec, SinkConfig
from lake_forge.domain.reports import ValidationReport
from lake_forge.infrastructure.engine.duckdb_runner import DuckDBEngine
from lake_forge.infrastructure.notifiers.stdout_notifier import StdoutNotifier
from lake_forge.infrastructure.notifiers.telegram_notifier import TelegramNotifier
from lake_forge.infrastructure.sinks.parquet_sink import ParquetSink
from lake_forge.infrastructure.sinks.postgres_sink import PostgresSink
from lake_forge.infrastructure.sources.file_source import FileSource
from lake_forge.infrastructure.sources.mariadb_source import MariaDBConnectionConfig, MariaDBSource
from lake_forge.ports.interfaces import NotifierPort, SinkPort, SourcePort


def build_source(workspace_dir: Path, spec: PipelineSpec) -> SourcePort:
    if spec.source.type == "file":
        return FileSource(base_path=(workspace_dir / spec.source.base_path).resolve())
    if spec.source.type == "mariadb":
        return MariaDBSource(
            MariaDBConnectionConfig(
                host=require_env(spec.source.host_env),
                port=int(require_env(spec.source.port_env)),
                user=require_env(spec.source.user_env),
                password=require_env(spec.source.password_env),
                database=require_env(spec.source.database_env),
            )
        )
    raise ValueError(f"Unsupported source type: {spec.source.type}")


def build_engine(workspace_dir: Path, spec: PipelineSpec) -> DuckDBEngine:
    return DuckDBEngine(
        duckdb_path=(workspace_dir / spec.engine.duckdb_path).resolve(),
        bronze_dir=(workspace_dir / spec.engine.bronze_dir).resolve(),
        silver_dir=(workspace_dir / spec.engine.silver_dir).resolve(),
        gold_dir=(workspace_dir / spec.engine.gold_dir).resolve(),
    )


def build_sinks(workspace_dir: Path, spec: PipelineSpec) -> list[tuple[SinkConfig, SinkPort]]:
    built: list[tuple[SinkConfig, SinkPort]] = []
    for cfg in spec.sinks:
        if not cfg.enabled:
            continue
        if cfg.type == "parquet":
            built.append((cfg, ParquetSink((workspace_dir / "data" / "published").resolve())))
        elif cfg.type == "postgres":
            built.append((cfg, PostgresSink(dsn=require_env(cfg.url_env), schema=cfg.schema_name)))
    return built


def build_notifiers(
    spec: PipelineSpec, console: Console
) -> list[tuple[NotificationConfig, NotifierPort]]:
    built: list[tuple[NotificationConfig, NotifierPort]] = []
    for cfg in spec.notifications:
        if not cfg.enabled:
            continue
        if cfg.type == "stdout":
            built.append((cfg, StdoutNotifier(console=console)))
        elif cfg.type == "telegram":
            built.append(
                (
                    cfg,
                    TelegramNotifier(
                        bot_token=require_env(cfg.bot_token_env),
                        chat_id=require_env(cfg.chat_id_env),
                    ),
                )
            )
    return built


def render_validation_table(console: Console, report: ValidationReport) -> None:
    if not report.findings:
        console.print("[bold green]Validation clean: zero errors or warnings.[/bold green]")
        return

    table = Table(title="Validation & DPO Audit Report")
    table.add_column("Severity")
    table.add_column("Target")
    table.add_column("Message")
    for finding in report.findings:
        color = "red" if finding.severity == "error" else "yellow"
        table.add_row(f"[{color}]{finding.severity.upper()}[/{color}]", finding.target, finding.message)
    console.print(table)
