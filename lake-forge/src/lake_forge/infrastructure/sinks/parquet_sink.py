"""Local Parquet sink adapter."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from lake_forge.infrastructure.sql_safety import validate_identifier


class ParquetSink:
    """Publishes Arrow tables as local Parquet files partitioned by layer."""

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def publish(self, table_name: str, layer: str, data: pa.Table) -> int:
        safe_layer = validate_identifier(layer)
        safe_table = validate_identifier(table_name)
        layer_dir = self._base_dir / safe_layer
        layer_dir.mkdir(parents=True, exist_ok=True)
        pq.write_table(data, layer_dir / f"{safe_table}.parquet")
        return int(data.num_rows)
