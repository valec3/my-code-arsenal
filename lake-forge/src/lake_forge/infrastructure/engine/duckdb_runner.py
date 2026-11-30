"""DuckDB Lakehouse runner: Bronze ingestion, Silver PII, and SQL models."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from lake_forge.domain.contracts import DataContract
from lake_forge.domain.reports import QualityCheckResult
from lake_forge.infrastructure.engine.pii_transformer import apply_pii_policy
from lake_forge.infrastructure.engine.quality_checks import run_contract_checks
from lake_forge.infrastructure.sql_safety import quote_double, validate_identifier


class DuckDBEngine:
    """Manages Bronze/Silver/Gold materialization in DuckDB and local Parquet files."""

    def __init__(
        self,
        duckdb_path: Path,
        bronze_dir: Path,
        silver_dir: Path,
        gold_dir: Path,
    ) -> None:
        self._duckdb_path = duckdb_path
        self._bronze_dir = bronze_dir
        self._silver_dir = silver_dir
        self._gold_dir = gold_dir
        for path in (duckdb_path.parent, bronze_dir, silver_dir, gold_dir):
            path.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(database=str(self._duckdb_path))

    def _write_arrow_layer(
        self, table_name: str, arrow_table: pa.Table, parquet_path: Path
    ) -> None:
        safe_table = validate_identifier(table_name)
        con = self._connect()
        try:
            con.register("_incoming_arrow", arrow_table)
            con.execute(
                f"CREATE OR REPLACE TABLE {quote_double(safe_table)} AS SELECT * FROM _incoming_arrow"
            )
            con.unregister("_incoming_arrow")
        finally:
            con.close()
        pq.write_table(arrow_table, parquet_path)

    def write_bronze(self, dataset: str, arrow_table: pa.Table) -> Path:
        table_name = f"bronze_{validate_identifier(dataset)}"
        parquet_path = self._bronze_dir / f"{dataset}.parquet"
        self._write_arrow_layer(table_name, arrow_table, parquet_path)
        return parquet_path

    def evaluate_quality(self, dataset: str, contract: DataContract) -> list[QualityCheckResult]:
        table_q = quote_double(f"bronze_{validate_identifier(dataset)}")
        con = self._connect()
        try:
            return run_contract_checks(con, dataset, table_q, contract)
        finally:
            con.close()

    def materialize_silver(
        self, dataset: str, contract: DataContract, pii_salt: str
    ) -> pa.Table:
        bronze_ident = quote_double(f"bronze_{validate_identifier(dataset)}")
        con = self._connect()
        try:
            bronze_arrow = con.sql(f"SELECT * FROM {bronze_ident}").to_arrow_table()
        finally:
            con.close()

        silver_arrow = apply_pii_policy(bronze_arrow, contract, pii_salt=pii_salt)
        silver_table = f"silver_{validate_identifier(dataset)}"
        self._write_arrow_layer(silver_table, silver_arrow, self._silver_dir / f"{dataset}.parquet")
        return silver_arrow

    def execute_sql_models(self, sql_files: list[Path], layer: str) -> dict[str, pa.Table]:
        if not sql_files:
            return {}

        target_dir = self._silver_dir if layer == "silver" else self._gold_dir
        con = self._connect()
        outputs: dict[str, pa.Table] = {}
        try:
            before_tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
            for sql_path in sql_files:
                con.execute(sql_path.read_text(encoding="utf-8"))
            after_tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
            prefix = f"{layer}_"
            candidates = sorted(
                t for t in after_tables if t.startswith(prefix) and (t not in before_tables or layer == "gold")
            )
            for table_name in candidates:
                arrow_tbl = con.sql(f"SELECT * FROM {quote_double(table_name)}").to_arrow_table()
                pq.write_table(arrow_tbl, target_dir / f"{table_name}.parquet")
                outputs[table_name] = arrow_tbl
        finally:
            con.close()
        return outputs
