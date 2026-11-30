"""Declarative pipeline specification models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SourceConfig(BaseModel):
    type: Literal["file", "mariadb"]
    base_path: str = "./data/raw"
    host_env: str = "MARIADB_HOST"
    port_env: str = "MARIADB_PORT"
    user_env: str = "MARIADB_USER"
    password_env: str = "MARIADB_PASSWORD"
    database_env: str = "MARIADB_DATABASE"


class DatasetEntry(BaseModel):
    name: str = Field(min_length=1)
    source_table: str = Field(min_length=1)
    contract: str = Field(min_length=1)


class EngineConfig(BaseModel):
    duckdb_path: str = "./data/lake.duckdb"
    bronze_dir: str = "./data/bronze"
    silver_dir: str = "./data/silver"
    gold_dir: str = "./data/gold"
    pii_salt_env: str = "LAKE_FORGE_PII_SALT"


class ModelsConfig(BaseModel):
    silver_dir: str = "./models/silver"
    gold_dir: str = "./models/gold"


class SinkConfig(BaseModel):
    type: Literal["parquet", "postgres"]
    enabled: bool = True
    url_env: str = "POSTGRES_SINK_URL"
    schema_name: str = Field(default="analytics", alias="schema")
    publish_layers: list[Literal["silver", "gold"]] = Field(default_factory=lambda: ["gold"])

    model_config = {"populate_by_name": True}


class NotificationConfig(BaseModel):
    type: Literal["stdout", "telegram"]
    enabled: bool = True
    bot_token_env: str = "TELEGRAM_BOT_TOKEN"
    chat_id_env: str = "TELEGRAM_CHAT_ID"
    notify_on: list[Literal["failure", "quality_breach", "summary"]] = Field(
        default_factory=lambda: ["failure", "quality_breach"]
    )


class PipelineSpec(BaseModel):
    version: int = 1
    workspace: str = Field(min_length=1)
    source: SourceConfig
    datasets: list[DatasetEntry] = Field(min_length=1)
    engine: EngineConfig = Field(default_factory=EngineConfig)
    models: ModelsConfig = Field(default_factory=ModelsConfig)
    sinks: list[SinkConfig] = Field(default_factory=list)
    notifications: list[NotificationConfig] = Field(default_factory=list)
