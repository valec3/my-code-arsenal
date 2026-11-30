"""PostgreSQL / Supabase sink adapter using psycopg3."""

from __future__ import annotations

import psycopg
import pyarrow as pa

from lake_forge.infrastructure.sql_safety import quote_double, validate_identifier


def _arrow_type_to_pg(arrow_type: pa.DataType) -> str:
    if pa.types.is_boolean(arrow_type):
        return "BOOLEAN"
    if pa.types.is_int64(arrow_type) or pa.types.is_uint64(arrow_type):
        return "BIGINT"
    if pa.types.is_integer(arrow_type):
        return "INTEGER"
    if pa.types.is_floating(arrow_type):
        return "DOUBLE PRECISION"
    if pa.types.is_decimal(arrow_type):
        return "NUMERIC"
    if pa.types.is_timestamp(arrow_type):
        return "TIMESTAMPTZ"
    if pa.types.is_date(arrow_type):
        return "DATE"
    return "TEXT"


class PostgresSink:
    """Publishes Arrow tables atomically into PostgreSQL or Supabase Postgres."""

    def __init__(self, dsn: str, schema: str = "analytics") -> None:
        self._dsn = dsn
        self._schema = validate_identifier(schema)

    def publish(self, table_name: str, layer: str, data: pa.Table) -> int:
        safe_table = validate_identifier(table_name)
        schema_q = quote_double(self._schema)
        table_q = quote_double(safe_table)
        fq_table = f"{schema_q}.{table_q}"

        col_defs = ", ".join(
            f"{quote_double(field.name)} {_arrow_type_to_pg(field.type)}"
            for field in data.schema
        )
        col_list = ", ".join(quote_double(name) for name in data.column_names)
        placeholders = ", ".join(["%s"] * len(data.column_names))

        rows = [
            tuple(row[col] for col in data.column_names)
            for row in data.to_pylist()
        ]

        with psycopg.connect(self._dsn, prepare_threshold=None) as conn:
            with conn.cursor() as cur:
                cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_q}")
                cur.execute(f"DROP TABLE IF EXISTS {fq_table}")
                cur.execute(f"CREATE TABLE {fq_table} ({col_defs})")
                if rows:
                    cur.executemany(
                        f"INSERT INTO {fq_table} ({col_list}) VALUES ({placeholders})",
                        rows,
                    )
            conn.commit()
        return len(rows)
