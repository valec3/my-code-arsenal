---
name: doc-compliance-review
description: >-
  Use this skill when reviewing a `doc-sentinel` workspace for legal/DPO compliance gaps,
  missing clauses, expired documents, or unexpected SHA-256 document modifications.
---

# Document Compliance Review (DPO Audit)

Perform a structured compliance review combining deterministic rule checks with semantic gap analysis on scrubbed catalog previews.

## Workflow

1. Run `doc-sentinel scan <ws>` (only if `.doc_catalog.md` is missing or stale) to produce a PII-scrubbed catalog.
2. Run deterministic audit:
   ```bash
   doc-sentinel audit <ws> --json
   ```
3. Inspect `workspaces/<ws>/.doc_catalog.md` alongside the audit JSON:
   - Flag any document where `changed_since_last_scan` is `true` so the owner confirms the edit.
   - Flag `pii_redactions` counts inside policy templates (templates should not contain real emails/IDs/phones).
   - Identify semantic ambiguities or missing cross-references that regex rules alone cannot catch, quoting the exact section heading.
4. Present findings grouped by **CRITICAL** (failed `error` rules or expired `review_due`), **WARNING**, and **REMEDIATION**.
