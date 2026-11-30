---
name: doc-ruleset-authoring
description: >-
  Use this skill when creating or updating declarative compliance rulesets under
  `workspaces/<ws>/rulesets/*.yaml` or registering documents in `sentinel.yaml`.
---

# Document Ruleset Authoring

Create reusable, deterministic compliance checklists for regulations, privacy notices, consents, or contracts.

## Steps

1. Read `workspaces/<ws>/.doc_catalog.md` to review document structure and section headings.
2. Author or update `workspaces/<ws>/rulesets/<name>.yaml` following [ruleset.example.yaml](./resources/ruleset.example.yaml).
3. Choose the appropriate `check_type`:
   - `any_pattern`: At least one regex matches (ideal for multilingual/synonym clauses).
   - `all_patterns`: Every listed regex must match.
   - `forbidden_pattern`: Fails if any regex matches (e.g., `[TODO]`, `[COMPLETAR]`, prohibited disclaimers).
   - `min_words`: Ensures a policy is not an empty stub.
4. Include actionable `remediation` text on every rule so audits produce clear action items.
5. Register the document in `workspaces/<ws>/sentinel.yaml` with `review_due` and `remind_days_before`.

## Verification

```bash
doc-sentinel audit <ws> --json
```
