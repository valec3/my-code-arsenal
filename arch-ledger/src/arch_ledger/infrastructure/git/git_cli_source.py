"""Git log numstat parser using subprocess (zero native Git library dependencies)."""

from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path

from arch_ledger.domain.models import CommitRecord, FileChange

_RECORD_PREFIX = "@@COMMIT@@"


class GitCliSource:
    def fetch_commits(self, repo_path: Path, since_days: int) -> list[CommitRecord]:
        if not (repo_path / ".git").exists():
            raise ValueError(f"Not a Git repository root: {repo_path}")

        cmd = [
            "git",
            "-C",
            str(repo_path),
            "log",
            f"--since={since_days}.days.ago",
            "--no-merges",
            "--numstat",
            f"--format={_RECORD_PREFIX}%H|%an|%aI|%s",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"git log failed: {proc.stderr.strip()}")

        return self._parse_output(proc.stdout)

    def _parse_output(self, stdout: str) -> list[CommitRecord]:
        commits: list[CommitRecord] = []
        current: CommitRecord | None = None

        for raw_line in stdout.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith(_RECORD_PREFIX):
                parts = line[len(_RECORD_PREFIX) :].split("|", 3)
                if len(parts) < 4:
                    continue
                current = CommitRecord(
                    sha=parts[0],
                    author=parts[1],
                    committed_at=datetime.fromisoformat(parts[2]),
                    subject=parts[3],
                )
                commits.append(current)
            elif current is not None and "\t" in raw_line:
                cols = raw_line.split("\t")
                if len(cols) >= 3:
                    added = int(cols[0]) if cols[0].isdigit() else 0
                    deleted = int(cols[1]) if cols[1].isdigit() else 0
                    current.files.append(
                        FileChange(path=cols[2].strip(), added=added, deleted=deleted)
                    )

        return commits
