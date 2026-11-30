"""Unit tests for MariaDBSource schema inspection, extraction, and SQL safety."""

from __future__ import annotations

from typing import Any, Self

import pytest

from lake_forge.infrastructure.sources.mariadb_source import MariaDBConnectionConfig, MariaDBSource


class _FakeCursor:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows
        self.executed: list[tuple[str, Any]] = []
        self.description = [("id",), ("status",)]

    def execute(self, sql: str, params: Any = None) -> None:
        self.executed.append((sql, params))

    def fetchall(self) -> list[dict[str, Any]]:
        return self._rows

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        return None


class _FakeConnection:
    def __init__(self, cursor: _FakeCursor) -> None:
        self._cursor = cursor

    def cursor(self) -> _FakeCursor:
        return self._cursor

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_mariadb_inspect_schema_groups_columns(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_cursor = _FakeCursor(
        [
            {"TABLE_NAME": "orders", "COLUMN_NAME": "id", "DATA_TYPE": "bigint", "IS_NULLABLE": "NO"},
            {"TABLE_NAME": "orders", "COLUMN_NAME": "total", "DATA_TYPE": "decimal", "IS_NULLABLE": "YES"},
        ]
    )
    monkeypatch.setattr(
        "lake_forge.infrastructure.sources.mariadb_source.pymysql.connect",
        lambda **kwargs: _FakeConnection(fake_cursor),
    )

    source = MariaDBSource(
        MariaDBConnectionConfig(host="localhost", port=3306, user="u", password="p", database="app")
    )
    schemas = source.inspect_schema(tables=["orders"])

    assert len(schemas) == 1
    assert schemas[0].name == "orders"
    assert [c.name for c in schemas[0].columns] == ["id", "total"]
    assert schemas[0].columns[0].nullable is False


def test_mariadb_extract_rejects_unsafe_identifiers() -> None:
    source = MariaDBSource(
        MariaDBConnectionConfig(host="localhost", port=3306, user="u", password="p", database="app")
    )
    with pytest.raises(ValueError, match="Unsafe SQL identifier"):
        source.extract_table("orders; DROP TABLE users")


def test_mariadb_extract_handles_mixed_types_gracefully(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_cursor = _FakeCursor(
        [
            {"id": 1, "legacy_flag": 1},
            {"id": 2, "legacy_flag": "N/A"},
            {"id": 3, "legacy_flag": None},
        ]
    )
    monkeypatch.setattr(
        "lake_forge.infrastructure.sources.mariadb_source.pymysql.connect",
        lambda **kwargs: _FakeConnection(fake_cursor),
    )

    source = MariaDBSource(
        MariaDBConnectionConfig(host="localhost", port=3306, user="u", password="p", database="app")
    )
    table = source.extract_table("orders", columns=["id", "legacy_flag"])

    assert table.num_rows == 3
    assert table.column("legacy_flag").to_pylist() == ["1", "N/A", None]
