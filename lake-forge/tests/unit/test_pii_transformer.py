"""Unit tests for Arrow PII anonymization strategies."""

import pyarrow as pa

from lake_forge.domain.contracts import (
    ColumnContract,
    DataContract,
    PiiCategory,
    PiiRule,
    PiiStrategy,
)
from lake_forge.infrastructure.engine.pii_transformer import apply_pii_policy


def test_apply_pii_policy_transforms_and_drops_columns() -> None:
    raw = pa.table(
        {
            "user_id": ["u-1", "u-1", None],
            "email": ["ana.perez@example.com", "luis@example.com", None],
            "age": [29, 44, None],
            "country": ["PE", "AR", "CL"],
            "secret_note": ["a", "b", "c"],
        }
    )
    contract = DataContract(
        dataset="users",
        source_table="users",
        columns=[
            ColumnContract(
                name="user_id",
                type="string",
                pii=PiiRule(category=PiiCategory.DIRECT_IDENTIFIER, strategy=PiiStrategy.HMAC_SHA256),
            ),
            ColumnContract(
                name="email",
                type="string",
                pii=PiiRule(category=PiiCategory.DIRECT_IDENTIFIER, strategy=PiiStrategy.MASK),
            ),
            ColumnContract(
                name="age",
                type="integer",
                pii=PiiRule(
                    category=PiiCategory.QUASI_IDENTIFIER,
                    strategy=PiiStrategy.BUCKET,
                    bucket_size=10,
                ),
            ),
            ColumnContract(
                name="country",
                type="string",
                pii=PiiRule(category=PiiCategory.NON_PII, strategy=PiiStrategy.NONE),
            ),
            ColumnContract(
                name="secret_note",
                type="string",
                pii=PiiRule(category=PiiCategory.SENSITIVE, strategy=PiiStrategy.DROP),
            ),
        ],
    )

    silver = apply_pii_policy(raw, contract, pii_salt="super-secret-salt")

    assert "secret_note" not in silver.column_names
    hashed = silver.column("user_id").to_pylist()
    assert hashed[0] == hashed[1]  # Deterministic for JOINs / COUNT(DISTINCT)
    assert hashed[0] != "u-1"
    assert hashed[2] is None

    assert silver.column("email").to_pylist() == ["an***@example.com", "lu***@example.com", None]
    assert silver.column("age").to_pylist() == ["20-29", "40-49", None]
    assert silver.column("country").to_pylist() == ["PE", "AR", "CL"]
