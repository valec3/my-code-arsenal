---
name: ops-access-audit
description: >-
  Use this skill when auditing `workspaces/<ws>/access_roster.yaml` for offboarded
  users with active accounts or overdue privilege reviews.
---

# Ops Access & Offboarding Audit

Verify least-privilege and offboarding compliance across systems.

## Steps

1. Run offline access audit:
   ```bash
   ops-sentinel audit-access <ws> --json
   ```
2. Flag any `critical` finding (`employment_status: offboarded` with `accounts[].status: active`) for immediate revocation.
3. Flag `warning` findings (overdue `last_reviewed` > `review_max_age_days` or missing review date).
