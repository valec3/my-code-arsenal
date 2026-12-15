# ops-sentinel

> Torre de control genérica y local-first de **Operaciones TI**: watchdog HTTP / SSL / Backups, auditoría de accesos (onboarding/offboarding DPO), alertas por **Telegram / Discord** y CMDB en **Notion**, con skills nativas para **Gemini / Antigravity**.

## Qué problema resuelve

Centraliza el monitoreo operativo y control de accesos sin acoplar datos de ninguna empresa en el código:

```text
workspaces/<ws>/ops.yaml + access_roster.yaml
      ├──▶ ops-sentinel watchdog <ws> [--notify]   (HTTP + SSL + frescura/tamaño de backups)
      ├──▶ ops-sentinel audit-access <ws>          (detecta ex-empleados con accesos activos)
      └──▶ ops-sentinel sync-cmdb <ws> [--dry-run] (actualiza estado de servicios en Notion)
```

## Instalación (aislada dentro de `ops-sentinel/`)

```powershell
cd ops-sentinel
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Uso rápido

```powershell
.\.venv\Scripts\ops-sentinel.exe init mi-infra
.\.venv\Scripts\ops-sentinel.exe watchdog mi-infra
.\.venv\Scripts\ops-sentinel.exe audit-access mi-infra
.\.venv\Scripts\ops-sentinel.exe sync-cmdb mi-infra --dry-run
```

## Tests y Linter

```powershell
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check src tests
```
