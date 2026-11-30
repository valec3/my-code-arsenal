"""Contract and DPO PII domain models."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, model_validator


class PiiCategory(str, Enum):
    DIRECT_IDENTIFIER = "direct_identifier"
    QUASI_IDENTIFIER = "quasi_identifier"
    SENSITIVE = "sensitive"
    NON_PII = "non_pii"


class PiiStrategy(str, Enum):
    NONE = "none"
    DROP = "drop"
    MASK = "mask"
    HMAC_SHA256 = "hmac_sha256"
    BUCKET = "bucket"


class PiiRule(BaseModel):
    category: PiiCategory
    strategy: PiiStrategy
    bucket_size: int | None = None
    mask_keep_start: int = Field(default=2, ge=0)
    mask_keep_end: int = Field(default=2, ge=0)
    verified_non_pii: bool = False

    @model_validator(mode="after")
    def validate_policy_consistency(self) -> PiiRule:
        if self.category != PiiCategory.NON_PII and self.strategy == PiiStrategy.NONE:
            raise ValueError(
                f"PII category '{self.category.value}' cannot use strategy 'none'; "
                "choose drop, mask, hmac_sha256, or bucket."
            )
        if self.strategy == PiiStrategy.BUCKET and (self.bucket_size is None or self.bucket_size <= 0):
            raise ValueError("Strategy 'bucket' requires a positive integer 'bucket_size'.")
        return self


class ColumnChecks(BaseModel):
    not_null: bool = False
    unique: bool = False
    min: float | None = None
    max: float | None = None
    accepted_values: list[str] | None = None

    @model_validator(mode="after")
    def validate_bounds(self) -> ColumnChecks:
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"Invalid range check: min ({self.min}) > max ({self.max}).")
        return self


class ColumnContract(BaseModel):
    name: str = Field(min_length=1)
    type: str = Field(min_length=1)
    pii: PiiRule
    checks: ColumnChecks = Field(default_factory=ColumnChecks)


class DataContract(BaseModel):
    version: int = 1
    dataset: str = Field(min_length=1)
    source_table: str = Field(min_length=1)
    description: str = ""
    columns: list[ColumnContract] = Field(min_length=1)
    excluded_columns: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_columns(self) -> DataContract:
        seen: set[str] = set()
        for col in self.columns:
            lowered = col.name.lower()
            if lowered in seen:
                raise ValueError(f"Duplicate column '{col.name}' in contract '{self.dataset}'.")
            seen.add(lowered)
        return self
