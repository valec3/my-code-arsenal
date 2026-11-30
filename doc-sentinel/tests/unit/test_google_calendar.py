"""Unit tests for GoogleCalendarAdapter idempotent create and 409 update flow."""

from datetime import date

import httpx

from doc_sentinel.domain.audit import CalendarReminderEvent
from doc_sentinel.infrastructure.calendar.google_calendar import (
    GoogleCalendarAdapter,
    GoogleCalendarAuthConfig,
)


def test_google_calendar_upsert_creates_and_updates_on_conflict() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        if request.method == "POST":
            return httpx.Response(409, json={"error": {"code": 409}})
        if request.method == "PUT":
            return httpx.Response(200, json={"id": "ds123456"})
        return httpx.Response(500)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = GoogleCalendarAdapter(
        auth_config=GoogleCalendarAuthConfig(calendar_id="primary"),
        token_provider=lambda: "fake-access-token",
        client=client,
    )
    event = CalendarReminderEvent(
        event_id="ds123456",
        doc_id="privacy",
        title="Review Privacy Policy",
        description="Annual DPO review",
        event_date=date(2026, 12, 31),
        timezone="America/Lima",
    )

    result_id = adapter.upsert_event(event)
    assert result_id == "ds123456"
    assert calls[0][0] == "POST"
    assert calls[1][0] == "PUT"
    assert calls[1][1].endswith("/calendars/primary/events/ds123456")
