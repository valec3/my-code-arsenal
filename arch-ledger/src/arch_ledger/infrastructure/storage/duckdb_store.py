"""DuckDB longitudinal store for architecture snapshots and file hotspots."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import duckdb

from arch_ledger.domain.models import RepoAnalysisReport


class DuckDBMetricsStore:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(database=str(self._db_path))

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS repo_snapshots (
                    captured_at TIMESTAMPTZ,
                    repo_name VARCHAR,
                    since_days INTEGER,
                    total_commits INTEGER,
                    commits_per_week DOUBLE,
                    feat_commits INTEGER,
                    fix_commits INTEGER,
                    fix_ratio DOUBLE,
                    median_files DOUBLE
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS file_hotspots (
                    captured_at TIMESTAMPTZ,
                    repo_name VARCHAR,
                    file_path VARCHAR,
                    commits INTEGER,
                    lines_added INTEGER,
                    lines_deleted INTEGER
                )
                """
            )
        finally:
            con.close()

    def save_report(self, report: RepoAnalysisReport) -> None:
        now = datetime.now(tz=UTC)
        con = self._connect()
        try:
            d = report.delivery
            con.execute(
                "INSERT INTO repo_snapshots VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    now,
                    report.repo_name,
                    report.since_days,
                    d.total_commits,
                    d.commits_per_week,
                    d.feat_commits,
                    d.fix_commits,
                    d.fix_ratio,
                    d.median_files_per_commit,
                ],
            )
            for h in report.hotspots:
                con.execute(
                    "INSERT INTO file_hotspots VALUES (?, ?, ?, ?, ?, ?)",
                    [now, report.repo_name, h.path, h.commits, h.lines_added, h.lines_deleted],
                )
        finally:
            con.close()
