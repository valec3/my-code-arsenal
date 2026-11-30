"""Local CSV/Parquet file source adapter powered by DuckDB."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pyarrow as pa

from lake_forge.domain.reports import ColumnSchema, TableSchema
from lake_forge.infrastructure.sql_safety import quote_double


class FileSource:
    """Reads schema metadata and data from local CSV and Parquet files."""

    SUPPORTED_SUFFIXES = frozenset({".csv", ".parquet"})

    def __init__(self, base_path: Path) -> None:
        self._base_path = base_path.resolve()

    def _resolve_file(self, table_name: str) -> Path:
        candidate = (self._base_path / table_name).resolve()
        if not str(candidate).startswith(str(self._base_path)):
            raise ValueError(f"Path traversal blocked for '{table_name}'.")
        if not candidate.exists():
            raise FileNotFoundError(f"Source file not found: {candidate}")
        if candidate.suffix.lower() not in self.SUPPORTED_SUFFIXES:
            raise ValueError(f"Unsupported file type '{candidate.suffix}' for '{table_name}'.")
        return candidate

    def _read_expr(self, file_path: Path) -> str:
        escaped = str(file_path).replace("'", "''")
        if file_path.suffix.lower() == ".parquet":
            return f"read_parquet('{escaped}')"
        return f"read_csv_auto('{escaped}', header=true)"

    def inspect_schema(self, tables: list[str] | None = None) -> list[TableSchema]:
        if not self._base_path.exists():
            return []

        targets: list[Path]
        if tables:
            targets = [self._resolve_file(name) for name in tables]
        else:
            targets = sorted(
                p
                for p in self._base_path.iterdir()
                if p.is_file() and p.suffix.lower() in self.SUPPORTED_SUFFIXES
            )

        con = duckdb.connect(database=":memory:")
        schemas: list[TableSchema] = []
        try:
            for file_path in targets:
                rel_name = file_path.name
                desc_rows = con.execute(
                    f"DESCRIBE SELECT * FROM {self._read_expr(file_path)}"
                ).fetchall()
                cols = [
                    ColumnSchema(
                        name=str(row[0]),
                        data_type=str(row[1]),
                        nullable=(str(row[2]).upper() == "YES"),
                    )
                    for row in desc_rows
                ]
                schemas.append(TableSchema(name=rel_name, columns=cols))
        finally:
            con.close()
        return schemas

    def extract_table(self, table_name: str, columns: list[str] | None = None) -> pa.Table:
        file_path = self._resolve_file(table_name)
        projection = ", ".join(quote_double(c) for c in columns) if columns else "*"
        con = duckdb.connect(database=":memory:")
        try:
            rel = con.sql(f"SELECT {projection} FROM {self._read_expr(file_path)}")
            return rel.to_arrow_table()
        finally:
            con.close()
