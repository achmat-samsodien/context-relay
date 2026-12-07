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

import contextlib
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .secrets import looks_secret

LIST_FIELDS = {"paths", "tasks"}
ORDER = ["id", "rule", "why", "paths", "tasks", "overrides", "check", "until", "forbid",
         "by", "said", "created", "retired"]
SECRET_FIELDS = ["rule", "why", "said", "check", "until", "forbid"]
GITIGNORE = ".lock\n*.tmp\nstats.json\npending_handoffs.json\nbreaks.json\nfailures.json\nlast_prompt.json\n"


@dataclass
class Rule:
    id: str
    rule: str
    why: str = ""
    paths: list[str] = field(default_factory=list)   # globs; empty = everywhere
    tasks: list[str] = field(default_factory=list)   # keywords that make it relevant to a task
    overrides: str = ""                              # id of a broader rule this one beats in scope
    check: str = ""                                  # self-check spec, see checks.py
    until: str = ""                                  # expiry: YYYY-MM-DD or a check spec
    forbid: str = ""                                 # '<Tool> "<regex>"': block when matched
    by: str = ""                                     # user | claude
    said: str = ""                                   # the user's exact words
    created: str = ""
    retired: str = ""
    notes: str = ""
    source: Path | None = None

    @property
    def is_global(self) -> bool:
        return not self.paths and not self.tasks

    def applies(self) -> str:
        """Where the rule applies, in words (derived; rewritten on every save)."""
        if self.is_global:
            where = "everywhere in this project"
        else:
            where = "; ".join(x for x in (self.paths and "files matching " + ", ".join(self.paths),
                                          self.tasks and "tasks about " + ", ".join(self.tasks)) if x)
        return where + (f", as an exception to {self.overrides}" if self.overrides else "")

    def origin(self) -> str:
        """Where the rule came from, in words (derived; rewritten on every save)."""
        when = self.created[:10] or "unknown date"
        how = {"auto-draft": "drafted by Context Relay from the user's words",
               "auto-learned": "learned by Context Relay from a failed command",
               "claude": "proposed by Claude"}.get(self.by, "stated by the user")
        return f"{how} on {when}" + (" (their words below)" if self.said else "")

    def render(self) -> str:
        lines = ["---"]
        for key in ORDER:
            val = getattr(self, key)
            if isinstance(val, list):
                val = ", ".join(val)
            if val:
                lines.append(f"{key}: {val}")
            if key == "why":
                lines += [f"applies: {self.applies()}", f"source: {self.origin()}"]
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


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def atomic_write(path: Path, text: str) -> None:
    """Write via a temp file and rename, so a reader never sees half a file."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


@contextlib.contextmanager
def lock(root: Path, wait: float = 5.0):
    """One hook at a time per project, so two sessions can't overwrite each other's state.

    Gives up after `wait` seconds and carries on unlocked: memory must never block work.
    """
    try:
        import fcntl
    except ImportError:  # shortcut: no lock on Windows, atomic writes still apply
        yield
        return
    d = relay_dir(root)
    try:
        d.mkdir(parents=True, exist_ok=True)
        f = open(d / ".lock", "a")
    except OSError:
        yield
        return
    got, end = False, time.monotonic() + wait
    with f:
        while not got and time.monotonic() < end:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                got = True
            except OSError:
                time.sleep(0.02)
        try:
            yield
        finally:
            if got:
                fcntl.flock(f, fcntl.LOCK_UN)


def ensure_relay_dir(root: Path | None = None) -> Path:
    d = relay_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    gi = d / ".gitignore"
    if not gi.exists():
        gi.write_text(GITIGNORE, encoding="utf-8")
    return d


def save(rule: Rule, root: Path | None = None) -> Path:
    if any(looks_secret(getattr(rule, k)) for k in SECRET_FIELDS):
        raise ValueError("refusing to save: rule looks like it contains a secret")
    ensure_relay_dir(root)
    d = rules_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    rule.said = " ".join(rule.said.split())
    if not rule.created:
        rule.created = now()
    path = rule.source or d / f"{rule.id}.md"
    atomic_write(path, rule.render())
    rule.source = path
    return path


def retire(rule_id: str, reason: str, root: Path | None = None) -> bool:
    """Move rules/<id>.md to retired/<id>.md, stamped with why it was retired."""
    src = rules_dir(root) / f"{rule_id}.md"
    r = parse(src.read_text(encoding="utf-8"), src) if src.exists() else None
    if r is None:
        return False
    r.retired = f"{reason} {now()}"
    dst = relay_dir(root) / "retired"
    dst.mkdir(parents=True, exist_ok=True)
    atomic_write(dst / src.name, r.render())
    src.unlink()
    return True


def remove(rule_id: str, root: Path | None = None) -> bool:
    p = rules_dir(root) / f"{rule_id}.md"
    if p.exists():
        p.unlink()
        return True
    return False
