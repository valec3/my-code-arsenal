---
name: doc-calendar-governance
description: >-
  Use this skill when scheduling, previewing, or troubleshooting document review deadlines
  and Google Calendar reminders in a `doc-sentinel` workspace.
---

# Document Calendar Governance

Schedule idempotent review deadlines and advance reminders via Google Calendar or offline `.ics` exports.

## Steps

1. Verify `review_due` (`YYYY-MM-DD`) and `remind_days_before` (e.g., `[30, 7]`) in `workspaces/<ws>/sentinel.yaml`.
2. Always preview planned events first without touching Google Calendar:
   ```bash
   doc-sentinel sync-calendar <ws> --dry-run
   ```
3. For offline testing or environments without GCP credentials, export `.ics` files:
   ```bash
   doc-sentinel sync-calendar <ws> --ics-only
   ```
4. Only after explicit human confirmation and `.env` verification (`GOOGLE_SERVICE_ACCOUNT_FILE` or OAuth2 refresh token), run:
   ```bash
   doc-sentinel sync-calendar <ws>
   ```

## Notes

Event IDs are deterministic hashes of `(workspace, doc_id, offset)`, so re-running `sync-calendar` updates existing events cleanly without creating duplicates.
