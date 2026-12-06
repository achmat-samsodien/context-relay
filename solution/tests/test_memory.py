import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_relay import ROOT, relay  # noqa: E402,F401
from relay import store  # noqa: E402


class Memory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def load(self):
        return {r.id: r for r in store.load(self.p)}

    def test_provenance_roundtrip(self):
        r = relay(self.p, "add", "Use pnpm", "--id", "pnpm", "--said", "always use pnpm, ok?", "--by", "claude")
        self.assertEqual(r.returncode, 0, r.stderr)
        rule = self.load()["pnpm"]
        self.assertEqual((rule.by, rule.said), ("claude", "always use pnpm, ok?"))
        self.assertRegex(rule.created, r"^\d{4}-\d\d-\d\dT\d\d:\d\dZ$")
        self.assertEqual((self.p / ".relay/.gitignore").read_text(), "stats.json\npending_handoffs.json\n")

    def test_until_forbid_validation(self):
        for flag, bad in [("--until", "someday"), ("--until", "2026-13-40"), ("--forbid", "Bash"),
                          ("--forbid", 'Bash "("')]:
            self.assertEqual(relay(self.p, "add", "x rule", flag, bad).returncode, 1, (flag, bad))
        ok = relay(self.p, "add", "no rm", "--id", "norm", "--until", "2099-01-01", "--forbid", 'Bash "rm -rf"')
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(self.load()["norm"].forbid, 'Bash "rm -rf"')
        self.assertEqual(relay(self.p, "add", "t", "--until", "exists a.txt").returncode, 0)

    def test_dedupe_updates(self):
        relay(self.p, "add", "Use pnpm for installs", "--id", "pnpm")
        r = relay(self.p, "add", "Always use pnpm for package installs")
        self.assertIn("updated pnpm (was: Use pnpm for installs)", r.stdout)
        self.assertEqual(len(self.load()), 1)
        relay(self.p, "add", "Use pnpm for installs", "--paths", "web/**")  # different scope: new rule
        self.assertEqual(len(self.load()), 2)

    def test_replaces_retires(self):
        relay(self.p, "add", "Use npm", "--id", "old")
        r = relay(self.p, "add", "Deploy with docker compose", "--id", "new", "--replaces", "old")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(list(self.load()), ["new"])
        self.assertIn("retired: replaced by new ", (self.p / ".relay/retired/old.md").read_text())
        self.assertNotIn("Use npm", relay(self.p, "list").stdout)

    def test_secret_refused(self):
        key = "sk-ant-" + "a" * 30
        for args in (["add", f"use key {key}"], ["add", "ok", "--why", "password: hunter2xyz"],
                     ["add", "ok", "--said", "ghp_" + "b" * 36]):
            r = relay(self.p, *args)
            self.assertEqual(r.returncode, 1)
            self.assertNotIn(key, r.stdout + r.stderr)
        self.assertFalse((self.p / ".relay/rules").exists())
        with self.assertRaises(ValueError):
            store.save(store.Rule(id="s", rule=f"key {key}"), self.p)


if __name__ == "__main__":
    unittest.main()
