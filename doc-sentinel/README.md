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

---

## Guía de Integraciones (Capa Gratuita)

Todas las credenciales van aisladas en `workspaces/<nombre>/.env` (ignorado por Git).

### 1. Google Calendar (`sync-calendar`)

Tenés dos formas de autenticarte (elegí una en `workspaces/<nombre>/.env`):

* **Opción A — Service Account (recomendada para CLI/cron)**:
  1. En Google Cloud Console habilitá **Google Calendar API** y creá una **Service Account** con su clave JSON (guardala fuera de Git o en una ruta local segura).
  2. En **Google Calendar (web) → Configuración y uso compartido** de tu calendario, agregá el correo de la Service Account (`...@...iam.gserviceaccount.com`) con permiso **Hacer cambios en eventos**.
  3. Configurá en `.env`:
     ```dotenv
     GOOGLE_CALENDAR_ID=tu_correo@gmail.com
     GOOGLE_SERVICE_ACCOUNT_FILE=C:\ruta\segura\sa-calendar.json
     ```
* **Opción B — OAuth2 Refresh Token**:
  ```dotenv
  GOOGLE_CALENDAR_ID=primary
  GOOGLE_CLIENT_ID=...
  GOOGLE_CLIENT_SECRET=...
  GOOGLE_REFRESH_TOKEN=...
  ```

Verificá primero sin escribir nada con `.\.venv\Scripts\doc-sentinel.exe sync-calendar mi-empresa --dry-run` (o usá `--ics-only` para exportar `.ics` sin credenciales).

### 2. Notion — Matriz de Cumplimiento (`sync-notion`)

1. Creá una **Internal Integration** en [notion.so/my-integrations](https://www.notion.so/my-integrations) y copiá el token (`NOTION_TOKEN`).
2. Creá una **Database** en Notion con estas **8 propiedades exactas**:
   * `Title` (*Title*)
   * `Doc ID` (*Text / Rich text*)
   * `Category` (*Select*)
   * `Owner` (*Text / Rich text*)
   * `Status` (*Select* — opciones: `Compliant`, `Due Soon`, `Non-Compliant`)
   * `Review Due` (*Date*)
   * `SHA256` (*Text / Rich text*)
   * `Failed Rules` (*Text / Rich text*)
3. En la página de esa base de datos (`••• → Connections`), vinculá tu integración y copiá el `NOTION_DATABASE_ID` de la URL.
4. Activá `notion.enabled: true` en `workspaces/<nombre>/sentinel.yaml` y cargá las variables en `.env`:
   ```dotenv
   NOTION_TOKEN=ntn_...
   NOTION_DATABASE_ID=...
   ```
5. Probá el plan con `.\.venv\Scripts\doc-sentinel.exe sync-notion mi-empresa --dry-run`.

### 3. Telegram — Alertas de Auditoría (`audit --notify`)

1. Creá un bot con `@BotFather` en Telegram para obtener `TELEGRAM_BOT_TOKEN`.
2. Escribile un mensaje al bot y consultá `https://api.telegram.org/bot<TOKEN>/getUpdates` para obtener tu `TELEGRAM_CHAT_ID`.
3. Activá `enabled: true` en el bloque `notifications` (`type: telegram`) de `workspaces/<nombre>/sentinel.yaml`, completá `.env` y ejecutá:
   ```powershell
   .\.venv\Scripts\doc-sentinel.exe audit mi-empresa --notify
   ```
