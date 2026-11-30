"""Typer CLI entrypoint for doc-sentinel."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import typer
from rich.console import Console

from doc_sentinel import __version__
from doc_sentinel.application.audit_workspace import audit_workspace
from doc_sentinel.application.init_workspace import init_workspace
from doc_sentinel.application.notify_audit import notify_audit_outcomes
from doc_sentinel.application.scan_workspace import scan_workspace
from doc_sentinel.application.sync_calendar import sync_calendar_workspace
from doc_sentinel.application.sync_notion import sync_notion_workspace
from doc_sentinel.application.workspace_config import (
    load_sentinel_spec,
    load_workspace_env,
    resolve_workspace_path,
)
from doc_sentinel.infrastructure.catalog.markdown_catalog import MarkdownDocCatalogWriter
from doc_sentinel.infrastructure.cli_wiring import (
    build_calendar,
    build_notifiers,
    build_notion,
    render_audit_table,
)
from doc_sentinel.infrastructure.parsers.local_document_source import LocalDocumentSource
from doc_sentinel.infrastructure.storage.sqlite_store import SqliteDocumentStore

app = typer.Typer(
    name="doc-sentinel",
    help="Generic Document Governance, Compliance & DPO Auditor.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def version() -> None:
    """Show doc-sentinel version."""
    typer.echo(f"doc-sentinel {__version__}")


@app.command()
def init(name: str = typer.Argument(..., help="Workspace name under workspaces/<name>.")) -> None:
    """Create a new isolated workspace from workspaces/_template (idempotent)."""
    try:
        target = init_workspace(Path.cwd(), name)
        console.print(f"[bold green]Workspace ready:[/bold green] {target}")
        console.print(
            f"Next: copy {target / '.env.example'} to {target / '.env'} for integrations."
        )
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command()
def scan(workspace: str = typer.Argument(..., help="Workspace name or path.")) -> None:
    """Extract PDF/DOCX/MD text, scrub PII, and write .doc_catalog.md/.json."""
    ws_dir = resolve_workspace_path(Path.cwd(), workspace)
    try:
        md_path = scan_workspace(ws_dir, LocalDocumentSource(), MarkdownDocCatalogWriter())
        console.print(f"[bold green]Scrubbed catalog generated:[/bold green] {md_path}")
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[bold red]Scan failed:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command()
def audit(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
    as_of: str | None = typer.Option(None, "--as-of", help="Reference YYYY-MM-DD date."),
    notify: bool = typer.Option(False, "--notify", help="Dispatch configured alerts."),
) -> None:
    """Audit all registered documents against declarative YAML rulesets offline."""
    root = Path.cwd()
    ws_dir = resolve_workspace_path(root, workspace)
    try:
        spec = load_sentinel_spec(ws_dir)
        ref_date = date.fromisoformat(as_of) if as_of else None
        store = SqliteDocumentStore((ws_dir / spec.state_db).resolve())
        report = audit_workspace(ws_dir, LocalDocumentSource(), store, today=ref_date)

        if notify:
            load_workspace_env(root, ws_dir)
            notify_audit_outcomes(spec, report, build_notifiers(spec, console))

        if as_json:
            typer.echo(report.model_dump_json(indent=2))
        else:
            render_audit_table(console, report)
        if not report.passed:
            raise typer.Exit(code=3)
    except typer.Exit:
        raise
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Audit error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command("sync-calendar")
def sync_calendar(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show planned events without API calls."),
    ics_only: bool = typer.Option(False, "--ics-only", help="Export local .ics files instead."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
) -> None:
    """Create or update review reminders in Google Calendar (or local .ics files)."""
    root = Path.cwd()
    ws_dir = resolve_workspace_path(root, workspace)
    try:
        spec = load_sentinel_spec(ws_dir)
        if dry_run:
            results = sync_calendar_workspace(ws_dir, calendar=None, dry_run=True)
        else:
            load_workspace_env(root, ws_dir)
            cal = build_calendar(ws_dir, spec, ics_only=ics_only)
            results = sync_calendar_workspace(ws_dir, calendar=cal, dry_run=False)

        if as_json:
            payload = [
                {
                    "event_id": ev.event_id,
                    "doc_id": ev.doc_id,
                    "date": ev.event_date.isoformat(),
                    "title": ev.title,
                    "target": target_id,
                }
                for ev, target_id in results
            ]
            typer.echo(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            for ev, target_id in results:
                console.print(
                    f"[green]{ev.event_date.isoformat()}[/green] {ev.title} -> {target_id}"
                )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Calendar sync failed:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command("sync-notion")
def sync_notion(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Compute sync plan without API calls."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
    as_of: str | None = typer.Option(None, "--as-of", help="Reference YYYY-MM-DD date."),
) -> None:
    """Audit documents and upsert compliance matrix rows into a Notion database."""
    root = Path.cwd()
    ws_dir = resolve_workspace_path(root, workspace)
    try:
        spec = load_sentinel_spec(ws_dir)
        ref_date = date.fromisoformat(as_of) if as_of else None
        store = SqliteDocumentStore((ws_dir / spec.state_db).resolve())
        notion = None
        if not dry_run:
            load_workspace_env(root, ws_dir)
            notion = build_notion(spec)

        records = sync_notion_workspace(
            ws_dir, LocalDocumentSource(), store, notion, dry_run=dry_run, today=ref_date
        )
        if as_json:
            typer.echo(json.dumps([r.model_dump() for r in records], indent=2))
        else:
            for rec in records:
                console.print(
                    f"[cyan]{rec.doc_id}[/cyan] -> {rec.status} ({rec.action}: {rec.page_id})"
                )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Notion sync failed:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc
