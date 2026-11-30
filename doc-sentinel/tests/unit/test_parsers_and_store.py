"""Unit tests for DOCX/Markdown parsing and SQLite scan history tracking."""

from pathlib import Path

from docx import Document as DocxDocument

from doc_sentinel.infrastructure.parsers.local_document_source import LocalDocumentSource
from doc_sentinel.infrastructure.storage.sqlite_store import SqliteDocumentStore


def test_docx_parser_extracts_headings_and_scrubs_pii(tmp_path: Path) -> None:
    docx_path = tmp_path / "consent.docx"
    doc = DocxDocument()
    doc.add_heading("Informed Consent", level=1)
    doc.add_paragraph("Contact dpo@clinic.org for revocation.")
    doc.save(str(docx_path))

    extracted = LocalDocumentSource().extract(docx_path, doc_id="consent")

    assert extracted.headings == ["Informed Consent"]
    assert "dpo@clinic.org" in extracted.raw_text
    assert "dpo@clinic.org" not in extracted.scrubbed_text
    assert extracted.pii_redactions == {"email": 1}


def test_sqlite_store_tracks_sha256_history(tmp_path: Path) -> None:
    md_path = tmp_path / "policy.md"
    md_path.write_text("# Policy\n\nInitial version.", encoding="utf-8")

    source = LocalDocumentSource()
    store = SqliteDocumentStore(tmp_path / ".sentinel.db")

    first = source.extract(md_path, doc_id="policy")
    assert store.get_last_hash("policy") is None
    store.record_scan(first, passed=True)
    assert store.get_last_hash("policy") == first.sha256

    md_path.write_text("# Policy\n\nUpdated version.", encoding="utf-8")
    second = source.extract(md_path, doc_id="policy")
    assert second.sha256 != store.get_last_hash("policy")
