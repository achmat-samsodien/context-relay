"""Fallback capture: when a turn ends with a stated rule unsaved, keep a draft from the user's own words.

Saving normally depends on Claude running `relay add`; if it skips or the shell is blocked, nothing is kept.
The draft makes sure something is: the user's sentence, a reason if they gave one, and an end condition.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import stats, store

SENTENCE = re.compile(r"(?<=[.!?])\s+|\s+(?:oh,? )?and also\s+|\n+", re.I)
REASON = re.compile(r"(?:,\s*|\s+)(?:because|since|as|so that|—|-)\s+(.+)$|,\s+((?:the|it|they|we)\b.+)$", re.I)
UNTIL = re.compile(r"\s+until\s+(.{4,120})$", re.I)
PATH = re.compile(r"(?<![\w/])((?:[\w.-]+/)+[\w.-]+\.\w+|[\w-]+\.(?:tsx?|jsx?|py|go|rs|md|json|ya?ml|toml))\b")
DIR = re.compile(r"(?<![\w/.])([\w-]+(?:/[\w-]+)*)/(?=[\s,.;:)]|$)")
EXCEPTION = re.compile(r"\b(may|can|are allowed to|is allowed to|exempt|except)\b", re.I)
LEAD = re.compile(r"^(oh,?\s*)?((and|also|ok(ay)?|so|no|nope|but|well|please|from now on)[,\s]+)+", re.I)


STRONG = re.compile(r"\b(always|never|don'?t|do not|must( not|n'?t)?|stop (doing|using|adding)|from now on|going forward|"
                    r"instead of|prefer|only (in|for|when)|except|leave .{1,40} alone|until)\b|\buse .{1,30}\b(not|instead)\b", re.I)


def is_rule(text: str) -> bool:
    """Does the user's message state a rule or decision, not only ask for something ("fix it again")? One word like
    "again" is a correction signal, but not a rule worth keeping."""
    return bool(text) and any(STRONG.search(s) or stats.DECISION.search(s) for s in SENTENCE.split(text))


def _picks(text: str) -> list:
    """Every sentence that carries a rule (so a second rule in the same message is not lost); the whole text if none stands out."""
    parts = [p.strip(" ,") for p in SENTENCE.split(text) if p and p.strip()]
    hits = [p for p in parts if stats.DECISION.search(p) or stats.CORRECTION.search(p)]
    if hits:  # an exception to the rule ("scripts/ may use raw fetch") is part of the same agreement
        hits += [p for p in parts if p not in hits and EXCEPTION.search(p)]
    return [h.strip() for h in hits] or [text.strip()]


def parse(text: str) -> dict:
    """Split the user's words into rule, why, until and paths. Pure, so it is easy to test."""
    return _parse_one(_picks(text)[0])


def _parse_one(sentence: str) -> dict:
    rule = LEAD.sub("", sentence).rstrip(" .")
    why = ""
    if m := REASON.search(rule):
        why = (m.group(1) or m.group(2)).rstrip(" .")
        rule = rule[: m.start()].rstrip(" ,")
    until = ""
    if m := UNTIL.search(rule):
        until = m.group(1).rstrip(" .")
        rule = rule[: m.start()].rstrip(" ,")
    files = {p for p in PATH.findall(rule) if "." in p}
    dirs = {d + "/**" for d in DIR.findall(rule) if not any(f.startswith(d + "/") for f in files)}
    paths = sorted(files | dirs)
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
    """The first draft kept from `said` (see save_drafts), or None."""
    kept = save_drafts(root, said)
    return kept[0] if kept else None


def save_drafts(root: Path, said: str) -> list:
    """Save a draft rule for each rule in `said` (at most 3); return what was kept, [] when nothing is safe to keep."""
    if not said or len(said) < 12:
        return []
    kept = []
    for sentence in _picks(said)[:3]:
        p = _parse_one(sentence)
        if len(p["rule"]) < 8 or covered(root, p["rule"]):
            continue
        rule = store.Rule(id="draft-" + store.slug(p["rule"])[:40], rule=p["rule"],
                          why=p["why"] or "(not given; refine with relay add --replaces)",
                          paths=p["paths"], until=p["until"], by="auto-draft", said=said)
        try:
            store.save(rule, root)
        except (ValueError, OSError):
            continue
        kept.append(rule)
    return kept
