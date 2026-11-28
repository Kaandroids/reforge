"""Tests for skills/reforge/scripts/render.py."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_lint import Project

RENDER = Path(__file__).resolve().parent.parent / "skills" / "reforge" / "scripts" / "render.py"


class RenderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.p = Project(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def render(self, *args):
        res = subprocess.run([sys.executable, str(RENDER), str(self.p.root), *args],
                             capture_output=True, text=True, check=True)
        return res.stdout.strip()

    def data(self, html):
        m = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)
        return json.loads(m.group(1))

    def test_review_page(self):
        url = self.render("01-map")
        self.assertTrue(url.startswith("file://") and url.endswith(".review/01-map.html"))
        html = (self.p.docs / ".review" / "01-map.html").read_text()
        d = self.data(html)
        self.assertEqual(d["start"], "docs/reforge/phases/01-map/README.md")
        self.assertIn("docs/reforge/features/orders/as-is.md", d["docs"])

    def test_project_adrs_are_included(self):
        self.p.approve_map_and_add_architecture()
        d = self.data((Path(self.render("02-architecture")[len("file://"):])).read_text())
        self.assertIn("new/docs/adr/0001-merge-orders-into-shop.md", d["docs"])
        self.assertEqual(d["adrDir"], "new/docs/adr")

    def test_output_is_ignored_by_git(self):
        self.render("01-map")
        self.assertIn(".review/", (self.p.docs / ".gitignore").read_text())
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.p.root,
                                capture_output=True, text=True).stdout
        self.assertNotIn(".review", status)

    def test_script_close_tag_in_a_document_is_escaped(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Handles </script><b>x</b>.")
        html = (Path(self.render()[len("file://"):])).read_text()
        self.assertEqual(html.count("</script>"), 5)  # data block and four script tags
        self.assertIn("</script><b>", self.data(html)["docs"]["docs/reforge/features/orders/as-is.md"])

    def test_html_comments_in_documents_keep_the_data_valid(self):
        """Every template has HTML comments; escaping them as <\\!-- broke the
        embedded JSON, and every real review page rendered empty."""
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Handles orders.\n\n<!-- a note -->")
        self.render("01-map")
        html = (self.p.docs / ".review" / "01-map.html").read_text()
        d = self.data(html)
        self.assertIn("<!-- a note -->", d["docs"]["docs/reforge/features/orders/as-is.md"])
        payload = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
        self.assertNotIn("<!--", payload)

    def test_the_design_system_is_inlined(self):
        """review.css is the one place the look is defined; every page carries it."""
        self.render("01-map")
        html = (self.p.docs / ".review" / "01-map.html").read_text()
        css = (RENDER.parent / "review.css").read_text()
        self.assertNotIn("__STYLE__", html)
        self.assertIn(css, html)
        self.assertIn("--brand-b", html)

    def test_render_does_not_trip_the_lint(self):
        self.render("01-map")
        res = subprocess.run([sys.executable, str(RENDER.parent / "lint.py"), str(self.p.root)],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout)


if __name__ == "__main__":
    unittest.main()
