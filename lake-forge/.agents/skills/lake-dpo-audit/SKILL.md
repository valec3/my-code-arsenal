---
name: lake-dpo-audit
description: >-
  Use this skill when auditing a `lake-forge` workspace for PII exposure, catalog drift,
  unsafe Gold SQL projections, or pre-execution compliance before running a pipeline.
---

# Lake DPO Audit (Read-Only Review)

Perform a strict privacy and contract compliance review on a workspace without running production writes.

## Audit Checklist

1. Run offline validation and DPO audit commands:
   ```bash
   lake-forge validate <ws> --json
   lake-forge audit-pii <ws> --json
   ```
2. Verify `.lake_catalog.json` matches every column declared in `contracts/*.yaml` and check for newly added source columns that could carry unguarded PII.
3. Inspect `models/gold/*.sql` to confirm:
   - Zero `SELECT *` statements.
   - No references to `bronze_*` tables.
   - Only aggregated or anonymized columns are exposed for downstream `PostgresSink` / BI publishing.
4. Confirm `workspaces/<ws>/.env` is not tracked by Git and `LAKE_FORGE_PII_SALT` is configured before live runs.

## Verdict

Report findings grouped as **CRITICAL** (exit `3` / PII leak risk — block `run`) or **WARNING** (schema drift / missing catalog), and wait for human approval before running `lake-forge run <ws>`.
