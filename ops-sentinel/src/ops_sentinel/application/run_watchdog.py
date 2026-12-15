"""Watchdog orchestration use case: HTTP, SSL, and backup probes + alerts."""

from __future__ import annotations

from pathlib import Path

from ops_sentinel.application.workspace_config import load_ops_spec
from ops_sentinel.domain.results import NotificationEvent, ProbeResult, WatchdogReport
from ops_sentinel.domain.specs import NotificationConfig
from ops_sentinel.ports.interfaces import (
    BackupProbePort,
    HttpProbePort,
    NotifierPort,
    SslProbePort,
    StateStorePort,
)


def _dispatch(
    notifiers: list[tuple[NotificationConfig, NotifierPort]],
    event: NotificationEvent,
) -> None:
    for cfg, adapter in notifiers:
        if cfg.enabled and event.kind in cfg.notify_on:
            adapter.send(event)


def run_watchdog_workspace(
    workspace_dir: Path,
    http_probe: HttpProbePort,
    ssl_probe: SslProbePort,
    backup_probe: BackupProbePort,
    state_store: StateStorePort | None = None,
    notifiers: list[tuple[NotificationConfig, NotifierPort]] | None = None,
) -> WatchdogReport:
    """Run all configured HTTP, SSL, and Backup probes and dispatch alerts."""
    spec = load_ops_spec(workspace_dir)
    results: list[ProbeResult] = []

    for t in spec.http_targets:
        results.append(http_probe.check(t))
    for t in spec.ssl_targets:
        results.append(ssl_probe.check(t))
    for t in spec.backup_targets:
        results.append(backup_probe.check(t))

    if state_store is not None:
        for res in results:
            state_store.record_probe(res)

    healthy = not any(r.status == "critical" for r in results)
    report = WatchdogReport(workspace=spec.workspace, healthy=healthy, results=results)

    if notifiers:
        criticals = [r for r in results if r.status == "critical"]
        warnings = [r for r in results if r.status == "warning"]
        if criticals:
            _dispatch(
                notifiers,
                NotificationEvent(
                    kind="critical",
                    workspace=spec.workspace,
                    title=f"CRITICAL watchdog alerts in '{spec.workspace}'",
                    message="\n".join(f"- [{r.kind}] {r.name}: {r.detail}" for r in criticals),
                ),
            )
        if warnings:
            _dispatch(
                notifiers,
                NotificationEvent(
                    kind="warning",
                    workspace=spec.workspace,
                    title=f"WARNING watchdog alerts in '{spec.workspace}'",
                    message="\n".join(f"- [{r.kind}] {r.name}: {r.detail}" for r in warnings),
                ),
            )
        _dispatch(
            notifiers,
            NotificationEvent(
                kind="summary",
                workspace=spec.workspace,
                title=f"Watchdog check for '{spec.workspace}'",
                message=(
                    f"Probes: {len(results)} | Critical: {len(criticals)} | "
                    f"Warning: {len(warnings)}"
                ),
            ),
        )

    return report
