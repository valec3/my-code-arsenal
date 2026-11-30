"""SQLite state store tracking document SHA-256 history and audit outcomes."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from doc_sentinel.domain.audit import ExtractedDocument


class SqliteDocumentStore:
    """Persists scan history in a local SQLite database."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self._db_path))

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    doc_id TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    word_count INTEGER NOT NULL,
                    passed INTEGER NOT NULL,
                    scanned_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_scan_doc_id ON scan_history(doc_id, id DESC)"
            )
            conn.commit()

    def get_last_hash(self, doc_id: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT sha256 FROM scan_history WHERE doc_id = ? ORDER BY id DESC LIMIT 1",
                (doc_id,),
            ).fetchone()
            return str(row[0]) if row else None

    def record_scan(self, doc: ExtractedDocument, passed: bool) -> None:
        now_iso = datetime.now(tz=UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO scan_history (doc_id, sha256, word_count, passed, scanned_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (doc.doc_id, doc.sha256, doc.word_count, 1 if passed else 0, now_iso),
            )
            conn.commit()
