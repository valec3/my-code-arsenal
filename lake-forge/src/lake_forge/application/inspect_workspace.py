"""Schema-only inspection use case."""

from __future__ import annotations

from pathlib import Path

from lake_forge.ports.interfaces import CatalogWriterPort, SourcePort


def inspect_workspace(
    workspace_dir: Path,
    source: SourcePort,
    catalog_writer: CatalogWriterPort,
    tables: list[str] | None = None,
) -> Path:
    """Inspect source schema metadata only and persist .lake_catalog.md/.json."""
    schemas = source.inspect_schema(tables=tables)
    return catalog_writer.write_catalog(workspace_dir=workspace_dir, tables=schemas)
