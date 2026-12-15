"""ADR creation and audit use cases."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from arch_ledger.domain.adr_auditor import audit_adr_directory
from arch_ledger.domain.models import AdrAuditReport

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slugify(title: str) -> str:
    slug = _SLUG_RE.sub("-", title.strip().lower()).strip("-")
    return slug or "decision"


def _next_adr_number(adr_dir: Path) -> int:
    highest = 0
    for md in adr_dir.glob("*.md"):
        prefix = md.stem.split("-", 1)[0]
        if prefix.isdigit():
            highest = max(highest, int(prefix))
    return highest + 1


def create_adr(
    adr_dir: Path,
    title: str,
    owner: str = "Tech Lead",
    dpo_impact: str = "low",
    today: date | None = None,
) -> Path:
    """Create a numbered Markdown ADR with YAML frontmatter and mandatory DPO section."""
    adr_dir.mkdir(parents=True, exist_ok=True)
    num = _next_adr_number(adr_dir)
    adr_id = f"ADR-{num:04d}"
    filename = f"{num:04d}-{_slugify(title)}.md"
    ref_date = (today or date.today()).isoformat()

    content = (
        f"---\n"
        f"id: {adr_id}\n"
        f'title: "{title}"\n'
        f"status: Proposed\n"
        f"date: {ref_date}\n"
        f"owners:\n"
        f"  - {owner}\n"
        f"dpo_impact: {dpo_impact}\n"
        f"---\n\n"
        f"# {adr_id}: {title}\n\n"
        f"## Context\n\nDescribe the architectural problem and constraints.\n\n"
        f"## Decision\n\nState the chosen solution clearly.\n\n"
        f"## Tradeoffs\n\n- **Pros**: ...\n- **Cons**: ...\n\n"
        f"## DPO / Privacy Impact\n\n"
        f"Document whether personal or sensitive data is touched, stored, or transferred.\n"
    )

    target = adr_dir / filename
    target.write_text(content, encoding="utf-8")
    return target


def audit_adrs(adr_dir: Path, today: date | None = None) -> AdrAuditReport:
    return audit_adr_directory(adr_dir=adr_dir, today=today)
