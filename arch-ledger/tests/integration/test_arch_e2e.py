"""End-to-end integration tests with a real temporary Git repo, DuckDB store, and CLI."""

from __future__ import annotations

import subprocess
from pathlib import Path

import duckdb
from typer.testing import CliRunner

from arch_ledger.cli import app


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def test_cli_analyze_real_git_repo_and_duckdb_persistence(tmp_path: Path) -> None:
    repo = tmp_path / "sample-repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Alice")
    _git(repo, "config", "user.email", "alice@example.com")

    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "src" / "helper.py").write_text("y = 2\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "feat(app): initial commit")

    (repo / "src" / "app.py").write_text("x = 2\n", encoding="utf-8")
    (repo / "src" / "helper.py").write_text("y = 3\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "fix(app): adjust value")

    db_path = tmp_path / "metrics.duckdb"
    runner = CliRunner()
    res = runner.invoke(
        app, ["analyze", str(repo), "--days", "30", "--save-db", str(db_path), "--json"]
    )

    assert res.exit_code == 0
    assert "src/app.py" in res.stdout

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        count = con.execute("SELECT COUNT(*) FROM repo_snapshots").fetchone()[0]
        assert count == 1
    finally:
        con.close()


def test_cli_adr_new_and_audit_flow(tmp_path: Path) -> None:
    adr_dir = tmp_path / "adrs"
    runner = CliRunner()

    res_new = runner.invoke(app, ["adr-new", str(adr_dir), "Use Hexagonal Ports", "--owner", "CTO"])
    assert res_new.exit_code == 0

    res_audit = runner.invoke(app, ["adr-audit", str(adr_dir), "--json"])
    assert res_audit.exit_code == 0
    assert '"passed": true' in res_audit.stdout
