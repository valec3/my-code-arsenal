"""Adapter wiring and Rich table rendering for ops-sentinel CLI."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from ops_sentinel.application.workspace_config import require_env
from ops_sentinel.domain.results import AccessAuditReport, WatchdogReport
from ops_sentinel.domain.specs import NotificationConfig, OpsSpec
from ops_sentinel.infrastructure.notifiers.discord_notifier import DiscordNotifier
from ops_sentinel.infrastructure.notifiers.stdout_notifier import StdoutNotifier
from ops_sentinel.infrastructure.notifiers.telegram_notifier import TelegramNotifier
from ops_sentinel.infrastructure.notion.notion_cmdb import NotionCmdbAdapter
from ops_sentinel.ports.interfaces import CmdbSyncPort, NotifierPort


def build_cmdb(spec: OpsSpec) -> CmdbSyncPort:
    if not spec.cmdb.enabled:
        raise RuntimeError("Notion CMDB sync is disabled in ops.yaml (cmdb.enabled: false).")
    return NotionCmdbAdapter(
        token=require_env(spec.cmdb.token_env),
        database_id=require_env(spec.cmdb.database_id_env),
    )


def build_notifiers(
    spec: OpsSpec, console: Console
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
        elif cfg.type == "discord":
            built.append((cfg, DiscordNotifier(webhook_url=require_env(cfg.webhook_url_env))))
    return built


def render_watchdog_table(console: Console, report: WatchdogReport) -> None:
    table = Table(title=f"Watchdog Report — {report.workspace}")
    table.add_column("Target")
    table.add_column("Kind")
    table.add_column("Status")
    table.add_column("Detail")
    for res in report.results:
        color = {"ok": "green", "warning": "yellow", "critical": "red"}[res.status]
        table.add_row(
            res.target_id, res.kind, f"[{color}]{res.status.upper()}[/{color}]", res.detail
        )
    console.print(table)


def render_access_table(console: Console, report: AccessAuditReport) -> None:
    if not report.findings:
        console.print(f"[bold green]Access audit clean for '{report.workspace}'.[/bold green]")
        return
    table = Table(title=f"Access Audit — {report.workspace}")
    table.add_column("Severity")
    table.add_column("Person")
    table.add_column("System")
    table.add_column("Message")
    for f in report.findings:
        color = "red" if f.severity == "critical" else "yellow"
        table.add_row(
            f"[{color}]{f.severity.upper()}[/{color}]", f.person_id, f.system, f.message
        )
    console.print(table)
