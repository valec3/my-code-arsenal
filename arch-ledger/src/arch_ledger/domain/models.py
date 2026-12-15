"""Pure domain models for Git mining, delivery metrics, and ADR governance."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class FileChange(BaseModel):
    path: str
    added: int = 0
    deleted: int = 0


class CommitRecord(BaseModel):
    sha: str
    author: str
    committed_at: datetime
    subject: str
    files: list[FileChange] = Field(default_factory=list)


class FileHotspot(BaseModel):
    path: str
    commits: int
    lines_added: int
    lines_deleted: int


class CouplingPair(BaseModel):
    file_a: str
    file_b: str
    shared_commits: int
    coupling_ratio: float


class BusFactorEntry(BaseModel):
    module: str
    total_commits: int
    top_author: str
    top_author_share: float
    at_risk: bool


class DeliveryMetrics(BaseModel):
    total_commits: int
    window_days: int
    commits_per_week: float
    feat_commits: int
    fix_commits: int
    fix_ratio: float
    median_files_per_commit: float


class RepoAnalysisReport(BaseModel):
    repo_name: str
    since_days: int
    delivery: DeliveryMetrics
    hotspots: list[FileHotspot] = Field(default_factory=list)
    temporal_coupling: list[CouplingPair] = Field(default_factory=list)
    bus_factor: list[BusFactorEntry] = Field(default_factory=list)


class AdrMeta(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    status: Literal["Proposed", "Accepted", "Deprecated", "Superseded"]
    date: date
    owners: list[str] = Field(min_length=1)
    dpo_impact: Literal["none", "low", "medium", "high"]


class AdrAuditFinding(BaseModel):
    file: str
    severity: Literal["error", "warning"]
    message: str


class AdrAuditReport(BaseModel):
    directory: str
    total_adrs: int
    passed: bool
    findings: list[AdrAuditFinding] = Field(default_factory=list)
