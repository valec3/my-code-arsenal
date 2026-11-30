"""Unit tests for PostgresSink Arrow-to-Postgres type mapping and atomic publish."""

from decimal import Decimal

import pyarrow as pa

from lake_forge.infrastructure.sinks.postgres_sink import PostgresSink, _arrow_type_to_pg


def test_arrow_type_to_pg_maps_numeric_and_temporal_types() -> None:
    assert _arrow_type_to_pg(pa.int64()) == "BIGINT"
    assert _arrow_type_to_pg(pa.float64()) == "DOUBLE PRECISION"
    assert _arrow_type_to_pg(pa.decimal128(10, 2)) == "NUMERIC"
    assert _arrow_type_to_pg(pa.date32()) == "DATE"
    assert _arrow_type_to_pg(pa.string()) == "TEXT"


def test_postgres_sink_executes_atomic_replace(monkeypatch) -> None:
    executed: list[tuple[str, object]] = []

    class _FakeCursor:
        def execute(self, sql: str, params=None) -> None:
            executed.append((sql.strip(), params))

        def executemany(self, sql: str, seq) -> None:
            executed.append((sql.strip(), list(seq)))

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

    class _FakeConn:
        def __init__(self) -> None:
            self.committed = False

        def cursor(self) -> _FakeCursor:
            return _FakeCursor()

        def commit(self) -> None:
            self.committed = True

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

    fake_conn = _FakeConn()
    monkeypatch.setattr(
        "lake_forge.infrastructure.sinks.postgres_sink.psycopg.connect",
        lambda dsn, prepare_threshold=None: fake_conn,
    )

    tbl = pa.table({"sucursal": ["Lima"], "total": pa.array([Decimal("12.50")])})
    rows = PostgresSink("postgresql://fake", schema="analytics").publish("gold_kpi", "gold", tbl)

    assert rows == 1
    assert fake_conn.committed is True
    assert 'CREATE SCHEMA IF NOT EXISTS "analytics"' in executed[0][0]
    assert "NUMERIC" in executed[2][0]
