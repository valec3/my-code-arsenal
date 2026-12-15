"""Unit tests for DPO/IT access roster auditing."""

from datetime import date

from ops_sentinel.domain.access_auditor import evaluate_access_roster
from ops_sentinel.domain.specs import AccessPerson, AccessRoster, AccountGrant


def test_access_auditor_flags_offboarded_active_and_overdue_reviews() -> None:
    roster = AccessRoster(
        review_max_age_days=90,
        people=[
            AccessPerson(
                person_id="ex-emp-1",
                role="Doctor",
                employment_status="offboarded",
                accounts=[AccountGrant(system="ehr", access_level="write", status="active")],
            ),
            AccessPerson(
                person_id="emp-2",
                role="Staff",
                employment_status="active",
                last_reviewed=date(2026, 1, 1),
                accounts=[AccountGrant(system="erp", access_level="read", status="active")],
            ),
            AccessPerson(
                person_id="emp-3",
                role="Admin",
                employment_status="active",
                last_reviewed=date(2026, 12, 1),
                accounts=[AccountGrant(system="erp", access_level="admin", status="active")],
            ),
        ],
    )

    report = evaluate_access_roster("demo", roster, today=date(2026, 12, 14))
    assert report.passed is False
    assert len(report.findings) == 2
    assert report.findings[0].severity == "critical"
    assert report.findings[0].person_id == "ex-emp-1"
    assert report.findings[1].severity == "warning"
    assert report.findings[1].person_id == "emp-2"
