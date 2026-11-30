# lake-forge

> Motor genérico, local-first y declarativo de **Lakehouse, Calidad de Datos y Privacidad (DPO)** sobre **DuckDB**, con skills nativas para **Gemini / Antigravity**.

## Qué problema resuelve

Permite analizar datos de múltiples orígenes (MariaDB, CSV, Parquet) sin hardcodear lógica de negocio ni exponer datos personales reales (PII) hacia capas analíticas o agentes de IA:

```text
Origen (MariaDB / CSV / Parquet)
      │  lake-forge inspect <ws>       (solo metadatos, cero filas reales)
      ▼
workspaces/<ws>/.lake_catalog.md       (el agente lee esquema + skills de .agents/skills/)
      │
      ▼  agente redacta contratos y SQL
contracts/*.yaml + models/*.sql
      │  lake-forge validate <ws>      (offline: contratos, SQL DuckDB y heurísticas DPO)
      │  lake-forge audit-pii <ws>     (auditoría de fugas PII y drift contra catálogo)
      ▼
lake-forge run <ws> [--dry-run]        (Bronze -> Calidad -> Silver anonimizado -> Gold -> Sinks/Alertas)
```

## Características principales

- **100% Genérico por Workspaces**: El núcleo en `src/lake_forge/` no conoce tablas de ninguna empresa. Cada proyecto vive aislado en `workspaces/<nombre>/` con su `.env`, `pipeline.yaml`, `contracts/` y `models/`.
- **Arquitectura Hexagonal**: Puertos (`SourcePort`, `SinkPort`, `NotifierPort`, `CatalogWriterPort`) desacoplados de adaptadores (`MariaDBSource` vía `PyMySQL`, `FileSource`, `DuckDBEngine`, `ParquetSink`, `PostgresSink` para Supabase o Postgres propio, `TelegramNotifier`).
- **Privacy by Design (DPO)**: Minimización automática (solo extrae columnas declaradas en el contrato), anonimización determinística (`hmac_sha256` para mantener integridad referencial sin exponer IDs), `mask`, `bucket`, `drop`, y prohibición de `SELECT *` en modelos Gold.
- **Nativo para Gemini / Antigravity**: Incluye `GEMINI.md` y `.agents/skills/` (`lake-pii-classification`, `lake-contracts`, `lake-sql-modeling`, `lake-dpo-audit`).

## Requisitos

- Python `>= 3.12`

## Instalación (aislada dentro de `lake-forge/`)

```bash
cd lake-forge
python -m venv .venv
```

En Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

En Linux / macOS:

```bash
.venv/bin/python -m pip install -e ".[dev]"
```

## Uso rápido

```powershell
# 1. Crear un workspace aislado desde la plantilla
.\.venv\Scripts\lake-forge.exe init mi-proyecto

# 2. Configurar credenciales locales
Copy-Item workspaces/mi-proyecto/.env.example workspaces/mi-proyecto/.env

# 3. Inspeccionar solo esquema (sin leer filas)
.\.venv\Scripts\lake-forge.exe inspect mi-proyecto

# 4. Validar contratos, sintaxis SQL y reglas DPO (100% offline)
.\.venv\Scripts\lake-forge.exe validate mi-proyecto --require-catalog
.\.venv\Scripts\lake-forge.exe audit-pii mi-proyecto

# 5. Simular plan y ejecutar pipeline
.\.venv\Scripts\lake-forge.exe run mi-proyecto --dry-run
.\.venv\Scripts\lake-forge.exe run mi-proyecto
```

## Tests y Linter

```powershell
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check src tests
```

---

## Visualización BI: Metabase OSS + Gemini AI (sobre Supabase `analytics`)

Una vez que `PostgresSink` publica tus tablas Gold (ya anonimizadas y agregadas) en el schema `analytics`, podés conectar **Metabase OSS** con **Metabot (Gemini AI)** sin exponer PII ni escribir código frontend.

### 1. Crear usuario solo lectura en Supabase

Ejecutá en el **SQL Editor** de Supabase:

```sql
CREATE ROLE metabase_ro WITH LOGIN PASSWORD 'PON_UNA_PASSWORD_FUERTE_AQUI';

GRANT USAGE ON SCHEMA analytics TO metabase_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO metabase_ro;

-- Mantiene SELECT automático cuando lake-forge recree las tablas Gold
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA analytics
GRANT SELECT ON TABLES TO metabase_ro;
```

> Al conectar desde Metabase usando el **Session Pooler** de Supabase (puerto `5432`, IPv4), el usuario debe incluir tu project-ref: `metabase_ro.<project-ref>`.

### 2. Desplegar Metabase en Dokploy (`docker-compose.yml`)

Creá un servicio **Compose** en Dokploy (sin publicar `:3000` en el host para evitar colisión con Dokploy; exponelo vía **Domains** apuntando al servicio `metabase`, puerto `3000`):

```yaml
services:
  metabase:
    image: metabase/metabase:latest
    restart: unless-stopped
    environment:
      MB_DB_TYPE: postgres
      MB_DB_DBNAME: metabase_app
      MB_DB_PORT: 5432
      MB_DB_USER: metabase
      MB_DB_PASS: ${METABASE_DB_PASS}
      MB_DB_HOST: metabase-db
      JAVA_TIMEZONE: America/Lima
    depends_on:
      metabase-db:
        condition: service_healthy
    networks:
      - dokploy-network

  metabase-db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: metabase_app
      POSTGRES_USER: metabase
      POSTGRES_PASSWORD: ${METABASE_DB_PASS}
    volumes:
      - metabase_pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U metabase -d metabase_app"]
      interval: 10s
      timeout: 5s
      retries: 5
    networks:
      - dokploy-network

volumes:
  metabase_pg_data:

networks:
  dokploy-network:
    external: true
```

En **Environment** de Dokploy definí `METABASE_DB_PASS=<password_segura>`.

### 3. Activar Gemini AI (Metabot)

1. Conectá la base **PostgreSQL** en Metabase usando `metabase_ro.<project-ref>` (solo verá el schema `analytics`).
2. Entrá a **Admin Settings → Settings → AI / LLM** (Metabase 60+ OSS).
3. Seleccioná **Google Gemini** y pegá tu API key.
4. Usá **`Ctrl+E`** / **`Cmd+E`** para consultar tus tablas Gold en lenguaje natural.
