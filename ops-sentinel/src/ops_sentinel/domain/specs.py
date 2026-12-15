"""Declarative specs for HTTP/SSL/Backup targets, access rosters, and notifications."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class HttpTarget(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    url: str = Field(min_length=1)
    expected_status: int = 200
    timeout_seconds: float = Field(default=5.0, gt=0)


class SslTarget(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    host: str = Field(min_length=1)
    port: int = 443
    warn_days_before: int = Field(default=21, ge=1)


class BackupTarget(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    path_glob: str = Field(min_length=1)
    max_age_hours: float = Field(default=26.0, gt=0)
    min_size_bytes: int = Field(default=1024, ge=0)


class CmdbConfig(BaseModel):
    enabled: bool = False
    token_env: str = "NOTION_TOKEN"
    database_id_env: str = "NOTION_CMDB_DATABASE_ID"


class NotificationConfig(BaseModel):
    type: Literal["stdout", "telegram", "discord"]
    enabled: bool = True
    bot_token_env: str = "TELEGRAM_BOT_TOKEN"
    chat_id_env: str = "TELEGRAM_CHAT_ID"
    webhook_url_env: str = "DISCORD_WEBHOOK_URL"
    notify_on: list[Literal["critical", "warning", "summary"]] = Field(
        default_factory=lambda: ["critical", "warning"]
    )


class OpsSpec(BaseModel):
    version: int = 1
    workspace: str = Field(min_length=1)
    state_db: str = "./.ops.db"
    access_roster: str = "./access_roster.yaml"
    http_targets: list[HttpTarget] = Field(default_factory=list)
    ssl_targets: list[SslTarget] = Field(default_factory=list)
    backup_targets: list[BackupTarget] = Field(default_factory=list)
    cmdb: CmdbConfig = Field(default_factory=CmdbConfig)
    notifications: list[NotificationConfig] = Field(default_factory=list)


class AccountGrant(BaseModel):
    system: str = Field(min_length=1)
    access_level: Literal["read", "write", "admin"] = "read"
    status: Literal["active", "revoked"] = "active"


class AccessPerson(BaseModel):
    person_id: str = Field(min_length=1)
    role: str = Field(min_length=1)
    employment_status: Literal["active", "offboarded"] = "active"
    last_reviewed: date | None = None
    accounts: list[AccountGrant] = Field(default_factory=list)


class AccessRoster(BaseModel):
    version: int = 1
    review_max_age_days: int = Field(default=90, ge=1)
    people: list[AccessPerson] = Field(default_factory=list)
