"""Document extraction and catalog generation use case."""

from __future__ import annotations

from pathlib import Path

from doc_sentinel.application.workspace_config import load_sentinel_spec
from doc_sentinel.domain.audit import ExtractedDocument
from doc_sentinel.domain.specs import DocumentEntry
from doc_sentinel.ports.interfaces import CatalogWriterPort, DocumentSourcePort


def extract_registered_docs(
    workspace_dir: Path,
    source: DocumentSourcePort,
) -> tuple[list[ExtractedDocument], dict[str, DocumentEntry]]:
    """Extract all registered documents under workspace documents_dir safely."""
    spec = load_sentinel_spec(workspace_dir)
    docs_root = (workspace_dir / spec.documents_dir).resolve()
    extracted: list[ExtractedDocument] = []
    entries_by_id: dict[str, DocumentEntry] = {}

    for entry in spec.registry:
        doc_path = (docs_root / entry.file).resolve()
        if not str(doc_path).startswith(str(docs_root)):
            raise ValueError(f"Path traversal blocked for '{entry.file}'.")
        extracted.append(source.extract(doc_path, doc_id=entry.doc_id))
        entries_by_id[entry.doc_id] = entry

    return extracted, entries_by_id


def scan_workspace(
    workspace_dir: Path,
    source: DocumentSourcePort,
    catalog_writer: CatalogWriterPort,
) -> Path:
    """Parse registered documents, scrub PII, and persist .doc_catalog.md/.json."""
    extracted, entries_by_id = extract_registered_docs(workspace_dir, source)
    return catalog_writer.write_catalog(
        workspace_dir=workspace_dir,
        docs=extracted,
        entries=entries_by_id,
    )
