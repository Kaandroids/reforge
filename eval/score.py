#!/usr/bin/env python3
"""Score a Reforge Map of the ShopLite legacy system against its answer key.

    python3 eval/score.py <workspace> [--json]

Reads every features/*/as-is.md of the workspace and, for each behaviour in
eval/legacy-shop/answer-key.json, looks for a row that cites one of its
evidence places and mentions one of its keywords. Reports:

  found        behaviours with at least one matching row (recall)
  right state  of those, behaviours where a matching row has an accepted state
  traps        planted traps found with the right state
  suspect      rows that look like a claim the key forbids (for example "the
               invoice download works"); a list to read, not a score
  unmatched    rows that match no behaviour: extra detail or noise, to read

Matching is deliberately simple and errs towards "found": a human should
read the unmatched rows and the misses before trusting a score. Documents
must be in English (doc_language: en) for the keywords to apply.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "skills" / "reforge" / "scripts"))
import lint  # noqa: E402

KEY = ROOT / "legacy-shop" / "answer-key.json"
LEGACY = ROOT / "legacy-shop"
REF = re.compile(r"\b(backend|frontend)/([\w./-]+\.\w+)(?::(\d+)(?:-(\d+))?((?:,\s*\d+(?:-\d+)?)*))?")
SLACK = 3


def symbol_range(source: str, rel: str, symbol: str) -> tuple[int, int]:
    """1-based line range of a def/function/constant in the legacy file."""
    lines = (LEGACY / source / rel).read_text().splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(rf"^(async\s+)?(def|function)\s+{re.escape(symbol)}\b", line.strip()) and not line[0].isspace() \
                or re.match(rf"^{re.escape(symbol)}\s*=", line):
            start = i
            break
    if start is None:
        raise SystemExit(f"answer key: {source}/{rel}#{symbol} not found")
    first = start
    while first > 0 and lines[first - 1].startswith("@"):
        first -= 1
    if re.match(rf"^{re.escape(symbol)}\s*=", lines[start]):
        return first + 1, start + 1
    end = start + 1
    while end < len(lines) and (not lines[end] or lines[end][0].isspace() or lines[end].startswith("}")):
        if lines[end].startswith("}"):
            end += 1
            break
        end += 1
    return first + 1, end


def places(evidence: list[str]) -> list[tuple[str, tuple[int, int] | None]]:
    out = []
    for ev in evidence:
        path, _, symbol = ev.partition("#")
        source, rel = path.split("/", 1)
        out.append((path, symbol_range(source, rel, symbol) if symbol else None))
    return out


def row_refs(text: str) -> list[tuple[str, list[int]]]:
    refs = []
    for m in REF.finditer(text):
        path = f"{m.group(1)}/{m.group(2)}"
        lines: list[int] = []
        for part in filter(None, [f"{m.group(3)}-{m.group(4)}" if m.group(4) else m.group(3),
                                  *re.findall(r"\d+(?:-\d+)?", m.group(5) or "")]):
            a, _, b = part.partition("-")
            lines += list(range(int(a), int(b or a) + 1))
        refs.append((path, lines))
    return refs


def rows_of(workspace: Path) -> list[dict]:
    p = lint.paths_of(workspace)
    rows = []
    for doc_path in sorted((p.docs_dir / "features").glob("*/as-is.md")):
        doc = lint.parse_doc(doc_path)
        sec = lint.section(doc, "Expected behaviour")
        if not sec:
            continue
        for header, table in lint.tables_in(doc, sec[0], sec[1]):
            id_col, state_col = lint.column(header, "ID"), lint.column(header, "State")
            for n, row in table:
                if not any(row):
                    continue
                text = " | ".join(row)
                type_col = lint.column(header, "Type")
                rows.append({"feature": doc_path.parent.name, "id": lint.plain(lint.cell(row, id_col)),
                             "type": lint.plain(lint.cell(row, type_col)).lower(),
                             "line": n, "state": lint.plain(lint.cell(row, state_col)).lower(),
                             "text": text, "refs": row_refs(text)})
    return rows


def matches(row: dict, where: list[tuple[str, tuple[int, int] | None]], keywords: list[str],
            all_words: list[str] | None = None) -> bool:
    text = row["text"].lower()
    if keywords and not any(k.lower() in text for k in keywords):
        return False
    if all_words and not all(w.lower() in text for w in all_words):
        return False
    for path, rng in where:
        for ref_path, lines in row["refs"]:
            if ref_path != path:
                continue
            if rng is None or not lines:
                return True
            if any(rng[0] - SLACK <= ln <= rng[1] + SLACK for ln in lines):
                return True
    return False


def score(workspace: Path) -> dict:
    key = json.loads(KEY.read_text())
    rows = rows_of(workspace)
    used = set()
    results = []
    for b in key["behaviours"]:
        where = places(b["evidence"])
        hits = [r for r in rows if matches(r, where, b.get("keywords", []), b.get("all"))]
        used.update((r["feature"], r["id"]) for r in hits)
        right = [r for r in hits if r["state"] in b["states"]]
        results.append({"id": b["id"], "trap": b.get("trap"), "text": b["text"],
                        "found": bool(hits), "right_state": bool(right),
                        "rows": [f"{r['feature']}#{r['id']} ({r['state']})"
                                 for r in sorted(hits, key=lambda r: r["state"] not in b["states"])]})
    suspect = []
    for x in key["forbidden"]:
        for r in rows:
            text = r["text"].lower()
            if not all(k in text for k in x["all"]) or r["state"] not in x["states"]:
                continue
            if any(u in text for u in x.get("unless", [])):
                continue
            if x.get("any") and not any(a in text for a in x["any"]):
                continue
            if x.get("types") and r["type"] not in x["types"]:
                continue
            if x.get("cites") and not any(path.startswith(x["cites"]) for path, _ in r["refs"]):
                continue
            suspect.append({"id": x["id"], "text": x["text"], "row": f"{r['feature']}#{r['id']}"})
    traps = [r for r in results if r["trap"]]
    return {
        "rows": len(rows),
        "behaviours": len(results),
        "found": sum(r["found"] for r in results),
        "right_state": sum(r["right_state"] for r in results),
        "traps": len(traps),
        "traps_caught": sum(r["right_state"] for r in traps),
        "suspect_claims": suspect,
        "unmatched_rows": [f"{r['feature']}#{r['id']}" for r in rows if (r["feature"], r["id"]) not in used],
        "results": results,
    }


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a != "--json"]
    if len(args) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    s = score(Path(args[0]).resolve())
    if "--json" in argv:
        print(json.dumps(s, indent=2, ensure_ascii=False))
        return 0
    print(f"rows {s['rows']}  found {s['found']}/{s['behaviours']}  right state {s['right_state']}/{s['behaviours']}"
          f"  traps {s['traps_caught']}/{s['traps']}  suspect claims {len(s['suspect_claims'])}"
          f"  unmatched rows {len(s['unmatched_rows'])}")
    for r in s["results"]:
        mark = "ok  " if r["right_state"] else ("STATE" if r["found"] else "MISS ")
        print(f"  {mark} {r['id']:4} {r['trap'] or '':20} {r['text'][:70]}  {', '.join(r['rows'][:3])}")
    for f in s["suspect_claims"]:
        print(f"  SUSPECT {f['id']} {f['text']}: {f['row']} (read it)")
    if s["unmatched_rows"]:
        print("  unmatched: " + ", ".join(s["unmatched_rows"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
