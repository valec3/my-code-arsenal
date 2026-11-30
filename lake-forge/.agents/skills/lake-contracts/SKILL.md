---
name: lake-contracts
description: >-
  Use this skill when creating or updating YAML dataset contracts under
  `workspaces/<ws>/contracts/*.yaml` and linking them in `pipeline.yaml` based on `.lake_catalog.md`.
---

# Lake Contracts Authoring

Write declarative dataset contracts defining schema expectations, data quality checks, and DPO privacy policies.

## Steps

1. Inspect `workspaces/<ws>/.lake_catalog.md` to verify exact `source_table` and column names.
2. Copy the structure from [contract.example.yaml](./resources/contract.example.yaml) into `workspaces/<ws>/contracts/<dataset>.yaml`.
3. Include **only** the columns actually needed for downstream analytics (data minimization: `lake-forge` only extracts columns declared in the contract).
4. Set `pii.category` and `pii.strategy` on every column using the `lake-pii-classification` skill.
5. Add appropriate `checks` (`not_null`, `unique`, `min`, `max`, `accepted_values`).
6. Register the dataset in `workspaces/<ws>/pipeline.yaml` under `datasets:`.

## Verification

Run offline validation before any execution:
```bash
lake-forge validate <ws> --require-catalog
```
Exit code must be `0`.
