---
name: lake-sql-modeling
description: >-
  Use this skill when writing or editing DuckDB SQL transformation models under
  `workspaces/<ws>/models/silver/*.sql` or `workspaces/<ws>/models/gold/*.sql`.
---

# Lake SQL Modeling (DuckDB Medallion)

Author idempotent, privacy-safe SQL models in DuckDB reading from anonymized `silver_<dataset>` tables.

## Rules

1. **Silver inputs only**: Gold models (`models/gold/*.sql`) MUST read from `silver_<dataset>` tables, never directly from `bronze_*`.
2. **No `SELECT *` in Gold**: Always list output columns explicitly in `models/gold/*.sql` so upstream schema drift cannot leak new columns. `lake-forge validate` rejects `SELECT *` in Gold.
3. **Table naming**: Name created tables `silver_<name>` (in `models/silver/`) or `gold_<name>` (in `models/gold/`) using `CREATE OR REPLACE TABLE ... AS ...` for idempotency.
4. Follow the template in [model.example.sql](./resources/model.example.sql).

## Verification

Validate DuckDB SQL syntax and Gold projection rules offline:
```bash
lake-forge validate <ws>
lake-forge run <ws> --dry-run
```
