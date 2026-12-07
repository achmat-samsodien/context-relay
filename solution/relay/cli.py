"""`relay` command: what Claude (or you) uses to save, inspect and prune project memory."""
from __future__ import annotations

import argparse
import re
import shlex
import sys
from datetime import date

from . import checks, guard, hooks, match, packets, stats, store
from .secrets import looks_secret


def _csv(s: str | None) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


_STOP = {"a", "an", "the", "to", "of", "in", "on", "for", "and", "or", "is", "are", "be", "use", "with", "it", "this", "that", "we", "do", "not", "never", "always"}
_SPEC = checks.SPEC_OPS


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9_]+", text.lower()) if w not in _STOP}


def _similar(a: str, b: str) -> bool:
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta | tb) and len(ta & tb) / len(ta | tb) >= 0.5


def _bad_until(v: str) -> str:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        try:
            date.fromisoformat(v)
            return ""
        except ValueError:
            return "--until: not a real date"
    # anything else is a plain-language condition ("auth refactor merged"): Claude asks about it at session start
    return "--until: keep it under 120 characters" if len(v) > 120 else ""


FORBID_TOOLS = {"Bash", "Edit", "Write", "MultiEdit", "NotebookEdit", "Agent", "Task"}  # the tools pre_tool sees


def _bad_forbid(v: str) -> str:
    try:
        parts = shlex.split(v)
        if len(parts) != 2 or not set(parts[0].split("|")) <= FORBID_TOOLS:
            return ("--forbid must be '<Tool> \"<regex>\"' with Tool one of " + ", ".join(sorted(FORBID_TOOLS))
                    + ", e.g. --forbid 'Bash \"^npm test\\b\"'")
        re.compile(parts[1])
        if guard.too_broad(v):
            return ("--forbid would block every file there. Name the exact file (Edit \"src/pages/checkout\\.tsx\") "
                    "or the text that must not be written (Write \"fetch\\(\") with --paths for where.")
    except (ValueError, re.error) as e:
        return f"--forbid invalid: {e}"
    return ""


def _validate(a: argparse.Namespace) -> str:
    if any(looks_secret(v) for v in (a.rule, a.why, a.said, a.check, a.until, a.forbid)):
        return "refusing to save: a field looks like a secret (value not shown). Remove it and retry."
    return (_bad_until(a.until) if a.until else "") or (_bad_forbid(a.forbid) if a.forbid else "")


UNTIL_IN_TEXT = re.compile(r"(.{8,}?)\s+until\s+(.{4,120})$", re.I | re.S)


def cmd_add(a: argparse.Namespace) -> int:
    root = store.project_dir()
    for k in ("why", "said", "check", "until", "forbid"):
        setattr(a, k, getattr(a, k) or "")
    a.said = a.said or hooks.last_said(root)
    a.until = re.sub(r"^\s*(plain[ -]?(words|language|text)|words|condition)\s*:\s*", "", a.until, flags=re.I).strip(" \"'")
    if not a.until and (m := UNTIL_IN_TEXT.match(a.rule)):
        a.rule, a.until = m.group(1).rstrip(" ,;"), m.group(2).rstrip(" .")  # "X until Y": Y is the end condition
    a.until = a.until.split(";")[0].strip()  # "merged; the team is changing it": the reason is not the condition
    if err := _validate(a):
        print(err, file=sys.stderr)
        return 1
    existing = {r.id: r for r in store.load(root)}
    paths, tasks = _csv(a.paths), _csv(a.tasks)
    rid = a.id or store.slug(a.rule)
    if rid not in existing and not a.id:
        twin = next((r for r in existing.values() if set(r.paths) == set(paths) and set(r.tasks) == set(tasks)
                     and _similar(r.rule, a.rule)), None)
        if twin:
            rid = twin.id
    base = existing.get(a.overrides)
    if base and set(base.paths) == set(paths) and set(base.tasks) == set(tasks):
        a.replaces, a.overrides = a.replaces or a.overrides, ""  # same scope: not an exception, a replacement
    if a.overrides and a.overrides not in existing:
        print(f"warning: --overrides {a.overrides!r} is not a known rule id", file=sys.stderr)
    old = existing.get(rid)
    r = old or store.Rule(id=rid, rule=a.rule)
    was = r.rule
    r.rule, r.why = a.rule, a.why or r.why
    r.paths, r.tasks = paths or r.paths, tasks or r.tasks
    r.overrides, r.check = a.overrides or r.overrides, a.check or r.check
    r.until, r.forbid = a.until or r.until, a.forbid or r.forbid
    # an update keeps who made the decision, unless it says otherwise; a refined draft is the user's decision again
    keep = old.by if old and old.by not in ("auto-draft", "") else "user"
    r.by, r.said = a.by or keep, a.said or r.said
    r.forbid = guard.freeze_forbid(r.rule, r.paths) or r.forbid  # a freeze blocks every way to edit, not just the one named
    if r.check:
        res = checks.run(r, root)
        if res and not res.ok:
            print(f"refusing to save: the check already fails ({res.detail}). Fix the check or the rule.", file=sys.stderr)
            return 1
    try:
        path = store.save(r, root)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    print((f"updated {rid} (was: {was})" if old else f"saved {rid} -> {path.relative_to(root)}")
          + (f" [until: {r.until}]" if r.until else ""))
    print(f"  why: {r.why}\n  applies: {r.applies()}\n  source: {r.origin()}"
          + (f"\n  said: \"{r.said[:140]}\"" if r.said else ""))
    if a.replaces and a.replaces != rid:  # same id: the update already replaced it
        done = store.retire(a.replaces, f"replaced by {rid}", root)
        print(f"retired {a.replaces}" if done else f"warning: --replaces {a.replaces!r} not found", file=None if done else sys.stderr)
    return 0


