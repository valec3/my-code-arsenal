"""Extracted document, compliance finding, audit report, and sync models."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class ExtractedDocument(BaseModel):
    doc_id: str
    file_path: str
    sha256: str
    word_count: int
    headings: list[str] = Field(default_factory=list)
    raw_text: str
    scrubbed_text: str
    pii_redactions: dict[str, int] = Field(default_factory=dict)


class RuleFinding(BaseModel):
    doc_id: str
    rule_id: str
    severity: Literal["error", "warning"]
    title: str
    passed: bool
    detail: str = ""
    remediation: str = ""


class DocumentAuditResult(BaseModel):
    doc_id: str
    title: str
    sha256: str
    changed_since_last_scan: bool
    days_until_review: int
    pii_redactions: dict[str, int] = Field(default_factory=dict)
    findings: list[RuleFinding] = Field(default_factory=list)


class AuditReport(BaseModel):
    workspace: str
    passed: bool
    documents: list[DocumentAuditResult] = Field(default_factory=list)


class CalendarReminderEvent(BaseModel):
    event_id: str
    doc_id: str
    title: str
    description: str
    event_date: date
    timezone: str
    duration_minutes: int = 30


class NotificationEvent(BaseModel):
    kind: Literal["audit_fail", "due_soon", "summary"]
    workspace: str
    title: str
    message: str


class NotionSyncRecord(BaseModel):
    doc_id: str
    action: Literal["created", "updated", "dry-run"]
    page_id: str
    status: str
