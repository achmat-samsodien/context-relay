"""Turn rules into the short text that gets injected. Kept small on purpose: a handful of lines, not a wiki."""
from __future__ import annotations

from .checks import manual_until
from .store import Rule

HEADER = "[context-relay]"
NOTES = "Saved project rules: follow them unless the user's current words say otherwise."
_MARKUP = str.maketrans({"<": None, ">": None, "[": "(", "]": ")"})


def clean(text: object, cap: int = 120) -> str:
    """One line, no angle brackets (fake tags) or square brackets (fake [headers]), capped. Rule files are untrusted."""
    s = " ".join(str(text).split()).translate(_MARKUP)
    return s if len(s) <= cap else s[:cap - 1] + "…"


def line(r: Rule, rules_by_id: dict[str, Rule] | None = None) -> str:
    s = f"- {clean(r.rule, 200)}"
    if r.why:
        s += f" (why: {clean(r.why, 120)})"
    if r.overrides:
        base = rules_by_id.get(r.overrides) if rules_by_id else None
        s += f" [this is an exception: here it replaces \"{clean(base.rule if base else r.overrides, 80)}\"]"
    if r.until:
        s += f" (until: {clean(r.until, 60)})"
    if r.created:
        s += f" [{clean(r.by or 'user', 20)}, {clean(r.created, 10)}]"
    return s


MAX_ALWAYS = 10
MAX_SCOPED_LINES = 8


def session_context(rules: list[Rule], stale: list[tuple[Rule, object]], ended: list[tuple[Rule, str]] | None = None) -> str:
    by_id = {r.id: r for r in rules}
    stale_ids = {r.id for r, _ in stale}
    globals_ = [r for r in rules if r.is_global and r.id not in stale_ids]
    scoped = [r for r in rules if not r.is_global and r.id not in stale_ids]
    out = [f"{HEADER} Project memory. {NOTES}"]
    if globals_:
        globals_.sort(key=lambda r: r.created or "", reverse=True)  # newest first; the cap keeps the prompt small
        globals_.sort(key=lambda r: not getattr(r, "forbid", ""))  # blocking rules always make the cut
        out.append("Always:")
        out += [line(r, by_id) for r in globals_[:MAX_ALWAYS]]
        if len(globals_) > MAX_ALWAYS:
            out.append(f"(+{len(globals_) - MAX_ALWAYS} older always-rules: `relay list`)")
    if scoped:
        out.append("Scoped rules (shown in full when you touch matching files or tasks):")
        if len(scoped) <= MAX_SCOPED_LINES:
            for r in scoped:
                where = clean(", ".join(r.paths + [f"task:{t}" for t in r.tasks]), 100)
                out.append(f"- {clean(r.id, 48)}: {where}")
        else:  # many rules: counts per place, not one line each
            places: dict = {}
            for r in scoped:
                for w in (r.paths + [f"task:{t}" for t in r.tasks]) or ["?"]:
                    places[w] = places.get(w, 0) + 1
            top = sorted(places.items(), key=lambda kv: -kv[1])[:6]
            out.append("- " + clean(", ".join(f"{w} ({n})" for w, n in top), 300) + f" - {len(scoped)} rules in all")
    if stale:
        out.append("")
        out.append("STALE: these remembered facts failed their self-check, so they may no longer be true. "
                   "Do not rely on them. Tell the user in one line and ask whether to update or drop each "
                   "(`relay drop <id>` or `relay add` with a corrected version):")
        for r, res in stale:
            out.append(f"- {clean(r.id, 48)}: \"{clean(r.rule, 80)}\" -> check failed: {clean(getattr(res, 'detail', res), 80)}")
    waiting = [r for r in rules if manual_until(r.until)]
    if waiting:
        out.append("Temporary: if the user says one has ended, run `relay end <id> \"<what happened>\"`:")
        out += [f"- {clean(r.id, 48)}: until {clean(r.until, 60)}" for r in waiting]
    if ended:
        out.append("Ended (no longer apply, now in .relay/retired/); mention to the user in one line:")
        out += [f"- {clean(r.id, 48)}: {clean(why, 80)}" for r, why in ended]
    out.append("When you start a worker/subagent, it receives the matching rules automatically.")
    return "\n".join(out)


def file_context(rules: list[Rule], rel_path: str, all_rules: list[Rule]) -> str:
    by_id = {r.id: r for r in all_rules}
    out = [f"{HEADER} Rules for {clean(rel_path, 100)} (follow unless the user's current words say otherwise):"]
    out += [line(r, by_id) for r in rules]
    return "\n".join(out)


def handoff(rules: list[Rule], all_rules: list[Rule]) -> str:
    by_id = {r.id: r for r in all_rules}
    out = [f"{HEADER} Handoff from the main session. You are a worker on this project. {NOTES} "
           "Include the exceptions:"]
    out += [line(r, by_id) for r in rules]
    return "\n".join(out)


CORRECTION_NUDGE = (
    f"{HEADER} User stated a rule/decision. SAVE first, then do it: `relay add \"<rule>\" --why \"<reason>\"` "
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
