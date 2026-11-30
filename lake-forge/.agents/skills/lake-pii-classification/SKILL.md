---
name: lake-pii-classification
description: >-
  Use this skill when classifying columns from `.lake_catalog.md` under Data Protection (DPO)
  criteria or deciding which PII anonymization strategy (drop, mask, hmac_sha256, bucket, or none)
  to apply in a `lake-forge` dataset contract.
---

# Lake PII Classification (DPO Guide)

Classify every column from the inspected schema before writing any contract or SQL model.

## Classification Workflow

1. Read `workspaces/<ws>/.lake_catalog.md` (schema only — never inspect raw data rows).
2. Classify each column into one of four categories:
   - `direct_identifier`: Uniquely identifies a person (IDs, government IDs, email, phone, full name).
   - `quasi_identifier`: Can re-identify when combined (birth date, exact age, zip code, timestamps + gender).
   - `sensitive`: Special-category attributes (health/clinical notes, diagnoses, salaries, credentials).
   - `non_pii`: Operational metrics, product codes, aggregate counters, country/category codes.
3. Consult [pii-strategies.md](./references/pii-strategies.md) to pick the exact `strategy` preserving analytical utility without leaking identity.
4. Ensure no `direct_identifier`, `quasi_identifier`, or `sensitive` column uses `strategy: none` (blocked by `lake-forge validate`).

## Verification

Run `lake-forge audit-pii <ws>` after updating contracts to confirm zero unguarded PII columns remain.
