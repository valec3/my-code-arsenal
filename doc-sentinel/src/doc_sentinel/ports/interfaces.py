"""Hexagonal port interfaces isolating domain/application logic from adapters."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from doc_sentinel.domain.audit import (
    CalendarReminderEvent,
    DocumentAuditResult,
    ExtractedDocument,
    NotificationEvent,
)
from doc_sentinel.domain.specs import DocumentEntry


class DocumentSourcePort(Protocol):
    def extract(self, file_path: Path, doc_id: str) -> ExtractedDocument:
        ...


class StateStorePort(Protocol):
    def get_last_hash(self, doc_id: str) -> str | None:
        ...

    def record_scan(self, doc: ExtractedDocument, passed: bool) -> None:
        ...


class CalendarPort(Protocol):
    def upsert_event(self, event: CalendarReminderEvent) -> str:
        ...


class RegistrySyncPort(Protocol):
    def upsert_document(
        self, entry: DocumentEntry, result: DocumentAuditResult, status: str
    ) -> tuple[str, str]:
        """Upsert a document compliance row and return (action, external_page_id)."""
        ...


class NotifierPort(Protocol):
    def send(self, event: NotificationEvent) -> None:
        ...


class CatalogWriterPort(Protocol):
    def write_catalog(
        self,
        workspace_dir: Path,
        docs: list[ExtractedDocument],
        entries: dict[str, DocumentEntry],
    ) -> Path:
        ...


class KnowledgeIndexPort(Protocol):
    """Future RAG port for semantic indexing over reference regulations."""

    def index_document(self, doc: ExtractedDocument) -> None:
        ...

    def query(self, question: str, top_k: int = 5) -> list[str]:
        ...
