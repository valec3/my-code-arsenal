# lake-forge — Reglas para Agentes (Gemini / Antigravity)

Este archivo aplica a `lake-forge/` y sus subdirectorios. Las reglas globales de aislamiento del monorepo están en [`../AGENT.md`](../AGENT.md) y [`../.agents/rules`](../.agents/rules).

## Propósito y Flujo Obligatorio

`lake-forge` es un motor genérico de Lakehouse, Calidad de Datos y Privacidad (DPO). La IA actúa como diseñadora de contratos y modelos SQL declarativos; **el humano aprueba y ejecuta**.

```text
lake-forge inspect <ws>   →  workspaces/<ws>/.lake_catalog.md (solo esquema)
      │
      ▼  el agente lee el catálogo y carga skills de .agents/skills/
contracts/*.yaml + models/*.sql
      │
      ▼  validación offline obligatoria
lake-forge validate <ws>  +  lake-forge audit-pii <ws>
      │
      ▼  plan sin credenciales ni escrituras
lake-forge run <ws> --dry-run
      │
      ▼  solo con aprobación explícita del humano
lake-forge run <ws>
```

## Reglas Estrictas de Seguridad y Privacidad (DPO)

1. **Cero PII real en prompts**: Nunca leas archivos `.env`, dumps crudos en `data/raw/`, ni ejecutes queries `SELECT` contra MariaDB o Postgres para ver filas reales. Leé únicamente `workspaces/<ws>/.lake_catalog.md`.
2. **Aislamiento de workspaces**: Cuando el usuario pida modelar o agregar tablas para un proyecto, escribí **solo** en `workspaces/<ws>/contracts/` y `workspaces/<ws>/models/`. No modifiques `src/` ni `workspaces/_template/` salvo que el pedido sea explícitamente sobre el core de `lake-forge`.
3. **Aprobación humana**: Nunca ejecutes `lake-forge run <ws>` (sin `--dry-run`) ni `lake-forge inspect <ws>` contra bases productivas sin aprobación explícita del usuario.
4. **Cero `SELECT *` en Gold**: Todo modelo en `models/gold/*.sql` debe proyectar columnas explícitas y leer desde tablas `silver_*` ya anonimizadas.
5. **No acoplar el core**: `src/lake_forge/` es 100% genérico y agnóstico del dominio de negocio. Jamás pongas nombres de tablas o reglas específicas de una empresa dentro de `src/`.
6. **Comandos aislados**: Ejecutá Python/CLI siempre dentro de `lake-forge/` usando `.\.venv\Scripts\python.exe` (Windows) o `.venv/bin/python` (Linux/macOS).

## Comandos Disponibles

- `lake-forge init <nombre>` — Crea un workspace desde `workspaces/_template` (idempotente).
- `lake-forge inspect <ws> [--tables t1,t2]` — Extrae solo metadatos (`INFORMATION_SCHEMA` o headers) y genera `.lake_catalog.md`.
- `lake-forge validate <ws> [--json] [--require-catalog]` — Valida contratos, sintaxis SQL DuckDB y reglas DPO 100% offline. Exit `0` limpio, `2` error.
- `lake-forge audit-pii <ws> [--json]` — Auditoría DPO estricta sobre contratos, drift contra catálogo y modelos Gold. Exit `0` limpio, `3` hallazgo crítico.
- `lake-forge run <ws> --dry-run [--json]` — Muestra el plan sin tocar orígenes ni destinos.
- `lake-forge run <ws>` — Ejecuta extracción minimizada, calidad, anonimización Silver, modelos SQL y publicación a Sinks + Notifiers.
