"""Pure Git analytics: hotspots, temporal coupling, bus factor, and delivery metrics."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import median

from arch_ledger.domain.models import (
    BusFactorEntry,
    CommitRecord,
    CouplingPair,
    DeliveryMetrics,
    FileHotspot,
)

_FEAT_RE = re.compile(r"^feat(\(.+\))?!?:", re.IGNORECASE)
_FIX_RE = re.compile(r"^fix(\(.+\))?!?:", re.IGNORECASE)


def compute_hotspots(commits: list[CommitRecord], top_n: int = 15) -> list[FileHotspot]:
    """Rank files by commit frequency and churn volume."""
    counts: Counter[str] = Counter()
    added: Counter[str] = Counter()
    deleted: Counter[str] = Counter()

    for commit in commits:
        for fc in commit.files:
            counts[fc.path] += 1
            added[fc.path] += fc.added
            deleted[fc.path] += fc.deleted

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], -(added[kv[0]] + deleted[kv[0]])))
    return [
        FileHotspot(path=p, commits=c, lines_added=added[p], lines_deleted=deleted[p])
        for p, c in ranked[:top_n]
    ]


def compute_temporal_coupling(
    commits: list[CommitRecord],
    min_shared: int = 2,
    max_files_per_commit: int = 50,
    top_n: int = 15,
) -> list[CouplingPair]:
    """Find pairs of files that change together across commits, ignoring bulk reformats."""
    file_counts: Counter[str] = Counter()
    pair_counts: Counter[tuple[str, str]] = Counter()

    for commit in commits:
        unique_paths = sorted({fc.path for fc in commit.files})
        if len(unique_paths) < 2 or len(unique_paths) > max_files_per_commit:
            continue
        for p in unique_paths:
            file_counts[p] += 1
        for a, b in combinations(unique_paths, 2):
            pair_counts[(a, b)] += 1

    pairs: list[CouplingPair] = []
    for (a, b), shared in pair_counts.items():
        if shared < min_shared:
            continue
        denom = min(file_counts[a], file_counts[b])
        ratio = round(shared / denom, 2) if denom else 0.0
        pairs.append(CouplingPair(file_a=a, file_b=b, shared_commits=shared, coupling_ratio=ratio))

    pairs.sort(key=lambda item: (-item.shared_commits, -item.coupling_ratio))
    return pairs[:top_n]


def compute_bus_factor(
    commits: list[CommitRecord],
    risk_threshold: float = 0.8,
) -> list[BusFactorEntry]:
    """Measure author concentration per top-level module directory."""
    module_authors: dict[str, Counter[str]] = defaultdict(Counter)

    for commit in commits:
        touched_modules = {
            Path(fc.path).parts[0] if len(Path(fc.path).parts) > 1 else "(root)"
            for fc in commit.files
        }
        for mod in touched_modules:
            module_authors[mod][commit.author] += 1

    entries: list[BusFactorEntry] = []
    for mod, author_counts in sorted(module_authors.items()):
        total = sum(author_counts.values())
        top_author, top_count = author_counts.most_common(1)[0]
        share = round(top_count / total, 2)
        entries.append(
            BusFactorEntry(
                module=mod,
                total_commits=total,
                top_author=top_author,
                top_author_share=share,
                at_risk=(total >= 3 and share >= risk_threshold),
            )
        )

    entries.sort(key=lambda e: (-e.total_commits, -e.top_author_share))
    return entries


def compute_delivery_metrics(commits: list[CommitRecord], window_days: int) -> DeliveryMetrics:
    """Compute delivery cadence and Conventional Commit feat/fix ratios."""
    total = len(commits)
    weeks = max(window_days / 7.0, 1.0)
    feat_count = sum(1 for c in commits if _FEAT_RE.match(c.subject.strip()))
    fix_count = sum(1 for c in commits if _FIX_RE.match(c.subject.strip()))
    med_files = float(median([len(c.files) for c in commits])) if commits else 0.0

    return DeliveryMetrics(
        total_commits=total,
        window_days=window_days,
        commits_per_week=round(total / weeks, 2),
        feat_commits=feat_count,
        fix_commits=fix_count,
        fix_ratio=round(fix_count / total, 2) if total else 0.0,
        median_files_per_commit=round(med_files, 1),
    )
