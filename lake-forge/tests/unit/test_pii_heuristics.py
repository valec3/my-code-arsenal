"""Unit tests for DPO PII heuristics and Gold SQL inspection."""

from lake_forge.domain.contracts import (
    ColumnContract,
    DataContract,
    PiiCategory,
    PiiRule,
    PiiStrategy,
)
from lake_forge.domain.pii_heuristics import audit_contract_pii, audit_gold_sql
from lake_forge.domain.reports import ColumnSchema, TableSchema


def test_audit_contract_detects_missing_catalog_pii_column() -> None:
    contract = DataContract(
        dataset="customers",
        source_table="customers",
        columns=[
            ColumnContract(
                name="country",
                type="string",
                pii=PiiRule(category=PiiCategory.NON_PII, strategy=PiiStrategy.NONE),
            )
        ],
    )
    catalog_tbl = TableSchema(
        name="customers",
        columns=[
            ColumnSchema(name="country", data_type="varchar", nullable=False),
            ColumnSchema(name="email", data_type="varchar", nullable=True),
        ],
    )
    findings = audit_contract_pii(contract, catalog_table=catalog_tbl)
    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert "email" in findings[0].target


def test_audit_contract_allows_explicitly_excluded_pii_columns() -> None:
    contract = DataContract(
        dataset="customers",
        source_table="customers",
        columns=[
            ColumnContract(
                name="country",
                type="string",
                pii=PiiRule(category=PiiCategory.NON_PII, strategy=PiiStrategy.NONE),
            )
        ],
        excluded_columns=["email"],
    )
    catalog_tbl = TableSchema(
        name="customers",
        columns=[
            ColumnSchema(name="country", data_type="varchar", nullable=False),
            ColumnSchema(name="email", data_type="varchar", nullable=True),
        ],
    )
    assert audit_contract_pii(contract, catalog_table=catalog_tbl) == []


def test_audit_contract_allows_explicit_non_pii_override() -> None:
    contract = DataContract(
        dataset="branches",
        source_table="branches",
        columns=[
            ColumnContract(
                name="nombre",
                type="string",
                pii=PiiRule(
                    category=PiiCategory.NON_PII,
                    strategy=PiiStrategy.NONE,
                    verified_non_pii=True,
                ),
            )
        ],
    )
    assert audit_contract_pii(contract) == []


def test_audit_gold_sql_blocks_select_star_outside_comments() -> None:
    bad_sql = "CREATE OR REPLACE TABLE gold_bad AS SELECT * FROM silver_users;"
    findings = audit_gold_sql("gold/bad.sql", bad_sql)
    assert len(findings) == 1
    assert findings[0].severity == "error"

    safe_sql = "-- Note: never use SELECT * here\nCREATE OR REPLACE TABLE gold_ok AS SELECT country FROM silver_users;"
    assert audit_gold_sql("gold/ok.sql", safe_sql) == []
