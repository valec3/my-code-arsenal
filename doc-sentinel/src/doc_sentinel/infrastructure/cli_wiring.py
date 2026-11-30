"""Adapter wiring and Rich table rendering for doc-sentinel CLI."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.table import Table

from doc_sentinel.application.workspace_config import get_env_optional, require_env
from doc_sentinel.domain.audit import AuditReport
from doc_sentinel.domain.specs import NotificationConfig, SentinelSpec
from doc_sentinel.infrastructure.calendar.google_calendar import (
    GoogleCalendarAdapter,
    GoogleCalendarAuthConfig,
)
from doc_sentinel.infrastructure.calendar.ics_calendar import IcsCalendarAdapter
from doc_sentinel.infrastructure.notifiers.stdout_notifier import StdoutNotifier
from doc_sentinel.infrastructure.notifiers.telegram_notifier import TelegramNotifier
from doc_sentinel.infrastructure.notion.notion_registry import NotionRegistryAdapter
from doc_sentinel.ports.interfaces import CalendarPort, NotifierPort, RegistrySyncPort


def build_calendar(workspace_dir: Path, spec: SentinelSpec, ics_only: bool) -> CalendarPort:
    if ics_only or spec.calendar.provider == "ics":
        return IcsCalendarAdapter((workspace_dir / spec.calendar.ics_output_dir).resolve())

    auth = GoogleCalendarAuthConfig(
        calendar_id=get_env_optional(spec.calendar.calendar_id_env, "primary") or "primary",
        service_account_file=get_env_optional("GOOGLE_SERVICE_ACCOUNT_FILE"),
        client_id=get_env_optional("GOOGLE_CLIENT_ID"),
        client_secret=get_env_optional("GOOGLE_CLIENT_SECRET"),
        refresh_token=get_env_optional("GOOGLE_REFRESH_TOKEN"),
    )
    return GoogleCalendarAdapter(auth)


def build_notion(spec: SentinelSpec) -> RegistrySyncPort:
    if not spec.notion.enabled:
        raise RuntimeError("Notion sync is disabled in sentinel.yaml (notion.enabled: false).")
    return NotionRegistryAdapter(
        token=require_env(spec.notion.token_env),
        database_id=require_env(spec.notion.database_id_env),
    )


def build_notifiers(
    spec: SentinelSpec, console: Console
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


def render_audit_table(console: Console, report: AuditReport) -> None:
    table = Table(title=f"Compliance Audit — {report.workspace}")
    table.add_column("Doc ID")
    table.add_column("Rule")
    table.add_column("Severity")
    table.add_column("Status")
    table.add_column("Detail / Remediation")

    for doc in report.documents:
        for f in doc.findings:
            if f.passed:
                continue
            color = "red" if f.severity == "error" else "yellow"
            msg = f"{f.detail} {f.remediation}".strip()
            table.add_row(
                doc.doc_id, f.rule_id, f"[{color}]{f.severity.upper()}[/{color}]", "FAIL", msg
            )

    if table.row_count == 0:
        console.print(
            f"[bold green]Audit passed for '{report.workspace}': "
            "all documents compliant.[/bold green]"
        )
    else:
        console.print(table)