def cmd_list(a: argparse.Namespace) -> int:
    root = store.project_dir()
    rules = store.load(root)
    if not rules:
        print("No rules yet. They are added as you correct Claude, or with `relay add`.")
    for r in rules:
        res = checks.run(r, root)
        state = "" if res is None else (" [ok]" if res.ok else " [STALE]")
        scope = ", ".join(r.paths + [f"task:{t}" for t in r.tasks]) or "everywhere"
        extra = f" overrides {r.overrides}" if r.overrides else ""
        print(f"{r.id}{state}  ({scope}{extra})\n    {r.rule}" + (f"\n    why: {r.why}" if r.why else ""))
    return 0


def cmd_check(a: argparse.Namespace) -> int:
    root = store.project_dir()
    rules = store.load(root)
    bad = checks.stale(rules, root)
    checked = sum(1 for r in rules if r.check)
    print(f"{checked} of {len(rules)} rules have self-checks; {len(bad)} stale.")
    for r, res in bad:
        print(f"  STALE {r.id}: {res.detail}")
    return 1 if bad else 0


def cmd_end(a: argparse.Namespace) -> int:
    ok = store.retire(a.id, f"ended: {a.reason}")
    print(f"ended {a.id} -> .relay/retired/{a.id}.md" if ok else f"no rule {a.id!r}")
    return 0 if ok else 1


def cmd_drop(a: argparse.Namespace) -> int:
    ok = store.remove(a.id)
    print("dropped" if ok else f"no rule {a.id!r}")
    return 0 if ok else 1


def cmd_packet(a: argparse.Namespace) -> int:
    root = store.project_dir()
    rules = store.load(root)
    hits = match.for_file(rules, a.text, root) if a.file else match.for_task(rules, a.text, root)
    print(packets.handoff(hits, rules) if hits else "(no rules match)")
    return 0


def cmd_stats(a: argparse.Namespace) -> int:
    print(stats.scoreboard())
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="relay", description="context-relay project memory")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("add", help="save or update a rule")
    s.add_argument("rule")
    s.add_argument("--id")
    s.add_argument("--why", required=True, help="why the user wants this (required)")
    s.add_argument("--paths", help="comma-separated globs, e.g. 'scripts/**,tools/*.py'")
    s.add_argument("--tasks", help="comma-separated keywords, e.g. 'migration,seed'")
    s.add_argument("--overrides", help="id of the broader rule this one is an exception to")
    s.add_argument("--check", help="self-check, e.g. 'exists pnpm-lock.yaml && absent package-lock.json'")
    s.add_argument("--by", choices=["user", "claude"], default=None, help="who made the decision (default: user)")
    s.add_argument("--said", help="the user's exact words")
    s.add_argument("--until", help="end condition: YYYY-MM-DD, a check spec (exists/absent/contains/lacks ...), or plain words")
    s.add_argument("--forbid", help="block when matched: '<Tool> \"<regex>\"'")
    s.add_argument("--replaces", help="id of an older rule to retire")
    s.set_defaults(fn=cmd_add)
    sub.add_parser("list", help="show rules and whether they still hold").set_defaults(fn=cmd_list)
    sub.add_parser("check", help="run every self-check").set_defaults(fn=cmd_check)
    s = sub.add_parser("end", help="retire a rule whose condition is met, keeping it in .relay/retired/")
    s.add_argument("id")
    s.add_argument("reason")
    s.set_defaults(fn=cmd_end)
    s = sub.add_parser("drop", help="delete a rule")
    s.add_argument("id")
    s.set_defaults(fn=cmd_drop)
    s = sub.add_parser("packet", help="preview what a worker (or a file edit) would receive")
    s.add_argument("text")
    s.add_argument("--file", action="store_true", help="treat text as a file path")
    s.set_defaults(fn=cmd_packet)
    sub.add_parser("stats", help="corrections-per-session scoreboard").set_defaults(fn=cmd_stats)
    a = p.parse_args(argv)
    return a.fn(a)
