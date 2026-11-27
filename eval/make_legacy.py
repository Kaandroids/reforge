#!/usr/bin/env python3
"""Create the ShopLite legacy system with its git history, for an eval run.

    python3 eval/make_legacy.py <dest>

Writes <dest>/shoplite-backend and <dest>/shoplite-frontend, each its own git
repository with the commits listed in eval/legacy-shop/history.json (author
dates included), so Map can read intent from the history as it would on a
real system. <dest> must not exist yet.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / "legacy-shop"


def git(repo: Path, *args: str, date: str | None = None, author: str | None = None) -> None:
    env = dict(os.environ)
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    if author:
        name, email = author.rsplit(" <", 1)
        env["GIT_AUTHOR_NAME"] = env["GIT_COMMITTER_NAME"] = name
        env["GIT_AUTHOR_EMAIL"] = env["GIT_COMMITTER_EMAIL"] = email.rstrip(">")
    subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)


def build(dest: Path) -> dict[str, Path]:
    history = json.loads((HERE / "history.json").read_text())
    repos = {}
    for part in ("backend", "frontend"):
        repo = dest / f"shoplite-{part}"
        repo.mkdir(parents=True)
        git(repo, "init", "-q", "-b", "main")
        for commit in history[part]:
            for rel in commit["files"]:
                target = repo / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(HERE / part / rel, target)
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "--allow-empty", "-m", commit["message"],
                date=commit["date"], author=history["author"])
        missing = [p.relative_to(HERE / part) for p in (HERE / part).rglob("*")
                   if p.is_file() and not (repo / p.relative_to(HERE / part)).exists()]
        if missing:
            raise SystemExit(f"history.json leaves out {part} files: {missing}")
        repos[part] = repo
    return repos


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    dest = Path(argv[1]).resolve()
    if dest.exists():
        print(f"{dest} exists; give a new folder", file=sys.stderr)
        return 2
    for part, repo in build(dest).items():
        print(f"{part}: {repo}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
