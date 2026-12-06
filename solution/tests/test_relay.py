import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from relay import checks, match, stats, store  # noqa: E402


ENV_FILE = Path(tempfile.mkdtemp()) / "claude-env"  # Claude Code sets CLAUDE_ENV_FILE for SessionStart hooks


def run_hook(handler: str, payload: dict, project: Path, env_file: bool = True) -> dict:
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(project))
    env.pop("CLAUDE_ENV_FILE", None)
    if env_file:
        env["CLAUDE_ENV_FILE"] = str(ENV_FILE)
    p = subprocess.run([sys.executable, str(ROOT / "scripts/hook.py"), handler],
                       input=json.dumps(payload), capture_output=True, text=True, env=env, check=True)
    assert p.stderr == "", p.stderr
    return json.loads(p.stdout) if p.stdout.strip() else {}


def relay(project: Path, *args: str) -> subprocess.CompletedProcess:
    if args[:1] == ("add",) and "--why" not in args:
        args = (*args, "--why", "test reason")  # --why is required by `relay add`
    return subprocess.run([sys.executable, str(ROOT / "bin/relay"), *args], cwd=project,
                          capture_output=True, text=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve()
        (self.p / "src/lib").mkdir(parents=True)
        (self.p / "scripts").mkdir()
        (self.p / "src/lib/api.ts").write_text("export function api(path) { return fetch(path) }\n")
        (self.p / "pnpm-lock.yaml").write_text("")
        relay(self.p, "add", "Use the api() wrapper for HTTP calls, never raw fetch()", "--id", "use-api",
              "--why", "it adds auth and retries", "--check", 'contains src/lib/api.ts "export function api"')
        relay(self.p, "add", "Call fetch() directly in scripts", "--id", "raw-fetch-scripts",
              "--paths", "scripts/**", "--tasks", "script,migration", "--overrides", "use-api",
              "--why", "scripts run outside the app, api() has no auth context")
        relay(self.p, "add", "Use pnpm, not npm", "--id", "pnpm",
              "--check", "exists pnpm-lock.yaml && absent package-lock.json")

    def tearDown(self):
        self.tmp.cleanup()


class StoreTests(Base):
    def test_roundtrip(self):
        rules = {r.id: r for r in store.load(self.p)}
        self.assertEqual(set(rules), {"use-api", "raw-fetch-scripts", "pnpm"})
        r = rules["raw-fetch-scripts"]
        self.assertEqual(r.paths, ["scripts/**"])
        self.assertEqual(r.tasks, ["script", "migration"])
        self.assertEqual(r.overrides, "use-api")
        self.assertTrue(rules["pnpm"].is_global)

    def test_refuses_rule_whose_check_already_fails(self):
        out = relay(self.p, "add", "Tests live in tests/", "--check", "exists tests/**/*.py")
        self.assertEqual(out.returncode, 1)
        self.assertIn("refusing", out.stderr)


class MatchTests(Base):
    def test_file_scope(self):
        rules = store.load(self.p)
        ids = [r.id for r in match.for_file(rules, str(self.p / "scripts/seed.ts"), self.p)]
        self.assertEqual(ids, ["raw-fetch-scripts"])
        self.assertEqual(match.for_file(rules, str(self.p / "src/app.ts"), self.p), [])

    def test_task_scope_and_override(self):
        rules = store.load(self.p)
        ids = {r.id for r in match.for_task(rules, "Write a migration that backfills users", self.p)}
        self.assertIn("raw-fetch-scripts", ids)
        self.assertNotIn("use-api", ids, "the exception must replace the default it overrides")
        ids = {r.id for r in match.for_task(rules, "Add a settings page to src/pages", self.p)}
        self.assertEqual(ids, {"use-api", "pnpm"})

    def test_paths_mentioned_in_task(self):
        rules = store.load(self.p)
        ids = {r.id for r in match.for_task(rules, "Fix the bug in scripts/export.ts", self.p)}
        self.assertIn("raw-fetch-scripts", ids)


class CheckTests(Base):
    def test_stale_after_rename(self):
        self.assertEqual(checks.stale(store.load(self.p), self.p), [])
        (self.p / "src/lib/api.ts").write_text("export function http(path) { return fetch(path) }\n")
        bad = checks.stale(store.load(self.p), self.p)
        self.assertEqual([r.id for r, _ in bad], ["use-api"])
        self.assertIn("no longer found", bad[0][1].detail)

    def test_stale_when_npm_lockfile_appears(self):
        (self.p / "package-lock.json").write_text("{}")
        self.assertEqual([r.id for r, _ in checks.stale(store.load(self.p), self.p)], ["pnpm"])

    def test_dotfiles_keep_their_dot(self):
        (self.p / ".env.example").write_text("X=1\n")
        self.assertTrue(checks.run_one("exists .env.example", self.p).ok)
        self.assertTrue(checks.run_one("exists ./.env.example", self.p).ok)
        r = store.Rule(id="ci", rule="ci", paths=[".github/**"])
        self.assertTrue(match.path_matches(r, ".github/workflows/ci.yml"))
        self.assertEqual(match._rel(str(self.p / ".github/x.yml"), self.p), ".github/x.yml")


class HookTests(Base):
    def test_session_start_injects_and_flags_stale(self):
        (self.p / "src/lib/api.ts").write_text("export function http() {}\n")
        out = run_hook("session_start", {"session_id": "s1", "source": "startup"}, self.p)
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Use pnpm, not npm", ctx)
        self.assertIn("STALE", ctx)
        self.assertIn("use-api", ctx)
        self.assertIn("1 stale", out["systemMessage"])

    def test_edit_surfaces_rule_once_per_session(self):
        payload = {"session_id": "s1", "tool_name": "Edit",
                   "tool_input": {"file_path": str(self.p / "scripts/seed.ts")}}
        out = run_hook("pre_tool", payload, self.p)
        self.assertIn("Call fetch() directly in scripts", out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("exception", out["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(run_hook("pre_tool", payload, self.p), {}, "don't repeat ourselves")

    def test_worker_handoff(self):
        run_hook("pre_tool", {"session_id": "s1", "tool_name": "Agent", "tool_input": {
            "description": "Write migration", "prompt": "Write a migration script", "subagent_type": "general-purpose"}},
            self.p)
        out = run_hook("subagent_start", {"session_id": "s1", "agent_type": "general-purpose"}, self.p)
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Handoff", ctx)
        self.assertIn("Call fetch() directly in scripts", ctx)
        self.assertNotIn("api() wrapper", ctx.split("replaces")[0], "overridden default should not be handed over")
        # Queue consumed; a second worker spawned some other way still gets the always-on rules.
        out = run_hook("subagent_start", {"session_id": "s1", "agent_type": "Explore"}, self.p)
        self.assertIn("Use pnpm", out["hookSpecificOutput"]["additionalContext"])

    def test_correction_counts_and_nudges(self):
        out = run_hook("user_prompt", {"session_id": "s1", "prompt": "No, we use pnpm here, not npm"}, self.p)
        self.assertIn("relay add", out["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(run_hook("user_prompt", {"session_id": "s1", "prompt": "Add a dark mode toggle"}, self.p), {})
        self.assertEqual(stats.load(self.p)["sessions"][0]["corrections"], 1)

    def test_hooks_never_crash_without_rules(self):
        empty = Path(tempfile.mkdtemp())
        for h in ("session_start", "user_prompt", "pre_tool", "subagent_start"):
            run_hook(h, {"session_id": "x", "prompt": "no", "tool_name": "Edit", "tool_input": {}}, empty)


if __name__ == "__main__":
    unittest.main()


class CliOnPathTests(unittest.TestCase):
    def test_session_start_puts_relay_on_path(self):
        with tempfile.TemporaryDirectory() as d:
            ENV_FILE.unlink(missing_ok=True)
            self.assertEqual(run_hook("session_start", {"session_id": "s"}, Path(d)), {})
            self.assertIn(f'export PATH="{ROOT / "bin"}:$PATH"', ENV_FILE.read_text())

    def test_fallback_note_without_env_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = run_hook("session_start", {"session_id": "s"}, Path(d), env_file=False)
            self.assertIn(str(ROOT / "bin" / "relay"), out["hookSpecificOutput"]["additionalContext"])

