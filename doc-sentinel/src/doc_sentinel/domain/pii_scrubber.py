"""PII scrubber to redact accidental personal data before building AI catalog artifacts."""

from __future__ import annotations

import re

_PII_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "gov_id",
        re.compile(
            r"(?i)\b(?:dni|ruc|ssn|pasaporte|passport|c[eé]dula)\s*[:#-]?\s*[A-Za-z0-9-]{6,15}\b"
        ),
        "[REDACTED_GOV_ID]",
    ),
    (
        "phone",
        re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)\d{3,4}[\s.-]?\d{3,4}\b"),
        "[REDACTED_PHONE]",
    ),
    (
        "secret_token",
        re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,})\b"),
        "[REDACTED_SECRET]",
    ),
)


def scrub_pii(text: str) -> tuple[str, dict[str, int]]:
    """Redact common PII patterns and return scrubbed text with counts per category."""
    cleaned = text
    counts: dict[str, int] = {}
    for label, pattern, replacement in _PII_PATTERNS:
        cleaned, num = pattern.subn(replacement, cleaned)
        if num > 0:
            counts[label] = num
    return cleaned, counts
