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
