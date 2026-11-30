"""Notion Database REST adapter for document governance matrices."""

from __future__ import annotations

import httpx

from doc_sentinel.domain.audit import DocumentAuditResult
from doc_sentinel.domain.specs import DocumentEntry


class NotionRegistryAdapter:
    """Upserts document compliance rows into a Notion database by Doc ID."""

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

    def _build_properties(
        self, entry: DocumentEntry, result: DocumentAuditResult, status: str
    ) -> dict[str, object]:
        failed = [f.rule_id for f in result.findings if not f.passed]
        failed_summary = ", ".join(failed) if failed else "None"
        return {
            "Title": {"title": [{"text": {"content": entry.title[:200]}}]},
            "Doc ID": {"rich_text": [{"text": {"content": entry.doc_id}}]},
            "Category": {"select": {"name": entry.category}},
            "Owner": {"rich_text": [{"text": {"content": entry.owner}}]},
            "Status": {"select": {"name": status}},
            "Review Due": {"date": {"start": entry.review_due.isoformat()}},
            "SHA256": {"rich_text": [{"text": {"content": result.sha256[:16]}}]},
            "Failed Rules": {"rich_text": [{"text": {"content": failed_summary[:200]}}]},
        }

    def _find_page_id(self, http: httpx.Client, doc_id: str) -> str | None:
        url = f"{self.BASE_URL}/databases/{self._database_id}/query"
        body = {"filter": {"property": "Doc ID", "rich_text": {"equals": doc_id}}}
        resp = http.post(url, headers=self._headers(), json=body, timeout=15.0)
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return str(results[0]["id"]) if results else None

    def upsert_document(
        self, entry: DocumentEntry, result: DocumentAuditResult, status: str
    ) -> tuple[str, str]:
        props = self._build_properties(entry, result, status)

        def _send(http: httpx.Client) -> tuple[str, str]:
            existing_id = self._find_page_id(http, entry.doc_id)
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
