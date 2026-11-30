"""Audit notification dispatch use case."""

from __future__ import annotations

from doc_sentinel.domain.audit import AuditReport, NotificationEvent
from doc_sentinel.domain.specs import NotificationConfig, SentinelSpec
from doc_sentinel.ports.interfaces import NotifierPort


def _dispatch(
    notifiers: list[tuple[NotificationConfig, NotifierPort]],
    event: NotificationEvent,
) -> int:
    sent = 0
    for cfg, adapter in notifiers:
        if cfg.enabled and event.kind in cfg.notify_on:
            adapter.send(event)
            sent += 1
    return sent


def notify_audit_outcomes(
    spec: SentinelSpec,
    report: AuditReport,
    notifiers: list[tuple[NotificationConfig, NotifierPort]],
) -> int:
    """Dispatch failure, upcoming-deadline, and summary events from an AuditReport."""
    if not notifiers:
        return 0

    sent = 0
    error_lines = [
        f"- {d.doc_id} [{f.rule_id}]: {f.detail or f.title}"
        for d in report.documents
        for f in d.findings
        if not f.passed and f.severity == "error"
    ]
    if error_lines:
        sent += _dispatch(
            notifiers,
            NotificationEvent(
                kind="audit_fail",
                workspace=spec.workspace,
                title=f"Compliance errors in '{spec.workspace}'",
                message="\n".join(error_lines),
            ),
        )

    due_lines = [
        f"- {d.doc_id}: review due in {d.days_until_review} days"
        for d in report.documents
        if any(not f.passed and f.rule_id == "review-deadline-upcoming" for f in d.findings)
    ]
    if due_lines:
        sent += _dispatch(
            notifiers,
            NotificationEvent(
                kind="due_soon",
                workspace=spec.workspace,
                title=f"Upcoming document reviews in '{spec.workspace}'",
                message="\n".join(due_lines),
            ),
        )

    sent += _dispatch(
        notifiers,
        NotificationEvent(
            kind="summary",
            workspace=spec.workspace,
            title=f"Audit finished for '{spec.workspace}'",
            message=(
                f"Documents: {len(report.documents)} | "
                f"Passed: {'YES' if report.passed else 'NO'}"
            ),
        ),
    )
    return sent
