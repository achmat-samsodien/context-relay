import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from relay import claudemd, store  # noqa: E402
from test_relay import relay, run_hook  # noqa: E402

START = {"session_id": "s1"}


class ClaudeMdBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve()
        (self.p / "src/lib").mkdir(parents=True)
        (self.p / "src/lib/api.ts").write_text("export function api() {}\n")

    def tearDown(self):
        self.tmp.cleanup()

    def md(self, text: str):
        (self.p / "CLAUDE.md").write_text(text)

    def reasons(self, rules=()):
        return claudemd.scan(self.p, list(rules))


class StaleTests(ClaudeMdBase):
    def test_stale_path_with_line_number(self):
        self.md("# Notes\nUse `src/lib/gone.ts` for HTTP\n")
        (f, n, _, why), = self.reasons()
        self.assertEqual((f, n), ("CLAUDE.md", 2))
        self.assertIn("src/lib/gone.ts", why)

    def test_moved_ambiguous_and_placeholder(self):
        (self.p / "pkg/a/src").mkdir(parents=True)
        (self.p / "pkg/b").mkdir(parents=True)
        (self.p / "pkg/a/src/only.ts").write_text("")
        for d in ("a", "b"):
            (self.p / f"pkg/{d}/pyproject.toml").write_text("")
        self.md("Edit `src/only.ts`\nSee `pyproject.toml`\nLog to `.worklog/<time>-x.md`\n"
                "Image `ghcr.io/org/app` and key `spec.image.tag`\n")
        (_, n, _, why), = self.reasons()
        self.assertEqual(n, 1)
        self.assertIn("moved? now at pkg/a/src/only.ts", why)

    def test_existing_path_ok(self):
        self.md("See `src/lib/api.ts` and `src/`\n")
        self.assertEqual(self.reasons(), [])

    def test_glob(self):
        self.md("Files: `src/**/*.ts`\n")
        self.assertEqual(self.reasons(), [])
        self.md("Files: `src/**/*.py`\n")
        self.assertEqual(len(self.reasons()), 1)

    def test_identifier_stale_only_with_existing_file(self):
        self.md("`api()` lives in `src/lib/api.ts`\n")
        self.assertEqual(self.reasons(), [])
        self.md("`request()` lives in `src/lib/api.ts`\n")
        self.assertEqual(len(self.reasons()), 1)
        self.md("`request()` lives in `src/lib/missing.ts`\n")
        self.assertEqual(len(self.reasons()), 1)  # only the path, not the identifier
        self.md("Call `request()` for HTTP\n")
        self.assertEqual(self.reasons(), [])

    def test_fenced_and_urls_ignored(self):
        self.md("```\n`src/gone.ts`\n```\nSee `https://x.io/a/b.html` and `npm run build.sh now`\n")
        self.assertEqual(self.reasons(), [])

    def test_no_claudemd(self):
        self.assertEqual(self.reasons(), [])

    def test_subfolder_file(self):
        (self.p / "src/CLAUDE.md").write_text("Use `lib/nope.ts`\n")
        self.assertEqual(self.reasons()[0][0], "src/CLAUDE.md")


class RuleTests(ClaudeMdBase):
    def test_npm_vs_pnpm(self):
        self.md("Install with npm install\nUse pnpm for installs\n")
        rules = [store.Rule(id="pnpm", rule="Use pnpm, not npm")]
        got = self.reasons(rules)
        self.assertEqual([(g[1]) for g in got], [1])
        self.assertIn("contradicts rule pnpm", got[0][3])

    def test_polarity(self):
        self.md("Never use raw fetch() in components\n")
        rules = [store.Rule(id="f", rule="Call fetch() directly for HTTP")]
        self.assertEqual(len(self.reasons(rules)), 1)

    def test_duplicate(self):
        self.md("- Use the api() wrapper for HTTP calls always\n")
        rules = [store.Rule(id="use-api", rule="Use the api() wrapper for HTTP calls")]
        self.assertIn("duplicates", self.reasons(rules)[0][3])

    def test_agreeing_line_not_flagged(self):
        self.md("Package manager is pnpm\n")
        self.assertEqual(self.reasons([store.Rule(id="pnpm", rule="Use pnpm, not npm")]), [])


class HookTests(ClaudeMdBase):
    def test_claudemd_only_project(self):
        self.md("Use `src/lib/gone.ts`\n")
        out = run_hook("session_start", START, self.p)
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("CLAUDE.md:1", ctx)
        self.assertIn("1 CLAUDE.md fixes", out["systemMessage"])

    def test_clean_and_no_rules_prints_nothing(self):
        self.md("Use `src/lib/api.ts`\n")
        self.assertEqual(run_hook("session_start", START, self.p), {})

    def test_with_rules_appends_section(self):
        relay(self.p, "add", "Use pnpm, not npm", "--id", "pnpm")
        self.md("Run npm install\n")
        out = run_hook("session_start", START, self.p)
        self.assertIn("contradicts rule pnpm", out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("1 CLAUDE.md fixes", out["systemMessage"])


class Budget(unittest.TestCase):
    def test_section_budget(self):
        stale = [("CLAUDE.md", i, "", f"`packages/some/long/path/file{i}.ts` no longer exists") for i in range(8)]
        conf = [("CLAUDE.md", 20 + i, "", f'contradicts rule use-pnpm-{i} ("Use pnpm, not npm for everything here")')
                for i in range(5)]
        self.assertLessEqual(len(claudemd.render(stale + conf)) // 4, 300)


if __name__ == "__main__":
    unittest.main()
