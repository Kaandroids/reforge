#!/usr/bin/env python3
"""Run Reforge on the ShopLite legacy system, headless, and score the result.

    python3 eval/run.py <out dir> [--until PHASE] [--budget USD] [--repo OWNER/NAME]
    python3 eval/run.py <out dir> --resume [--until PHASE] [--budget USD]

PHASE is map, architecture, plan, connect, platform, build, increment or
review. Beyond plan, --repo names a new private GitHub repository the run may
create for the new project (tracker, CI, pull requests); delete it afterwards.
build stops after the first milestone: built, merged, checked by the parity
and security reviewers, and accepted. increment builds the remaining
milestones, closes the increment on a local test installation (the eval's
stand-in for staging and production), reports its go-live and reaches
Build's review page. review approves Build, runs Review and approves it: the
project is done. --resume continues a stopped run (usage limit, budget) in
its session, from the first step it did not finish; with a later --until it
also extends a finished run.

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

PHASES = ["map", "architecture", "plan", "connect", "platform", "build", "increment", "review"]
PHASE_DIR = {"map": "01-map", "architecture": "02-architecture", "plan": "03-plan",
             "connect": "04-connect", "platform": "05-platform", "build": "06-build",
             "increment": "06-build", "review": "07-review"}
APPROVE = ("/reforge:approve For every question on the review page, I take your recommendation. "
           "Commit and approve, then start {phase}. ")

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
    "plan": APPROVE.format(phase="Plan") + (
        "No tracker (the plans are the tracker), issue size M, and take your recommendation on "
        "everything else. Continue to the review page."
    ),
    "plan-github": APPROVE.format(phase="Plan") + (
        "Tracker: GitHub issues in a new private repository {repo} for the new project; yes, create "
        "it with gh repo create --private. Issue size M, and take your recommendation on everything "
        "else. Continue to the review page."
    ),
    "connect": APPROVE.format(phase="Connect") + (
        "The connections you derive are fine. Yes to every check and setup step that needs no "
        "credentials from me, and yes to writing the permissions for Build. Continue to the review page."
    ),
    "platform": APPROVE.format(phase="Platform") + (
        "Keep the platform minimal for a small shop tool: GitHub Actions CI (tests and linters) only; "
        "no cloud resources, no infrastructure to apply and no deployment; observability is structured "
        "logs. Delivery: merge pr-auto, parallel 2, design_approval never, main branch main. Yes to "
        "pushing the repository and to the branch protection. This time you may merge the first pull "
        "request yourself once CI passes. Continue to the review page."
    ),
    "build": APPROVE.format(phase="Build") + (
        "Build only the first milestone of the first increment, taking your recommendation on its "
        "design decisions. When all its issues are merged, run the parity reviewer and the security "
        "reviewer for the features it covers, as in 'Close the increment', step 1 (parity and security "
        "only: no staging, data or coexistence steps), and record their results in the milestone "
        "report. Then I accept the milestone: set its report to approved and stop."
    ),
    "increment": (
        "Continue Build with every remaining milestone of the increment, in order, taking your "
        "recommendation on their design decisions. I accept each milestone once its report is complete "
        "and CI is green on main: set it to approved without waiting for me. Then close the increment. "
        "There is no cloud and no production in this eval: staging is a local test installation of the "
        "new system on this machine, and yes to running it. For the data rehearsal, build a copy of the "
        "shop's data by running the old backend locally on a fresh SQLite file and creating sample "
        "staff, customers and orders through its API (made-up data, no real personal data); yes to "
        "running the data steps against that copy. The migration is a big bang, so coexistence means "
        "only checking the switch and its rollback on the test installation. Write the cutover document "
        "through a pull request. I accept the increment. Then I report the go-live: done today on the "
        "test installation, which stands in for production, result OK, no rollback. Record it, set the "
        "features Live in new, write Build's review page and stop there."
    ),
    "review": APPROVE.format(phase="Review") + (
        "The test installation stands in for production: take non-functional evidence from tests and "
        "from it, and run no load against anything else. For each gap, take your recommendation (fix "
        "it in a Hardening milestone, or accept it with your stated reason). The old system: it is "
        "stopped and receives no traffic; nothing else runs there. Continue to the review page."
    ),
    "done": ("/reforge:approve I take your recommendation on every question on the review page. "
             "Commit and approve Review: the project is done."),
}
NUDGE = ("Continue, taking your recommendation on any open question, until the review page is written. "
         "This session is non-interactive: agents left running when your last turn ended have stopped, "
         "so run every work item still marked running again, in the foreground, and wait for it.")
BUILD_NUDGE = ("Continue with the first milestone, taking your recommendation on any open question, "
               "until its report is approved as agreed. This session is non-interactive: agents left "
               "running when your last turn ended have stopped, so check open pull requests and run "
               "every work item still marked running again, in the foreground, and wait for it.")
INCREMENT_NUDGE = ("Continue Build as agreed, taking your recommendation on any open question, until "
                   "Build's review page is written. This session is non-interactive: agents left running "
                   "when your last turn ended have stopped, so check open pull requests and run every "
                   "work item still marked running again, in the foreground, and wait for it.")
NUDGE_FOR = {"build": BUILD_NUDGE, "increment": INCREMENT_NUDGE}
NUDGES = {"build": 20, "increment": 60, "review": 15}
LIMIT = ("you've hit your", "you have hit your")  # Claude's own message; agents' text may say "rate limit"


def review_ready(workspace: Path, phase: str) -> bool:
    folder = workspace / "docs/reforge/phases" / PHASE_DIR[phase]
    if phase == "build":  # the first milestone, accepted
        return any("status: approved" in m.read_text() for m in sorted(folder.glob("M*.md")))
    if phase == "review" and (folder / "APPROVAL.md").is_file():
        return True  # also past its review page: approved
    readme = folder / "README.md"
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
    until, budget, repo, resume = "map", 40.0, None, "--resume" in args
    if resume:
        args.remove("--resume")
    if "--until" in args:
        i = args.index("--until"); until = args[i + 1]; del args[i:i + 2]
    if "--budget" in args:
        i = args.index("--budget"); budget = float(args[i + 1]); del args[i:i + 2]
    if "--repo" in args:
        i = args.index("--repo"); repo = args[i + 1]; del args[i:i + 2]
    if len(args) != 1 or until not in PHASES or args[0].startswith("-"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    if PHASES.index(until) > PHASES.index("plan") and not repo and not resume:
        print("beyond plan, give --repo OWNER/NAME for the new project's repository", file=sys.stderr)
        return 2
    out = Path(args[0]).resolve()
    workspace, new = out / "workspace", out / "next"
    log: list[dict] = []

    def spent() -> float:
        return next((e["cost_usd_total"] for e in reversed(log) if e["cost_usd_total"]), 0.0)

    if resume:
        state = json.loads((out / "run.json").read_text())
        session, log, reached = state["session"], state["turns"], state["reached"]
        repo = repo or state.get("repo")
        add = [Path(d) for d in state["add_dirs"]]
    else:
        if out.exists():
            print(f"{out} exists; give a new folder", file=sys.stderr)
            return 2
        repos = make_legacy.build(out / "src")
        workspace.mkdir()
        session, reached = str(uuid.uuid4()), []
        add = [repos["backend"], repos["frontend"], out]
        turn(workspace, session, True, "/reforge:start", budget, add, log)
        turn(workspace, session, False, SETUP.format(backend=repos["backend"], frontend=repos["frontend"],
                                                     next=new), budget - spent(), add, log)

    fresh = len(log)  # turns before this run: a resumed run's last turn may be the old limit

    def limited() -> bool:
        return len(log) > fresh and log[-1]["result"].lower().lstrip().startswith(LIMIT)

    def save(stopped: str | None) -> dict:
        result = {"until": until, "session": session, "repo": repo, "add_dirs": [str(d) for d in add],
                  "cost_usd": spent(), "reached": reached, "complete": stopped is None,
                  "stopped": stopped, "turns": log}
        (out / "run.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
        return result

    stopped = None
    for phase in PHASES[:PHASES.index(until) + 1]:
        if phase in reached:
            continue
        key = "plan-github" if phase == "plan" and repo else phase
        folder = workspace / "docs/reforge/phases" / PHASE_DIR[phase]
        if phase == "increment":  # past the first milestone
            started = len(list(folder.glob("M*.md"))) > 1
        else:
            started = (folder / "progress.md").is_file()
        if not review_ready(workspace, phase) and not (resume and started):
            turn(workspace, session, False, TURNS[key].format(repo=repo), budget - spent(), add, log)
        for _ in range(NUDGES.get(phase, 5)):
            if review_ready(workspace, phase) or spent() >= budget or limited():
                break
            turn(workspace, session, False, NUDGE_FOR.get(phase, NUDGE),
                 budget - spent(), add, log)
        if not review_ready(workspace, phase):
            stopped = f"{phase} did not reach its review page" + (" (usage limit)" if limited() else "")
            print(f"stopped: {stopped}", file=sys.stderr)
            break
        reached.append(phase)
        save("running")
    if not stopped and until == "review" and "done" not in reached:
        status = workspace / "docs/reforge/STATUS.md"
        for _ in range(3):
            if (workspace / "docs/reforge/phases/07-review/APPROVAL.md").is_file() \
                    or spent() >= budget or limited():
                break
            turn(workspace, session, False, TURNS["done"], budget - spent(), add, log)
        if "current phase:** done" in status.read_text().lower():
            reached.append("done")
        else:
            stopped = "Review was not approved" + (" (usage limit)" if limited() else "")
            print(f"stopped: {stopped}", file=sys.stderr)

    result = save(stopped)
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
