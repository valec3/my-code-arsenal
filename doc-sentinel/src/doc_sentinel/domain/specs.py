"""Declarative workspace, calendar, Notion, notification, and ruleset models."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class DocumentEntry(BaseModel):
    doc_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    file: str = Field(min_length=1)
    category: str = Field(min_length=1)
    owner: str = Field(min_length=1)
    ruleset: str = Field(min_length=1)
    review_due: date
    remind_days_before: list[int] = Field(default_factory=lambda: [30, 7])

    @model_validator(mode="after")
    def validate_reminders(self) -> DocumentEntry:
        if any(d < 0 for d in self.remind_days_before):
            raise ValueError("remind_days_before values must be >= 0.")
        return self


class CalendarConfig(BaseModel):
    provider: Literal["google_calendar", "ics"] = "google_calendar"
    calendar_id_env: str = "GOOGLE_CALENDAR_ID"
    ics_output_dir: str = "./calendar_exports"
    timezone: str = "America/Lima"
    default_duration_minutes: int = Field(default=30, ge=5, le=480)


class NotionConfig(BaseModel):
    enabled: bool = False
    token_env: str = "NOTION_TOKEN"
    database_id_env: str = "NOTION_DATABASE_ID"


class NotificationConfig(BaseModel):
    type: Literal["stdout", "telegram"]
    enabled: bool = True
    bot_token_env: str = "TELEGRAM_BOT_TOKEN"
    chat_id_env: str = "TELEGRAM_CHAT_ID"
    notify_on: list[Literal["audit_fail", "due_soon", "summary"]] = Field(
        default_factory=lambda: ["audit_fail", "due_soon"]
    )


class SentinelSpec(BaseModel):
    version: int = 1
    workspace: str = Field(min_length=1)
    documents_dir: str = "./documents"
    state_db: str = "./.sentinel.db"
    registry: list[DocumentEntry] = Field(min_length=1)
    calendar: CalendarConfig = Field(default_factory=CalendarConfig)
    notion: NotionConfig = Field(default_factory=NotionConfig)
    notifications: list[NotificationConfig] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_doc_ids(self) -> SentinelSpec:
        seen: set[str] = set()
        for entry in self.registry:
            key = entry.doc_id.lower()
            if key in seen:
                raise ValueError(f"Duplicate doc_id '{entry.doc_id}' in sentinel.yaml.")
            seen.add(key)
        return self


class ComplianceRule(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    severity: Literal["error", "warning"] = "error"
    check_type: Literal["any_pattern", "all_patterns", "forbidden_pattern", "min_words"]
    patterns: list[str] = Field(default_factory=list)
    min_words: int | None = None
    remediation: str = ""

    @model_validator(mode="after")
    def validate_rule_params(self) -> ComplianceRule:
        if self.check_type == "min_words":
            if self.min_words is None or self.min_words <= 0:
                raise ValueError("check_type 'min_words' requires positive 'min_words'.")
        elif not self.patterns:
            raise ValueError(f"check_type '{self.check_type}' requires non-empty 'patterns'.")
        return self


class RulePack(BaseModel):
    version: int = 1
    name: str = Field(min_length=1)
    description: str = ""
    rules: list[ComplianceRule] = Field(min_length=1)
