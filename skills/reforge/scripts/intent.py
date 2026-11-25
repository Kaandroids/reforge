#!/usr/bin/env python3
"""Reforge approval intent: a Claude Code UserPromptSubmit hook.

When the user types `/reforge:approve`, it records the time in
<claude config dir>/reforge/approve-intent.json. The phase gate lets an
APPROVAL.md say "approved" only while that record is fresh, so an approval
always follows the user's own command; the agent cannot approve by itself.

One command approves one phase, in the session it was typed in: the gate
binds the record to the first APPROVAL.md it lets through (see use()), so
the same APPROVAL.md may be written again, for example after an
interruption, but no other phase or workspace.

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


def load() -> dict | None:
    try:
        data = json.loads(intent_path().read_text())
        float(data["time"])
        return data
    except (OSError, ValueError, KeyError, TypeError):
        return None


def fresh(now: float | None = None, session_id: str | None = None) -> bool:
    """A record from the last 30 minutes, typed in this session when both
    sessions are known."""
    data = load()
    if not data or (now or time.time()) - float(data["time"]) > VALID_FOR:
        return False
    return not (session_id and data.get("session_id") and data["session_id"] != session_id)


def used_for(approval: str) -> str | None:
    """The approval the record is bound to already, if another one: None when
    the record is free or bound to this approval."""
    data = load() or {}
    used = data.get("used_for")
    return used if used and used != approval else None


def use(approval: str) -> None:
    """Bind the record to one approval (an APPROVAL.md path)."""
    data = load()
    if data is not None and not data.get("used_for"):
        data["used_for"] = approval
        intent_path().write_text(json.dumps(data))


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
