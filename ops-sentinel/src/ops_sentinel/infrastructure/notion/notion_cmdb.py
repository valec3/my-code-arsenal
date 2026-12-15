"""Notion CMDB REST adapter for service health and backup status."""

from __future__ import annotations

import httpx

from ops_sentinel.domain.results import ProbeResult


class NotionCmdbAdapter:
    BASE_URL = "https://api.notion.com/v1"
    NOTION_VERSION = "2022-06-28"

    def __init__(
        self,
        token: str,
        database_id: str,
        client: httpx.Client | None = None,
    ) -> None:
        self._token = token
        self._database_id = database_id
        self._client = client

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Notion-Version": self.NOTION_VERSION,
            "Content-Type": "application/json",
        }

    def _build_properties(self, workspace: str, result: ProbeResult) -> dict[str, object]:
        return {
            "Name": {"title": [{"text": {"content": result.name[:200]}}]},
            "Target ID": {"rich_text": [{"text": {"content": result.target_id}}]},
            "Workspace": {"rich_text": [{"text": {"content": workspace}}]},
            "Kind": {"select": {"name": result.kind}},
            "Status": {"select": {"name": result.status}},
            "Detail": {"rich_text": [{"text": {"content": result.detail[:200]}}]},
        }

    def _find_page_id(self, http: httpx.Client, target_id: str) -> str | None:
        url = f"{self.BASE_URL}/databases/{self._database_id}/query"
        body = {"filter": {"property": "Target ID", "rich_text": {"equals": target_id}}}
        resp = http.post(url, headers=self._headers(), json=body, timeout=15.0)
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return str(results[0]["id"]) if results else None

    def upsert_service_status(self, workspace: str, result: ProbeResult) -> tuple[str, str]:
        props = self._build_properties(workspace, result)

        def _send(http: httpx.Client) -> tuple[str, str]:
            existing_id = self._find_page_id(http, result.target_id)
            if existing_id:
                resp = http.patch(
                    f"{self.BASE_URL}/pages/{existing_id}",
                    headers=self._headers(),
                    json={"properties": props},
                    timeout=15.0,
                )
                resp.raise_for_status()
                return "updated", str(resp.json().get("id", existing_id))

            resp = http.post(
                f"{self.BASE_URL}/pages",
                headers=self._headers(),
                json={"parent": {"database_id": self._database_id}, "properties": props},
                timeout=15.0,
            )
            resp.raise_for_status()
            return "created", str(resp.json()["id"])

        if self._client is not None:
            return _send(self._client)
        with httpx.Client() as http:
            return _send(http)
