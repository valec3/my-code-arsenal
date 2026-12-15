---
name: ops-watchdog-config
description: >-
  Use this skill when adding or modifying HTTP, SSL/TLS, or backup targets in
  `workspaces/<ws>/ops.yaml` for `ops-sentinel`.
---

# Ops Watchdog Configuration

Configure declarative infrastructure checks without hardcoding environment logic.

## Steps

1. Edit `workspaces/<ws>/ops.yaml`:
   - `http_targets`: set `id`, `url`, `expected_status`, and `timeout_seconds`.
   - `ssl_targets`: set `id`, `host`, `port` (default `443`), and `warn_days_before`.
   - `backup_targets`: set `path_glob`, `max_age_hours`, and `min_size_bytes`.
2. Verify offline config and run probes without dispatching external alerts:
   ```bash
   ops-sentinel watchdog <ws> --json
   ```
3. Only dispatch `--notify` (Telegram/Discord) after human confirmation.
