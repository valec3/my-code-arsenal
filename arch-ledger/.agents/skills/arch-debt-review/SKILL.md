---
name: arch-debt-review
description: >-
  Use this skill when running `arch-ledger analyze` on a Git repository to diagnose
  churn hotspots, hidden temporal coupling, bus factor risks, and delivery health.
---

# Architecture Debt & Delivery Review

Interpret Git mining signals objectively for Lead Tech and CTO decision-making.

## Steps

1. Run read-only analysis on the target repository:
   ```bash
   arch-ledger analyze <repo_path> --days 90 --json
   ```
2. Cross-reference the four signals:
   - **Hotspots**: Files with both high commit frequency and high line churn are primary refactor candidates.
   - **Temporal Coupling**: Files changing together (`coupling_ratio >= 0.6` and `shared_commits >= 3`) without explicit contracts indicate hidden architectural coupling.
   - **Bus Factor**: Modules flagged `at_risk: true` (>= 80% commits by one author) need pairing, docs, or review rotation.
   - **Delivery Health**: Elevated `fix_ratio` (> 0.40) combined with high `median_files_per_commit` signals brittle changes and missing tests.
3. Recommend concrete ADRs or targeted refactors backed by the measured numbers.
