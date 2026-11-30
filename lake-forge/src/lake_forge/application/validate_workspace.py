"""Offline contract, SQL syntax, and DPO PII validation use cases."""

from __future__ import annotations

from pathlib import Path

import duckdb
import yaml
from pydantic import ValidationError

from lake_forge.application.workspace_config import (
    load_catalog_tables,
    load_contract,
    load_pipeline_spec,
)
from lake_forge.domain.pii_heuristics import audit_contract_pii, audit_gold_sql
from lake_forge.domain.reports import AuditFinding, ValidationReport


def list_sql_files(directory: Path) -> list[Path]:
    """Return sorted .sql files inside directory if it exists."""
    return sorted(directory.glob("*.sql")) if directory.exists() else []


def _validate_sql_syntax(sql_path: Path, target: str) -> list[AuditFinding]:
    sql_text = sql_path.read_text(encoding="utf-8")
    if not sql_text.strip():
        return [AuditFinding(severity="warning", target=target, message="SQL file is empty.")]
    try:
        if not duckdb.extract_statements(sql_text):
            return [
                AuditFinding(
                    severity="warning",
                    target=target,
                    message="SQL file contains no executable statements.",
                )
            ]
    except duckdb.ParserException as exc:
        return [AuditFinding(severity="error", target=target, message=f"SQL syntax error: {exc}")]
    return []


def validate_workspace(workspace_dir: Path, require_catalog: bool = False) -> ValidationReport:
    """Validate pipeline.yaml, contracts, SQL syntax, and DPO rules offline."""
    findings: list[AuditFinding] = []
    try:
        spec = load_pipeline_spec(workspace_dir)
    except (FileNotFoundError, ValidationError, yaml.YAMLError, ValueError) as exc:
        return ValidationReport(
            valid=False,
            findings=[AuditFinding(severity="error", target="pipeline.yaml", message=str(exc))],
        )

    catalog = load_catalog_tables(workspace_dir)
    if require_catalog and not catalog:
        findings.append(
            AuditFinding(
                severity="warning",
                target=".lake_catalog.json",
                message="No catalog found. Run 'lake-forge inspect' to verify column drift.",
            )
        )

    seen: set[str] = set()
    for ds in spec.datasets:
        if ds.name.lower() in seen:
            findings.append(
                AuditFinding(
                    severity="error",
                    target=ds.name,
                    message=f"Duplicate dataset name '{ds.name}' in pipeline.yaml.",
                )
            )
        seen.add(ds.name.lower())

        try:
            contract = load_contract(workspace_dir, ds.contract)
        except (FileNotFoundError, ValidationError, yaml.YAMLError, ValueError) as exc:
            findings.append(AuditFinding(severity="error", target=ds.contract, message=str(exc)))
            continue

        if contract.dataset != ds.name:
            findings.append(
                AuditFinding(
                    severity="error",
                    target=ds.contract,
                    message=f"Contract dataset '{contract.dataset}' does not match '{ds.name}'.",
                )
            )

        catalog_table = catalog.get(ds.source_table.lower())
        if catalog and catalog_table is None:
            findings.append(
                AuditFinding(
                    severity="error",
                    target=ds.source_table,
                    message="Source table not found in .lake_catalog.json.",
                )
            )
        findings.extend(audit_contract_pii(contract=contract, catalog_table=catalog_table))

    for sql_file in list_sql_files((workspace_dir / spec.models.silver_dir).resolve()):
        findings.extend(_validate_sql_syntax(sql_file, f"silver/{sql_file.name}"))

    for sql_file in list_sql_files((workspace_dir / spec.models.gold_dir).resolve()):
        rel_target = f"gold/{sql_file.name}"
        findings.extend(_validate_sql_syntax(sql_file, rel_target))
        findings.extend(audit_gold_sql(rel_target, sql_file.read_text(encoding="utf-8")))

    return ValidationReport(
        valid=not any(f.severity == "error" for f in findings),
        findings=findings,
    )


def audit_pii_workspace(workspace_dir: Path) -> ValidationReport:
    """Run DPO audit requiring catalog verification."""
    return validate_workspace(workspace_dir=workspace_dir, require_catalog=True)
