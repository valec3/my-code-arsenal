# doc-sentinel — Reglas para Agentes (Gemini / Antigravity)

Este archivo aplica a `doc-sentinel/` y sus subdirectorios. Las reglas globales de aislamiento del monorepo están en [`../AGENT.md`](../AGENT.md) y [`../.agents/rules`](../.agents/rules).

## Propósito y Flujo Obligatorio

`doc-sentinel` es un motor genérico de gobierno documental, auditoría normativa y vencimientos con Google Calendar. La IA redacta rulesets declarativos y analiza *gaps* usando salidas ya sanitizadas; **el humano aprueba documentos y sincroniza calendarios**.

```text
doc-sentinel scan <ws>         →  workspaces/<ws>/.doc_catalog.md (texto con PII enmascarada)
      │
      ▼  el agente lee el catálogo y carga skills de .agents/skills/
rulesets/*.yaml + informe de gaps
      │
      ▼  auditoría determinística offline
doc-sentinel audit <ws>        →  Exit 0 limpio | Exit 3 incumplimiento / vencimiento
      │
      ▼  simulación obligatoria antes de tocar Google Calendar API
doc-sentinel sync-calendar <ws> --dry-run
      │
      ▼  solo con aprobación explícita del humano
doc-sentinel sync-calendar <ws>
```

## Reglas Estrictas de Privacidad y Aislamiento

1. **Leer solo el catálogo sanitizado**: No leas documentos crudos con datos personales reales ni archivos `.env` cuando existan datos sensibles. Usá `workspaces/<ws>/.doc_catalog.md` generado por `scan` (que ya enmascara emails, DNI/RUC, teléfonos y tokens).
2. **Core agnóstico**: `src/doc_sentinel/` es 100% genérico. Nunca agregues reglas específicas de una empresa o industria dentro de `src/`. Todo va en `workspaces/<ws>/rulesets/` y `sentinel.yaml`.
3. **Aprobación humana para integraciones**: Nunca ejecutes `doc-sentinel sync-calendar <ws>` (sin `--dry-run` ni `--ics-only`), `doc-sentinel sync-notion <ws>` (sin `--dry-run`) ni `doc-sentinel audit <ws> --notify` sin aprobación explícita del usuario.
4. **Comandos aislados**: Ejecutá Python/CLI siempre dentro de `doc-sentinel/` usando `.\.venv\Scripts\python.exe` (Windows) o `.venv/bin/python` (Linux/macOS).

## Comandos Disponibles

- `doc-sentinel init <nombre>` — Crea un workspace aislado desde `workspaces/_template` (idempotente).
- `doc-sentinel scan <ws>` — Extrae texto de PDF/DOCX/MD, calcula SHA-256, redacta PII y escribe `.doc_catalog.md`.
- `doc-sentinel audit <ws> [--json] [--as-of YYYY-MM-DD] [--notify]` — Evalúa `rulesets/*.yaml` y fechas de vencimiento. Exit `0` limpio, `3` incumplimiento.
- `doc-sentinel sync-calendar <ws> [--dry-run] [--ics-only] [--json]` — Sincroniza vencimientos y recordatorios en Google Calendar (idempotente) o genera `.ics`.
- `doc-sentinel sync-notion <ws> [--dry-run] [--json]` — Audita y sincroniza el estado de cada documento a una base de datos de Notion.
