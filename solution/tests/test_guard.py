import json
import tempfile
import unittest
from pathlib import Path

from test_relay import run_hook

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from relay import guard  # noqa: E402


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

    def test_first_break_reminds_second_denies_across_sessions(self):
        out = self.hook(bash("npm install left-pad"))
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("breaks rule pnpm", ctx)
        self.assertNotIn("permissionDecision", out["hookSpecificOutput"])
        out = self.hook(bash("npm run build", sid="other-session"))
        h = out["hookSpecificOutput"]
        self.assertEqual(h["permissionDecision"], "deny")
        self.assertIn("broken 2 times", h["permissionDecisionReason"])
        self.assertEqual(json.loads((self.p / ".relay/breaks.json").read_text()), {"pnpm": 2})

    def test_non_matching_command_is_silent(self):
        self.assertEqual(self.hook(bash("pnpm install")), {})
        self.assertFalse((self.p / ".relay/breaks.json").exists())

    def test_edit_forbid_matches_file_path(self):
        write_rule(self.p, "legacy", 'rule: Do not touch legacy\nforbid: Edit "src/legacy/"')
        edit = {"session_id": "s", "tool_name": "Edit", "tool_input": {"file_path": str(self.p / "src/legacy/a.py")}}
        self.assertIn("breaks rule legacy", self.hook(edit)["hookSpecificOutput"]["additionalContext"])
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
