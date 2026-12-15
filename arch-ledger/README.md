# arch-ledger

> CLI genérico y local-first de **Ingeniería Basada en Evidencia**: minería de repositorios Git (hotspots, acoplamiento temporal, bus factor y métricas de entrega) + gobierno de **ADRs (*Architecture Decision Records*) con impacto DPO**, persistido en **DuckDB** y con skills nativas para **Gemini / Antigravity**.

## Qué problema resuelve

Permite tomar decisiones de arquitectura y liderazgo técnico (Lead Tech / CTO) con datos objetivos del código en lugar de intuición:

```text
Cualquier Repo Git local
      ├──▶ arch-ledger analyze <repo> [--days 90] [--save-db metrics.duckdb]
      │      • Hotspots (churn por archivo)
      │      • Acoplamiento temporal oculto (archivos que cambian juntos)
      │      • Bus factor por módulo
      │      • Cadencia y ratio fix/feat (Conventional Commits)
      └──▶ arch-ledger adr-new / adr-audit <docs/adrs>
             • Plantillas ADR con sección obligatoria de Impacto DPO/Privacidad
```

## Instalación (aislada dentro de `arch-ledger/`)

```powershell
cd arch-ledger
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Uso rápido

```powershell
# Analizar cualquier repositorio Git (últimos 90 días)
.\.venv\Scripts\arch-ledger.exe analyze .. --days 90

# Crear y auditar ADRs
.\.venv\Scripts\arch-ledger.exe adr-new ./docs/adrs "Adoptar DuckDB para analytics local" --owner "Tech Lead"
.\.venv\Scripts\arch-ledger.exe adr-audit ./docs/adrs
```

## Tests y Linter

```powershell
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check src tests
```
