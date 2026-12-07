"""Enforcement: block a rule that keeps being broken (breaks.json), learn from failed commands (failures.json)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import match, store

REDACT = re.compile(r"(sk-[\w-]+|gh[pousr]_\w+|AKIA\w+|Bearer\s+\S+|password=\S+|token=\S+)", re.I)
MAX_FAILURES = 20
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")


def redact(text: str) -> str:
    return REDACT.sub("[removed]", text)


def _read(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def _write(path: Path, data) -> None:
    store.ensure_relay_dir(path.parent.parent)
    path.write_text(json.dumps(data, indent=1))


def forbid_of(rule) -> str:
    v = getattr(rule, "forbid", "")
    if v or not rule.source:
        return v
    # shortcut: store.parse may not carry `forbid` yet; read it from the file. Drop once store does.
    m = re.search(r"^forbid:\s*(.+)$", rule.source.read_text(encoding="utf-8"), re.M)
    return m.group(1).strip() if m else ""


def _target(tool: str, tin: dict) -> str:
    if tool in EDIT_TOOLS:
        return tin.get("file_path") or tin.get("notebook_path") or ""
    if tool == "Bash":
        return tin.get("command", "")
    return json.dumps(tin)


def _violates(rule, tool: str, tin: dict) -> bool:
    m = re.match(r'\s*(\w+)\s+"(.*)"\s*$', forbid_of(rule))
    if not m or m.group(1) != tool:
        return False
    try:
        return bool(re.search(m.group(2), _target(tool, tin)))
    except re.error:
        return False


def check(tool: str, tin: dict, live: list, root: Path) -> tuple[str, str]:
    """Returns (deny_reason, reminder); at most one is non-empty."""
    hits = [r for r in live if _violates(r, tool, tin)]
    if not hits:
        return "", ""
    if tool in EDIT_TOOLS:
        scoped = match.for_file(live, _target(tool, tin), root)
    else:
        scoped = match.for_task(live, _target(tool, tin), root)
    beaten = {r.overrides for r in scoped}
    hits = [r for r in hits if r.id not in beaten]
    if not hits:
        return "", ""
    path = store.relay_dir(root) / "breaks.json"
    breaks = _read(path)
    r = hits[0]
    breaks[r.id] = n = breaks.get(r.id, 0) + 1
    _write(path, breaks)
    why = f" (why: {r.why})" if r.why else ""
    if n == 1:
        return "", f"[context-relay] This breaks rule {r.id}: {r.rule}{why}. Next time it will be blocked."
    return (f"[context-relay] Blocked: {r.rule}{why}. Rule {r.id}, broken {n} times. "
            "If the rule is wrong, ask the user to drop or change it."), ""


NUDGE = ("[context-relay] That command failed. Find the form that works (package.json, README, config), run it, then "
         "save it: `relay add \"<how to do this here>\" --why \"<what failed>\"`, adding --forbid for the wrong form. "
         "Tell the user in one line.")


def failure_nudge(sid: str, command: str, root: Path, error: str = "") -> str:
    cmd = redact(command)[:200]
    path = store.relay_dir(root) / "failures.json"
    data = _read(path)
    data.setdefault("open", {})[sid] = {"cmd": cmd, "err": redact(error.strip())[:160], "t": time.time()}
    seen = data.get(sid, [])
    if cmd in seen:
        return ""
    data[sid] = (seen + [cmd])[-MAX_FAILURES:]
    for old in [k for k in data if k != "open"][:-MAX_FAILURES]:  # newest sessions only, keeps the file small
        del data[old]
    _write(path, data)
    return NUDGE


def resolve(sid: str, command: str, root: Path) -> None:
    """A command succeeded: if it is another form of the one that just failed (same program), remember it as the fix."""
    path = store.relay_dir(root) / "failures.json"
    data = _read(path)
    last = data.get("open", {}).get(sid)
    if not last or "fix" in last or not command.split() or command.split()[0] != last["cmd"].split()[0]:
        return
    last["fix"] = redact(command)[:200]
    _write(path, data)


def take_fix(sid: str, root: Path) -> dict | None:
    """The failed command and the form that worked, once, for the Stop hook to keep if Claude didn't."""
    path = store.relay_dir(root) / "failures.json"
    data = _read(path)
    last = data.get("open", {}).pop(sid, None)
    if last:
        _write(path, data)
    return last if last and "fix" in last else None
