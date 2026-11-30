"""DPO PII anonymization transformations operating on Apache Arrow tables."""

from __future__ import annotations

import hashlib
import hmac

import pyarrow as pa

from lake_forge.domain.contracts import DataContract, PiiRule, PiiStrategy


def _hmac_value(value: object, salt: str) -> str | None:
    if value is None:
        return None
    digest = hmac.new(salt.encode("utf-8"), str(value).encode("utf-8"), hashlib.sha256)
    return digest.hexdigest()


def _mask_value(value: object, keep_start: int, keep_end: int) -> str | None:
    if value is None:
        return None
    text = str(value)
    if "@" in text:
        local, domain = text.split("@", 1)
        prefix = local[: min(keep_start, len(local))]
        return f"{prefix}***@{domain}"
    if len(text) <= keep_start + keep_end:
        return "*" * len(text)
    end_part = text[-keep_end:] if keep_end > 0 else ""
    return f"{text[:keep_start]}***{end_part}"


def _bucket_value(value: object, bucket_size: int) -> str | None:
    if value is None:
        return None
    num = int(float(value))
    low = (num // bucket_size) * bucket_size
    high = low + bucket_size - 1
    return f"{low}-{high}"


def _transform_column(values: list[object], rule: PiiRule, pii_salt: str) -> pa.Array:
    if rule.strategy == PiiStrategy.HMAC_SHA256:
        return pa.array([_hmac_value(v, pii_salt) for v in values], type=pa.string())
    if rule.strategy == PiiStrategy.MASK:
        return pa.array(
            [_mask_value(v, rule.mask_keep_start, rule.mask_keep_end) for v in values],
            type=pa.string(),
        )
    if rule.strategy == PiiStrategy.BUCKET:
        assert rule.bucket_size is not None
        return pa.array(
            [_bucket_value(v, rule.bucket_size) for v in values],
            type=pa.string(),
        )
    raise ValueError(f"Unsupported PII transform strategy: {rule.strategy}")


def apply_pii_policy(table: pa.Table, contract: DataContract, pii_salt: str) -> pa.Table:
    """Apply contract PII rules to produce an anonymized Arrow table for the Silver layer."""
    out_arrays: list[pa.Array] = []
    out_names: list[str] = []
    col_lookup = {name.lower(): name for name in table.column_names}

    for col_contract in contract.columns:
        actual_name = col_lookup.get(col_contract.name.lower())
        if actual_name is None:
            raise KeyError(
                f"Contract column '{col_contract.name}' missing from extracted dataset '{contract.dataset}'."
            )
        if col_contract.pii.strategy == PiiStrategy.DROP:
            continue

        arr = table.column(actual_name)
        if col_contract.pii.strategy == PiiStrategy.NONE:
            out_arrays.append(arr)
        else:
            transformed = _transform_column(arr.to_pylist(), col_contract.pii, pii_salt)
            out_arrays.append(transformed)
        out_names.append(col_contract.name)

    return pa.table(out_arrays, names=out_names)
