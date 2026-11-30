"""DuckDB SQL quality check evaluators."""

from __future__ import annotations

import duckdb

from lake_forge.domain.contracts import ColumnContract, DataContract
from lake_forge.domain.reports import QualityCheckResult
from lake_forge.infrastructure.sql_safety import quote_double


def _check_not_null(
    con: duckdb.DuckDBPyConnection, table_q: str, col_q: str
) -> tuple[int, str]:
    cnt = int(con.execute(f"SELECT COUNT(*) FROM {table_q} WHERE {col_q} IS NULL").fetchone()[0])
    return cnt, f"{cnt} null rows" if cnt else ""


def _check_unique(
    con: duckdb.DuckDBPyConnection, table_q: str, col_q: str
) -> tuple[int, str]:
    cnt = int(
        con.execute(
            f"SELECT COALESCE(SUM(c - 1), 0) FROM ("
            f"SELECT COUNT(*) AS c FROM {table_q} WHERE {col_q} IS NOT NULL "
            f"GROUP BY {col_q} HAVING COUNT(*) > 1)"
        ).fetchone()[0]
    )
    return cnt, f"{cnt} duplicate rows" if cnt else ""


def _check_bound(
    con: duckdb.DuckDBPyConnection, table_q: str, col_q: str, op: str, limit: float
) -> tuple[int, str]:
    cnt = int(
        con.execute(
            f"SELECT COUNT(*) FROM {table_q} "
            f"WHERE {col_q} IS NOT NULL AND TRY_CAST({col_q} AS DOUBLE) {op} ?",
            [limit],
        ).fetchone()[0]
    )
    return cnt, f"{cnt} rows {op} {limit}" if cnt else ""


def _check_accepted(
    con: duckdb.DuckDBPyConnection, table_q: str, col_q: str, allowed: list[str]
) -> tuple[int, str]:
    placeholders = ", ".join(["?"] * len(allowed))
    cnt = int(
        con.execute(
            f"SELECT COUNT(*) FROM {table_q} "
            f"WHERE {col_q} IS NOT NULL AND CAST({col_q} AS VARCHAR) NOT IN ({placeholders})",
            allowed,
        ).fetchone()[0]
    )
    return cnt, f"{cnt} unexpected values" if cnt else ""


def evaluate_column_checks(
    con: duckdb.DuckDBPyConnection,
    dataset: str,
    table_q: str,
    col: ColumnContract,
) -> list[QualityCheckResult]:
    """Run all configured quality checks for a single column."""
    col_q = quote_double(col.name)
    checks = col.checks
    specs: list[tuple[str, tuple[int, str]]] = []

    if checks.not_null:
        specs.append(("not_null", _check_not_null(con, table_q, col_q)))
    if checks.unique:
        specs.append(("unique", _check_unique(con, table_q, col_q)))
    if checks.min is not None:
        specs.append(("min", _check_bound(con, table_q, col_q, "<", checks.min)))
    if checks.max is not None:
        specs.append(("max", _check_bound(con, table_q, col_q, ">", checks.max)))
    if checks.accepted_values is not None:
        specs.append(("accepted_values", _check_accepted(con, table_q, col_q, checks.accepted_values)))

    return [
        QualityCheckResult(
            dataset=dataset,
            column=col.name,
            check=name,
            passed=(cnt == 0),
            failures=cnt,
            detail=detail,
        )
        for name, (cnt, detail) in specs
    ]


def run_contract_checks(
    con: duckdb.DuckDBPyConnection,
    dataset: str,
    table_q: str,
    contract: DataContract,
) -> list[QualityCheckResult]:
    """Evaluate all column quality checks for a dataset contract."""
    results: list[QualityCheckResult] = []
    for col in contract.columns:
        results.extend(evaluate_column_checks(con, dataset, table_q, col))
    return results
