"""Discord Webhook notifier."""

from __future__ import annotations

import httpx

from ops_sentinel.domain.results import NotificationEvent


class DiscordNotifier:
    def __init__(self, webhook_url: str, timeout: float = 10.0) -> None:
        self._webhook_url = webhook_url
        self._timeout = timeout

    def send(self, event: NotificationEvent) -> None:
        content = f"**{event.title}**\n{event.message}" if event.message else f"**{event.title}**"
        resp = httpx.post(
            self._webhook_url,
            json={"content": content[:2000]},
            timeout=self._timeout,
        )
        resp.raise_for_status()
