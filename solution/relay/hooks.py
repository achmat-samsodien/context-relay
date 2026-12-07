"""Hook entry points. Each reads the hook JSON on stdin and prints hook JSON on stdout.

Never fail loudly: a broken memory plugin must not block the user's work, so every handler
swallows its own errors and exits 0.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from . import checks, claudemd, draft, guard, lifecycle, match, packets, secrets, stats, store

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


BIN = Path(__file__).resolve().parents[1] / "bin"


def _expose_cli() -> str:
    """Put `relay` on PATH for Claude's Bash calls. Some hosts don't add a plugin's bin/ themselves.

    Returns a one-line fallback note (the full path) when the host gives us no env file to write to."""
    import os
    env_file = os.environ.get("CLAUDE_ENV_FILE")
    if env_file:
        with open(env_file, "a", encoding="utf-8") as f:
            f.write(f'export PATH="{BIN}:$PATH"\n')
        return ""
    return f"[context-relay] If `relay` is not found, run it as `{BIN / 'relay'}`."


def session_start(data: dict) -> None:
    root = _root(data)
    cli_note = _expose_cli()
    ended = lifecycle.retire_ended(store.load(root), root)
    gone = {r.id for r, _ in ended}
    rules = [r for r in store.load(root) if r.id not in gone]
    fixes = claudemd.scan(root, rules)
    if not rules and not ended and not fixes:
        if cli_note:
            _out("SessionStart", cli_note)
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
    _out("SessionStart", ctx + ("\n" + cli_note if cli_note else ""), ", ".join(parts))


def user_prompt(data: dict) -> None:
    prompt = data.get("prompt", "") or ""
    root = _root(data)
    sid = data.get("session_id", "")
    corr = stats.looks_like_correction(prompt) or stats.looks_like_override(prompt)
    dec = stats.looks_like_decision(prompt)
    _remember_prompt(root, sid, prompt, corr or dec)
    parts = []
    tasked = _task_rules(root, sid, prompt)
    if tasked:
        parts.append(tasked)
    parts += [packets.UNTIL_MET.format(id=r.id, until=r.until) for r in _until_met(root, prompt)]
    if corr or dec:
        stats.bump(sid, "corrections" if corr else "decisions", 1, root)
        parts.append(packets.CORRECTION_NUDGE)
    _out("UserPromptSubmit", "\n".join(parts))


def _stems(text: str) -> set:
    return {w[:4] for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 4}


def _until_met(root: Path, prompt: str) -> list:
    """Live rules whose plain-words end condition the prompt seems to report ("the auth refactor has landed")."""
    said = _stems(prompt)
    hits = []
    for r in store.load(root):
        want = _stems(r.until) if checks.manual_until(r.until) else set()
        hit = len(want & said)
        if len(want) >= 2 and (hit * 3 >= len(want) * 2 or hit >= 3):
            hits.append(r)
    return hits[:2]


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
        store.atomic_write(p, json.dumps(q[-20:]))
        stats.bump(sid, "handoffs", 1, root)


def subagent_start(data: dict) -> None:
    root = _root(data)
    p = _pending_path(root)
    q = json.loads(p.read_text()) if p.exists() else []
    agent_type = data.get("agent_type", "")
    idx = next((i for i, e in enumerate(q) if e["agent_type"] == agent_type), 0 if q else None)
    if idx is not None:
        entry = q.pop(idx)
        store.atomic_write(p, json.dumps(q))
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
    msg = guard.failure_nudge(data.get("session_id", ""), cmd, _root(data), str(data.get("error", ""))) if cmd else ""
    _out("PostToolUseFailure", msg)


# A piped command (`npm test | tail`) exits 0 even when it failed, so PostToolUseFailure never fires for it.
FAILURE_MARK = re.compile(r"npm (error|ERR!)|ERR_PNPM|command not found|Missing script|Traceback \(most recent|"
                          r"No such file or directory|ModuleNotFoundError|No module named|error TS\d+|FAIL(ED)?\b.*\btests?\b|"
                          r"No rule to make target|make: \*\*\*|no Go files|cannot find (package|module)|"
                          r"no required module|could not compile|error: no such command")


def post_tool(data: dict) -> None:
    if data.get("tool_name") != "Bash":
        return
    resp = data.get("tool_response") or {}
    text = f"{resp.get('stdout', '')}\n{resp.get('stderr', '')}" if isinstance(resp, dict) else str(resp)
    cmd = (data.get("tool_input") or {}).get("command", "")
    if not cmd:
        return
    if m := FAILURE_MARK.search(text[-20000:]):
        line = text[-20000:][m.start():].split("\n", 1)[0]
        _out("PostToolUse", guard.failure_nudge(data.get("session_id", ""), cmd, _root(data), line))
    else:
        guard.resolve(data.get("session_id", ""), cmd, _root(data))


def _prompt_path(root: Path) -> Path:
    return store.relay_dir(root) / "last_prompt.json"


def _load_prompts(root: Path) -> dict:
    try:
        return json.loads(_prompt_path(root).read_text())
    except (OSError, ValueError):
        return {}


def _remember_prompt(root: Path, sid: str, prompt: str, pending: bool) -> None:
    """Keep the latest prompt per session so `relay add` can fill `said` and Stop can check it got saved."""
    import time
    text = "" if secrets.looks_secret(prompt) else " ".join(prompt.split())[:300]
    db = _load_prompts(root)
    db[sid or "unknown"] = {"text": text, "ts": store.now(), "t": time.time(), "pending": pending}
    db = dict(sorted(db.items(), key=lambda kv: kv[1].get("t", 0))[-20:])
    store.ensure_relay_dir(root)
    store.atomic_write(_prompt_path(root), json.dumps(db))


def last_said(root: Path) -> str:
    """The user's most recent prompt text (empty if none or it looked secret)."""
    db = _load_prompts(root)
    if not db:
        return ""
    return max(db.values(), key=lambda e: e.get("t", 0)).get("text", "")


