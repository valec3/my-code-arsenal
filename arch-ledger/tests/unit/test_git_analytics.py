"""Unit tests for pure Git analytics: hotspots, coupling, bus factor, and delivery KPIs."""

from datetime import UTC, datetime

from arch_ledger.domain.git_analytics import (
    compute_bus_factor,
    compute_delivery_metrics,
    compute_hotspots,
    compute_temporal_coupling,
)
from arch_ledger.domain.models import CommitRecord, FileChange


def _commit(sha: str, author: str, subject: str, files: list[str]) -> CommitRecord:
    return CommitRecord(
        sha=sha,
        author=author,
        committed_at=datetime(2026, 12, 1, tzinfo=UTC),
        subject=subject,
        files=[FileChange(path=f, added=10, deleted=2) for f in files],
    )


def test_hotspots_coupling_bus_factor_and_delivery() -> None:
    commits = [
        _commit("1", "alice", "feat(api): add route", ["api/router.py", "api/schema.py"]),
        _commit("2", "alice", "fix(api): handle null", ["api/router.py", "api/schema.py"]),
        _commit("3", "alice", "fix(api): edge case", ["api/router.py", "core/auth.py"]),
        _commit("4", "bob", "feat(core): token check", ["core/auth.py"]),
    ]

    hotspots = compute_hotspots(commits, top_n=5)
    assert hotspots[0].path == "api/router.py"
    assert hotspots[0].commits == 3

    coupling = compute_temporal_coupling(commits, min_shared=2)
    assert len(coupling) == 1
    assert coupling[0].file_a == "api/router.py"
    assert coupling[0].file_b == "api/schema.py"
    assert coupling[0].coupling_ratio == 1.0

    bus = {b.module: b for b in compute_bus_factor(commits)}
    assert bus["api"].at_risk is True
    assert bus["core"].at_risk is False

    delivery = compute_delivery_metrics(commits, window_days=14)
    assert delivery.feat_commits == 2
    assert delivery.fix_commits == 2
    assert delivery.fix_ratio == 0.5
    assert delivery.commits_per_week == 2.0
