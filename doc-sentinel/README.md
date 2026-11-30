# doc-sentinel

> Auditor genérico, local-first y declarativo de **Gobierno Documental, Reglamentos, Consentimientos y Cumplimiento (DPO)** con sincronización idempotente a **Google Calendar** (o exportación `.ics`) y skills nativas para **Gemini / Antigravity**.

## Qué problema resuelve

Controla versiones (SHA-256), vencimientos y cumplimiento de políticas, reglamentos internos, contratos y consentimientos en PDF, DOCX o Markdown sin acoplar reglas de negocio en el código:

```text
Documentos (PDF / DOCX / MD)
      │  doc-sentinel scan <ws>         (extrae texto, SHA-256 y enmascara PII accidental)
      ▼
workspaces/<ws>/.doc_catalog.md         (índice seguro para Gemini / Antigravity)
      │
      ├──▶ doc-sentinel audit <ws>      (reglas declarativas YAML + control de vencimientos)
      └──▶ doc-sentinel sync-calendar <ws> [--dry-run | --ics-only]
```

## Características principales

- **100% Genérico por Workspaces**: Las reglas normativas (`rulesets/*.yaml`) y el registro (`sentinel.yaml`) viven aislados en `workspaces/<nombre>/`.
- **Privacy by Design**: Incluye scrubber automático (`pii_scrubber.py`) que redacta emails, teléfonos, documentos de identidad y tokens antes de generar `.doc_catalog.md`.
- **Trazabilidad e Integridad**: Guarda historial de hashes `SHA-256` en SQLite local (`.sentinel.db`) para detectar cualquier alteración en un documento aprobado.
- **Google Calendar Idempotente**: Usa `event_id` determinístico (`POST` + actualización `PUT` ante `409`) para no duplicar recordatorios al re-ejecutar. Incluye adaptador offline `.ics`.
- **Matriz Visual en Notion y Alertas en Telegram**: `sync-notion` actualiza el estado de cada documento (`Compliant`, `Due Soon`, `Non-Compliant`), su hash `SHA-256` y reglas fallidas en Notion; `audit --notify` envía alertas a Telegram o terminal.
- **Nativo para Gemini / Antigravity**: `GEMINI.md` + `.agents/skills/` (`doc-ruleset-authoring`, `doc-compliance-review`, `doc-calendar-governance`, `doc-notion-sync`).

## Requisitos

- Python `>= 3.12`

## Instalación (aislada dentro de `doc-sentinel/`)

```powershell
cd doc-sentinel
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Uso rápido

```powershell
# 1. Crear workspace aislado desde plantilla
.\.venv\Scripts\doc-sentinel.exe init mi-empresa

# 2. Escanear documentos y generar catálogo limpio (sin PII)
.\.venv\Scripts\doc-sentinel.exe scan mi-empresa

# 3. Auditar contra rulesets YAML (y opcionalmente alertar por Telegram/stdout)
.\.venv\Scripts\doc-sentinel.exe audit mi-empresa
.\.venv\Scripts\doc-sentinel.exe audit mi-empresa --notify

# 4. Previsualizar o sincronizar recordatorios en Google Calendar (o .ics)
.\.venv\Scripts\doc-sentinel.exe sync-calendar mi-empresa --dry-run
.\.venv\Scripts\doc-sentinel.exe sync-calendar mi-empresa --ics-only
.\.venv\Scripts\doc-sentinel.exe sync-calendar mi-empresa

# 5. Previsualizar o sincronizar matriz de cumplimiento en Notion
.\.venv\Scripts\doc-sentinel.exe sync-notion mi-empresa --dry-run
.\.venv\Scripts\doc-sentinel.exe sync-notion mi-empresa
```

## Tests y Linter

```powershell
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check src tests
```
