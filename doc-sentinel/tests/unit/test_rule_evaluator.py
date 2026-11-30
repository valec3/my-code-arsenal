"""Unit tests for compliance rule evaluation, deadlines, and calendar event generation."""

from datetime import date

from doc_sentinel.domain.audit import ExtractedDocument
from doc_sentinel.domain.rule_evaluator import evaluate_document
from doc_sentinel.domain.schedule_builder import build_calendar_events
from doc_sentinel.domain.specs import (
    ComplianceRule,
    DocumentEntry,
    RulePack,
    SentinelSpec,
)


def _sample_doc(text: str) -> ExtractedDocument:
    return ExtractedDocument(
        doc_id="policy",
        file_path="policy.md",
        sha256="abc123",
        word_count=len(text.split()),
        headings=["Purpose"],
        raw_text=text,
        scrubbed_text=text,
    )


def test_evaluate_document_handles_rules_and_expired_deadline() -> None:
    entry = DocumentEntry(
        doc_id="policy",
        title="Privacy Policy",
        file="policy.md",
        category="privacy_notice",
        owner="dpo@example.com",
        ruleset="rulesets/dpo.yaml",
        review_due=date(2026, 11, 1),
        remind_days_before=[30, 7],
    )
    ruleset = RulePack(
        name="dpo",
        rules=[
            ComplianceRule(
                id="purpose",
                title="Purpose stated",
                check_type="any_pattern",
                patterns=[r"(?i)finalidad"],
            ),
            ComplianceRule(
                id="no-todo",
                title="No TODOs",
                check_type="forbidden_pattern",
                patterns=[r"\[TODO\]"],
            ),
            ComplianceRule(
                id="min-len",
                title="Minimum words",
                check_type="min_words",
                min_words=10,
            ),
        ],
    )

    doc = _sample_doc("Finalidad del tratamiento. [TODO]")
    findings = evaluate_document(doc, entry, ruleset, today=date(2026, 11, 10))
    by_id = {f.rule_id: f for f in findings}

    assert by_id["purpose"].passed is True
    assert by_id["no-todo"].passed is False
    assert by_id["min-len"].passed is False
    assert by_id["review-deadline"].passed is False
    assert by_id["review-deadline"].severity == "error"


def test_build_calendar_events_generates_deterministic_ids() -> None:
    spec = SentinelSpec(
        workspace="acme",
        registry=[
            DocumentEntry(
                doc_id="reglamento",
                title="Reglamento Interno",
                file="reglamento.pdf",
                category="policy",
                owner="legal@acme.com",
                ruleset="rulesets/base.yaml",
                review_due=date(2026, 12, 31),
                remind_days_before=[30, 7],
            )
        ],
    )
    events = build_calendar_events(spec)
    assert len(events) == 3
    assert [e.event_date for e in events] == [
        date(2026, 12, 31),
        date(2026, 12, 1),
        date(2026, 12, 24),
    ]
    assert events[0].event_id.startswith("ds")
    assert len({e.event_id for e in events}) == 3
