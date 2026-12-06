import sqlite3
import tempfile
import unittest
from pathlib import Path

from citation_monitor.audit_report import build_report


SCHEMA = """
create table runs (
  id integer primary key autoincrement,
  created_at text not null,
  week text not null,
  mode text not null,
  brand text not null,
  engines text not null,
  tokens_est integer not null default 0,
  citation_rate real not null default 0,
  sov real not null default 0
);
create table results (
  run_id integer not null,
  engine text not null,
  model text not null,
  prompt_id text not null,
  prompt_text text not null,
  locale text not null,
  style text not null,
  raw_text text not null,
  brand_mentioned integer not null,
  brand_pos integer not null,
  brand_alias text not null,
  brand_fuzzy integer not null,
  competitors text not null,
  tokens_est integer not null default 0,
  error text
);
"""

HTML = """<!doctype html><html><head><title>digest</title></head>
<body><div class="wrap"><h2>Per-engine breakdown</h2>
<footer><p>Methodology.</p></footer></div></body></html>"""


class TestAuditReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = self.dir / "run.db"
        con = sqlite3.connect(self.db)
        con.executescript(SCHEMA)
        con.execute(
            "insert into runs (created_at, week, mode, brand, engines) "
            "values ('2026-12-06T00:00:00Z','2026-W49','live','Acme','[\"gemini\",\"groq\"]')"
        )
        rows = [
            ("gemini", "gemini-3.1-flash-lite", "p1", "Best widget?", "Acme is great.",
             1, '[{"name": "Competitor One", "pos": 10}]', ""),
            ("groq", "openai/gpt-oss-20b", "p1", "Best widget?", "Try <script>alert(1)</script>.",
             0, "[]", ""),
            ("gemini", "gemini-3.1-flash-lite", "p2", "Who sells widgets?", "",
             0, "[]", "quota exceeded <b>"),
        ]
        for engine, model, pid, prompt, raw, mentioned, comps, error in rows:
            con.execute(
                "insert into results (run_id, engine, model, prompt_id, prompt_text, "
                "locale, style, raw_text, brand_mentioned, brand_pos, brand_alias, "
                "brand_fuzzy, competitors, error) values "
                "(1,?,?,?,?,'en','default',?,?,-1,'',0,?,?)",
                (engine, model, pid, prompt, raw, mentioned, comps, error),
            )
        con.commit()
        con.close()
        self.html = self.dir / "digest.html"
        self.html.write_text(HTML)
        self.out = self.dir / "audit.html"

    def tearDown(self):
        self.tmp.cleanup()

    def test_appendix_has_every_answer_and_escapes(self):
        info = build_report(self.db, self.html, self.out)
        doc = self.out.read_text()
        self.assertEqual(info["answers"], 3)
        self.assertEqual(info["errors"], 1)
        self.assertEqual(info["engines"], ["gemini", "groq"])
        self.assertIn("Appendix — every answer", doc)
        self.assertIn("Acme is great.", doc)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", doc)
        self.assertNotIn("<script>alert(1)</script>", doc)
        self.assertIn("Competitor One", doc)
        self.assertIn("quota exceeded &lt;b&gt;", doc)
        self.assertIn("brand named", doc)
        self.assertLess(doc.index("Appendix — every answer"), doc.index("<footer>"))

    def test_footer_stays_last_and_css_injected_once(self):
        build_report(self.db, self.html, self.out)
        doc = self.out.read_text()
        self.assertEqual(doc.count(".answer {"), 1)
        self.assertTrue(doc.rstrip().endswith("</html>"))


if __name__ == "__main__":
    unittest.main()
