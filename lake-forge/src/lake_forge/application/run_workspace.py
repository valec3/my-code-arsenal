"""Pipeline execution use case."""

from __future__ import annotations

from pathlib import Path

from lake_forge.application.validate_workspace import list_sql_files, validate_workspace
from lake_forge.application.workspace_config import (
    load_contract,
    load_pipeline_spec,
    require_env,
)
from lake_forge.domain.pipeline import NotificationConfig, PipelineSpec, SinkConfig
from lake_forge.domain.reports import NotificationEvent, RunSummary
from lake_forge.infrastructure.engine.duckdb_runner import DuckDBEngine
from lake_forge.ports.interfaces import NotifierPort, SinkPort, SourcePort


def _dispatch(
    notifiers: list[tuple[NotificationConfig, NotifierPort]],
    event: NotificationEvent,
) -> None:
    for cfg, adapter in notifiers:
        if cfg.enabled and event.kind in cfg.notify_on:
            adapter.send(event)


def _publish_layers(
    sinks: list[tuple[SinkConfig, SinkPort]],
    layer_outputs: dict[str, dict[str, object]],
) -> dict[str, int]:
    published: dict[str, int] = {}
    for sink_cfg, sink_adapter in sinks:
        if not sink_cfg.enabled:
            continue
        for layer_name in sink_cfg.publish_layers:
            for table_name, arrow_tbl in layer_outputs[layer_name].items():
                rows = sink_adapter.publish(table_name=table_name, layer=layer_name, data=arrow_tbl)
                published[f"{sink_cfg.type}:{layer_name}.{table_name}"] = rows
    return published


def _execute_live(
    workspace_dir: Path,
    spec: PipelineSpec,
    source: SourcePort,
    engine: DuckDBEngine,
    sinks: list[tuple[SinkConfig, SinkPort]],
    notifiers: list[tuple[NotificationConfig, NotifierPort]],
    silver_sqls: list[Path],
    gold_sqls: list[Path],
) -> RunSummary:
    pii_salt = require_env(spec.engine.pii_salt_env)
    summary = RunSummary(workspace=spec.workspace, dry_run=False)
    silver_tables: dict[str, object] = {}

    for ds in spec.datasets:
        contract = load_contract(workspace_dir, ds.contract)
        cols = [c.name for c in contract.columns]
        raw_arrow = source.extract_table(ds.source_table, columns=cols)
        engine.write_bronze(ds.name, raw_arrow)
        summary.quality_results.extend(engine.evaluate_quality(ds.name, contract))
        silver_tables[f"silver_{ds.name}"] = engine.materialize_silver(
            ds.name, contract, pii_salt=pii_salt
        )
        summary.datasets_processed.append(ds.name)

    if summary.has_quality_breaches:
        breaches = [r for r in summary.quality_results if not r.passed]
        msg = "\n".join(
            f"- {b.dataset}.{b.column} [{b.check}]: {b.failures} failures ({b.detail})"
            for b in breaches
        )
        _dispatch(
            notifiers,
            NotificationEvent(
                kind="quality_breach",
                workspace=spec.workspace,
                title=f"Quality breach in workspace '{spec.workspace}'",
                message=msg,
            ),
        )

    custom_silver = engine.execute_sql_models(silver_sqls, layer="silver")
    gold_tables = engine.execute_sql_models(gold_sqls, layer="gold")
    summary.models_executed = [f"silver/{p.name}" for p in silver_sqls] + [
        f"gold/{p.name}" for p in gold_sqls
    ]
    summary.published_tables = _publish_layers(
        sinks,
        {"silver": {**silver_tables, **custom_silver}, "gold": gold_tables},
    )

    _dispatch(
        notifiers,
        NotificationEvent(
            kind="summary",
            workspace=spec.workspace,
            title=f"Pipeline completed for '{spec.workspace}'",
            message=(
                f"Datasets: {', '.join(summary.datasets_processed)} | "
                f"Models: {len(summary.models_executed)} | "
                f"Breaches: {sum(1 for r in summary.quality_results if not r.passed)}"
            ),
        ),
    )
    return summary


def run_workspace(
    workspace_dir: Path,
    source: SourcePort,
    engine: DuckDBEngine,
    sinks: list[tuple[SinkConfig, SinkPort]],
    notifiers: list[tuple[NotificationConfig, NotifierPort]],
    dry_run: bool = False,
) -> RunSummary:
    """Validate and execute ELT + quality checks + Silver PII + Gold SQL + sinks."""
    validation = validate_workspace(workspace_dir)
    if not validation.valid:
        errors = [f"[{f.target}] {f.message}" for f in validation.findings if f.severity == "error"]
        raise ValueError("Validation failed:\n" + "\n".join(errors))

    spec = load_pipeline_spec(workspace_dir)
    silver_sqls = list_sql_files((workspace_dir / spec.models.silver_dir).resolve())
    gold_sqls = list_sql_files((workspace_dir / spec.models.gold_dir).resolve())

    if dry_run:
        return RunSummary(
            workspace=spec.workspace,
            dry_run=True,
            datasets_processed=[ds.name for ds in spec.datasets],
            models_executed=[f"silver/{p.name}" for p in silver_sqls]
            + [f"gold/{p.name}" for p in gold_sqls],
        )

    try:
        return _execute_live(
            workspace_dir, spec, source, engine, sinks, notifiers, silver_sqls, gold_sqls
        )
    except Exception as exc:
        _dispatch(
            notifiers,
            NotificationEvent(
                kind="failure",
                workspace=spec.workspace,
                title=f"Pipeline failed in '{spec.workspace}'",
                message=str(exc),
            ),
        )
        raise
