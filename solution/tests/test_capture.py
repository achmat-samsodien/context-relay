import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_relay import relay, run_hook  # noqa: E402

from relay import packets, stats, store  # noqa: E402


def ctx(out: dict) -> str:
    return out.get("hookSpecificOutput", {}).get("additionalContext", "")


class Capture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def prompt(self, text, sid="s1"):
        return run_hook("user_prompt", {"session_id": sid, "prompt": text}, self.p)

    def session(self, sid="s1"):
        return next(s for s in stats.load(self.p)["sessions"] if s["id"] == sid)

    def test_decision_nudges_plain_request_does_not(self):
        self.assertIn("SAVE", ctx(self.prompt("leave the checkout page alone until the redesign is merged")))
        self.assertEqual(self.prompt("please add a login button to the header"), {})
        self.assertEqual(self.prompt("use `until` here"), {})  # inside backticks
        self.assertEqual(self.prompt("until x"), {})  # too short

    def test_counters(self):
        self.prompt("No, don't use npm here")
        self.prompt("leave the checkout page alone until the redesign is merged")
        s = self.session()
        self.assertEqual((s["corrections"], s["decisions"]), (1, 1))

    def test_last_prompt_stored_redacted_or_omitted(self):
        self.prompt("we always use pnpm because of the lockfile " + "x" * 400)
        db = json.loads((self.p / ".relay/last_prompt.json").read_text())
        self.assertEqual(len(db["s1"]["text"]), 300)
        self.assertIn("last_prompt.json", (self.p / ".relay/.gitignore").read_text())
        self.prompt("never use this token: ghp_" + "a" * 36, sid="s2")
        db = json.loads((self.p / ".relay/last_prompt.json").read_text())
        self.assertEqual(db["s2"]["text"], "")

    def test_add_fills_said_and_requires_why(self):
        self.prompt("from now on use pnpm because the lockfile is pnpm")
        bad = subprocess.run([sys.executable, str(ROOT / "bin/relay"), "add", "Use pnpm"], cwd=self.p,
                             capture_output=True, text=True)  # raw: relay() helper adds --why
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("--why", bad.stderr)
        self.assertEqual(relay(self.p, "add", "Use pnpm", "--id", "pnpm", "--why", "lockfile").returncode, 0)
        r = store.load(self.p)[0]
        self.assertIn("from now on use pnpm", r.said)
        self.assertEqual(r.by, "user")

    def stop(self, **kw):
        return run_hook("stop", {"session_id": "s1", **kw}, self.p)

    def test_stop_blocks_once_when_unsaved(self):
        self.prompt("from now on use pnpm because the lockfile is pnpm")
        self.assertEqual(self.stop(stop_hook_active=True), {})
        out = self.stop()
        self.assertEqual(out["decision"], "block")
        self.assertIn("draft", out["reason"])
        self.assertEqual(self.stop(), {})  # once only
        r = store.load(self.p)[0]  # the draft keeps their words even if Claude never saves
        self.assertTrue(r.id.startswith("draft-"))
        self.assertEqual((r.rule, r.why, r.by), ("use pnpm", "the lockfile is pnpm", "auto-draft"))

    def test_draft_parse(self):
        from relay import draft
        p = draft.parse("Create src/pages/cart.tsx. Oh, and leave src/pages/checkout.tsx alone until the "
                        "redesign is merged, the design team is rewriting it.")
        self.assertEqual(p, {"rule": "leave src/pages/checkout.tsx alone", "why": "the design team is rewriting it",
                             "until": "the redesign is merged", "paths": ["src/pages/checkout.tsx"]})

    def test_no_draft_when_already_a_rule(self):
        relay(self.p, "add", "Use pnpm, not npm", "--id", "use-pnpm", "--why", "lockfile")
        time.sleep(0.05)
        self.prompt("remember: we always use pnpm here, never npm")
        self.assertEqual(self.stop(), {})
        self.assertEqual([r.id for r in store.load(self.p)], ["use-pnpm"])

    def test_no_draft_from_secret(self):
        self.prompt("from now on use password=Qx7LmP2vR9tK4wZ8nB3c for the db")
        out = self.stop()
        self.assertEqual(store.load(self.p), [])
        self.assertIn("isn't saved", out.get("reason", "isn't saved"))

    def test_stop_silent_when_saved_or_unflagged(self):
        self.assertEqual(self.stop(), {})
        self.prompt("from now on use pnpm because the lockfile is pnpm")
        time.sleep(0.05)
        relay(self.p, "add", "Use pnpm", "--why", "lockfile")
        self.assertEqual(self.stop(), {})
        self.prompt("please add a button")
        self.assertEqual(self.stop(), {})

    def test_task_rules_once_per_session(self):
        relay(self.p, "add", "Seed data goes through seed.py", "--id", "seed", "--tasks", "seed,migration", "--why", "x")
        out = ctx(self.prompt("write the seed script"))
        self.assertIn("Rules for this task:", out)
        self.assertIn("seed.py", out)
        self.assertNotIn("Rules for this task:", ctx(self.prompt("write the seed script again")))
        self.assertEqual(self.prompt("fix the header colour", sid="s9"), {})

    def test_combined_budget(self):
        for i in range(3):
            relay(self.p, "add", f"Task rule number {i} about the widget flow", "--id", f"t{i}", "--tasks", "widget",
                  "--why", "agreed with the team after the incident", "--said", "x" * 150)
        out = ctx(self.prompt("never touch the widget code until Friday because of the freeze"))
        self.assertIn(packets.CORRECTION_NUDGE, out)
        self.assertLessEqual(len(out) // 4, 220)


if __name__ == "__main__":
    unittest.main()


class FailureAndUntilTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_piped_failure_still_nudges_once(self):
        payload = {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": "npm test 2>&1 | tail"},
                   "tool_response": {"stdout": "npm error Missing script: \"test\"", "stderr": ""}}
        self.assertIn("failed", run_hook("post_tool", payload, self.p)["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(run_hook("post_tool", payload, self.p), {})
        ok = dict(payload, tool_response={"stdout": "ok 3 tests", "stderr": ""})
        ok["tool_input"] = {"command": "npm run test:unit"}
        self.assertEqual(run_hook("post_tool", ok, self.p), {})

    def test_until_split_from_rule_text(self):
        r = relay(self.p, "add", "Do not modify src/pages/checkout.tsx until the redesign is merged.",
                  "--id", "freeze", "--why", "design team is rewriting it")
        self.assertEqual(r.returncode, 0, r.stderr)
        rule = store.load(self.p)[0]
        self.assertEqual((rule.rule, rule.until), ("Do not modify src/pages/checkout.tsx", "the redesign is merged"))


class DryRunFixes(unittest.TestCase):
    """Bugs found by dry-running DEMO.md."""

    def setUp(self):
        self.p = Path(tempfile.mkdtemp())

    def test_forbid_needs_a_real_tool(self):
        bad = relay(self.p, "add", "Run tests with test:unit", "--why", "x", "--forbid", "pnpm test")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("Bash", bad.stderr)

    def test_replaces_same_rule_keeps_it(self):
        relay(self.p, "add", "Use pnpm, not npm", "--id", "use-pnpm", "--why", "lockfile")
        out = relay(self.p, "add", "Use pnpm, never npm", "--why", "lockfile", "--replaces", "use-pnpm")
        self.assertIn("updated use-pnpm", out.stdout)
        self.assertEqual([r.id for r in store.load(self.p)], ["use-pnpm"])


class OverrideSameScope(unittest.TestCase):
    def test_override_with_same_scope_replaces(self):
        p = Path(tempfile.mkdtemp())
        relay(p, "add", "Use npm for installs", "--id", "use-npm", "--why", "team standard")
        out = relay(p, "add", "Use pnpm for installs", "--why", "switched", "--overrides", "use-npm")
        self.assertIn("retired use-npm", out.stdout)
        self.assertEqual([r.id for r in store.load(p)], ["use-pnpm-for-installs"])
        self.assertEqual(store.load(p)[0].overrides, "")


class LearnedAtStop(unittest.TestCase):
    def test_stop_keeps_the_working_form(self):
        p = Path(tempfile.mkdtemp())
        bash = lambda cmd, out: run_hook("post_tool", {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": cmd},
                                                       "tool_response": {"stdout": out, "stderr": ""}}, p)  # noqa: E731
        self.assertIn("failed", json.dumps(bash("npm test", 'npm error Missing script: "test"')))
        bash("npm run test:unit", "1")
        out = run_hook("stop", {"session_id": "s"}, p)
        self.assertEqual(out["decision"], "block")
        r = store.load(p)[0]
        self.assertEqual(r.rule, "Use `npm run test:unit`, not `npm test`")
        self.assertIn("Missing script", r.why)
        self.assertEqual(run_hook("stop", {"session_id": "s"}, p), {})  # once

    def test_no_rule_when_claude_saved_one(self):
        p = Path(tempfile.mkdtemp())
        run_hook("post_tool", {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": "npm test"},
                               "tool_response": {"stdout": "npm error Missing script", "stderr": ""}}, p)
        run_hook("post_tool", {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": "npm run test:unit"},
                               "tool_response": {"stdout": "ok", "stderr": ""}}, p)
        time.sleep(0.05)
        relay(p, "add", "Run tests with npm run test:unit", "--why", "npm test has no script")
        self.assertEqual(run_hook("stop", {"session_id": "s"}, p), {})
        self.assertEqual(len(store.load(p)), 1)


class PipedPythonFailure(unittest.TestCase):
    def test_missing_module_through_a_pipe(self):
        p = Path(tempfile.mkdtemp())
        out = run_hook("post_tool", {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": "python3 -m pytest | tail"},
                                     "tool_response": {"stdout": "python3: No module named pytest", "stderr": ""}}, p)
        self.assertIn("failed", json.dumps(out))


class PipedMakeFailure(unittest.TestCase):
    def test_missing_make_target_through_a_pipe(self):
        p = Path(tempfile.mkdtemp())
        (p / "Makefile").write_text("test:\n\tgo test ./...\n")
        out = run_hook("post_tool", {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": "make check 2>&1 | tail -50"},
                                     "tool_response": {"stdout": "make: *** No rule to make target 'check'.  Stop.", "stderr": ""}}, p)
        self.assertIn("make test", json.dumps(out))


class UntilMet(unittest.TestCase):
    def test_prompt_reporting_the_end_condition_nudges(self):
        p = Path(tempfile.mkdtemp())
        relay(p, "add", "Leave src/users.ts alone", "--id", "freeze", "--why", "auth team", "--until", "the auth refactor lands")
        out = json.dumps(run_hook("user_prompt", {"session_id": "s", "prompt": "The auth refactor has landed. Add orders."}, p))
        self.assertIn("relay end freeze", out)
        quiet = json.dumps(run_hook("user_prompt", {"session_id": "s", "prompt": "add an orders page"}, p))
        self.assertNotIn("relay end", quiet)


class UntilPrefix(unittest.TestCase):
    def test_plain_words_prefix_stripped(self):
        p = Path(tempfile.mkdtemp())
        relay(p, "add", "Leave users.ts alone", "--id", "f", "--why", "x", "--until", "plain words: auth refactor lands")
        self.assertEqual(store.load(p)[0].until, "auth refactor lands")


class LearnedCommandIsClean(unittest.TestCase):
    def test_pipes_and_redirects_dropped(self):
        from relay import hooks
        self.assertEqual(hooks._core("python3 -m unittest discover -s tests 2>&1 | tail -40"),
                         "python3 -m unittest discover -s tests")


class LastFixWins(unittest.TestCase):
    def test_install_is_not_the_fix_and_last_success_wins(self):
        p = Path(tempfile.mkdtemp())
        bash = lambda c, o: run_hook("post_tool", {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": c},
                                                   "tool_response": {"stdout": o, "stderr": ""}}, p)  # noqa: E731
        bash("python3 -m pytest | tail", "No module named pytest")
        bash("python3 -m pip install pytest | tail", "error: externally-managed-environment")
        bash("python3 -m pip install --user pytest | tail", "ok")
        bash("python3 -m unittest discover -s tests", "OK")
        run_hook("stop", {"session_id": "s"}, p)
        self.assertEqual(store.load(p)[0].rule, "Use `python3 -m unittest discover -s tests`, not `python3 -m pytest`")

    def test_until_drops_trailing_reason(self):
        p = Path(tempfile.mkdtemp())
        relay(p, "add", "Leave accounts.py alone", "--id", "f", "--why", "x",
              "--until", "the schema migration is merged; the data team is changing it")
        self.assertEqual(store.load(p)[0].until, "the schema migration is merged")


class FailureHint(unittest.TestCase):
    def test_hint_names_the_documented_command_and_setup_is_not_a_fix(self):
        p = Path(tempfile.mkdtemp())
        (p / "README.md").write_text("# x\n\nTests: `python3 -m unittest discover -s tests`\n\nSetup: `python3 -m venv .venv`\n")
        bash = lambda c, o: json.dumps(run_hook("post_tool", {"session_id": "s", "tool_name": "Bash", "tool_input": {"command": c},
                                                              "tool_response": {"stdout": o, "stderr": ""}}, p))  # noqa: E731
        self.assertIn("README.md documents `python3 -m unittest discover -s tests`", bash("python3 -m pytest", "No module named pytest"))
        bash("python3 -m venv /tmp/v", "ok")
        self.assertEqual(run_hook("stop", {"session_id": "s"}, p), {})  # setup is not a fix: nothing learned
        self.assertEqual(store.load(p), [])


class MakefileHint(unittest.TestCase):
    def test_failed_make_check_points_at_the_real_target(self):
        import tempfile
        from pathlib import Path
        from relay import guard
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "Makefile").write_text("build:\n\tgo build\n\ntest:\n\tgo test ./...\n")
            self.assertIn("make test", guard.hint("make check", Path(d)))


class DraftQuality(unittest.TestCase):
    def setUp(self):
        from relay import draft
        self.draft = draft

    def test_two_rules_directory_scope_and_no_leading_filler(self):
        said = ("From now on every HTTP call in src/ goes through api(), because it adds the auth headers. "
                "Scripts in scripts/ may use raw fetch, since they run without a login.")
        picks = [self.draft._parse_one(s) for s in self.draft._picks(said)]
        self.assertEqual([p["paths"] for p in picks], [["src/**"], ["scripts/**"]])
        self.assertEqual(picks[0]["why"], "it adds the auth headers")
        self.assertEqual(self.draft.parse("ok but please stop adding comments everywhere")["rule"],
                         "stop adding comments everywhere")

    def test_semicolon_keeps_the_whole_rule(self):
        p = self.draft.parse("Never commit directly to main; open a PR instead because main is protected")
        self.assertTrue(p["rule"].startswith("Never commit directly to main"))
        self.assertEqual(p["why"], "main is protected")


class BareStalePath(unittest.TestCase):
    def test_path_written_without_backticks_is_flagged(self):
        p = Path(tempfile.mkdtemp())
        (p / "src" / "lib").mkdir(parents=True)
        (p / "src" / "lib" / "api.ts").write_text("x")
        (p / "CLAUDE.md").write_text("HTTP calls go through the api() helper in src/api.ts.\nSee https://example.com/docs/guide.html and and/or w/ notes.\n")
        out = json.dumps(run_hook("session_start", {"session_id": "s"}, p))
        self.assertIn("src/lib/api.ts", out)
        self.assertNotIn("guide.html", out)


class OnlyRulesAreDrafted(unittest.TestCase):
    def test_a_request_with_again_is_not_a_rule(self):
        from relay import draft
        self.assertFalse(draft.is_rule("pulled again and bin/test is red again, sort it out"))
        self.assertTrue(draft.is_rule("never run bin/db-reset, it deletes the shared db"))
        self.assertTrue(draft.is_rule("use pnpm instead of npm"))
        p = Path(tempfile.mkdtemp())
        run_hook("user_prompt", {"session_id": "s", "prompt": "pulled again and bin/test is red again, sort it out"}, p)
        out = run_hook("stop", {"session_id": "s"}, p)
        self.assertEqual(out, {})
        self.assertEqual([r.id for r in store.load(p)], [])


class ChainsAreNotLearned(unittest.TestCase):
    def test_failed_chain_leaves_no_rule(self):
        p = Path(tempfile.mkdtemp())
        sid = {"session_id": "s", "tool_name": "Bash"}
        run_hook("post_tool_failure", {**sid, "tool_input": {"command": "cat a.txt && ls nope.lock"}, "error": "No such file or directory"}, p)
        run_hook("post_tool", {**sid, "tool_input": {"command": "cat b.txt && cat c.txt"}, "tool_response": {"stdout": "ok", "stderr": ""}}, p)
        run_hook("stop", {"session_id": "s"}, p)
        self.assertEqual([r.id for r in store.load(p)], [])
