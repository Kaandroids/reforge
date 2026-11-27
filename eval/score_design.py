#!/usr/bin/env python3
"""Score the Architecture and Plan of a Reforge run on ShopLite.

    python3 eval/score_design.py <workspace> [--json]

There is no single right design, but some outcomes are expected (answer-key.json,
"decide" on each behaviour):

  adopt     a defect or risk users would notice: improvements.md must decide to
            fix it (an improvement citing the behaviour's row, decision adopt)
  decided   a judgement call (refunds, invoices, the account lock, time zones):
            any decision, as long as one is recorded
  (none)    the behaviour works: a to-be.md keeps it as a parity requirement
            (or a change cites it)

The behaviour's rows are the ones score.py matches in the Map. Also reports the
size of the result: improvements by decision, ADRs, issues by size, milestones.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

EVAL = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL))
import score  # noqa: E402
from score import lint  # noqa: E402

KEY = EVAL / "legacy-shop" / "answer-key.json"


def table_rows(doc, title: str):
    sec = lint.section(doc, title)
    if not sec:
        return []
    out = []
    for header, rows in lint.tables_in(doc, sec[0], sec[1]):
        out += [{h.strip(): lint.cell(r, i) for i, h in enumerate(header)} for _, r in rows if any(r)]
    return out


def score_design(workspace: Path) -> dict:
    key = {b["id"]: b for b in json.loads(KEY.read_text())["behaviours"]}
    p = lint.paths_of(workspace)
    docs = p.docs_dir
    mapped = score.score(workspace)
    rows_of = {r["id"]: {e.split(" ")[0] for e in r["rows"]} for r in mapped["results"]}

    improvements = []
    imp = docs / "improvements.md"
    if imp.is_file():
        for row in table_rows(lint.parse_doc(imp), "Decisions"):
            improvements.append({"id": lint.plain(row.get("ID", "")),
                                 "decision": lint.plain(row.get("Decision", "")).lower(),
                                 "refs": set(m.group(0) for m in lint.BEHAVIOUR_REF.finditer(row.get("Source", "")))})
    cited_in_to_be = set()
    for tb in docs.glob("features/*/to-be.md"):
        cited_in_to_be |= {m.group(0) for m in lint.BEHAVIOUR_REF.finditer(tb.read_text())}

    results = []
    for bid, b in key.items():
        want = b.get("decide")
        mine = rows_of.get(bid, set())
        decisions = sorted({i["decision"] for i in improvements if i["refs"] & mine})
        if want == "adopt":
            ok = "adopt" in decisions
        elif want == "decided":
            ok = bool(decisions)
        else:
            ok = bool(mine & cited_in_to_be)
        results.append({"id": bid, "want": want or "keep", "ok": ok, "decisions": decisions,
                        "text": b["text"]})

    sizes: dict[str, int] = {}
    for plan in docs.glob("features/*/plan.md"):
        for row in table_rows(lint.parse_doc(plan), "Issues"):
            if re.match(r"^[a-z0-9-]+-\d+$", lint.plain(row.get("ID", ""))):
                s = lint.plain(row.get("Size", "")).upper()
                sizes[s] = sizes.get(s, 0) + 1
    roadmap = docs / "roadmap.md"
    milestones = len([r for r in table_rows(lint.parse_doc(roadmap), "Milestones")
                      if re.match(r"^M\d+$", lint.plain(r.get("ID", "")))]) if roadmap.is_file() else 0
    adrs = len([f for f in p.adr_dir.glob("[0-9][0-9][0-9][0-9]-*.md")]) if p.adr_dir.is_dir() else 0
    by_decision: dict[str, int] = {}
    for i in improvements:
        by_decision[i["decision"]] = by_decision.get(i["decision"], 0) + 1

    def count(want):
        group = [r for r in results if r["want"] == want]
        return f"{sum(r['ok'] for r in group)}/{len(group)}"

    return {"fixed": count("adopt"), "decided": count("decided"), "kept": count("keep"),
            "improvements": by_decision, "adrs": adrs, "issues": sizes, "milestones": milestones,
            "results": results}


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a != "--json"]
    if len(args) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    s = score_design(Path(args[0]).resolve())
    if "--json" in argv:
        print(json.dumps(s, indent=2, ensure_ascii=False))
        return 0
    print(f"fixed {s['fixed']}  decided {s['decided']}  kept {s['kept']}  improvements {s['improvements']}"
          f"  ADRs {s['adrs']}  issues {s['issues']}  milestones {s['milestones']}")
    for r in s["results"]:
        if not r["ok"]:
            print(f"  MISS {r['id']:4} want {r['want']:8} got {r['decisions'] or '-'}  {r['text'][:70]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
