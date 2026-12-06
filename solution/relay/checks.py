"""Self-checks: every fact can carry a tiny, side-effect-free check that proves it is still true.

Check spec (one line, no shell is ever run):
    exists  <glob>                 at least one file matches
    absent  <glob>                 no file matches
    contains <glob> "<regex>"      some matching file contains the regex
    lacks   <glob> "<regex>"       no matching file contains the regex
Several checks can be joined with " && ".
"""
from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .store import Rule

SPEC_OPS = ("exists", "absent", "contains", "lacks")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".relay"}
MAX_FILES = 5000


@dataclass
class Result:
    ok: bool
    detail: str


def _files(root: Path, pattern: str) -> list[Path]:
    pattern = pattern.removeprefix("./")
    out = []
    for p in root.glob(pattern):
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if p.is_file():
            out.append(p)
            if len(out) >= MAX_FILES:
                break
    return out


def _grep(files: list[Path], regex: str) -> Path | None:
    rx = re.compile(regex)
    for f in files:
        try:
            if rx.search(f.read_text(encoding="utf-8", errors="ignore")):
                return f
        except OSError:
            continue
    return None


def run_one(spec: str, root: Path) -> Result:
    try:
        parts = shlex.split(spec)
    except ValueError as e:
        return Result(False, f"unreadable check: {e}")
    if len(parts) < 2:
        return Result(False, f"unreadable check: {spec!r}")
    op, glob = parts[0], parts[1]
    files = _files(root, glob)
    if op == "exists":
        return Result(bool(files), f"{glob} {'exists' if files else 'no longer exists'}")
    if op == "absent":
        return Result(not files, f"{glob} {'is absent' if not files else 'now exists: ' + files[0].relative_to(root).as_posix()}")
    if op in ("contains", "lacks") and len(parts) >= 3:
        hit = _grep(files, parts[2])
        if op == "contains":
            return Result(hit is not None, f"{parts[2]!r} {'found' if hit else 'no longer found'} in {glob}")
        where = hit.relative_to(root).as_posix() if hit else glob
        return Result(hit is None, f"{parts[2]!r} {'not present' if not hit else 'now appears in ' + where}")
    return Result(False, f"unknown check: {spec!r}")


def run(rule: Rule, root: Path) -> Result | None:
    if not rule.check:
        return None
    details = []
    for spec in rule.check.split("&&"):
        r = run_one(spec.strip(), root)
        if not r.ok:
            return r
        details.append(r.detail)
    return Result(True, "; ".join(details))


def stale(rules: list[Rule], root: Path) -> list[tuple[Rule, Result]]:
    out = []
    for r in rules:
        res = run(r, root)
        if res is not None and not res.ok:
            out.append((r, res))
    return out


def manual_until(until: str) -> bool:
    """A plain-language end condition nobody can check automatically ("auth refactor merged")."""
    u = until.strip()
    return bool(u) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", u) and u.split(None, 1)[0] not in SPEC_OPS


def ended(rule: Rule, root: Path, today: date | None = None) -> str | None:
    """Reason the rule's `until` is met, else None. Anything unreadable never ends a rule."""
    until = rule.until.strip()
    if not until:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", until):
        try:
            return f"ended on {until}" if (today or date.today()) >= date.fromisoformat(until) else None
        except ValueError:
            return None
    if manual_until(until):
        return None  # only the user can say it's over: asked at session start, ended with `relay end`
    r = run_one(until, root)
    return f"ended: {r.detail}" if r.ok else None
