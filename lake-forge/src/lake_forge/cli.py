"""Typer CLI entrypoint for lake-forge."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from lake_forge import __version__
from lake_forge.application.init_workspace import init_workspace
from lake_forge.application.inspect_workspace import inspect_workspace
from lake_forge.application.run_workspace import run_workspace
from lake_forge.application.validate_workspace import audit_pii_workspace, validate_workspace
from lake_forge.application.workspace_config import (
    load_pipeline_spec,
    load_workspace_env,
    resolve_workspace_path,
)
from lake_forge.infrastructure.catalog.markdown_catalog import MarkdownCatalogWriter
from lake_forge.infrastructure.cli_wiring import (
    build_engine,
    build_notifiers,
    build_sinks,
    build_source,
    render_validation_table,
)
from lake_forge.infrastructure.sources.file_source import FileSource

app = typer.Typer(
    name="lake-forge",
    help="Generic, local-first Lakehouse, Data Quality & DPO Privacy CLI.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def version() -> None:
    """Show lake-forge version."""
    typer.echo(f"lake-forge {__version__}")


@app.command()
def init(name: str = typer.Argument(..., help="Workspace name under workspaces/<name>.")) -> None:
    """Create a new isolated workspace from workspaces/_template (idempotent)."""
    try:
        target = init_workspace(Path.cwd(), name)
        console.print(f"[bold green]Workspace ready:[/bold green] {target}")
        console.print(f"Next: copy {target / '.env.example'} to {target / '.env'} and configure it.")
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command()
def inspect(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    tables: str | None = typer.Option(None, "--tables", help="Comma-separated tables to inspect."),
) -> None:
    """Inspect source schema metadata only and write .lake_catalog.md (zero row reads)."""
    root = Path.cwd()
    ws_dir = resolve_workspace_path(root, workspace)
    try:
        load_workspace_env(root, ws_dir)
        spec = load_pipeline_spec(ws_dir)
        table_list = [t.strip() for t in tables.split(",") if t.strip()] if tables else None
        md_path = inspect_workspace(
            workspace_dir=ws_dir,
            source=build_source(ws_dir, spec),
            catalog_writer=MarkdownCatalogWriter(),
            tables=table_list,
        )
        console.print(f"[bold green]Catalog generated:[/bold green] {md_path}")
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Inspect failed:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc


@app.command()
def validate(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
    require_catalog: bool = typer.Option(
        False, "--require-catalog", help="Warn if .lake_catalog.json is missing."
    ),
) -> None:
    """Validate pipeline.yaml, contracts, SQL syntax, and DPO rules offline."""
    ws_dir = resolve_workspace_path(Path.cwd(), workspace)
    report = validate_workspace(ws_dir, require_catalog=require_catalog)
    if as_json:
        typer.echo(report.model_dump_json(indent=2))
    else:
        render_validation_table(console, report)
    if not report.valid:
        raise typer.Exit(code=2)


@app.command("audit-pii")
def audit_pii(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
) -> None:
    """Run DPO privacy audit across contracts, catalog drift, and Gold SQL models."""
    ws_dir = resolve_workspace_path(Path.cwd(), workspace)
    report = audit_pii_workspace(ws_dir)
    if as_json:
        typer.echo(report.model_dump_json(indent=2))
    else:
        render_validation_table(console, report)
    if not report.valid:
        raise typer.Exit(code=3)


@app.command()
def run(
    workspace: str = typer.Argument(..., help="Workspace name or path."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Validate and show execution plan only."),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output."),
) -> None:
    """Run the full ELT + quality + PII anonymization + sink pipeline."""
    root = Path.cwd()
    ws_dir = resolve_workspace_path(root, workspace)
    try:
        spec = load_pipeline_spec(ws_dir)
        if dry_run:
            summary = run_workspace(
                workspace_dir=ws_dir,
                source=FileSource(ws_dir),
                engine=build_engine(ws_dir, spec),
                sinks=[],
                notifiers=[],
                dry_run=True,
            )
        else:
            load_workspace_env(root, ws_dir)
            summary = run_workspace(
                workspace_dir=ws_dir,
                source=build_source(ws_dir, spec),
                engine=build_engine(ws_dir, spec),
                sinks=build_sinks(ws_dir, spec),
                notifiers=build_notifiers(spec, console),
                dry_run=False,
            )

        if as_json:
            typer.echo(summary.model_dump_json(indent=2))
        else:
            label = "Dry-run" if dry_run else "Run"
            console.print(
                f"[bold green]{label} completed:[/bold green] "
                f"{json.dumps(summary.model_dump(), indent=2)}"
            )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Execution error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc
