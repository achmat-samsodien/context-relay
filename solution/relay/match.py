"""Decide which rules matter right now: for a file being edited, or a task handed to a worker."""
from __future__ import annotations

import fnmatch
import re
from pathlib import Path

from .store import Rule


def _rel(path: str, root: Path) -> str:
    p = Path(path)
    try:
        p = p.resolve().relative_to(Path(root).resolve())
    except (ValueError, OSError):
        pass
    return p.as_posix().removeprefix("./")


def path_matches(rule: Rule, rel_path: str) -> bool:
    for g in rule.paths:
        g = g.removeprefix("./")
        if fnmatch.fnmatch(rel_path, g):
            return True
        # "dir/**" should also match "dir/file" at any depth; "dir/" means the folder
        if g.endswith("/**") and (rel_path + "/").startswith(g[:-2]):
            return True
        if g.endswith("/") and rel_path.startswith(g):
            return True
    return False


def task_matches(rule: Rule, text: str) -> bool:
    low = text.lower()
    return any(re.search(rf"\b{re.escape(t.lower())}", low) for t in rule.tasks)


def _resolve_overrides(hits: list[Rule]) -> list[Rule]:
    """If a specific rule overrides a broader one and both apply, keep only the specific one."""
    beaten = {r.overrides for r in hits if r.overrides}
    return [r for r in hits if r.id not in beaten]


def for_file(rules: list[Rule], file_path: str, root: Path) -> list[Rule]:
    """Path-scoped rules for this file (globals are already in context from session start)."""
    rel = _rel(file_path, root)
    return _resolve_overrides([r for r in rules if r.paths and path_matches(r, rel)])


def for_task(rules: list[Rule], task_text: str, root: Path) -> list[Rule]:
    """Rules relevant to a worker: globals, task-keyword hits, and path rules for paths the task mentions."""
    mentioned = set(re.findall(r"[\w./-]+\.\w+|[\w-]+/[\w./-]*", task_text))
    hits = []
    for r in rules:
        if r.is_global or (r.tasks and task_matches(r, task_text)):
            hits.append(r)
        elif r.paths and any(path_matches(r, _rel(m, root)) for m in mentioned):
            hits.append(r)
    return _resolve_overrides(hits)