def _task_rules(root: Path, sid: str, prompt: str) -> str:
    rules = store.load(root)
    stale_ids = {r.id for r, _ in checks.stale(rules, root)}
    live = [r for r in rules if r.tasks and r.id not in stale_ids]
    hits = [r for r in match.for_task(live, prompt, root) if stats.first_time(sid, r.id, root)]
    if not hits:
        return ""
    stats.bump(sid, "rules_surfaced", len(hits), root)
    by_id = {r.id: r for r in rules}
    return "\n".join([packets.TASK_HEADER] + [packets.line(r, by_id) for r in hits])


def stop(data: dict) -> None:
    """Safety net: block once if the user stated a rule this turn and nothing was saved."""
    if data.get("stop_hook_active"):
        return
    root = _root(data)
    sid = data.get("session_id", "") or "unknown"
    db = _load_prompts(root)
    if _keep_fix(root, sid):
        return
    entry = db.get(sid)
    if not entry or not entry.get("pending"):
        return
    entry["pending"] = False  # at most once per flagged prompt
    store.atomic_write(_prompt_path(root), json.dumps(db))
    saved = any(p.stat().st_mtime >= entry.get("t", 0) for p in store.rules_dir(root).glob("*.md"))
    if not saved and draft.is_rule(entry.get("text", "")) and not draft.covered(root, entry.get("text", "")):
        kept = draft.save_drafts(root, entry.get("text", ""))
        reason = (packets.STOP_DRAFT.format(id=" and ".join(k.id for k in kept),
                                            summary=" | ".join(draft.summary(k) for k in kept))
                  if kept else packets.STOP_REASON)
        print(json.dumps({"decision": "block", "reason": reason}))


def _core(cmd: str) -> str:
    """The command itself, without output plumbing (`2>&1 | tail -40`)."""
    return re.sub(r"\s*\d?>&\d", "", cmd.split("|")[0]).strip()


def _keep_fix(root: Path, sid: str) -> bool:
    """A command failed and another form worked, but no rule was saved since: keep it, and have Claude say so."""
    fix = guard.take_fix(sid, root)
    if not fix or any(p.stat().st_mtime >= fix["t"] for p in store.rules_dir(root).glob("*.md")):
        return False
    err = fix["err"].split("\n")[0] or "it failed"
    fix = {**fix, "cmd": _core(fix["cmd"]), "fix": _core(fix["fix"])}
    rule = store.Rule(id=store.slug("run " + fix["fix"])[:48], rule=f"Use `{fix['fix']}`, not `{fix['cmd']}`",
                      why=f"`{fix['cmd']}` failed here: {err}", by="auto-learned", said=last_said(root))
    try:
        store.save(rule, root)
    except (ValueError, OSError):
        return False
    print(json.dumps({"decision": "block", "reason": packets.STOP_LEARNED.format(id=rule.id, rule=rule.rule)}))
    return True


HANDLERS = {
    "post_tool_failure": post_tool_failure,
    "post_tool": post_tool,
    "session_start": session_start,
    "user_prompt": user_prompt,
    "stop": stop,
    "pre_tool": pre_tool,
    "subagent_start": subagent_start,
}


def main(argv: list[str]) -> int:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    try:
        with store.lock(_root(data)):
            HANDLERS[argv[1]](data)
    except Exception as e:  # noqa: BLE001 - memory must never block work
        print(f"context-relay hook error: {e}", file=sys.stderr)
    return 0
