"""Unit tests for NotionCmdbAdapter and Discord/Telegram notifiers."""

import httpx

from ops_sentinel.domain.results import NotificationEvent, ProbeResult
from ops_sentinel.infrastructure.notifiers.discord_notifier import DiscordNotifier
from ops_sentinel.infrastructure.notifiers.telegram_notifier import TelegramNotifier
from ops_sentinel.infrastructure.notion.notion_cmdb import NotionCmdbAdapter


def test_notion_cmdb_creates_and_updates_by_target_id() -> None:
    def handler_create(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/query"):
            return httpx.Response(200, json={"results": []})
        return httpx.Response(200, json={"id": "cmdb-page-1"})

    adapter = NotionCmdbAdapter(
        "tok", "db-1", client=httpx.Client(transport=httpx.MockTransport(handler_create))
    )
    probe = ProbeResult(target_id="web", kind="http", name="Web", status="ok", detail="HTTP 200")
    action, page_id = adapter.upsert_service_status("demo", probe)
    assert (action, page_id) == ("created", "cmdb-page-1")

    def handler_update(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/query"):
            return httpx.Response(200, json={"results": [{"id": "cmdb-page-1"}]})
        return httpx.Response(200, json={"id": "cmdb-page-1"})

    adapter_upd = NotionCmdbAdapter(
        "tok", "db-1", client=httpx.Client(transport=httpx.MockTransport(handler_update))
    )
    action2, page_id2 = adapter_upd.upsert_service_status("demo", probe)
    assert (action2, page_id2) == ("updated", "cmdb-page-1")


def test_discord_and_telegram_notifiers_post_expected_payload(monkeypatch) -> None:
    posts: list[tuple[str, dict[str, object]]] = []

    def fake_post(url: str, json: dict[str, object], timeout: float) -> httpx.Response:
        posts.append((url, json))
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(
        "ops_sentinel.infrastructure.notifiers.discord_notifier.httpx.post", fake_post
    )
    monkeypatch.setattr(
        "ops_sentinel.infrastructure.notifiers.telegram_notifier.httpx.post", fake_post
    )

    ev = NotificationEvent(kind="critical", workspace="demo", title="Down", message="HTTP 503")
    DiscordNotifier("https://discord.com/api/webhooks/1/abc").send(ev)
    TelegramNotifier("bot1", "chat1").send(ev)

    assert len(posts) == 2
    assert posts[0][1] == {"content": "**Down**\nHTTP 503"}
    assert posts[1][1] == {
        "chat_id": "chat1",
        "text": "*Down*\n\nHTTP 503",
        "parse_mode": "Markdown",
    }
