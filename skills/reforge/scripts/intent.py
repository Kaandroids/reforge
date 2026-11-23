#!/usr/bin/env python3
"""Reforge approval intent: a Claude Code UserPromptSubmit hook.

When the user types `/reforge:approve`, it records the time in
<claude config dir>/reforge/approve-intent.json. The phase gate lets an
APPROVAL.md say "approved" only while that record is fresh, so an approval
always follows the user's own command; the agent cannot approve by itself.

Silent: prints nothing and never blocks the prompt.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

VALID_FOR = 30 * 60  # seconds


def intent_path() -> Path:
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return base / "reforge" / "approve-intent.json"


def is_approve_command(prompt: str) -> bool:
    """/reforge:approve, or /approve, which reaches the same skill when no other
    command has that name."""
    return bool(re.match(r"^\s*/(?:reforge:)?approve\b", prompt or ""))


def record(data: dict) -> None:
    path = intent_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"time": time.time(), "session_id": data.get("session_id"),
                                "cwd": data.get("cwd")}))


def fresh(now: float | None = None) -> bool:
    try:
        data = json.loads(intent_path().read_text())
        return (now or time.time()) - float(data["time"]) <= VALID_FOR
    except (OSError, ValueError, KeyError, TypeError):
        return False


def main() -> int:
    try:
        data = json.load(sys.stdin)
        if is_approve_command(data.get("prompt", "")):
            record(data)
    except Exception:
        pass  # never get in the way of the user's prompt
    return 0


if __name__ == "__main__":
    sys.exit(main())
