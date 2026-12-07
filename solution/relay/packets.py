"""Turn rules into the short text that gets injected. Kept small on purpose: a handful of lines, not a wiki."""
from __future__ import annotations

from .checks import manual_until
from .store import Rule

HEADER = "[context-relay]"


def line(r: Rule, rules_by_id: dict[str, Rule] | None = None) -> str:
    s = f"- {r.rule}"
    if r.why:
        s += f" (why: {r.why})"
    if r.overrides:
        base = rules_by_id.get(r.overrides) if rules_by_id else None
        s += f" [this is an exception: here it replaces \"{base.rule if base else r.overrides}\"]"
    if r.until:
        s += f" (until: {r.until[:60]})"
    if r.created:
        s += f" [{r.by or 'user'}, {r.created[:10]}]"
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
    waiting = [r for r in rules if manual_until(r.until)]
    if waiting:
        out.append("Temporary: if the user says one has ended, run `relay end <id> \"<what happened>\"`:")
        out += [f"- {r.id}: until {r.until[:60]}" for r in waiting]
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
    f"{HEADER} User stated a rule/decision. Do it, then SAVE now: `relay add \"<rule>\" --why \"<reason>\"` "
    "+ --paths/--tasks scope, --overrides <id> exception, --until temporary, --check verifiable, "
    "--forbid '<Tool> \"<re>\"' never-allowed. Then say: Saved <id> (relay drop <id> to undo). No secrets."
)
TASK_HEADER = f"{HEADER} Rules for this task:"
STOP_REASON = (f"{HEADER} The user stated a rule/decision this turn and it isn't saved. "
               "Save it with `relay add` now, run on its own (not chained, so it isn't blocked), then tell them in one line.")
STOP_DRAFT = (f"{HEADER} The user stated a rule/decision this turn and it wasn't saved, so a draft was kept "
              "from their words: saved {id}: {summary}. Tell them in one line. To improve it: `relay add \"<rule>\" --why \"<reason>\" [flags] --replaces {id}` "
              "(run on its own).")
STOP_LEARNED = (f"{HEADER} Learned from the failed command and saved `{{id}}`: {{rule}}. Tell the user in one line; "
                "if it's wrong, fix it with `relay add ... --replaces {id}` or `relay drop {id}`.")
UNTIL_MET = (f"{HEADER} The user may be saying rule {{id}} has ended (until: {{until}}). "
             "If so, run `relay end {id} \"<what happened>\"` first.")
