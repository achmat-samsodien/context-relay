"""`relay` command: what Claude (or you) uses to save, inspect and prune project memory."""
from __future__ import annotations

import argparse
import sys

from . import checks, match, packets, stats, store


def _csv(s: str | None) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def cmd_add(a: argparse.Namespace) -> int:
    root = store.project_dir()
    existing = {r.id: r for r in store.load(root)}
    rid = a.id or store.slug(a.rule)
    if a.overrides and a.overrides not in existing:
        print(f"warning: --overrides {a.overrides!r} is not a known rule id", file=sys.stderr)
    r = existing.get(rid) or store.Rule(id=rid, rule=a.rule)
    r.rule, r.why = a.rule, a.why or r.why
    r.paths, r.tasks = _csv(a.paths) or r.paths, _csv(a.tasks) or r.tasks
    r.overrides, r.check = a.overrides or r.overrides, a.check or r.check
    if r.check:
        res = checks.run(r, root)
        if res and not res.ok:
            print(f"refusing to save: the check already fails ({res.detail}). Fix the check or the rule.", file=sys.stderr)
            return 1
    path = store.save(r, root)
    print(f"{'updated' if rid in existing else 'saved'} {rid} -> {path.relative_to(root)}")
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
    s.add_argument("--why")
    s.add_argument("--paths", help="comma-separated globs, e.g. 'scripts/**,tools/*.py'")
    s.add_argument("--tasks", help="comma-separated keywords, e.g. 'migration,seed'")
    s.add_argument("--overrides", help="id of the broader rule this one is an exception to")
    s.add_argument("--check", help="self-check, e.g. 'exists pnpm-lock.yaml && absent package-lock.json'")
    s.set_defaults(fn=cmd_add)
    sub.add_parser("list", help="show rules and whether they still hold").set_defaults(fn=cmd_list)
    sub.add_parser("check", help="run every self-check").set_defaults(fn=cmd_check)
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
