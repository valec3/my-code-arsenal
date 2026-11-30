"""Calendar reminder synchronization use case."""

from __future__ import annotations

from pathlib import Path

from doc_sentinel.application.workspace_config import load_sentinel_spec
from doc_sentinel.domain.audit import CalendarReminderEvent
from doc_sentinel.domain.schedule_builder import build_calendar_events
from doc_sentinel.ports.interfaces import CalendarPort


def sync_calendar_workspace(
    workspace_dir: Path,
    calendar: CalendarPort | None,
    dry_run: bool = False,
) -> list[tuple[CalendarReminderEvent, str]]:
    """Create or update review reminder events idempotently via CalendarPort."""
    spec = load_sentinel_spec(workspace_dir)
    events = build_calendar_events(spec)

    if dry_run:
        return [(ev, "dry-run") for ev in events]

    if calendar is None:
        raise RuntimeError("CalendarPort adapter is required when dry_run=False.")

    return [(ev, calendar.upsert_event(ev)) for ev in events]
