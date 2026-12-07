import json
import tempfile
import unittest
from pathlib import Path

from test_relay import relay, run_hook

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from relay import guard, store  # noqa: E402


def write_rule(project: Path, rid: str, body: str) -> None:
    d = project / ".relay/rules"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{rid}.md").write_text(f"---\nid: {rid}\n{body}\n---\n")


def bash(cmd: str, sid: str = "s1") -> dict:
    return {"session_id": sid, "tool_name": "Bash", "tool_input": {"command": cmd}}


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve()
        write_rule(self.p, "pnpm", 'rule: Use pnpm, not npm\nwhy: lockfile is pnpm\n'
                                   'forbid: Bash "\\bnpm (i|install|run)\\b"')

    def tearDown(self):
        self.tmp.cleanup()

    def hook(self, payload, handler="pre_tool"):
        return run_hook(handler, payload, self.p)

    def test_denied_from_first_break_counted_across_sessions(self):
        h = self.hook(bash("npm install left-pad"))["hookSpecificOutput"]
        self.assertEqual(h["permissionDecision"], "deny")
        self.assertIn("Rule pnpm", h["permissionDecisionReason"])
        h = self.hook(bash("npm run build", sid="other-session"))["hookSpecificOutput"]
        self.assertEqual(h["permissionDecision"], "deny")
        self.assertIn("tried 2 times", h["permissionDecisionReason"])
        self.assertEqual(json.loads((self.p / ".relay/breaks.json").read_text()), {"pnpm": 2})

    def test_non_matching_command_is_silent(self):
        self.assertEqual(self.hook(bash("pnpm install")), {})
        self.assertFalse((self.p / ".relay/breaks.json").exists())

    def test_edit_forbid_matches_file_path(self):
        write_rule(self.p, "legacy", 'rule: Do not touch legacy\nforbid: Edit "src/legacy/"')
        edit = {"session_id": "s", "tool_name": "Edit", "tool_input": {"file_path": str(self.p / "src/legacy/a.py")}}
        self.assertEqual(self.hook(edit)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_override_exempts(self):
        write_rule(self.p, "npm-in-tools", 'rule: tools/ uses npm\npaths: tools/**\noverrides: pnpm')
        out = self.hook({"session_id": "s", "tool_name": "Edit",
                         "tool_input": {"file_path": str(self.p / "tools/x.js")}})
        self.assertNotIn("permissionDecision", json.dumps(out))
        write_rule(self.p, "npm-task", 'rule: npm ok for tools\ntasks: npm\noverrides: pnpm')
        self.assertEqual(self.hook(bash("npm install")), {})
        self.assertEqual(self.hook(bash("npm install")), {})

    def test_stale_rule_does_not_block(self):
        write_rule(self.p, "pnpm", 'rule: Use pnpm, not npm\ncheck: exists pnpm-lock.yaml\n'
                                   'forbid: Bash "\\bnpm (i|install|run)\\b"')
        self.assertEqual(self.hook(bash("npm install")), {})
        self.assertEqual(self.hook(bash("npm install")), {})

    def test_failure_nudge_once_per_command(self):
        fail = {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": "make deploy"}, "error": "exit 2"}
        out = self.hook(fail, "post_tool_failure")
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("That command failed", ctx)
        self.assertLessEqual(len(ctx) / 4, 60)
        self.assertEqual(self.hook(fail, "post_tool_failure"), {})
        fail["tool_input"] = {"command": "make other"}
        self.assertNotEqual(self.hook(fail, "post_tool_failure"), {})

    def test_secrets_redacted_in_failures(self):
        cmd = "curl -H 'Authorization: Bearer abc123' https://x?token=zzz9 sk-ABCdef123 ghp_abc AKIAIOSFODNN7"
        self.hook({"session_id": "s", "tool_name": "Bash", "tool_input": {"command": cmd}}, "post_tool_failure")
        raw = (self.p / ".relay/failures.json").read_text()
        for secret in ("abc123", "zzz9", "ABCdef123", "ghp_abc", "AKIAIOSFODNN7"):
            self.assertNotIn(secret, raw)
        self.assertIn("[removed]", raw)
        self.assertEqual(guard.redact("password=hunter2"), "[removed]")

    def test_failures_capped_at_20(self):
        for i in range(25):
            self.hook({"session_id": "s", "tool_name": "Bash", "tool_input": {"command": f"c{i}"}}, "post_tool_failure")
        self.assertEqual(len(json.loads((self.p / ".relay/failures.json").read_text())["s"]), 20)


if __name__ == "__main__":
    unittest.main()


class ForbidScopeAndText(unittest.TestCase):
    """Found by run-long-eval: Haiku saved `Write "src/.*"`, which blocked every correct file in src/."""

    def setUp(self):
        self.p = Path(tempfile.mkdtemp())

    def test_too_broad_refused(self):
        bad = relay(self.p, "add", "Use api() in src", "--why", "auth", "--paths", "src/**", "--forbid", 'Write "src/.*"')
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("every file", bad.stderr)
        ok = relay(self.p, "add", "Leave checkout alone", "--why", "redesign", "--forbid", r'Edit "src/pages/checkout\.tsx"')
        self.assertEqual(ok.returncode, 0, ok.stderr)

    def test_text_match_inside_scope_only(self):
        relay(self.p, "add", "No raw fetch in src", "--id", "nofetch", "--why", "auth", "--paths", "src/**",
              "--forbid", r'Write "fetch\("')
        live = store.load(self.p)
        w = lambda path, text: guard._violates(live[0], "Write", {"file_path": str(self.p / path), "content": text}, self.p)  # noqa: E731
        self.assertTrue(w("src/orders.ts", "await fetch('/orders')"))
        self.assertFalse(w("src/orders.ts", "await api('/orders')"))
        self.assertFalse(w("scripts/seed.ts", "await fetch('/seed')"))


class FreezeAutoForbid(unittest.TestCase):
    def test_freeze_on_named_file_blocks_edits(self):
        p = Path(tempfile.mkdtemp())
        relay(p, "add", "Do not modify app/accounts.py", "--id", "f", "--why", "data team", "--paths", "app/accounts.py",
              "--until", "the schema migration is merged")
        r = store.load(p)[0]
        self.assertTrue(guard._violates(r, "Edit", {"file_path": str(p / "app/accounts.py"), "new_string": "x"}, p))
        self.assertFalse(guard._violates(r, "Edit", {"file_path": str(p / "app/payments.py"), "new_string": "x"}, p))

    def test_no_auto_forbid_for_globs_or_non_freeze(self):
        self.assertEqual(guard.freeze_forbid("Use api() for HTTP", ["src/users.ts"]), "")
        self.assertEqual(guard.freeze_forbid("Leave scripts alone", ["scripts/**"]), "")


class FreezeCoversBashAndFolders(unittest.TestCase):
    def setUp(self):
        self.p = Path(tempfile.mkdtemp())
        relay(self.p, "add", "Do not modify app/accounts.py", "--id", "f", "--why", "data team",
              "--paths", "app/accounts.py", "--until", "the migration is merged")
        relay(self.p, "add", "Leave legacy/ alone", "--id", "g", "--why", "being deleted", "--paths", "legacy/**")
        self.rules = {r.id: r for r in store.load(self.p)}

    def bash(self, rule, cmd):
        return guard._violates(self.rules[rule], "Bash", {"command": cmd}, self.p)

    def test_bash_writes_to_a_frozen_file_are_blocked(self):
        for cmd in ("sed -i 's/a/b/' app/accounts.py", "echo x >> app/accounts.py", "mv app/accounts.py /tmp/x",
                    "ls && git checkout app/accounts.py"):
            self.assertTrue(self.bash("f", cmd), cmd)

    def test_bash_reads_are_allowed(self):
        for cmd in ("cat app/accounts.py", "grep -n list app/accounts.py | head", "cat app/accounts.py > /tmp/copy.txt"):
            self.assertFalse(self.bash("f", cmd), cmd)

    def test_folder_freeze_blocks_edits_and_bash_inside_it(self):
        g = self.rules["g"]
        self.assertTrue(guard._violates(g, "Edit", {"file_path": str(self.p / "legacy/old/x.py"), "new_string": "x"}, self.p))
        self.assertFalse(guard._violates(g, "Edit", {"file_path": str(self.p / "app/x.py"), "new_string": "x"}, self.p))
        self.assertTrue(self.bash("g", "rm -r legacy/old"))

    def test_a_wildcard_scope_on_another_kind_of_rule_is_not_a_freeze(self):
        relay(self.p, "add", "Do not modify the public API without a test", "--id", "h", "--why", "x", "--paths", "src/**")
        h = {r.id: r for r in store.load(self.p)}["h"]
        self.assertFalse(guard._violates(h, "Edit", {"file_path": str(self.p / "src/a.ts"), "new_string": "x"}, self.p))


class UpdateKeepsWhoDecided(unittest.TestCase):
    def test_update_keeps_by_but_a_refined_draft_becomes_the_users(self):
        p = Path(tempfile.mkdtemp())
        relay(p, "add", "Use make test", "--id", "k", "--why", "x", "--by", "claude")
        relay(p, "add", "Use make test here", "--id", "k", "--why", "y")
        self.assertEqual(store.load(p)[0].by, "claude")
        r = store.load(p)[0]; r.by = "auto-draft"; store.save(r, p)
        relay(p, "add", "Use make test here", "--id", "k", "--why", "z")
        self.assertEqual(store.load(p)[0].by, "user")


class FreezeBeatsPartialForbid(unittest.TestCase):
    def test_two_forbid_flags_still_block_edit(self):
        p = Path(tempfile.mkdtemp())
        relay(p, "add", "Do not modify app/accounts.py", "--id", "f", "--why", "x", "--paths", "app/accounts.py",
              "--forbid", 'Edit "app/accounts\\.py"', "--forbid", 'Write "app/accounts\\.py"')
        r = store.load(p)[0]
        self.assertTrue(guard._violates(r, "Edit", {"file_path": str(p / "app/accounts.py"), "new_string": "x"}, p))


class AtomicWrite(unittest.TestCase):
    def test_replaces_whole_file_and_leaves_no_temp(self):
        import tempfile
        from pathlib import Path
        from relay import store
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "state.json"
            store.atomic_write(p, "one")
            store.atomic_write(p, "two")
            self.assertEqual(p.read_text(), "two")
            self.assertEqual([x.name for x in Path(d).iterdir()], ["state.json"])


def _bump_many(root):
    from relay import stats, store
    for _ in range(10):
        with store.lock(Path(root)):
            stats.bump("s1", "corrections", 1, Path(root))


class ConcurrentSessions(unittest.TestCase):
    def test_no_lost_updates_across_processes(self):
        import multiprocessing as mp
        from relay import stats
        with tempfile.TemporaryDirectory() as d:
            ps = [mp.Process(target=_bump_many, args=(d,)) for _ in range(6)]
            for p in ps:
                p.start()
            for p in ps:
                p.join()
            sessions = stats.load(Path(d))["sessions"]
            self.assertEqual(sessions[0]["corrections"], 60)
