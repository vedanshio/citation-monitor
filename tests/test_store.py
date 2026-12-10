import tempfile
import unittest
from datetime import datetime, timezone

from citation_monitor import store


def _meta(week, mode="live"):
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "week": week,
        "mode": mode,
        "brand": "StableDesk",
        "engines": ["gemini", "groq"],
        "tokens_est": 0,
        "citation_rate": 0.0,
        "sov": 0.0,
    }


class TestPreviousRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cm-store-")
        self.conn = store.connect(self.tmp.name + "/history.db")

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_same_week_rerun_is_not_the_baseline(self):
        w45 = store.save_run(self.conn, _meta("2026-W45"), [])
        store.save_run(self.conn, _meta("2026-W46"), [])
        rerun = store.save_run(self.conn, _meta("2026-W46"), [])

        prev = store.previous_run(self.conn, rerun)
        self.assertEqual(prev["id"], w45)

    def test_first_run_has_no_previous(self):
        first = store.save_run(self.conn, _meta("2026-W45"), [])
        self.assertIsNone(store.previous_run(self.conn, first))

    def test_mode_filter_skips_demo_weeks(self):
        store.save_run(self.conn, _meta("2026-W45", mode="demo"), [])
        live = store.save_run(self.conn, _meta("2026-W46", mode="live"), [])
        self.assertIsNone(store.previous_run(self.conn, live, mode="live"))

    def test_history_keeps_latest_run_per_week(self):
        store.save_run(self.conn, _meta("2026-W45"), [])
        store.save_run(self.conn, _meta("2026-W46"), [])
        latest = store.save_run(self.conn, _meta("2026-W46"), [])
        rows = store.history(self.conn)
        self.assertEqual([r["week"] for r in rows], ["2026-W45", "2026-W46"])
        self.assertEqual(rows[-1]["id"], latest)


if __name__ == "__main__":
    unittest.main()
