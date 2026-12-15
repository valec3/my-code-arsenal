"""Repository Git analysis use case."""

from __future__ import annotations

from pathlib import Path

from arch_ledger.domain.git_analytics import (
    compute_bus_factor,
    compute_delivery_metrics,
    compute_hotspots,
    compute_temporal_coupling,
)
from arch_ledger.domain.models import RepoAnalysisReport
from arch_ledger.ports.interfaces import GitSourcePort, MetricsStorePort


def analyze_repository(
    repo_path: Path,
    git_source: GitSourcePort,
    since_days: int = 90,
    top_n: int = 15,
    metrics_store: MetricsStorePort | None = None,
) -> RepoAnalysisReport:
    """Mine Git history and compute hotspots, coupling, bus factor, and delivery KPIs."""
    resolved = repo_path.resolve()
    commits = git_source.fetch_commits(resolved, since_days=since_days)

    report = RepoAnalysisReport(
        repo_name=resolved.name,
        since_days=since_days,
        delivery=compute_delivery_metrics(commits, window_days=since_days),
        hotspots=compute_hotspots(commits, top_n=top_n),
        temporal_coupling=compute_temporal_coupling(commits, top_n=top_n),
        bus_factor=compute_bus_factor(commits),
    )

    if metrics_store is not None:
        metrics_store.save_report(report)

    return report
