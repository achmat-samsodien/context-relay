"""Turn rules into the short text that gets injected. Kept small on purpose: a handful of lines, not a wiki."""
from __future__ import annotations

from .store import Rule

HEADER = "[context-relay]"


def line(r: Rule, rules_by_id: dict[str, Rule] | None = None) -> str:
    s = f"- {r.rule}"
    if r.why:
        s += f" (why: {r.why})"
    if r.overrides:
        base = rules_by_id.get(r.overrides) if rules_by_id else None
        s += f" [this is an exception: here it replaces \"{base.rule if base else r.overrides}\"]"
    return s


def session_context(rules: list[Rule], stale: list[tuple[Rule, object]], ended: list[tuple[Rule, str]] | None = None) -> str:
    by_id = {r.id: r for r in rules}
    stale_ids = {r.id for r, _ in stale}
    globals_ = [r for r in rules if r.is_global and r.id not in stale_ids]
    scoped = [r for r in rules if not r.is_global and r.id not in stale_ids]
    out = [f"{HEADER} Project memory. These rules came from the user; follow them without being reminded."]
    if globals_:
        out.append("Always:")
        out += [line(r, by_id) for r in globals_]
    if scoped:
        out.append("Scoped rules (shown in full when you touch matching files or tasks):")
        for r in scoped:
            where = ", ".join(r.paths + [f"task:{t}" for t in r.tasks])
            out.append(f"- {r.id}: {where}")
    if stale:
        out.append("")
        out.append("STALE: these remembered facts failed their self-check, so they may no longer be true. "
                   "Do not rely on them. Tell the user in one line and ask whether to update or drop each "
                   "(`relay drop <id>` or `relay add` with a corrected version):")
        for r, res in stale:
            out.append(f"- {r.id}: \"{r.rule}\" -> check failed: {getattr(res, 'detail', res)}")
    if ended:
        out.append("Ended (no longer apply, now in .relay/retired/); mention to the user in one line:")
        out += [f"- {r.id}: {why}" for r, why in ended]
    out.append("When you start a worker/subagent, it receives the matching rules automatically.")
    return "\n".join(out)


def file_context(rules: list[Rule], rel_path: str, all_rules: list[Rule]) -> str:
    by_id = {r.id: r for r in all_rules}
    out = [f"{HEADER} Rules for {rel_path}:"]
    out += [line(r, by_id) for r in rules]
    return "\n".join(out)


def handoff(rules: list[Rule], all_rules: list[Rule]) -> str:
    by_id = {r.id: r for r in all_rules}
    out = [f"{HEADER} Handoff from the main session. You are a worker on this project. The user set these rules; "
           "follow them exactly, including the exceptions, and do not ask the user to repeat them:"]
    out += [line(r, by_id) for r in rules]
    return "\n".join(out)


CORRECTION_NUDGE = (
    f"{HEADER} The user seems to be correcting you or stating a project rule. Do what they asked. "
    "Then, in one short line, offer to remember it so they never have to say it again. If they agree, save it with "
    "the `relay add` command (on PATH): scope it with --paths (globs) and/or --tasks (keywords) when it only "
    "applies somewhere; when it is an exception to an existing rule, pass --overrides <that rule's id>; add --why; "
    "and add --check when there is a cheap way to verify the fact later (exists/absent/contains/lacks <glob> \"regex\")."
)
