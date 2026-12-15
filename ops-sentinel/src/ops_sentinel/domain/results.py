"""Watchdog probe results, access audit findings, and notification models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ProbeResult(BaseModel):
    target_id: str
    kind: Literal["http", "ssl", "backup"]
    name: str
    status: Literal["ok", "warning", "critical"]
    latency_ms: float | None = None
    detail: str = ""


class WatchdogReport(BaseModel):
    workspace: str
    healthy: bool
    results: list[ProbeResult] = Field(default_factory=list)

    @property
    def critical_count(self) -> int:
        return sum(1 for r in self.results if r.status == "critical")

    @property
    def warning_count(self) -> int:
        return sum(1 for r in self.results if r.status == "warning")


class AccessAuditFinding(BaseModel):
    severity: Literal["critical", "warning"]
    person_id: str
    system: str
    message: str


class AccessAuditReport(BaseModel):
    workspace: str
    passed: bool
    findings: list[AccessAuditFinding] = Field(default_factory=list)


class NotificationEvent(BaseModel):
    kind: Literal["critical", "warning", "summary"]
    workspace: str
    title: str
    message: str


class CmdbSyncRecord(BaseModel):
    target_id: str
    action: Literal["created", "updated", "dry-run"]
    page_id: str
    status: str
