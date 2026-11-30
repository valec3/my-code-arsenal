"""Local file parser supporting PDF, DOCX, Markdown, and plain text."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

from doc_sentinel.domain.audit import ExtractedDocument
from doc_sentinel.domain.pii_scrubber import scrub_pii

_MD_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+)$")


class LocalDocumentSource:
    """Extracts normalized text, headings, SHA-256 hash, and scrubbed preview."""

    SUPPORTED_SUFFIXES = frozenset({".pdf", ".docx", ".md", ".txt"})

    def extract(self, file_path: Path, doc_id: str) -> ExtractedDocument:
        resolved = file_path.resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"Document file not found: {resolved}")

        suffix = resolved.suffix.lower()
        if suffix not in self.SUPPORTED_SUFFIXES:
            raise ValueError(f"Unsupported document extension '{suffix}' for {resolved.name}")

        raw_bytes = resolved.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()

        if suffix == ".pdf":
            raw_text, headings = self._parse_pdf(resolved)
        elif suffix == ".docx":
            raw_text, headings = self._parse_docx(resolved)
        else:
            raw_text, headings = self._parse_text(resolved)

        scrubbed_text, redactions = scrub_pii(raw_text)
        word_count = len(raw_text.split())

        return ExtractedDocument(
            doc_id=doc_id,
            file_path=str(resolved),
            sha256=sha256,
            word_count=word_count,
            headings=headings,
            raw_text=raw_text,
            scrubbed_text=scrubbed_text,
            pii_redactions=redactions,
        )

    def _parse_pdf(self, path: Path) -> tuple[str, list[str]]:
        reader = PdfReader(str(path))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        text = "\n\n".join(p for p in pages if p)
        return text, []

    def _parse_docx(self, path: Path) -> tuple[str, list[str]]:
        doc = DocxDocument(str(path))
        paragraphs: list[str] = []
        headings: list[str] = []
        for para in doc.paragraphs:
            content = para.text.strip()
            if not content:
                continue
            paragraphs.append(content)
            style_name = para.style.name if para.style else ""
            if style_name.lower().startswith("heading"):
                headings.append(content)
        return "\n".join(paragraphs), headings

    def _parse_text(self, path: Path) -> tuple[str, list[str]]:
        text = path.read_text(encoding="utf-8")
        headings: list[str] = []
        for line in text.splitlines():
            match = _MD_HEADING_RE.match(line)
            if match:
                headings.append(match.group(1).strip())
        return text, headings
