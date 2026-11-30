"""Pure DPO heuristics for unguarded PII columns and Gold SQL projections."""

from __future__ import annotations

import re

from lake_forge.domain.contracts import DataContract, PiiStrategy
from lake_forge.domain.reports import AuditFinding, TableSchema

SUSPECT_PII_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"(^|_)(email|correo|mail)(_|$)", "Possible email identifier"),
    (r"(^|_)(dni|ruc|ssn|nif|curp|passport|pasaporte|cedula)(_|$)", "Possible government ID"),
    (r"(^|_)(phone|telefono|celular|mobile|whatsapp)(_|$)", "Possible phone number"),
    (r"(^|_)(first_name|last_name|nombre|apellido|full_name)(_|$)", "Possible personal name"),
    (r"(^|_)(address|direccion|domicilio|street)(_|$)", "Possible physical address"),
    (r"(^|_)(birth|nacimiento|dob)(_|$)", "Possible birth date quasi-identifier"),
    (r"(^|_)(password|passwd|secret|token|api_key)(_|$)", "Possible credential or secret"),
    (r"(^|_)(diagnosis|diagnostico|historia|clinical|medical)(_|$)", "Possible sensitive health field"),
    (r"(^|_)(salary|sueldo|income|ingreso)(_|$)", "Possible sensitive financial field"),
)

_SQL_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
_SQL_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_SELECT_STAR_RE = re.compile(r"\bselect\s+\*", re.IGNORECASE)


def match_pii_heuristic(column_name: str) -> str | None:
    """Return a reason string when column_name matches common PII tokens."""
    lowered = column_name.strip().lower()
    for pattern, reason in SUSPECT_PII_PATTERNS:
        if re.search(pattern, lowered):
            return reason
    return None


def audit_contract_pii(
    contract: DataContract,
    catalog_table: TableSchema | None = None,
) -> list[AuditFinding]:
    """Check a contract and optional catalog schema for unguarded PII columns."""
    findings: list[AuditFinding] = []
    contract_cols = {c.name.lower(): c for c in contract.columns}

    for col in contract.columns:
        reason = match_pii_heuristic(col.name)
        if reason and col.pii.strategy == PiiStrategy.NONE and not col.pii.verified_non_pii:
            findings.append(
                AuditFinding(
                    severity="error",
                    target=f"{contract.dataset}.{col.name}",
                    message=f"{reason}, but PII strategy is 'none'. Declare drop/mask/hmac_sha256/bucket.",
                )
            )

    excluded = {c.lower() for c in contract.excluded_columns}
    if catalog_table is not None:
        for cat_col in catalog_table.columns:
            col_lower = cat_col.name.lower()
            if col_lower not in contract_cols and col_lower not in excluded:
                reason = match_pii_heuristic(cat_col.name)
                sev = "error" if reason else "warning"
                detail = f" ({reason})" if reason else ""
                findings.append(
                    AuditFinding(
                        severity=sev,
                        target=f"{contract.dataset}.{cat_col.name}",
                        message=f"Column exists in inspected catalog but is missing from contract{detail}.",
                    )
                )

    return findings


def audit_gold_sql(model_name: str, sql: str) -> list[AuditFinding]:
    """Reject SELECT * in Gold SQL models outside comments."""
    no_block = _SQL_BLOCK_COMMENT_RE.sub(" ", sql)
    cleaned = _SQL_LINE_COMMENT_RE.sub(" ", no_block)
    if _SELECT_STAR_RE.search(cleaned):
        return [
            AuditFinding(
                severity="error",
                target=model_name,
                message="Gold SQL models must explicitly project columns; 'SELECT *' is forbidden.",
            )
        ]
    return []
