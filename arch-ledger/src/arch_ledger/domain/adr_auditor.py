"""ADR Markdown + YAML frontmatter parser and DPO/completeness auditor."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import yaml
from pydantic import ValidationError

from arch_ledger.domain.models import AdrAuditFinding, AdrAuditReport, AdrMeta

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)
REQUIRED_SECTIONS: tuple[str, ...] = (
    "context",
    "decision",
    "tradeoffs",
    "dpo / privacy impact",
)


def _extract_headings(body: str) -> set[str]:
    headings: set[str] = set()
    for line in body.splitlines():
        if line.strip().startswith("## "):
            headings.add(line.strip()[3:].strip().lower())
    return headings


def audit_adr_directory(
    adr_dir: Path,
    today: date | None = None,
    max_proposed_days: int = 30,
) -> AdrAuditReport:
    """Audit all Markdown ADRs in adr_dir for metadata, required sections, and stale drafts."""
    ref_date = today or date.today()
    if not adr_dir.exists():
        return AdrAuditReport(
            directory=str(adr_dir),
            total_adrs=0,
            passed=False,
            findings=[
                AdrAuditFinding(
                    file=str(adr_dir), severity="error", message="ADR directory does not exist."
                )
            ],
        )

    files = sorted(adr_dir.glob("*.md"))
    findings: list[AdrAuditFinding] = []

    for md_path in files:
        content = md_path.read_text(encoding="utf-8")
        match = _FRONTMATTER_RE.match(content)
        if not match:
            findings.append(
                AdrAuditFinding(
                    file=md_path.name,
                    severity="error",
                    message="Missing YAML frontmatter block (--- ... ---).",
                )
            )
            continue

        try:
            raw_meta = yaml.safe_load(match.group(1)) or {}
            meta = AdrMeta.model_validate(raw_meta)
        except (ValidationError, yaml.YAMLError) as exc:
            findings.append(
                AdrAuditFinding(
                    file=md_path.name,
                    severity="error",
                    message=f"Invalid ADR frontmatter: {exc}",
                )
            )
            continue

        headings = _extract_headings(match.group(2))
        for req in REQUIRED_SECTIONS:
            if req not in headings:
                findings.append(
                    AdrAuditFinding(
                        file=md_path.name,
                        severity="error",
                        message=f"Missing required section '## {req.title()}'.",
                    )
                )

        if meta.status == "Proposed" and (ref_date - meta.date).days > max_proposed_days:
            age = (ref_date - meta.date).days
            findings.append(
                AdrAuditFinding(
                    file=md_path.name,
                    severity="warning",
                    message=f"ADR stuck in 'Proposed' for {age} days (> {max_proposed_days}).",
                )
            )

    has_error = any(f.severity == "error" for f in findings)
    return AdrAuditReport(
        directory=str(adr_dir),
        total_adrs=len(files),
        passed=not has_error,
        findings=findings,
    )
