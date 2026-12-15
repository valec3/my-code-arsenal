"""Pure DPO/security access roster auditor."""

from __future__ import annotations

from datetime import date

from ops_sentinel.domain.results import AccessAuditFinding, AccessAuditReport
from ops_sentinel.domain.specs import AccessRoster


def evaluate_access_roster(
    workspace: str,
    roster: AccessRoster,
    today: date | None = None,
) -> AccessAuditReport:
    """Detect offboarded users with active grants and overdue privilege reviews."""
    ref_date = today or date.today()
    findings: list[AccessAuditFinding] = []

    for person in roster.people:
        active_grants = [a for a in person.accounts if a.status == "active"]

        if person.employment_status == "offboarded" and active_grants:
            for grant in active_grants:
                findings.append(
                    AccessAuditFinding(
                        severity="critical",
                        person_id=person.person_id,
                        system=grant.system,
                        message=(
                            f"Offboarded user still holds active '{grant.access_level}' access."
                        ),
                    )
                )
            continue

        if person.employment_status == "active" and active_grants:
            if person.last_reviewed is None:
                findings.append(
                    AccessAuditFinding(
                        severity="warning",
                        person_id=person.person_id,
                        system="*",
                        message="Active user has never had an access review recorded.",
                    )
                )
            elif (ref_date - person.last_reviewed).days > roster.review_max_age_days:
                age = (ref_date - person.last_reviewed).days
                findings.append(
                    AccessAuditFinding(
                        severity="warning",
                        person_id=person.person_id,
                        system="*",
                        message=(
                            f"Access review overdue ({age} days > {roster.review_max_age_days})."
                        ),
                    )
                )

    has_critical = any(f.severity == "critical" for f in findings)
    return AccessAuditReport(workspace=workspace, passed=not has_critical, findings=findings)
