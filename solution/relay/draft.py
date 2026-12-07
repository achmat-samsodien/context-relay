"""Fallback capture: when a turn ends with a stated rule unsaved, keep a draft from the user's own words.

Saving normally depends on Claude running `relay add`; if it skips or the shell is blocked, nothing is kept.
The draft makes sure something is: the user's sentence, a reason if they gave one, and an end condition.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import stats, store

SENTENCE = re.compile(r"(?<=[.!?;])\s+|\s+(?:oh,? )?and also\s+|\n+", re.I)
REASON = re.compile(r"(?:,\s*|\s+)(?:because|since|as|so that|—|-)\s+(.+)$|,\s+((?:the|it|they|we)\b.+)$", re.I)
UNTIL = re.compile(r"\s+until\s+(.{4,120})$", re.I)
PATH = re.compile(r"(?<![\w/])((?:[\w.-]+/)+[\w.-]+\.\w+|[\w-]+\.(?:tsx?|jsx?|py|go|rs|md|json|ya?ml|toml))\b")


def _pick(text: str) -> str:
    """The sentence that carries the rule; the whole text if none stands out."""
    parts = [p.strip(" ,") for p in SENTENCE.split(text) if p and p.strip()]
    hits = [p for p in parts if stats.DECISION.search(p) or stats.CORRECTION.search(p)]
    return (hits[0] if hits else text).strip()


def parse(text: str) -> dict:
    """Split the user's words into rule, why, until and paths. Pure, so it is easy to test."""
    rule = re.sub(r"^(oh,?\s*)?(and|also|ok(ay)?|so|no|nope)[,\s]+", "", _pick(text), flags=re.I).rstrip(" .")
    why = ""
    if m := REASON.search(rule):
        why = (m.group(1) or m.group(2)).rstrip(" .")
        rule = rule[: m.start()].rstrip(" ,")
    until = ""
    if m := UNTIL.search(rule):
        until = m.group(1).rstrip(" .")
        rule = rule[: m.start()].rstrip(" ,")
    paths = sorted({p for p in PATH.findall(rule) if "." in p})
    return {"rule": rule, "why": why, "until": until, "paths": paths}


def covered(root: Path, said: str) -> bool:
    """True when a live rule already says this (all its key words are in their sentence): no draft, no nag."""
    from .cli import _similar, _tokens  # lazy: cli imports hooks, which imports this module
    rule = parse(said)["rule"]
    words = _tokens(rule)
    return any((t := _tokens(r.rule)) and t <= words or _similar(r.rule, rule) for r in store.load(root))


def summary(r: store.Rule) -> str:
    """One line of what the draft kept, so Claude, the user and anyone reading the transcript can see it."""
    extra = "".join(f" [{k}: {v}]" for k, v in (("why", r.why), ("paths", ", ".join(r.paths)), ("until", r.until)) if v)
    return f"{r.rule}{extra}"


def save_draft(root: Path, said: str) -> store.Rule | None:
    """Save a draft rule from `said`; return it, or None when there is nothing safe to keep."""
    if not said or len(said) < 12:
        return None
    p = parse(said)
    if len(p["rule"]) < 8:
        return None
    rid = "draft-" + store.slug(p["rule"])[:40]
    rule = store.Rule(id=rid, rule=p["rule"], why=p["why"] or "(not given; refine with relay add --replaces)",
                      paths=p["paths"], until=p["until"], by="auto-draft", said=said)
    try:
        store.save(rule, root)
    except (ValueError, OSError):
        return None
    return rule
