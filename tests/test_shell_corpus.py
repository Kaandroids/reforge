"""Runs the gate's shell check over tests/shell_corpus.txt.

    python3 -m unittest -v test_shell_corpus     (from tests/)

Fails with a report of false refusals (a read the gate refuses) and missed
writes (a write it lets through). Known blind spots (gap-<x>) are listed, not
failed.
"""

import sys
import tempfile
import unittest
from pathlib import Path

from test_lint import Project

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "reforge" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import gate  # noqa: E402

CORPUS = Path(__file__).resolve().parent / "shell_corpus.txt"


def load():
    for n, line in enumerate(CORPUS.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        expect, _, command = line.partition("\t")
        yield n, expect.strip(), command.replace("\\n", "\n")


class ShellCorpus(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.p = Project(Path(self._tmp.name))
        self.src = (Path(self._tmp.name) / "old").resolve()  # outside the workspace: protected
        self.src.mkdir()
        cfg = self.p.root / ".reforge.yml"
        cfg.write_text(cfg.read_text().replace("path: .", f"path: {self.src}"))

    def tearDown(self):
        self._tmp.cleanup()

    def decide(self, command):
        label = gate.shell_writes_protected(self.p.root.resolve(), command, self.p.root.resolve(),
                                            {gate.OWN_FILES: gate.PLUGIN_ROOT})
        if label is None:
            return "reads"
        if label == gate.OWN_FILES:
            return "reforge"
        return "source" if label.startswith("the source") else "docs"

    def test_corpus(self):
        values = {"src": str(self.src), "docs": str(self.p.docs.resolve()),
                  "scripts": str(SCRIPTS), "plugin": str(gate.PLUGIN_ROOT)}
        refused, missed, gaps, caught_gaps = [], [], [], []
        total = 0
        for n, expect, command in load():
            total += 1
            got = self.decide(command.format(**values))
            if expect.startswith("gap-"):
                (caught_gaps if got == expect[4:] else gaps).append((n, expect, command))
            elif got != expect:
                (refused if expect == "reads" else missed).append((n, expect, got, command))
        if gaps or caught_gaps:
            print(f"\nshell corpus: {total} commands; {len(gaps)} known blind spot(s)"
                  + (f"; caught now, promote them: {[n for n, *_ in caught_gaps]}" if caught_gaps else ""),
                  file=sys.stderr)
        report = []
        for title, rows in (("False refusals (reads the gate refuses)", refused),
                            ("Missed writes (writes the gate lets through)", missed)):
            if rows:
                report.append(title + ":")
                report += [f"  line {n}: expected {e}, got {g}: {c!r}" for n, e, g, c in rows]
        self.assertFalse(report, "\n" + "\n".join(report))


if __name__ == "__main__":
    unittest.main()
