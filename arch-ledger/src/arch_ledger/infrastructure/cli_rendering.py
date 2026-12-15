"""Rich rendering helpers for arch-ledger CLI."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from arch_ledger.domain.models import AdrAuditReport, RepoAnalysisReport


def render_repo_report(console: Console, report: RepoAnalysisReport) -> None:
    d = report.delivery
    console.print(
        f"[bold cyan]{report.repo_name}[/bold cyan] ({report.since_days}d) | "
        f"Commits: [bold]{d.total_commits}[/bold] ({d.commits_per_week}/wk) | "
        f"feat: {d.feat_commits} / fix: {d.fix_commits} (fix ratio {d.fix_ratio:.0%}) | "
        f"Median files/commit: {d.median_files_per_commit}"
    )

    if report.hotspots:
        t = Table(title="Top Churn Hotspots")
        t.add_column("File")
        t.add_column("Commits", justify="right")
        t.add_column("+Lines", justify="right")
        t.add_column("-Lines", justify="right")
        for h in report.hotspots[:10]:
            t.add_row(h.path, str(h.commits), str(h.lines_added), str(h.lines_deleted))
        console.print(t)

    if report.temporal_coupling:
        c = Table(title="Temporal Coupling (Files Changing Together)")
        c.add_column("File A")
        c.add_column("File B")
        c.add_column("Shared", justify="right")
        c.add_column("Ratio", justify="right")
        for pair in report.temporal_coupling[:8]:
            c.add_row(
                pair.file_a, pair.file_b, str(pair.shared_commits), f"{pair.coupling_ratio:.0%}"
            )
        console.print(c)

    if report.bus_factor:
        b = Table(title="Bus Factor by Module")
        b.add_column("Module")
        b.add_column("Commits", justify="right")
        b.add_column("Top Author")
        b.add_column("Share", justify="right")
        b.add_column("Risk")
        for entry in report.bus_factor[:10]:
            risk = "[red]AT RISK[/red]" if entry.at_risk else "[green]OK[/green]"
            b.add_row(
                entry.module,
                str(entry.total_commits),
                entry.top_author,
                f"{entry.top_author_share:.0%}",
                risk,
            )
        console.print(b)


def render_adr_audit(console: Console, report: AdrAuditReport) -> None:
    if not report.findings:
        console.print(
            f"[bold green]ADR audit clean ({report.total_adrs} ADRs checked).[/bold green]"
        )
        return
    t = Table(title=f"ADR Audit — {report.directory}")
    t.add_column("Severity")
    t.add_column("File")
    t.add_column("Message")
    for f in report.findings:
        color = "red" if f.severity == "error" else "yellow"
        t.add_row(f"[{color}]{f.severity.upper()}[/{color}]", f.file, f.message)
    console.print(t)
