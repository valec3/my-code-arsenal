"""Unit tests for audit notification dispatch and TelegramNotifier."""

from datetime import date

import httpx

from doc_sentinel.application.notify_audit import notify_audit_outcomes
from doc_sentinel.domain.audit import (
    AuditReport,
    DocumentAuditResult,
    NotificationEvent,
    RuleFinding,
)
from doc_sentinel.domain.specs import DocumentEntry, NotificationConfig, SentinelSpec
from doc_sentinel.infrastructure.notifiers.telegram_notifier import TelegramNotifier


class _MemoryNotifier:
    def __init__(self) -> None:
        self.events: list[NotificationEvent] = []

    def send(self, event: NotificationEvent) -> None:
        self.events.append(event)


def test_notify_audit_outcomes_dispatches_failure_due_soon_and_summary() -> None:
    spec = SentinelSpec(
        workspace="demo",
        registry=[
            DocumentEntry(
                doc_id="p1",
                title="Policy 1",
                file="p1.md",
                category="policy",
                owner="dpo@example.com",
                ruleset="rulesets/dpo.yaml",
                review_due=date(2026, 12, 10),
            )
        ],
    )
    report = AuditReport(
        workspace="demo",
        passed=False,
        documents=[
            DocumentAuditResult(
                doc_id="p1",
                title="Policy 1",
                sha256="abc",
                changed_since_last_scan=True,
                days_until_review=12,
                findings=[
                    RuleFinding(
                        doc_id="p1",
                        rule_id="no-todo",
                        severity="error",
                        title="No TODO",
                        passed=False,
                        detail="Found [TODO]",
                    ),
                    RuleFinding(
                        doc_id="p1",
                        rule_id="review-deadline-upcoming",
                        severity="warning",
                        title="Due soon",
                        passed=False,
                        detail="Review due in 12 days",
                    ),
                ],
            )
        ],
    )
    cfg = NotificationConfig(
        type="stdout", enabled=True, notify_on=["audit_fail", "due_soon", "summary"]
    )
    mem = _MemoryNotifier()

    sent = notify_audit_outcomes(spec, report, [(cfg, mem)])

    assert sent == 3
    assert [e.kind for e in mem.events] == ["audit_fail", "due_soon", "summary"]


def test_telegram_notifier_posts_markdown_payload(monkeypatch) -> None:
    captured: list[dict[str, object]] = []

    def fake_post(url: str, json: dict[str, object], timeout: float) -> httpx.Response:
        captured.append({"url": url, "json": json, "timeout": timeout})
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(
        "doc_sentinel.infrastructure.notifiers.telegram_notifier.httpx.post", fake_post
    )

    notifier = TelegramNotifier(bot_token="bot123", chat_id="chat999")
    notifier.send(
        NotificationEvent(
            kind="audit_fail",
            workspace="demo",
            title="Alert",
            message="Details",
        )
    )

    assert len(captured) == 1
    assert "bot123/sendMessage" in str(captured[0]["url"])
    assert captured[0]["json"] == {
        "chat_id": "chat999",
        "text": "*Alert*\n\nDetails",
        "parse_mode": "Markdown",
    }
