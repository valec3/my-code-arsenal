"""Offline RFC-5545 .ics calendar adapter for zero-auth reminder exports."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from doc_sentinel.domain.audit import CalendarReminderEvent


def _escape_ics(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


class IcsCalendarAdapter:
    """Exports deterministic .ics event files compatible with Google/Outlook/Apple Calendar."""

    def __init__(self, output_dir: Path) -> None:
        self._output_dir = output_dir
        self._output_dir.mkdir(parents=True, exist_ok=True)

    def upsert_event(self, event: CalendarReminderEvent) -> str:
        start_str = event.event_date.strftime("%Y%m%d")
        end_str = (event.event_date + timedelta(days=1)).strftime("%Y%m%d")
        stamp = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%SZ")

        ics_content = "\r\n".join(
            [
                "BEGIN:VCALENDAR",
                "VERSION:2.0",
                "PRODID:-//doc-sentinel//DPO Governance//EN",
                "BEGIN:VEVENT",
                f"UID:{event.event_id}@doc-sentinel",
                f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{start_str}",
                f"DTEND;VALUE=DATE:{end_str}",
                f"SUMMARY:{_escape_ics(event.title)}",
                f"DESCRIPTION:{_escape_ics(event.description)}",
                "END:VEVENT",
                "END:VCALENDAR",
                "",
            ]
        )

        target = self._output_dir / f"{event.event_id}.ics"
        target.write_text(ics_content, encoding="utf-8")
        return str(target)
