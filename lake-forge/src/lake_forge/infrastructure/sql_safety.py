"""Shared identifier validation and SQL quoting helpers."""

from __future__ import annotations

import re

_VALID_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def validate_identifier(name: str) -> str:
    """Ensure SQL identifiers contain only safe characters before interpolation."""
    cleaned = name.strip()
    if not _VALID_IDENTIFIER_RE.match(cleaned):
        raise ValueError(f"Unsafe SQL identifier: '{name}'")
    return cleaned


def quote_backtick(name: str) -> str:
    """Quote a validated MariaDB/MySQL identifier with backticks."""
    return f"`{validate_identifier(name)}`"


def quote_double(name: str) -> str:
    """Quote a validated DuckDB/Postgres identifier with double quotes."""
    return f'"{validate_identifier(name)}"'
