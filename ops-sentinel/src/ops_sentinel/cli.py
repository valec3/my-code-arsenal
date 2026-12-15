"""Typer CLI entrypoint for ops-sentinel."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import typer
from rich.console import Console

from ops_sentinel import __version__
from ops_sentinel.application.audit_access import audit_access_workspace
from ops_sentinel.application.init_workspace import init_workspace
from ops_sentinel.application.run_watchdog import run_watchdog_workspace
from ops_sentinel.application.sync_cmdb import sync_cmdb_workspace
from ops_sentinel.application.workspace_config import (
    load_ops_spec,
    load_workspace_env,
    resolve_workspace_path,
)
from ops_sentinel.infrastructure.cli_wiring import (
    build_cmdb,
    build_notifiers,
    render_access_table,
    render_watchdog_table,
)
from ops_sentinel.infrastructure.probes.backup_probe import BackupProbe
from ops_sentinel.infrastructure.probes.http_probe import HttpProbe
from ops_sentinel.infrastructure.probes.ssl_probe import SslProbe
from ops_sentinel.infrastructure.storage.sqlite_store import SqliteOpsStore

app = typer.Typer(
    name="ops-sentinel",
    help="Generic IT Operations Control Tower: HTTP/SSL/Backup watchdog and access auditing.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def version() -> None:
    """Show ops-sentinel version."""
    typer.echo(f"ops-sentinel {__version__}")


@app.command()
def init(name: str = typer.Argument(..., help="Workspace name under workspaces/<name>.")) -> None:
    """Create a new isolated workspace from workspaces/_template (idempotent)."""
    try:
        target = init_workspace(Path.cwd(), name)
        console.print(f"[bold green]Workspace ready:[/bold green] {target}")
        console.print(f"Next: copy {target / '.env.example'} to {target / '.env'} for alerts/CMDB.")
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command()
def watchdog(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    notify: bool = typer.Option(False, "--notify", help="Dispatch Telegram/Discord/stdout alerts."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
) -> None:
    """Run HTTP, SSL certificate, and backup freshness probes."""
    root = Path.cwd()
    ws_dir = resolve_workspace_path(root, workspace)
    try:
        spec = load_ops_spec(ws_dir)
        store = SqliteOpsStore((ws_dir / spec.state_db).resolve())
        notifiers = []
        if notify:
            load_workspace_env(root, ws_dir)
            notifiers = build_notifiers(spec, console)

        report = run_watchdog_workspace(
            workspace_dir=ws_dir,
            http_probe=HttpProbe(),
            ssl_probe=SslProbe(),
            backup_probe=BackupProbe(ws_dir),
            state_store=store,
            notifiers=notifiers,
        )
        if as_json:
            typer.echo(report.model_dump_json(indent=2))
        else:
            render_watchdog_table(console, report)
        if not report.healthy:
            raise typer.Exit(code=3)
    except typer.Exit:
        raise
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Watchdog error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command("audit-access")
def audit_access(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
    as_of: str | None = typer.Option(None, "--as-of", help="Reference YYYY-MM-DD date."),
) -> None:
    """Audit access_roster.yaml for offboarded active grants and overdue reviews."""
    ws_dir = resolve_workspace_path(Path.cwd(), workspace)
    try:
        ref_date = date.fromisoformat(as_of) if as_of else None
        report = audit_access_workspace(ws_dir, today=ref_date)
        if as_json:
            typer.echo(report.model_dump_json(indent=2))
        else:
            render_access_table(console, report)
        if not report.passed:
            raise typer.Exit(code=3)
    except typer.Exit:
        raise
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[bold red]Access audit error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command("sync-cmdb")
def sync_cmdb(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview CMDB sync without Notion API."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
) -> None:
    """Run probes and upsert service statuses into Notion CMDB."""
    root = Path.cwd()
    ws_dir = resolve_workspace_path(root, workspace)
    try:
        spec = load_ops_spec(ws_dir)
        cmdb = None
        if not dry_run:
            load_workspace_env(root, ws_dir)
            cmdb = build_cmdb(spec)

        records = sync_cmdb_workspace(
            workspace_dir=ws_dir,
            http_probe=HttpProbe(),
            ssl_probe=SslProbe(),
            backup_probe=BackupProbe(ws_dir),
            cmdb=cmdb,
            dry_run=dry_run,
        )
        if as_json:
            typer.echo(json.dumps([r.model_dump() for r in records], indent=2))
        else:
            for rec in records:
                console.print(
                    f"[cyan]{rec.target_id}[/cyan] -> {rec.status} ({rec.action}: {rec.page_id})"
                )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[bold red]CMDB sync failed:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc
