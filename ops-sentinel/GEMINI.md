# ops-sentinel — Reglas para Agentes (Gemini / Antigravity)

Este archivo aplica a `ops-sentinel/` y sus subdirectorios. Las reglas globales de aislamiento del monorepo están en [`../AGENT.md`](../AGENT.md) y [`../.agents/rules`](../.agents/rules).

## Propósito y Flujo Obligatorio

`ops-sentinel` es una torre de control genérica para operaciones de TI: monitoreo HTTP/SSL/backups, auditoría de accesos (onboarding/offboarding DPO) y sincronización con Notion CMDB / Telegram / Discord.

```text
workspaces/<ws>/ops.yaml + access_roster.yaml
      │
      ├──▶ ops-sentinel watchdog <ws> [--notify]   (HTTP + TLS + frescura de backups)
      ├──▶ ops-sentinel audit-access <ws>          (detecta bajas con accesos activos)
      └──▶ ops-sentinel sync-cmdb <ws> [--dry-run] (actualiza CMDB en Notion)
```

## Reglas Estrictas

1. **Core agnóstico**: `src/ops_sentinel/` es 100% genérico. Nunca pongas URLs, nombres de servidores ni personas reales dentro de `src/`. Todo va en `workspaces/<ws>/`.
2. **Aprobación humana**: Nunca ejecutes `ops-sentinel watchdog <ws> --notify` ni `ops-sentinel sync-cmdb <ws>` (sin `--dry-run`) contra entornos reales sin aprobación explícita del usuario.
3. **Sin PII en rosters**: En `access_roster.yaml` usá `person_id` opacos (ej. `user-01`) y roles; nunca guardes contraseñas ni tokens en YAML.
4. **Comandos aislados**: Ejecutá Python/CLI siempre dentro de `ops-sentinel/` usando `.\.venv\Scripts\python.exe` (Windows) o `.venv/bin/python` (Linux/macOS).
