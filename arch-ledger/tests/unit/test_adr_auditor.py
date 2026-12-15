"""Unit tests for ADR creation and DPO/completeness auditing."""

from datetime import date
from pathlib import Path

from arch_ledger.application.adr_service import audit_adrs, create_adr


def test_create_adr_and_audit_passes(tmp_path: Path) -> None:
    first = create_adr(tmp_path, title="Adopt DuckDB", owner="CTO", today=date(2026, 12, 1))
    second = create_adr(tmp_path, title="Hash Patient IDs", owner="DPO", today=date(2026, 12, 2))

    assert first.name == "0001-adopt-duckdb.md"
    assert second.name == "0002-hash-patient-ids.md"

    report = audit_adrs(tmp_path, today=date(2026, 12, 14))
    assert report.passed is True
    assert report.total_adrs == 2
    assert report.findings == []


def test_audit_flags_missing_dpo_section_and_stale_proposed(tmp_path: Path) -> None:
    bad = tmp_path / "0001-bad.md"
    bad.write_text(
        "---\nid: ADR-0001\ntitle: Bad ADR\nstatus: Proposed\n"
        "date: 2026-01-01\nowners:\n  - Dev\ndpo_impact: high\n---\n\n"
        "## Context\nText\n\n## Decision\nText\n\n## Tradeoffs\nText\n",
        encoding="utf-8",
    )

    report = audit_adrs(tmp_path, today=date(2026, 12, 14))
    assert report.passed is False
    messages = [f.message for f in report.findings]
    assert any("Dpo / Privacy Impact" in m for m in messages)
    assert any("Proposed" in m for m in messages)
