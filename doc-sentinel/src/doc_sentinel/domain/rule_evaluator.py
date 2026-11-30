"""Pure deterministic compliance evaluator for RulePack rules and review deadlines."""

from __future__ import annotations

import re
from datetime import date

from doc_sentinel.domain.audit import ExtractedDocument, RuleFinding
from doc_sentinel.domain.specs import ComplianceRule, DocumentEntry, RulePack


def evaluate_rule(doc: ExtractedDocument, rule: ComplianceRule) -> RuleFinding:
    """Evaluate a single ComplianceRule against extracted document text."""
    text = doc.raw_text

    if rule.check_type == "any_pattern":
        matched = any(re.search(p, text) for p in rule.patterns)
        return RuleFinding(
            doc_id=doc.doc_id,
            rule_id=rule.id,
            severity=rule.severity,
            title=rule.title,
            passed=matched,
            detail="" if matched else "None of the required patterns matched.",
            remediation="" if matched else rule.remediation,
        )

    if rule.check_type == "all_patterns":
        missing = [p for p in rule.patterns if not re.search(p, text)]
        passed = len(missing) == 0
        return RuleFinding(
            doc_id=doc.doc_id,
            rule_id=rule.id,
            severity=rule.severity,
            title=rule.title,
            passed=passed,
            detail="" if passed else f"Missing patterns: {', '.join(missing)}",
            remediation="" if passed else rule.remediation,
        )

    if rule.check_type == "forbidden_pattern":
        hits = [p for p in rule.patterns if re.search(p, text)]
        passed = len(hits) == 0
        return RuleFinding(
            doc_id=doc.doc_id,
            rule_id=rule.id,
            severity=rule.severity,
            title=rule.title,
            passed=passed,
            detail="" if passed else f"Forbidden pattern matched: {', '.join(hits)}",
            remediation="" if passed else rule.remediation,
        )

    if rule.check_type == "min_words":
        assert rule.min_words is not None
        passed = doc.word_count >= rule.min_words
        return RuleFinding(
            doc_id=doc.doc_id,
            rule_id=rule.id,
            severity=rule.severity,
            title=rule.title,
            passed=passed,
            detail="" if passed else f"Word count {doc.word_count} < {rule.min_words}.",
            remediation="" if passed else rule.remediation,
        )

    raise ValueError(f"Unsupported check_type: {rule.check_type}")


def evaluate_document(
    doc: ExtractedDocument,
    entry: DocumentEntry,
    ruleset: RulePack,
    today: date | None = None,
) -> list[RuleFinding]:
    """Evaluate all rules in a RulePack plus review expiration status."""
    findings = [evaluate_rule(doc, rule) for rule in ruleset.rules]
    ref_date = today or date.today()
    days_left = (entry.review_due - ref_date).days

    if days_left < 0:
        findings.append(
            RuleFinding(
                doc_id=entry.doc_id,
                rule_id="review-deadline",
                severity="error",
                title="Document review deadline expired",
                passed=False,
                detail=(
                    f"Review due on {entry.review_due.isoformat()} "
                    f"({abs(days_left)} days overdue)."
                ),
                remediation="Review and approve document, then update review_due in sentinel.yaml.",
            )
        )
    elif days_left <= max(entry.remind_days_before, default=30):
        findings.append(
            RuleFinding(
                doc_id=entry.doc_id,
                rule_id="review-deadline-upcoming",
                severity="warning",
                title="Document review due soon",
                passed=False,
                detail=f"Review due in {days_left} days ({entry.review_due.isoformat()}).",
                remediation="Schedule DPO/legal review before expiration.",
            )
        )

    return findings
