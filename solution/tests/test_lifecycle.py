import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from relay import checks, store  # noqa: E402
from test_relay import run_hook  # noqa: E402


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, rid: str, until: str) -> None:
        store.save(store.Rule(id=rid, rule=f"rule {rid}", until=until), self.p)

    def start(self) -> dict:
        return run_hook("session_start", {"session_id": "s", "cwd": str(self.p)}, self.p)

    def test_date_past_ends_future_does_not(self):
        self.add("a", "2026-01-01")
        self.add("b", "2999-01-01")
        rules = {r.id: r for r in store.load(self.p)}
        self.assertEqual(checks.ended(rules["a"], self.p, date(2026, 1, 1)), "ended on 2026-01-01")
        self.assertIsNone(checks.ended(rules["b"], self.p))

    def test_check_form_ends_when_file_appears(self):
        self.add("c", "exists src/v2.tsx")
        r = store.load(self.p)[0]
        self.assertIsNone(checks.ended(r, self.p))
        (self.p / "src").mkdir()
        (self.p / "src/v2.tsx").write_text("")
        self.assertEqual(checks.ended(r, self.p), "ended: src/v2.tsx exists")

    def test_unreadable_until_never_ends(self):
        for u in ("whenever", "exists", "2026-13-45", '"unclosed'):
            self.add("x", u)
            self.assertIsNone(checks.ended(store.load(self.p)[0], self.p), u)

    def test_session_start_retires_and_mentions_once(self):
        self.add("old", "2020-01-01")
        self.add("keep", "")
        out = self.start()
        self.assertIn("Ended", out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("- old: ended on 2020-01-01", out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("1 ended", out["systemMessage"])
        self.assertFalse((self.p / ".relay/rules/old.md").exists())
        text = (self.p / ".relay/retired/old.md").read_text()
        self.assertIn("Retired ", text)
        self.assertIn("ended on 2020-01-01", text)
        again = self.start()["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("Ended", again)
        self.assertNotIn("old", again)

    def test_only_ended_rule_still_reports(self):
        self.add("solo", "2020-01-01")
        self.assertIn("solo", self.start()["hookSpecificOutput"]["additionalContext"])


if __name__ == "__main__":
    unittest.main()
