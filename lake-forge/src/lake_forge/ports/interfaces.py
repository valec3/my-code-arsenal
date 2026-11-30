"""Hexagonal port interfaces isolating domain/application logic from adapters."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

import pyarrow as pa

from lake_forge.domain.reports import NotificationEvent, TableSchema


class SourcePort(Protocol):
    def inspect_schema(self, tables: list[str] | None = None) -> list[TableSchema]:
        ...

    def extract_table(self, table_name: str, columns: list[str] | None = None) -> pa.Table:
        ...


class SinkPort(Protocol):
    def publish(self, table_name: str, layer: str, data: pa.Table) -> int:
        ...


class NotifierPort(Protocol):
    def send(self, event: NotificationEvent) -> None:
        ...


class CatalogWriterPort(Protocol):
    def write_catalog(self, workspace_dir: Path, tables: list[TableSchema]) -> Path:
        ...
