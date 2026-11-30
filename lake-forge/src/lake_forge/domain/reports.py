"""Catalog schema, audit, execution summary, and notification models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ColumnSchema(BaseModel):
    name: str
    data_type: str
    nullable: bool = True


class TableSchema(BaseModel):
    name: str
    columns: list[ColumnSchema]


class QualityCheckResult(BaseModel):
    dataset: str
    column: str
    check: str
    passed: bool
    failures: int = 0
    detail: str = ""


class AuditFinding(BaseModel):
    severity: Literal["error", "warning"]
    target: str
    message: str


class ValidationReport(BaseModel):
    valid: bool
    findings: list[AuditFinding] = Field(default_factory=list)


class RunSummary(BaseModel):
    workspace: str
    dry_run: bool
    datasets_processed: list[str] = Field(default_factory=list)
    models_executed: list[str] = Field(default_factory=list)
    quality_results: list[QualityCheckResult] = Field(default_factory=list)
    published_tables: dict[str, int] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)

    @property
    def has_quality_breaches(self) -> bool:
        return any(not r.passed for r in self.quality_results)


class NotificationEvent(BaseModel):
    kind: Literal["failure", "quality_breach", "summary"]
    workspace: str
    title: str
    message: str
