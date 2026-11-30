"""Standard output notifier using Rich."""

from __future__ import annotations

from rich.console import Console

from lake_forge.domain.reports import NotificationEvent


class StdoutNotifier:
    """Prints operational alerts and summaries cleanly to the terminal."""

    def __init__(self, console: Console | None = None) -> None:
        self._console = console or Console()

    def send(self, event: NotificationEvent) -> None:
        style = {
            "failure": "bold red",
            "quality_breach": "bold yellow",
            "summary": "bold green",
        }[event.kind]
        self._console.print(f"[{style}][{event.kind.upper()}] {event.title}[/{style}]")
        if event.message:
            self._console.print(event.message)
