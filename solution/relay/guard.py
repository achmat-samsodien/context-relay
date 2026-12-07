"""Enforcement: block a rule that keeps being broken (breaks.json), learn from failed commands (failures.json)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import match, store
from .secrets import scrub

REDACT = re.compile(r"(sk-[\w-]+|gh[pousr]_\w+|AKIA\w+|Bearer\s+\S+|password=\S+|token=\S+)", re.I)
MAX_FAILURES = 20
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")


def redact(text: str) -> str:
    return scrub(REDACT.sub("[removed]", text))


def _read(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def _write(path: Path, data) -> None:
    store.ensure_relay_dir(path.parent.parent)
    store.atomic_write(path, json.dumps(data, indent=1))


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


def _new_text(tin: dict) -> str:
    edits = tin.get("edits") or []
    return "\n".join([tin.get("content") or "", tin.get("new_string") or "", tin.get("new_source") or ""]
                     + [e.get("new_string", "") for e in edits if isinstance(e, dict)])


FREEZE = re.compile(r"\b(leave .{0,60}\balone|do(n'?t| not) (modify|touch|edit)|hands off|frozen)\b", re.I)
WRITES = re.compile(r"\b(sed|perl)\b[^|;&]*\s-\w*i|\b(tee|mv|rm|cp|patch|truncate|install)\b|\bgit\s+(checkout|restore|apply)\b")


def frozen_bases(rule) -> list:
    """The files or folders a freeze rule names in its own words (so `src/**` on a rule about something else is not a freeze)."""
    if not rule.paths or not FREEZE.search(rule.rule):
        return []
    bases = [p.rstrip("*/").removeprefix("./") for p in rule.paths]
    return [b for b in bases if b and b in rule.rule]


def _frozen_hit(rule, tool: str, tin: dict, root: Path | None) -> bool:
    bases = frozen_bases(rule)
    if not bases:
        return False
    target = _target(tool, tin)
    if tool in EDIT_TOOLS:
        return match.path_matches(rule, match._rel(target, root or store.project_dir()))
    if tool != "Bash":
        return False
    for seg in re.split(r"&&|\|\||;|\|", target):  # judge each command on its own
        for b in bases:
            if b in seg and (WRITES.search(seg) or re.search(r">>?\s*['\"]?[^\s'\"]*" + re.escape(b), seg)):
                return True
    return False


def _violates(rule, tool: str, tin: dict, root: Path | None = None) -> bool:
    if _frozen_hit(rule, tool, tin, root):
        return True
    m = re.match(r'\s*([\w|]+)\s+"(.*)"\s*$', forbid_of(rule))
    if not m or tool not in m.group(1).split("|"):
        return False
    target = _target(tool, tin)
    if tool in EDIT_TOOLS:
        if rule.paths and not match.path_matches(rule, match._rel(target, root or store.project_dir())):
            return False  # a scoped rule blocks only inside its scope
        target = f"{target}\n{_new_text(tin)}"  # match the file path or the text being written
    try:
        return bool(re.search(m.group(2), target, re.M))  # per line: the path is line 1
    except re.error:
        return False


PROBES = ("src/zq_new.ts", "zq_new.py", "app/zq_new.js", "scripts/zq_new.ts", "lib/zq/zq_new.go")


def too_broad(forbid: str) -> bool:
    """An Edit/Write forbid that matches any new file would block all work there, not one action."""
    m = re.match(r'\s*([\w|]+)\s+"(.*)"\s*$', forbid)
    if not m or not set(m.group(1).split("|")) & set(EDIT_TOOLS):
        return False
    try:
        return any(re.search(m.group(2), p) for p in PROBES)
    except re.error:
        return False


def check(tool: str, tin: dict, live: list, root: Path) -> tuple[str, str]:
    """Returns (deny_reason, reminder); at most one is non-empty."""
    hits = [r for r in live if _violates(r, tool, tin, root)]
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
    # The rule text is already the reminder (session start, before matching edits); a forbid is the block.
    return (f"[context-relay] Blocked: {r.rule}{why}. Rule {r.id}" + (f", tried {n} times" if n > 1 else "")
            + ". Don't work around it: tell the user, and if the rule is over, `relay end` it first."), ""


NUDGE = ("[context-relay] That command failed. Find the form that works (package.json, README, config), run it, then "
         "save it: `relay add \"<how to do this here>\" --why \"<what failed>\"`, adding --forbid for the wrong form. "
         "Tell the user in one line.")


SETUP = re.compile(r"\b(install|venv|virtualenv|mkdir|cd|add|brew|apt(-get)?|pip3?|uv|conda|chmod|export)\b")


def hint(command: str, root: Path) -> str:
    """Where the project itself documents the command, so the model doesn't have to hunt (or install things)."""
    word = next((w for w in ("test", "check", "build", "lint", "dev", "start", "seed") if w in command), "")
    if not word:
        return ""
    near = {"check": ("test", "check", "lint")}.get(word, (word,))
    try:  # a Makefile target is as good as a package.json script
        for target in re.findall(r"^([\w.-]+):", (root / "Makefile").read_text(errors="ignore")[:20000], re.M):
            if any(w in target for w in near):
                return f" The project's Makefile has target `make {target}`."
    except OSError:
        pass
    try:
        scripts = json.loads((root / "package.json").read_text()).get("scripts", {})
        for name in scripts:
            if word in name:
                return f" The project's package.json has script `{name}`."
    except (OSError, ValueError, AttributeError):
        pass
    for doc in sorted(root.glob("README*"))[:2]:
        try:
            for m in re.finditer(r"`([^`\n]{6,100})`", doc.read_text(errors="ignore")[:20000]):
                if word in m.group(1) and not SETUP.search(m.group(1)):
                    return f" {doc.name} documents `{m.group(1)}`."
        except OSError:
            pass
    return ""


CHAIN = re.compile(r"&&|\|\||;|\n")


def failure_nudge(sid: str, command: str, root: Path, error: str = "") -> str:
    cmd = redact(command)[:200]
    if CHAIN.search(command):  # a chain fails for many reasons; only a single command is worth learning from
        return NUDGE + hint(command, root)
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
    return NUDGE + hint(command, root)


def resolve(sid: str, command: str, root: Path) -> None:
    """A command succeeded: if it is another form of the one that just failed (same program), remember it as the fix."""
    path = store.relay_dir(root) / "failures.json"
    data = _read(path)
    last = data.get("open", {}).get(sid)
    if not last or not command.split() or command.split()[0] != last["cmd"].split()[0] or SETUP.search(command) or CHAIN.search(command):
        return  # the last related success wins; installing a tool is not another form of the command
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


def freeze_forbid(rule_text: str, paths: list) -> str:
    """A rule that freezes named files blocks edits to them, even if Claude didn't add --forbid."""
    files = [p for p in paths if not re.search(r"[*?\[]", p)]
    if not files or not FREEZE.search(rule_text):
        return ""
    return 'Edit|Write|MultiEdit|NotebookEdit "(^|/)(' + "|".join(re.escape(f.removeprefix("./")) for f in files) + ')$"'
