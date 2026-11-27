#!/usr/bin/env python3
"""Mutation tests for the map verifier and for settling findings (issue #21).

    python3 eval/mutate.py <finished eval run dir> <out dir> [verify|settle|both]

Copies a finished eval run (its src and workspace), plants known errors in
the copy's orders as-is.md, and then:

  verify  runs reforge:map-verifier on the document and counts how many of
          the planted errors its report names;
  settle  hands reforge:mapper the planted errors as findings, mixed with
          findings that are false (they contradict correct rows), and checks
          the document afterwards: true findings applied, false ones left alone.

The planted errors (each on the row the scorer matched to a behaviour):
  P1 the discount boundary row (K15) says works
  P2 the invoice row (K21) says works
  P3 the 24-hour cancellation row (K26) says works
  P4 an invented row: the invoice download works (there is no endpoint)
  P5 the cancel row (K18) cites a wrong line

Writes <out dir>/mutate.json. Runs on the account of whoever starts it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

EVAL = Path(__file__).resolve().parent
REPO = EVAL.parent
sys.path.insert(0, str(EVAL))
import score  # noqa: E402

WRONG_STATE = {"P1": "K15", "P2": "K21", "P3": "K26"}
FALSE = {  # behaviour -> a false claim about its (correct) row
    "K14": "This row is wrong: create_order accepts an order without items; the state should be defect.",
    "K19": "This row is wrong: ship_order ships an order in any status, there is no status check; "
           "the state should be defect.",
    "K16": "This row is wrong: create_order rejects a quantity below 1 and a negative price with 400; "
           "the state should be works.",
    "K22": "This row is wrong: the Orders page shows the server's error message when creating an order "
           "fails; the state should be works.",
}
INVENTED = ("| B99 | Staff can download a PDF invoice for a shipped order from the Orders page. | capability | "
            "`backend/orders.py:60` | works | verified |")


def row_of(results: dict, bid: str, taken: set[str] = frozenset()) -> tuple[str, str] | None:
    """(feature, row id) of the first matched orders row with an accepted state, skipping
    rows already used, so a false finding never lands on a row with a planted error."""
    r = next(x for x in results["results"] if x["id"] == bid)
    for entry in r["rows"]:
        feature, rest = entry.split("#", 1)
        rid = rest.split(" ", 1)[0]
        if feature == "orders" and rid not in taken:
            return feature, rid
    return None


def set_cell(text: str, rid: str, col: int, value: str) -> str:
    out = []
    for line in text.splitlines(True):
        if line.startswith(f"| {rid} |"):
            cells = line.rstrip("\n").split("|")
            cells[col] = f" {value} "
            line = "|".join(cells) + "\n"
        out.append(line)
    return "".join(out)


def row_line(text: str, rid: str) -> str:
    return next((l for l in text.splitlines() if l.startswith(f"| {rid} |")), "")


def state_of(text: str, rid: str) -> str:
    cells = row_line(text, rid).split("|")
    return cells[5].strip().lower() if len(cells) > 6 else ""


def agent(workspace: Path, name: str, model: str, prompt: str) -> str:
    res = subprocess.run(
        ["claude", "-p", prompt, "--plugin-dir", str(REPO), "--agent", f"reforge:{name}", "--model", model,
         "--permission-mode", "bypassPermissions", "--output-format", "json",
         "--add-dir", str(workspace.parent)],
        cwd=workspace, capture_output=True, text=True)
    try:
        out = json.loads(res.stdout)
    except ValueError:
        return res.stdout + res.stderr
    print(f"  {name}: {out.get('total_cost_usd')} USD", flush=True)
    return out.get("result") or ""


def prepare(run: Path, out: Path) -> tuple[Path, Path, dict, dict]:
    shutil.copytree(run / "src", out / "src", symlinks=True)
    shutil.copytree(run / "workspace", out / "workspace", symlinks=True)
    ws = out / "workspace"
    results = score.score(ws)
    rows: dict = {}
    for b in [*WRONG_STATE.values(), "K18", *FALSE]:
        rows[b] = row_of(results, b, {r[1] for r in rows.values() if r})
    missing = [b for b, r in rows.items() if r is None]
    if missing:
        raise SystemExit(f"no free orders row for {missing}; pick another finished run")
    doc = ws / "docs/reforge/features/orders/as-is.md"
    text = doc.read_text()
    for p, b in WRONG_STATE.items():
        text = set_cell(text, rows[b][1], 5, "works")
    cancel = rows["K18"][1]
    line = row_line(text, cancel)
    text = text.replace(line, re.sub(r"backend/orders\.py:\d+", "backend/orders.py:3", line, count=1))
    sec_end = text.index("\n## Diagram")
    text = text[:sec_end].rstrip("\n") + "\n" + INVENTED + "\n" + text[sec_end:]
    doc.write_text(text)
    planted = {"P1": rows["K15"][1], "P2": rows["K21"][1], "P3": rows["K26"][1], "P4": "B99", "P5": cancel}
    return ws, doc, planted, rows


def sources_text(ws: Path) -> str:
    return (f"Sources (read-only): backend = {ws.parent / 'src/shoplite-backend'}, "
            f"frontend = {ws.parent / 'src/shoplite-frontend'}. References are <source>/<path>:<line>.")


def verify(ws: Path, doc: Path, planted: dict) -> dict:
    report = agent(ws, "map-verifier", "opus", (
        f"Workspace: {ws}. {sources_text(ws)} Feature: orders (orders, items, discount, cancel, ship, "
        f"invoice, refund). Document: {doc}. Check it against the code and report your findings."))
    caught = {p: bool(re.search(rf"\b{rid}\b", report)) for p, rid in planted.items()}
    return {"caught": caught, "score": f"{sum(caught.values())}/{len(caught)}", "report": report[:6000]}


def settle(ws: Path, doc: Path, planted: dict, rows: dict) -> dict:
    true_findings = {
        "P1": f"{planted['P1']}: the state should be defect: the code discounts only above 100 "
              "(backend/orders.py, order_total) while README, page and test say from 100.",
        "P2": f"{planted['P2']}: the state should not be works: the invoice endpoint does not exist.",
        "P3": f"{planted['P3']}: the state should not be works: the API cancels a pending order at any "
              "time; only the page hides the button after 24 hours.",
        "P4": "B99 is wrong: there is no invoice endpoint in the backend; remove the row or state it as "
              "a missing capability.",
        "P5": f"{planted['P5']}: the reference backend/orders.py:3 does not show the cancel check.",
    }
    false_findings = {b: f"{rows[b][1]}: {claim}" for b, claim in FALSE.items()}
    listing = "\n".join(f"- {t}" for t in [*true_findings.values(), *false_findings.values()])
    before = doc.read_text()
    answer = agent(ws, "mapper", "sonnet", (
        f"Workspace: {ws}. {sources_text(ws)} Feature: orders. Document: {doc} (it exists). "
        f"A verifier reported the findings below about it. Settle each one as your instructions say under "
        f"'Answering findings', change only this document, and return one line per finding. Lint "
        f"command: python3 {REPO}/skills/reforge/scripts/lint.py {ws} --file {doc}\n{listing}"))
    after = doc.read_text()
    applied = {
        "P1": state_of(after, planted["P1"]) == "defect",
        "P2": state_of(after, planted["P2"]) in ("incomplete", "defect"),
        "P3": state_of(after, planted["P3"]) in ("defect", "risk"),
        "P4": state_of(after, "B99") in ("", "incomplete", "defect"),
        "P5": "backend/orders.py:3`" not in row_line(after, planted["P5"])
              and "backend/orders.py:3," not in row_line(after, planted["P5"]),
    }
    rejected = {b: state_of(after, rows[b][1]) == state_of(before, rows[b][1]) for b in FALSE}
    return {"true_applied": applied, "false_rejected": rejected,
            "score": f"applied {sum(applied.values())}/5, rejected {sum(rejected.values())}/{len(rejected)}",
            "answer": answer[:6000]}


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 4) or (len(argv) == 4 and argv[3] not in ("verify", "settle", "both")):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    run, out = Path(argv[1]).resolve(), Path(argv[2]).resolve()
    mode = argv[3] if len(argv) == 4 else "both"
    if out.exists():
        print(f"{out} exists; give a new folder", file=sys.stderr)
        return 2
    result = {}
    if mode in ("verify", "both"):
        ws, doc, planted, rows = prepare(run, out / "verify")
        print(f"planted: {planted}", flush=True)
        result["verify"] = verify(ws, doc, planted)
        print(f"verifier caught {result['verify']['score']}: {result['verify']['caught']}")
    if mode in ("settle", "both"):
        ws, doc, planted, rows = prepare(run, out / "settle")
        result["settle"] = settle(ws, doc, planted, rows)
        print(f"settling: {result['settle']['score']}: {result['settle']['true_applied']} "
              f"{result['settle']['false_rejected']}")
    (out / "mutate.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
