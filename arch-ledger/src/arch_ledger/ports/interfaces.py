"""Hexagonal port interfaces for arch-ledger."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from arch_ledger.domain.models import CommitRecord, RepoAnalysisReport


class GitSourcePort(Protocol):
    def fetch_commits(self, repo_path: Path, since_days: int) -> list[CommitRecord]:
        ...


class MetricsStorePort(Protocol):
    def save_report(self, report: RepoAnalysisReport) -> None:
        ...
