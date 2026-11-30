"""Unit tests for Pydantic domain contracts and validation rules."""

import pytest
from pydantic import ValidationError

from lake_forge.domain.contracts import (
    ColumnChecks,
    ColumnContract,
    DataContract,
    PiiCategory,
    PiiRule,
    PiiStrategy,
)


def test_pii_rule_rejects_none_strategy_for_sensitive_category() -> None:
    with pytest.raises(ValidationError, match="cannot use strategy 'none'"):
        PiiRule(category=PiiCategory.DIRECT_IDENTIFIER, strategy=PiiStrategy.NONE)


def test_pii_rule_requires_positive_bucket_size() -> None:
    with pytest.raises(ValidationError, match="bucket_size"):
        PiiRule(category=PiiCategory.QUASI_IDENTIFIER, strategy=PiiStrategy.BUCKET)


def test_column_checks_rejects_inverted_bounds() -> None:
    with pytest.raises(ValidationError, match="min .* > max"):
        ColumnChecks(min=100, max=10)


def test_data_contract_rejects_duplicate_columns() -> None:
    rule = PiiRule(category=PiiCategory.NON_PII, strategy=PiiStrategy.NONE)
    with pytest.raises(ValidationError, match="Duplicate column"):
        DataContract(
            dataset="users",
            source_table="users",
            columns=[
                ColumnContract(name="id", type="string", pii=rule),
                ColumnContract(name="ID", type="string", pii=rule),
            ],
        )
