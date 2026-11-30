"""Deterministic calendar reminder schedule builder."""

from __future__ import annotations

import hashlib
from datetime import timedelta

from doc_sentinel.domain.audit import CalendarReminderEvent
from doc_sentinel.domain.specs import SentinelSpec


def _deterministic_event_id(workspace: str, doc_id: str, tag: str) -> str:
    # Google Calendar eventId accepts lowercase base32hex [0-9a-v]; hex [0-9a-f] is a valid subset.
    digest = hashlib.sha256(f"{workspace}:{doc_id}:{tag}".encode()).hexdigest()[:30]
    return f"ds{digest}"


def build_calendar_events(spec: SentinelSpec) -> list[CalendarReminderEvent]:
    """Build deterministic review due and advance reminder events for all documents."""
    events: list[CalendarReminderEvent] = []
    for entry in spec.registry:
        events.append(
            CalendarReminderEvent(
                event_id=_deterministic_event_id(spec.workspace, entry.doc_id, "due"),
                doc_id=entry.doc_id,
                title=f"[DPO Review Due] {entry.title}",
                description=(
                    f"Workspace: {spec.workspace}\nDoc ID: {entry.doc_id}\n"
                    f"Category: {entry.category}\nOwner: {entry.owner}\nFile: {entry.file}"
                ),
                event_date=entry.review_due,
                timezone=spec.calendar.timezone,
                duration_minutes=spec.calendar.default_duration_minutes,
            )
        )
        for days in sorted(set(entry.remind_days_before), reverse=True):
            if days == 0:
                continue
            events.append(
                CalendarReminderEvent(
                    event_id=_deterministic_event_id(spec.workspace, entry.doc_id, f"rem-{days}"),
                    doc_id=entry.doc_id,
                    title=f"[DPO Reminder -{days}d] {entry.title}",
                    description=(
                        f"Upcoming review in {days} days (due {entry.review_due.isoformat()}).\n"
                        f"Owner: {entry.owner} | File: {entry.file}"
                    ),
                    event_date=entry.review_due - timedelta(days=days),
                    timezone=spec.calendar.timezone,
                    duration_minutes=spec.calendar.default_duration_minutes,
                )
            )
    return events
