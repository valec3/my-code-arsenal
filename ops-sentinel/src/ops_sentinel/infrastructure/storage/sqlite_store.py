"""SQLite state store recording watchdog probe history."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from ops_sentinel.domain.results import ProbeResult


class SqliteOpsStore:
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
                CREATE TABLE IF NOT EXISTS probe_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    target_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    status TEXT NOT NULL,
                    latency_ms REAL,
                    detail TEXT NOT NULL,
                    checked_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def record_probe(self, result: ProbeResult) -> None:
        now_iso = datetime.now(tz=UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO probe_history (target_id, kind, status, latency_ms, detail, checked_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    result.target_id,
                    result.kind,
                    result.status,
                    result.latency_ms,
                    result.detail,
                    now_iso,
                ),
            )
            conn.commit()
