"""Behaviour at volume: 60 realistic rules, real hooks, no model calls."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from relay import store  # noqa: E402
from test_relay import relay, run_hook  # noqa: E402

AREAS = {"src/api": "api", "src/ui": "ui", "scripts": "scripts", "tests": "tests", "docs": "docs"}


def build(p: Path) -> None:
    n = 0

    def add(**kw):
        nonlocal n
        n += 1
        store.save(store.Rule(by="user", created=f"2026-11-{(n % 28) + 1:02d}T10:00Z", **kw), p)

    for i in range(13):   # globals
        add(id=f"global-{i}", rule=f"Global convention number {i}: keep commits small and named", why="team agreement")
    for d, tag in AREAS.items():   # path rules, 7 per area = 35
        for i in range(7):
            add(id=f"{tag}-rule-{i}", rule=f"In {d}/ follow convention {i} for {tag} code", why=f"{tag} reasons",
                paths=[f"{d}/**"])
    for i in range(4):    # task scoped
        add(id=f"task-{i}", rule=f"When doing migration {i}, take a backup first", why="data safety",
            tasks=["migration", "backup"])
    add(id="use-api", rule="Use the api() wrapper for HTTP calls", why="auth and retries")
    add(id="api-raw-fetch", rule="In src/api/webhooks/ call fetch() directly", why="no auth context",
        paths=["src/api/webhooks/**"], overrides="use-api")
    add(id="scripts-raw", rule="Scripts call fetch() directly", why="outside the app",
        paths=["scripts/**"], overrides="use-api")
    for i in range(3):    # expired
        add(id=f"old-{i}", rule=f"Temporary freeze {i} on src/api/legacy", why="release week",
            paths=["src/api/**"], until="2020-01-01")
    for i, pat in enumerate(["rm -rf", "git push --force"]):
        add(id=f"forbid-{i}", rule=f"Never run {pat}", why="destroys work", forbid=f'Bash "{pat}"')
    assert len(store.load(p)) == 60, len(store.load(p))


class Volume(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.p = Path(cls.tmp.name).resolve()
        build(cls.p)
        cls.start = run_hook("session_start", {"session_id": "v"}, cls.p)
        cls.ctx = cls.start["hookSpecificOutput"]["additionalContext"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def edit(self, rel, sid="e1"):
        out = run_hook("pre_tool", {"session_id": sid, "tool_name": "Edit",
                                    "tool_input": {"file_path": str(self.p / rel)}}, self.p)
        return out.get("hookSpecificOutput", {}).get("additionalContext", "")

    # session_context caps the always-rules at 10 (newest first) and collapses the scoped list into counts.
    def test_session_start_budget_and_picks(self):
        tokens = len(self.ctx) // 4
        print(f"\n[volume] session_start tokens={tokens}")
        self.assertLessEqual(tokens, 400)
        shown_full = [l for l in self.ctx.splitlines() if l.startswith("- Global") or l.startswith("- Never")]
        print(f"[volume] full-text rules at start: {len(shown_full)}")
        self.assertTrue(shown_full, "global rules should be in full")
        self.assertLessEqual(len(shown_full), 10)
        self.assertIn("Never run rm -rf", self.ctx)  # a blocking rule makes the cut even among many
        self.assertNotIn("Temporary freeze", self.ctx)  # expired rules are retired, not listed

    def test_expired_retired(self):
        retired = {x.name for x in (self.p / ".relay/retired").glob("*.md")}
        self.assertEqual(retired, {"old-0.md", "old-1.md", "old-2.md"})
        self.assertFalse(list((self.p / ".relay/rules").glob("old-*.md")))

    def test_edit_api_only_scoped_or_global(self):
        ctx = self.edit("src/api/users/list.ts")
        self.assertIn("src/api/users/list.ts", ctx)
        self.assertIn("api reasons", ctx)
        for other in ("src/ui/", "scripts/", "docs/", "tests/", "migration", "Temporary freeze"):
            self.assertNotIn(other, ctx)

    def test_exception_beats_base(self):
        rules = store.load(self.p)
        from relay import match
        hits = match.for_file(rules + [r for r in rules if r.id == "use-api"], "src/api/webhooks/x.ts", self.p)
        ids = {r.id for r in hits}
        self.assertIn("api-raw-fetch", ids)
        self.assertNotIn("use-api", ids)

    def test_forbid_blocks(self):
        out = run_hook("pre_tool", {"session_id": "f", "tool_name": "Bash",
                                    "tool_input": {"command": "git push --force origin main"}}, self.p)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        ok = run_hook("pre_tool", {"session_id": "f", "tool_name": "Bash",
                                   "tool_input": {"command": "ls"}}, self.p)
        self.assertNotIn("permissionDecision", json.dumps(ok))

    def test_latency(self):
        payload = {"session_id": "lat", "tool_name": "Edit", "tool_input": {"file_path": str(self.p / "src/api/a.ts")}}
        run_hook("pre_tool", payload, self.p)  # warm
        best = min(self._time(payload) for _ in range(3))
        print(f"[volume] pre_tool latency best-of-3 = {best * 1000:.0f} ms")
        self.assertLess(best, 0.5)

    def _time(self, payload):
        t = time.perf_counter()
        run_hook("pre_tool", payload, self.p)
        return time.perf_counter() - t

    def test_list_readable(self):
        out = relay(self.p, "list").stdout
        lines = out.splitlines()
        print(f"[volume] relay list: {len(lines)} lines, max width {max(map(len, lines))}")
        self.assertLessEqual(len(lines), 3 * 57 + 5)  # 3 lines per rule: name+scope, text, why
        self.assertLessEqual(max(map(len, lines)), 200)
        self.assertIn("global-0", out)


if __name__ == "__main__":
    unittest.main()
