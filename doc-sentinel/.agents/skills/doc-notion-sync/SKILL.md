---
name: doc-notion-sync
description: >-
  Use this skill when configuring or syncing a `doc-sentinel` compliance matrix
  to a Notion database using `sync-notion`.
---

# Document Notion Governance Sync

Synchronize audit status, SHA-256 hashes, failed rules, and review dates into a Notion database without exposing raw document text.

## Required Notion Database Properties

Ensure the target Notion database has these exact property names and types:
- `Title` (Title)
- `Doc ID` (Rich text)
- `Category` (Select)
- `Owner` (Rich text)
- `Status` (Select: `Compliant`, `Due Soon`, `Non-Compliant`)
- `Review Due` (Date)
- `SHA256` (Rich text)
- `Failed Rules` (Rich text)

## Steps

1. Set `notion.enabled: true` in `workspaces/<ws>/sentinel.yaml` and configure `NOTION_TOKEN` + `NOTION_DATABASE_ID` in `workspaces/<ws>/.env`.
2. Preview sync status locally without calling Notion:
   ```bash
   doc-sentinel sync-notion <ws> --dry-run --json
   ```
3. Only after human confirmation, execute live sync:
   ```bash
   doc-sentinel sync-notion <ws>
   ```
