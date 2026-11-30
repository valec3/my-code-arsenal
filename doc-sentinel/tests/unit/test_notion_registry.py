"""Unit tests for NotionRegistryAdapter idempotent create and update flows."""

from datetime import date

import httpx

from doc_sentinel.domain.audit import DocumentAuditResult, RuleFinding
from doc_sentinel.domain.specs import DocumentEntry
from doc_sentinel.infrastructure.notion.notion_registry import NotionRegistryAdapter


def _sample_entry_and_result() -> tuple[DocumentEntry, DocumentAuditResult]:
    entry = DocumentEntry(
        doc_id="privacy-policy",
        title="Privacy Notice",
        file="privacy.md",
        category="privacy_notice",
        owner="dpo@example.com",
        ruleset="rulesets/dpo.yaml",
        review_due=date(2026, 12, 31),
    )
    result = DocumentAuditResult(
        doc_id="privacy-policy",
        title="Privacy Notice",
        sha256="abcdef1234567890",
        changed_since_last_scan=True,
        days_until_review=33,
        findings=[
            RuleFinding(
                doc_id="privacy-policy",
                rule_id="retention",
                severity="error",
                title="Retention",
                passed=False,
            )
        ],
    )
    return entry, result


def test_notion_creates_page_when_missing() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        if request.url.path.endswith("/query"):
            return httpx.Response(200, json={"results": []})
        if request.url.path.endswith("/pages"):
            return httpx.Response(200, json={"id": "page-new-1"})
        return httpx.Response(500)

    adapter = NotionRegistryAdapter(
        token="secret-token",
        database_id="db-123",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    entry, result = _sample_entry_and_result()
    action, page_id = adapter.upsert_document(entry, result, status="Non-Compliant")

    assert action == "created"
    assert page_id == "page-new-1"
    assert calls[0][0] == "POST"
    assert calls[1][0] == "POST"


def test_notion_updates_page_when_existing() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        if request.url.path.endswith("/query"):
            return httpx.Response(200, json={"results": [{"id": "page-existing-9"}]})
        if request.method == "PATCH":
            return httpx.Response(200, json={"id": "page-existing-9"})
        return httpx.Response(500)

    adapter = NotionRegistryAdapter(
        token="secret-token",
        database_id="db-123",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    entry, result = _sample_entry_and_result()
    action, page_id = adapter.upsert_document(entry, result, status="Compliant")

    assert action == "updated"
    assert page_id == "page-existing-9"
    assert calls[1][0] == "PATCH"
    assert calls[1][1].endswith("/pages/page-existing-9")
