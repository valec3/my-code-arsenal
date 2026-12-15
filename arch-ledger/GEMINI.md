# arch-ledger — Reglas para Agentes (Gemini / Antigravity)

Este archivo aplica a `arch-ledger/` y sus subdirectorios. Las reglas globales de aislamiento del monorepo están en [`../AGENT.md`](../AGENT.md) y [`../.agents/rules`](../.agents/rules).

## Propósito y Flujo

`arch-ledger` extrae evidencia objetiva de cualquier repositorio Git (hotspots, acoplamiento temporal, bus factor y cadencia) y audita ADRs con sección obligatoria de impacto DPO.

```text
arch-ledger analyze <repo> [--days 90] [--json]
arch-ledger adr-new <adr_dir> "<title>" --owner "<owner>" --dpo-impact <level>
arch-ledger adr-audit <adr_dir> [--json]
```

## Reglas Estrictas

1. **Core genérico**: Nunca pongas rutas ni reglas específicas de una empresa dentro de `src/arch_ledger/`.
2. **Solo lectura sobre repositorios externos**: `analyze` solo ejecuta `git log` en modo solo lectura; nunca modifiques repositorios analizados.
3. **ADRs con evidencia y DPO**: Todo ADR debe incluir `Context`, `Decision`, `Tradeoffs` y `DPO / Privacy Impact`, y pasar `arch-ledger adr-audit`.
4. **Comandos aislados**: Ejecutá Python/CLI siempre dentro de `arch-ledger/` usando `.\.venv\Scripts\python.exe` (Windows) o `.venv/bin/python` (Linux/macOS).
