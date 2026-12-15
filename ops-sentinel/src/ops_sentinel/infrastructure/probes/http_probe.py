"""HTTP endpoint probe adapter using httpx."""

from __future__ import annotations

import time

import httpx

from ops_sentinel.domain.results import ProbeResult
from ops_sentinel.domain.specs import HttpTarget


class HttpProbe:
    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client

    def check(self, target: HttpTarget) -> ProbeResult:
        start = time.perf_counter()
        try:
            if self._client is not None:
                resp = self._client.get(target.url, timeout=target.timeout_seconds)
            else:
                with httpx.Client(follow_redirects=True) as http:
                    resp = http.get(target.url, timeout=target.timeout_seconds)

            latency = round((time.perf_counter() - start) * 1000, 1)
            ok = resp.status_code == target.expected_status
            return ProbeResult(
                target_id=target.id,
                kind="http",
                name=target.name,
                status="ok" if ok else "critical",
                latency_ms=latency,
                detail=f"HTTP {resp.status_code} (expected {target.expected_status})",
            )
        except httpx.HTTPError as exc:
            latency = round((time.perf_counter() - start) * 1000, 1)
            return ProbeResult(
                target_id=target.id,
                kind="http",
                name=target.name,
                status="critical",
                latency_ms=latency,
                detail=f"Request failed: {exc}",
            )
