"""Scoreboard: how often you had to correct the agent, per session. The brief's goal is this going down."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .store import atomic_write, ensure_relay_dir, relay_dir

# Phrases that usually mean "you got it wrong, I'm repeating myself". Deliberately simple and explainable.
CORRECTION = re.compile(
    r"(^|\b)(no[,.!]|nope|don'?t|do not|stop (doing|using)\b|wrong|instead\b|not that|i (told|said)|"
    r"again[,.!]|as i said|remember (to|that)|always use|never use|except (for|in|when)|"
    r"we (use|don'?t use)|should(n'?t| not) (use|be))",
    re.I,
)
OVERRIDE = re.compile(r"\b(except|unless|but (in|for|when)|override|only (in|for|when))\b", re.I)
# Decisions made in passing ("leave X alone until Y", "from now on ..."): worth saving even without a complaint.
DECISION = re.compile(
    r"\b(until|because)\b|from now on|going forward|let'?s (always|never|use|keep)|leave .{1,40} alone|"
    r"we (prefer|always|never)\b|\b(always|never) (use|run|call|edit|touch)\b|don'?t touch|the rule is|remember that",
    re.I,
)
_CODE = re.compile(r"```.*?```|`[^`]*`", re.S)


def looks_like_decision(prompt: str) -> bool:
    text = _CODE.sub(" ", prompt[:600])
    return len(text.strip()) >= 12 and bool(DECISION.search(text))


def looks_like_correction(prompt: str) -> bool:
    return bool(CORRECTION.search(prompt[:600]))


def looks_like_override(prompt: str) -> bool:
    return bool(OVERRIDE.search(prompt[:600]))


def _path(root: Path | None = None) -> Path:
    return relay_dir(root) / "stats.json"


def load(root: Path | None = None) -> dict:
    p = _path(root)
    if p.exists():
        try:
            return json.loads(p.read_text())
        except (OSError, ValueError):
            pass
    return {"sessions": []}


def _save(data: dict, root: Path | None = None) -> None:
    p = _path(root)
    ensure_relay_dir(p.parent.parent)
    atomic_write(p, json.dumps(data, indent=1))


def _session(data: dict, session_id: str) -> dict:
    for s in data["sessions"]:
        if s["id"] == session_id:
            return s
    s = {"id": session_id, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "corrections": 0, "decisions": 0, "rules_surfaced": 0, "handoffs": 0, "stale": 0, "seen": []}
    data["sessions"].append(s)
    data["sessions"] = data["sessions"][-50:]
    return s


def bump(session_id: str, key: str, n: int = 1, root: Path | None = None) -> dict:
    data = load(root)
    s = _session(data, session_id or "unknown")
    s[key] = s.get(key, 0) + n
    _save(data, root)
    return s


def first_time(session_id: str, rule_id: str, root: Path | None = None) -> bool:
    """True the first time a rule is surfaced in a session, so we don't repeat ourselves either."""
    data = load(root)
    s = _session(data, session_id or "unknown")
    if rule_id in s["seen"]:
        return False
    s["seen"].append(rule_id)
    _save(data, root)
    return True


def scoreboard(root: Path | None = None, last: int = 10) -> str:
    sessions = load(root)["sessions"][-last:]
    if not sessions:
        return "No sessions recorded yet."
    peak = max(1, max(s["corrections"] for s in sessions))
    lines = ["Corrections per session (lower = the agent needs you less)", ""]
    for i, s in enumerate(sessions, 1):
        bar = "#" * round(20 * s["corrections"] / peak)
        lines.append(f"  #{i:<3} {s['started'][:16].replace('T', ' ')}  {bar:<20} {s['corrections']}"
                     f"   (rules surfaced {s['rules_surfaced']}, worker handoffs {s['handoffs']}, stale {s['stale']})")
    return "\n".join(lines)
