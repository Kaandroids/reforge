#!/usr/bin/env python3
"""Run Reforge on the ShopLite legacy system, headless, and score the result.

    python3 eval/run.py <out dir> [--until map|architecture|plan] [--budget USD]

Builds the legacy system (make_legacy.py) under <out dir>/src, starts a
`claude -p` session in an empty workspace with this working copy as the
plugin (--plugin-dir), and plays the user: it answers setup, accepts the
agent's recommendations, and approves each phase up to --until (default:
map). Then it scores the Map (score.py) and writes <out dir>/run.json with
the cost and time of every turn.

The script sends /reforge:approve itself. That is the point of an eval run,
and the person who starts it makes that decision; the gate's rule, that the
agent never approves its own work, still holds inside the session.

Everything runs on the account of whoever starts it; --budget stops a turn
that would spend more (default 40 USD for the whole run).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

EVAL = Path(__file__).resolve().parent
REPO = EVAL.parent
sys.path.insert(0, str(EVAL))
import make_legacy  # noqa: E402
import score  # noqa: E402

PHASES = ["map", "architecture", "plan"]
PHASE_DIR = {"map": "01-map", "architecture": "02-architecture", "plan": "03-plan"}

SETUP = (
    "Answers to every setup question, no need to ask them one by one: sources are {backend} "
    "named backend and {frontend} named frontend; the workspace is this folder, with no backup "
    "remote for now; the new project is {next} (a new git repository on main); documents in "
    "English (en), other defaults as proposed; models Balanced; at most 3 agents at a time; "
    "write the settings file for access; commit the setup. Then continue with Map."
)
TURNS = {
    "map": "The feature list is fine as proposed. Map every feature and continue to the review page.",
    "architecture": (
        "/reforge:approve For every question on the review page, I take your recommendation. "
        "Commit and approve, then start Architecture. Drivers: correctness and security first; a "
        "small shop tool with low load; keep the current stack (Python/Flask and plain JavaScript) "
        "in one repository; big bang migration; one developer, low budget. For other questions take "
        "your recommendation and continue to the review page."
    ),
    "plan": (
        "/reforge:approve For every question on the review page, I take your recommendation. "
        "Commit and approve, then start Plan: no tracker (the plans are the tracker), issue size M, "
        "and take your recommendation on everything else. Continue to the review page."
    ),
}
NUDGE = ("Continue, taking your recommendation on any open question, until the review page is written. "
         "This session is non-interactive: agents left running when your last turn ended have stopped, "
         "so run every work item still marked running again, in the foreground, and wait for it.")
LIMIT = ("hit your", "usage limit", "rate limit")


def review_ready(workspace: Path, phase: str) -> bool:
    readme = workspace / "docs/reforge/phases" / PHASE_DIR[phase] / "README.md"
    return readme.is_file() and "status: in-review" in readme.read_text()


def turn(workspace: Path, session: str, first: bool, prompt: str, budget: float,
         add_dirs: list[Path], log: list[dict]) -> dict:
    cmd = ["claude", "-p", prompt, "--plugin-dir", str(REPO), "--permission-mode", "bypassPermissions",
           "--output-format", "json", "--max-budget-usd", f"{budget:.2f}",
           "--add-dir", *map(str, add_dirs)]
    cmd += ["--session-id", session] if first else ["--resume", session]
    started = time.time()
    res = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True)
    try:
        out = json.loads(res.stdout)
    except ValueError:
        out = {"result": res.stdout[-2000:], "error": res.stderr[-2000:]}
    entry = {"prompt": prompt[:80], "seconds": round(time.time() - started),
             "cost_usd_total": out.get("total_cost_usd"), "result": (out.get("result") or "")[:4000]}
    log.append(entry)
    print(f"[{len(log)}] {entry['seconds']}s, total {entry['cost_usd_total']} USD: {prompt[:60]}", flush=True)
    return entry


def main(argv: list[str]) -> int:
    args = argv[1:]
    until, budget = "map", 40.0
    if "--until" in args:
        i = args.index("--until"); until = args[i + 1]; del args[i:i + 2]
    if "--budget" in args:
        i = args.index("--budget"); budget = float(args[i + 1]); del args[i:i + 2]
    if len(args) != 1 or until not in PHASES:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    out = Path(args[0]).resolve()
    if out.exists():
        print(f"{out} exists; give a new folder", file=sys.stderr)
        return 2
    repos = make_legacy.build(out / "src")
    workspace, new = out / "workspace", out / "next"
    workspace.mkdir()
    session = str(uuid.uuid4())
    log: list[dict] = []

    def spent() -> float:
        return next((e["cost_usd_total"] for e in reversed(log) if e["cost_usd_total"]), 0.0)

    add = [repos["backend"], repos["frontend"], out]
    turn(workspace, session, True, "/reforge:start", budget, add, log)
    turn(workspace, session, False, SETUP.format(backend=repos["backend"], frontend=repos["frontend"],
                                                 next=new), budget - spent(), add, log)
    def limited() -> bool:
        return any(w in log[-1]["result"].lower() for w in LIMIT)

    reached = []
    stopped = None
    for phase in PHASES[:PHASES.index(until) + 1]:
        turn(workspace, session, False, TURNS[phase], budget - spent(), add, log)
        for _ in range(5):
            if review_ready(workspace, phase) or spent() >= budget or limited():
                break
            turn(workspace, session, False, NUDGE, budget - spent(), add, log)
        if not review_ready(workspace, phase):
            stopped = f"{phase} did not reach its review page" + (" (usage limit)" if limited() else "")
            print(f"stopped: {stopped}", file=sys.stderr)
            break
        reached.append(phase)

    result = {"until": until, "session": session, "cost_usd": spent(), "reached": reached,
              "complete": stopped is None, "stopped": stopped, "turns": log}
    if (workspace / "docs/reforge/features").is_dir():
        result["score"] = score.score(workspace)
        s = result["score"]
        if "map" not in reached:
            print("INCOMPLETE: Map did not reach its review page; the score is of unverified drafts")
        print(f"score: found {s['found']}/{s['behaviours']}, right state {s['right_state']}, "
              f"traps {s['traps_caught']}/{s['traps']}, suspect claims {len(s['suspect_claims'])}")
    lint = subprocess.run([sys.executable, str(REPO / "skills/reforge/scripts/lint.py"), str(workspace)],
                          capture_output=True, text=True)
    result["lint"] = lint.stdout.strip().splitlines()[-1:] + [
        line for line in lint.stdout.splitlines() if line.startswith(("error", "warning"))]
    (out / "run.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"cost {spent()} USD; details in {out / 'run.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
