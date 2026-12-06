"""Hook entry points. Each reads the hook JSON on stdin and prints hook JSON on stdout.

Never fail loudly: a broken memory plugin must not block the user's work, so every handler
swallows its own errors and exits 0.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import checks, claudemd, guard, lifecycle, match, packets, stats, store

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
AGENT_TOOLS = {"Agent", "Task"}


def _out(event: str, context: str = "", system_message: str = "") -> None:
    payload: dict = {}
    if context:
        payload["hookSpecificOutput"] = {"hookEventName": event, "additionalContext": context[:9500]}
    if system_message:
        payload["systemMessage"] = system_message
    if payload:
        print(json.dumps(payload))


def _root(data: dict) -> Path:
    # CLAUDE_PROJECT_DIR is exported to plugin hooks; fall back to the hook's cwd.
    import os
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        return store.project_dir()
    return Path(data.get("cwd") or os.getcwd()).resolve()


def _pending_path(root: Path) -> Path:
    return store.relay_dir(root) / "pending_handoffs.json"


def session_start(data: dict) -> None:
    root = _root(data)
    ended = lifecycle.retire_ended(store.load(root), root)
    gone = {r.id for r, _ in ended}
    rules = [r for r in store.load(root) if r.id not in gone]
    fixes = claudemd.scan(root, rules)
    if not rules and not ended and not fixes:
        return
    parts, ctx = [], ""
    if rules or ended:
        bad = checks.stale(rules, root)
        stats.bump(data.get("session_id", ""), "stale", len(bad), root)
        msg = f"context-relay: {len(rules)} rules loaded"
        if bad:
            msg += f", {len(bad)} stale ({', '.join(r.id for r, _ in bad)})"
        if ended:
            msg += f", {len(ended)} ended"
        parts.append(msg)
        ctx = packets.session_context(rules, bad, ended)
    if fixes:
        parts.append(f"{len(fixes)} CLAUDE.md fixes" if parts else f"context-relay: {len(fixes)} CLAUDE.md fixes")
        ctx = (ctx + "\n" if ctx else "") + claudemd.render(fixes)
    _out("SessionStart", ctx, ", ".join(parts))


def user_prompt(data: dict) -> None:
    prompt = data.get("prompt", "") or ""
    if not stats.looks_like_correction(prompt) and not stats.looks_like_override(prompt):
        return
    root = _root(data)
    stats.bump(data.get("session_id", ""), "corrections", 1, root)
    _out("UserPromptSubmit", packets.CORRECTION_NUDGE)


def pre_tool(data: dict) -> None:
    tool = data.get("tool_name", "")
    tin = data.get("tool_input", {}) or {}
    root = _root(data)
    rules = store.load(root)
    if not rules:
        return
    sid = data.get("session_id", "")
    stale_ids = {r.id for r, _ in checks.stale(rules, root)}
    live = [r for r in rules if r.id not in stale_ids]

    deny, extra = guard.check(tool, tin, live, root)
    if deny:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": deny}}))
        return

    if tool in EDIT_TOOLS:
        path = tin.get("file_path") or tin.get("notebook_path") or ""
        if not path:
            if extra:
                _out("PreToolUse", extra)
            return
        hits = [r for r in match.for_file(live, path, root) if stats.first_time(sid, r.id, root)]
        if hits:
            stats.bump(sid, "rules_surfaced", len(hits), root)
            rel = match._rel(path, root)
            extra = (extra + "\n" if extra else "") + packets.file_context(hits, rel, rules)
        if extra:
            _out("PreToolUse", extra)
        return

    if extra:
        _out("PreToolUse", extra)

    if tool in AGENT_TOOLS:
        task = " ".join(str(tin.get(k, "")) for k in ("description", "prompt"))
        hits = match.for_task(live, task, root)
        if not hits:
            return
        # Queue the packet; SubagentStart (which can't see the task text) pops it and injects it.
        p = _pending_path(root)
        q = json.loads(p.read_text()) if p.exists() else []
        q.append({"agent_type": tin.get("subagent_type") or "general-purpose",
                  "packet": packets.handoff(hits, rules), "rules": [r.id for r in hits]})
        store.ensure_relay_dir(root)
        p.write_text(json.dumps(q[-20:]))
        stats.bump(sid, "handoffs", 1, root)


def subagent_start(data: dict) -> None:
    root = _root(data)
    p = _pending_path(root)
    q = json.loads(p.read_text()) if p.exists() else []
    agent_type = data.get("agent_type", "")
    idx = next((i for i, e in enumerate(q) if e["agent_type"] == agent_type), 0 if q else None)
    if idx is not None:
        entry = q.pop(idx)
        p.write_text(json.dumps(q))
        _out("SubagentStart", entry["packet"])
        return
    # No queued packet (e.g. spawned some other way): still hand over the always-on rules.
    rules = store.load(root)
    live = [r for r in rules if r.is_global]
    if live:
        _out("SubagentStart", packets.handoff(live, rules))


def post_tool_failure(data: dict) -> None:
    if data.get("tool_name") != "Bash" or data.get("is_interrupt"):
        return
    cmd = (data.get("tool_input") or {}).get("command", "")
    msg = guard.failure_nudge(data.get("session_id", ""), cmd, _root(data)) if cmd else ""
    _out("PostToolUseFailure", msg)


HANDLERS = {
    "post_tool_failure": post_tool_failure,
    "session_start": session_start,
    "user_prompt": user_prompt,
    "pre_tool": pre_tool,
    "subagent_start": subagent_start,
}


def main(argv: list[str]) -> int:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    try:
        HANDLERS[argv[1]](data)
    except Exception as e:  # noqa: BLE001 - memory must never block work
        print(f"context-relay hook error: {e}", file=sys.stderr)
    return 0
