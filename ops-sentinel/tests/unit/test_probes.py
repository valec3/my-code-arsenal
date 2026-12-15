"""Unit tests for HTTP and Backup probes."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from ops_sentinel.domain.specs import BackupTarget, HttpTarget
from ops_sentinel.infrastructure.probes.backup_probe import BackupProbe
from ops_sentinel.infrastructure.probes.http_probe import HttpProbe


def test_http_probe_ok_and_status_mismatch() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "down" in str(request.url):
            return httpx.Response(503)
        return httpx.Response(200)

    probe = HttpProbe(client=httpx.Client(transport=httpx.MockTransport(handler)))

    res_ok = probe.check(HttpTarget(id="web", name="Web", url="https://ok.local"))
    assert res_ok.status == "ok"

    res_bad = probe.check(HttpTarget(id="api", name="API", url="https://down.local"))
    assert res_bad.status == "critical"


def test_backup_probe_validates_presence_size_and_age(tmp_path: Path) -> None:
    bdir = tmp_path / "backups"
    bdir.mkdir()
    probe = BackupProbe(tmp_path)
    target = BackupTarget(
        id="db", name="DB", path_glob="backups/*.sql.gz", max_age_hours=24, min_size_bytes=10
    )

    assert probe.check(target).status == "critical"

    dump = bdir / "db_today.sql.gz"
    dump.write_bytes(b"123")
    assert probe.check(target).status == "critical"  # too small

    dump.write_bytes(b"x" * 64)
    assert probe.check(target).status == "ok"

    old_ts = (datetime.now(tz=UTC) - timedelta(hours=30)).timestamp()
    os.utime(dump, (old_ts, old_ts))
    assert probe.check(target).status == "critical"  # stale
