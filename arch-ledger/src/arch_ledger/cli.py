"""Typer CLI entrypoint for arch-ledger."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import typer
from rich.console import Console

from arch_ledger import __version__
from arch_ledger.application.adr_service import audit_adrs, create_adr
from arch_ledger.application.analyze_repo import analyze_repository
from arch_ledger.infrastructure.cli_rendering import render_adr_audit, render_repo_report
from arch_ledger.infrastructure.git.git_cli_source import GitCliSource
from arch_ledger.infrastructure.storage.duckdb_store import DuckDBMetricsStore

app = typer.Typer(
    name="arch-ledger",
    help="Evidence-based Git mining, ADR governance with DPO impact, and delivery metrics.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def version() -> None:
    """Show arch-ledger version."""
    typer.echo(f"arch-ledger {__version__}")


@app.command()
def analyze(
    repo_path: str = typer.Argument(".", help="Path to a local Git repository."),
    days: int = typer.Option(90, "--days", help="Lookback window in days."),
    top: int = typer.Option(15, "--top", help="Top N hotspots and coupling pairs."),
    save_db: str | None = typer.Option(None, "--save-db", help="Optional DuckDB path to persist."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
) -> None:
    """Analyze Git history for hotspots, temporal coupling, bus factor, and delivery cadence."""
    try:
        store = DuckDBMetricsStore(Path(save_db)) if save_db else None
        report = analyze_repository(
            repo_path=Path(repo_path),
            git_source=GitCliSource(),
            since_days=days,
            top_n=top,
            metrics_store=store,
        )
        if as_json:
            typer.echo(report.model_dump_json(indent=2))
        else:
            render_repo_report(console, report)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Analysis error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command("adr-new")
def adr_new(
    adr_dir: str = typer.Argument(..., help="Directory storing ADR Markdown files."),
    title: str = typer.Argument(..., help="Short architectural decision title."),
    owner: str = typer.Option("Tech Lead", "--owner", help="Decision owner."),
    dpo_impact: str = typer.Option("low", "--dpo-impact", help="none | low | medium | high."),
) -> None:
    """Create a numbered ADR Markdown file with mandatory DPO privacy impact section."""
    try:
        created = create_adr(Path(adr_dir), title=title, owner=owner, dpo_impact=dpo_impact)
        console.print(f"[bold green]ADR created:[/bold green] {created}")
    except (OSError, ValueError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command("adr-audit")
def adr_audit(
    adr_dir: str = typer.Argument(..., help="Directory storing ADR Markdown files."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
    as_of: str | None = typer.Option(None, "--as-of", help="Reference YYYY-MM-DD date."),
) -> None:
    """Validate ADR frontmatter, required sections (including DPO), and stale Proposed drafts."""
    ref_date = date.fromisoformat(as_of) if as_of else None
    report = audit_adrs(Path(adr_dir), today=ref_date)
    if as_json:
        typer.echo(report.model_dump_json(indent=2))
    else:
        render_adr_audit(console, report)
    if not report.passed:
        raise typer.Exit(code=3)
