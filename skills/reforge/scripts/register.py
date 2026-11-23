#!/usr/bin/env python3
"""Register a Reforge workspace so the phase gate can find it from files that
live outside it: the new project and the sources.

    python3 register.py <workspace>     add it (idempotent)
    python3 register.py --list          show registered workspaces

The registry is <claude config dir>/reforge/workspaces.json. Entries whose
.reforge.yml no longer exists are dropped.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def registry_path() -> Path:
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return base / "reforge" / "workspaces.json"


def load() -> list[str]:
    try:
        data = json.loads(registry_path().read_text())
        return [w for w in data.get("workspaces", []) if (Path(w) / ".reforge.yml").is_file()]
    except (OSError, ValueError):
        return []


def save(workspaces: list[str]) -> None:
    path = registry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"workspaces": sorted(set(workspaces))}, indent=2) + "\n")


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] == "--list":
        print("\n".join(load()))
        return 0
    if len(argv) != 2 or argv[1].startswith("-"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    ws = Path(argv[1]).expanduser().resolve()
    if not (ws / ".reforge.yml").is_file():
        print(f"error: {ws}/.reforge.yml not found", file=sys.stderr)
        return 2
    save(load() + [str(ws)])
    print(f"registered {ws}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
