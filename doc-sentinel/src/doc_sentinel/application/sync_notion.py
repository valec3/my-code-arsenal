"""Notion registry synchronization use case."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from doc_sentinel.application.audit_workspace import audit_workspace
from doc_sentinel.application.workspace_config import load_sentinel_spec
from doc_sentinel.domain.audit import DocumentAuditResult, NotionSyncRecord
from doc_sentinel.ports.interfaces import DocumentSourcePort, RegistrySyncPort, StateStorePort


def derive_compliance_status(result: DocumentAuditResult) -> str:
    """Map rule findings and deadline proximity to a single status label."""
    has_error = any(not f.passed and f.severity == "error" for f in result.findings)
    if has_error:
        return "Non-Compliant"
    has_warning = any(not f.passed and f.severity == "warning" for f in result.findings)
    if has_warning:
        return "Due Soon"
    return "Compliant"


def sync_notion_workspace(
    workspace_dir: Path,
    source: DocumentSourcePort,
    state_store: StateStorePort,
    registry_sync: RegistrySyncPort | None,
    dry_run: bool = False,
    today: date | None = None,
) -> list[NotionSyncRecord]:
    """Audit workspace documents and sync status rows idempotently to Notion."""
    spec = load_sentinel_spec(workspace_dir)
    report = audit_workspace(workspace_dir, source=source, state_store=state_store, today=today)
    entries_by_id = {e.doc_id: e for e in spec.registry}

    records: list[NotionSyncRecord] = []
    for doc_res in report.documents:
        status = derive_compliance_status(doc_res)
        if dry_run:
            records.append(
                NotionSyncRecord(
                    doc_id=doc_res.doc_id,
                    action="dry-run",
                    page_id="dry-run",
                    status=status,
                )
            )
            continue

        if registry_sync is None:
            raise RuntimeError("RegistrySyncPort adapter is required when dry_run=False.")

        action, page_id = registry_sync.upsert_document(
            entry=entries_by_id[doc_res.doc_id],
            result=doc_res,
            status=status,
        )
        records.append(
            NotionSyncRecord(doc_id=doc_res.doc_id, action=action, page_id=page_id, status=status)
        )
    return records
