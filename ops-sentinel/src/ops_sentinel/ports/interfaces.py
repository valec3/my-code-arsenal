"""Hexagonal port interfaces isolating ops-sentinel domain from adapters."""

from __future__ import annotations

from typing import Protocol

from ops_sentinel.domain.results import NotificationEvent, ProbeResult
from ops_sentinel.domain.specs import BackupTarget, HttpTarget, SslTarget


class HttpProbePort(Protocol):
    def check(self, target: HttpTarget) -> ProbeResult:
        ...


class SslProbePort(Protocol):
    def check(self, target: SslTarget) -> ProbeResult:
        ...


class BackupProbePort(Protocol):
    def check(self, target: BackupTarget) -> ProbeResult:
        ...


class StateStorePort(Protocol):
    def record_probe(self, result: ProbeResult) -> None:
        ...


class NotifierPort(Protocol):
    def send(self, event: NotificationEvent) -> None:
        ...


class CmdbSyncPort(Protocol):
    def upsert_service_status(self, workspace: str, result: ProbeResult) -> tuple[str, str]:
        """Upsert a service/probe row into CMDB and return (action, external_page_id)."""
        ...
