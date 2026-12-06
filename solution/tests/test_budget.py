import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from relay import packets, store  # noqa: E402


def tok(text: str) -> int:
    return len(text) // 4


class Budget(unittest.TestCase):
    def test_nudge(self):
        self.assertLessEqual(tok(packets.CORRECTION_NUDGE), 75)

    def test_nudge_plus_task_rules(self):
        rules = [store.Rule(id=f"t{i}", rule="Task rule about the widget flow", why="agreed after the incident",
                            tasks=["widget"], by="user", created="2026-12-06T20:55Z") for i in range(3)]
        out = "\n".join([packets.TASK_HEADER] + [packets.line(r) for r in rules] + [packets.CORRECTION_NUDGE])
        self.assertLessEqual(tok(out), 220)

    def test_skill(self):
        self.assertLessEqual(tok((ROOT / "skills/remember/SKILL.md").read_text()), 300)

    def test_line(self):
        r = store.Rule(id="a", rule="Call fetch() directly in scripts", why="api() has no auth context there",
                       paths=["scripts/**"], tasks=["cli"], overrides="use-api", check="exists a",
                       until="2030-01-01", forbid='Bash "x"', by="user", said="x" * 200,
                       created="2026-12-06T20:55Z")
        base = store.Rule(id="use-api", rule="Use the api() wrapper")
        self.assertLessEqual(tok(packets.line(r, {"use-api": base})), 45)

    def test_session_context(self):
        rules = [store.Rule(id=f"g{i}", rule=f"Global rule number {i} about style", why="because it is agreed",
                            by="user", created="2026-12-06T20:55Z") for i in range(3)]
        rules += [store.Rule(id=f"s{i}", rule="scoped", paths=[f"src/mod{i}/**"], tasks=["t"]) for i in range(7)]
        self.assertLessEqual(tok(packets.session_context(rules, [])), 400)


if __name__ == "__main__":
    unittest.main()
