"""Rule store: one markdown file per rule under <project>/.relay/rules/.

Each rule file is plain markdown with a small frontmatter block, so a human can
read and edit it (ICM: "every output is an edit surface"). Only a tiny subset of
YAML is supported on purpose: `key: value` lines, values split on commas for
list fields. No third-party dependencies.

    ---
    id: raw-fetch-in-scripts
    rule: In scripts/, call fetch() directly instead of the api() wrapper
    why: scripts run outside the app, so api() has no auth context
    paths: scripts/**
    tasks: script, cli, migration
    overrides: use-api-wrapper
    check: contains src/lib/api.ts "export function api"
    ---
    Optional free-form notes.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

LIST_FIELDS = {"paths", "tasks"}
ORDER = ["id", "rule", "why", "by", "said", "paths", "tasks", "overrides", "check", "until", "forbid", "created"]


@dataclass
class Rule:
    id: str
    rule: str
    why: str = ""
    paths: list[str] = field(default_factory=list)   # globs; empty = everywhere
    tasks: list[str] = field(default_factory=list)   # keywords that make it relevant to a task
    overrides: str = ""                              # id of a broader rule this one beats in scope
    check: str = ""                                  # self-check spec, see checks.py
    by: str = ""                                     # who set it: "user" or "claude"
    said: str = ""                                   # the user's own words, one line
    until: str = ""                                  # end condition: a check spec or a YYYY-MM-DD date
    forbid: str = ""                                 # '<Tool> "<regex>"': repeated breaks get blocked
    created: str = ""
    notes: str = ""
    source: Path | None = None

    @property
    def is_global(self) -> bool:
        return not self.paths and not self.tasks

    def render(self) -> str:
        lines = ["---"]
        for key in ORDER:
            val = getattr(self, key)
            if isinstance(val, list):
                val = ", ".join(val)
            if val:
                lines.append(f"{key}: {val}")
        lines.append("---")
        if self.notes:
            lines.append(self.notes.rstrip())
        return "\n".join(lines) + "\n"


def project_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()


def relay_dir(root: Path | None = None) -> Path:
    return (root or project_dir()) / ".relay"


def rules_dir(root: Path | None = None) -> Path:
    return relay_dir(root) / "rules"


def parse(text: str, source: Path | None = None) -> Rule | None:
    m = re.match(r"\s*---\s*\n(.*?)\n---\s*\n?(.*)", text, re.S)
    if not m:
        return None
    data: dict[str, object] = {}
    for line in m.group(1).splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if key in LIST_FIELDS:
            data[key] = [v.strip() for v in val.split(",") if v.strip()]
        else:
            data[key] = val
    if not data.get("id") or not data.get("rule"):
        return None
    known = {k: v for k, v in data.items() if k in ORDER}
    return Rule(notes=m.group(2).strip(), source=source, **known)  # type: ignore[arg-type]


def load(root: Path | None = None) -> list[Rule]:
    d = rules_dir(root)
    if not d.is_dir():
        return []
    rules = []
    for p in sorted(d.glob("*.md")):
        r = parse(p.read_text(encoding="utf-8"), p)
        if r:
            rules.append(r)
    return rules


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:48] or "rule"


def save(rule: Rule, root: Path | None = None) -> Path:
    d = rules_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    if not rule.created:
        rule.created = date.today().isoformat()
    path = rule.source or d / f"{rule.id}.md"
    path.write_text(rule.render(), encoding="utf-8")
    rule.source = path
    return path


def remove(rule_id: str, root: Path | None = None) -> bool:
    p = rules_dir(root) / f"{rule_id}.md"
    if p.exists():
        p.unlink()
        return True
    return False
