# PII Anonymization Strategies Matrix

| Strategy | When to Use | Analytical Utility | Example |
| :--- | :--- | :--- | :--- |
| `hmac_sha256` | Foreign keys or user IDs needed for `JOIN` and `COUNT(DISTINCT)` in Silver/Gold | Preserves referential integrity & cardinality deterministically using `LAKE_FORGE_PII_SALT` | `u-001` → `9f86d081...` |
| `mask` | Emails or codes where only domain/prefix pattern is useful for debugging/support | Keeps format/domain (`a***@example.com`), hides identity | `ana.perez@example.com` → `an***@example.com` |
| `bucket` | Numeric quasi-identifiers like `age` or `income` | Enables demographic grouping without exact values (`bucket_size: 10`) | `29` → `"20-29"` |
| `drop` | Free-text notes, raw addresses, passwords, tokens, clinical narratives not needed in BI | Zero leakage: column is removed before Silver materialization | Column omitted |
| `none` | Only valid for `category: non_pii` (catalog codes, statuses, amounts, country codes) | Passed through unchanged | `"PE"` → `"PE"` |
