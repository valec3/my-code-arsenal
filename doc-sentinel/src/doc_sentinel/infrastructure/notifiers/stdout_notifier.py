"""Terminal notifier using Rich."""

from __future__ import annotations

from rich.console import Console

from doc_sentinel.domain.audit import NotificationEvent


class StdoutNotifier:
    def __init__(self, console: Console | None = None) -> None:
        self._console = console or Console()

    def send(self, event: NotificationEvent) -> None:
        style = {
            "audit_fail": "bold red",
            "due_soon": "bold yellow",
            "summary": "bold green",
        }[event.kind]
        self._console.print(f"[{style}][{event.kind.upper()}] {event.title}[/{style}]")
        if event.message:
            self._console.print(event.message)
