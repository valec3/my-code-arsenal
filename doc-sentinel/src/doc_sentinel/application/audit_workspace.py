"""Deterministic compliance audit use case."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from doc_sentinel.application.scan_workspace import extract_registered_docs
from doc_sentinel.application.workspace_config import load_rule_pack, load_sentinel_spec
from doc_sentinel.domain.audit import AuditReport, DocumentAuditResult
from doc_sentinel.domain.rule_evaluator import evaluate_document
from doc_sentinel.ports.interfaces import DocumentSourcePort, StateStorePort


def audit_workspace(
    workspace_dir: Path,
    source: DocumentSourcePort,
    state_store: StateStorePort,
    today: date | None = None,
) -> AuditReport:
    """Evaluate compliance rulesets and review deadlines for every registered document."""
    spec = load_sentinel_spec(workspace_dir)
    extracted, entries_by_id = extract_registered_docs(workspace_dir, source)
    ref_date = today or date.today()
    doc_results: list[DocumentAuditResult] = []
    overall_passed = True

    for doc in extracted:
        entry = entries_by_id[doc.doc_id]
        ruleset = load_rule_pack(workspace_dir, entry.ruleset)
        findings = evaluate_document(doc=doc, entry=entry, ruleset=ruleset, today=ref_date)

        has_error = any(not f.passed and f.severity == "error" for f in findings)
        if has_error:
            overall_passed = False

        last_hash = state_store.get_last_hash(doc.doc_id)
        state_store.record_scan(doc=doc, passed=not has_error)

        doc_results.append(
            DocumentAuditResult(
                doc_id=doc.doc_id,
                title=entry.title,
                sha256=doc.sha256,
                changed_since_last_scan=(last_hash is None or last_hash != doc.sha256),
                days_until_review=(entry.review_due - ref_date).days,
                pii_redactions=doc.pii_redactions,
                findings=findings,
            )
        )

    return AuditReport(workspace=spec.workspace, passed=overall_passed, documents=doc_results)
