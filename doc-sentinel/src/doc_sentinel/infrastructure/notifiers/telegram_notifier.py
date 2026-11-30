"""Telegram Bot API notifier using httpx."""

from __future__ import annotations

import httpx

from doc_sentinel.domain.audit import NotificationEvent


class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str, timeout: float = 10.0) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._timeout = timeout

    def send(self, event: NotificationEvent) -> None:
        url = f"https://api.telegram.org/bot{self._bot_token}/sendMessage"
        text = f"*{event.title}*\n\n{event.message}" if event.message else f"*{event.title}*"
        resp = httpx.post(
            url,
            json={"chat_id": self._chat_id, "text": text, "parse_mode": "Markdown"},
            timeout=self._timeout,
        )
        resp.raise_for_status()
