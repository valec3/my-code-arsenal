"""MariaDB source adapter using PyMySQL (Option A: Python driver -> Arrow)."""

from __future__ import annotations

from dataclasses import dataclass

import pyarrow as pa
import pymysql
import pymysql.cursors

from lake_forge.domain.reports import ColumnSchema, TableSchema
from lake_forge.infrastructure.sql_safety import quote_backtick


@dataclass(frozen=True)
class MariaDBConnectionConfig:
    """Connection settings for MariaDB extraction."""

    host: str
    port: int
    user: str
    password: str
    database: str


def _to_arrow_array(values: list[object]) -> pa.Array:
    """Convert raw PyMySQL column values to Arrow, falling back to string on mixed types."""
    try:
        return pa.array(values)
    except (pa.ArrowInvalid, pa.ArrowTypeError):
        return pa.array([None if v is None else str(v) for v in values], type=pa.string())


class MariaDBSource:
    """Extracts schema metadata and table rows from MariaDB via PyMySQL."""

    def __init__(self, config: MariaDBConnectionConfig) -> None:
        self._config = config

    def _connect(self) -> pymysql.connections.Connection:
        return pymysql.connect(
            host=self._config.host,
            port=self._config.port,
            user=self._config.user,
            password=self._config.password,
            database=self._config.database,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
        )

    def inspect_schema(self, tables: list[str] | None = None) -> list[TableSchema]:
        query = """
            SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = %s
        """
        params: list[object] = [self._config.database]
        if tables:
            placeholders = ", ".join(["%s"] * len(tables))
            query += f" AND TABLE_NAME IN ({placeholders})"
            params.extend(tables)
        query += " ORDER BY TABLE_NAME, ORDINAL_POSITION"

        grouped: dict[str, list[ColumnSchema]] = {}
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query, params)
            for row in cur.fetchall():
                tbl_name = str(row["TABLE_NAME"])
                grouped.setdefault(tbl_name, []).append(
                    ColumnSchema(
                        name=str(row["COLUMN_NAME"]),
                        data_type=str(row["DATA_TYPE"]),
                        nullable=(str(row["IS_NULLABLE"]).upper() == "YES"),
                    )
                )
        return [TableSchema(name=name, columns=cols) for name, cols in grouped.items()]

    def extract_table(self, table_name: str, columns: list[str] | None = None) -> pa.Table:
        projection = ", ".join(quote_backtick(c) for c in columns) if columns else "*"
        sql = f"SELECT {projection} FROM {quote_backtick(table_name)}"
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
            if not rows:
                col_names = columns or [desc[0] for desc in (cur.description or [])]
                return pa.table({name: pa.array([], type=pa.string()) for name in col_names})
            col_names = list(rows[0].keys())
            arrays = [_to_arrow_array([row[col] for row in rows]) for col in col_names]
            return pa.table(arrays, names=col_names)
