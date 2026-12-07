"""Check the user's own CLAUDE.md files: stale references, and lines that contradict or duplicate our rules.

Conservative on purpose: a false alarm costs more trust than a missed one. Stdlib only, no repo walk.
"""
from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

GENERATED = {"node_modules", ".git", "dist", "build", "out", "target", "venv", ".venv", "__pycache__",
             "coverage", ".next"}
MAX_STALE, MAX_CONFLICT = 8, 5
MAX_WALK = 20_000  # dirs+files looked at when searching for a moved file
PLACEHOLDER = re.compile(r"[<>{}$]")
RIVALS = [{"npm", "pnpm", "yarn", "bun"}, {"jest", "vitest"}, {"fetch()", "axios", "api()"}]
NEG = re.compile(r"(?:\bnot|\bnever|\bno|n't|\bavoid|\binstead of|\bover|\brather than|\bwithout)\W+(?:\w+\W+){0,2}$",
                 re.I)
TICK = re.compile(r"`([^`\n]+)`")
IDENT = re.compile(r"^([A-Za-z_]\w*)\(\)$")
TOKEN = re.compile(r"\b(npm|pnpm|yarn|bun|jest|vitest|axios)\b|\b([A-Za-z_]\w*\(\))", re.I)
GLOB = re.compile(r"[*?\[{]")


def find_files(root: Path) -> list[Path]:
    out = [p for p in (root / "CLAUDE.md", root / ".claude" / "CLAUDE.md") if p.is_file()]

    def subdirs(d: Path) -> list[Path]:
        try:
            return [Path(e.path) for e in os.scandir(d)
                    if e.is_dir(follow_symlinks=False) and e.name not in GENERATED and not e.name.startswith(".")]
        except OSError:
            return []

    for d in subdirs(root):
        out += [dd / "CLAUDE.md" for dd in [d] + subdirs(d) if (dd / "CLAUDE.md").is_file()]
    return out


def _lines(path: Path) -> list[tuple[int, str]]:
    """(line_no, text) outside fenced code blocks."""
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return []
    out, fence = [], False
    for n, ln in enumerate(text.splitlines(), 1):
        if ln.lstrip().startswith(("```", "~~~")):
            fence = not fence
        elif not fence:
            out.append((n, ln))
    return out


def _path_like(tok: str) -> bool:
    if " " in tok or "://" in tok or tok[0] in "/~$<-@" or ".." in tok:
        return False
    if tok.startswith((".env", "./.env")) or tok.split("/")[0] in GENERATED:
        return False
    if "." in tok.split("/")[0] and "/" in tok or "/" not in tok and tok.count(".") > 1:
        return False  # dotted keys and hostnames (a.b.c, registry.azurecr.io), not files
    return tok.endswith("/") or tok.count("/") >= 2 or bool(re.search(r"\.[A-Za-z]\w{0,4}$", tok))


def _exists(tok: str, root: Path, base: Path) -> bool:
    for b in (root, base):
        if GLOB.search(tok):
            if next(b.glob(tok), None) is not None:
                return True
        elif (b / tok).exists():
            return True
    return False


@lru_cache(maxsize=256)
def _elsewhere(root: Path, tail: str) -> tuple[str, ...]:
    """Up to 2 project paths ending in `tail` (e.g. "scripts/gates.sh"), to tell a moved file from a deleted one."""
    hits, seen, name = [], 0, tail.split("/")[-1]
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in GENERATED and not x.startswith(".")]
        seen += len(dirs) + len(files)
        rels = (os.path.relpath(os.path.join(d, x), root).replace(os.sep, "/") for x in dirs + files if x == name)
        hits += [r for r in rels if r == tail or r.endswith("/" + tail)]
        if len(hits) >= 2 or seen > MAX_WALK:
            break
    return tuple(hits[:2])


def _missing(tok: str, root: Path) -> str | None:
    """Reason text for a missing ref, or None when it's ambiguous (exists in several places) or a placeholder."""
    if PLACEHOLDER.search(tok):
        return None
    if GLOB.search(tok):
        return f"`{tok}` no longer exists"
    parts = tok.rstrip("/").split("/")
    hits = _elsewhere(root, "/".join(parts[-2:]))  # a moved `a/b` must still sit in a folder named a
    if not hits:
        by_name = _elsewhere(root, parts[-1]) if "." in parts[-1] else ()  # a file moved to another folder: same name, one place
        return f"`{tok}` moved? now at {by_name[0]}" if len(by_name) == 1 else f"`{tok}` no longer exists"
    return f"`{tok}` moved? now at {hits[0]}" if len(hits) == 1 else None


def _read(p: Path) -> str:
    try:
        return p.read_text(errors="ignore")[:300_000]
    except OSError:
        return ""


BARE = re.compile(r"(?<![\w/.:@~-])((?:[\w.-]+/)+[\w.-]+\.[A-Za-z]\w{0,4})(?![\w/-])")  # src/api.ts written without backticks


def _stale(root: Path, f: Path) -> list[tuple[int, str, str]]:
    found = []
    for n, ln in _lines(f):
        toks = [t.strip() for t in TICK.findall(ln)]
        toks += [b for b in BARE.findall(TICK.sub(" ", ln)) if b not in toks and "://" not in ln.split(b)[0][-8:]]
        paths = [t for t in toks if _path_like(t)]
        live = [t for t in paths if _exists(t, root, f.parent)]
        found += [(n, ln, why) for t in paths if t not in live and (why := _missing(t, root))]
        files = [root / t for t in live if not GLOB.search(t) and (root / t).is_file()]
        for t in toks:
            m = IDENT.match(t)
            if m and files and not any(re.search(rf"\b{m.group(1)}\b", _read(p)) for p in files):
                found.append((n, ln, f"`{t}` not found in {live[0]}"))
    return found


def polarity(text: str) -> dict[str, bool]:
    """token -> True if used positively, False if negated ("not npm", "never raw fetch()")."""
    out: dict[str, bool] = {}
    for m in TOKEN.finditer(text):
        tok = (m.group(1) or m.group(2)).lower()
        pos = not NEG.search(text[max(0, m.start() - 24):m.start()])
        out[tok] = out.get(tok, True) and pos
    return out


def _conflicts(rule_text: str, line: str) -> bool:
    rp, lp = polarity(rule_text), polarity(line)
    if any(t in lp and lp[t] != p for t, p in rp.items()):
        return True
    rpos, lpos = {t for t, p in rp.items() if p}, {t for t, p in lp.items() if p}
    return any(rpos & g and lpos & g and not (rpos & lpos & g) for g in RIVALS)


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9()]+", s.lower()) if len(w) > 2}


def _dup(rule_text: str, line: str) -> bool:
    a, b = _words(rule_text), _words(line)
    return len(b) >= 4 and len(a & b) / len(a | b) >= 0.6


def _vs_rules(f: Path, rules: list) -> list[tuple[int, str, str]]:
    found = []
    for n, ln in _lines(f):
        s = ln.strip().lstrip("-*> ").strip()
        if len(s) < 12 or s.startswith("#"):
            continue
        for r in rules:
            if r.overrides:
                continue  # scoped exception, not a conflict
            if _dup(r.rule, s):
                found.append((n, ln, f"duplicates rule {r.id}"))
                break
            if _conflicts(r.rule, s):
                found.append((n, ln, f"contradicts rule {r.id} (\"{r.rule[:50]}\")"))
                break
    return found


def scan(root: Path, rules: list) -> list[tuple[str, int, str, str]]:
    """[(file, line_no, line_text, reason)]: stale refs first (max 8), then rule conflicts/dups (max 5)."""
    stale, conf = [], []
    for f in find_files(root):
        rel = str(f.relative_to(root))
        stale += [(rel, n, ln, why) for n, ln, why in _stale(root, f)]
        conf += [(rel, n, ln, why) for n, ln, why in _vs_rules(f, rules)]
    seen = {(f, n) for f, n, _, _ in stale}
    conf = [c for c in conf if (c[0], c[1]) not in seen]
    return stale[:MAX_STALE] + conf[:MAX_CONFLICT]


def render(findings: list[tuple[str, int, str, str]]) -> str:
    if not findings:
        return ""
    out = ["CLAUDE.md needs a fix (edit the line in place, don't add a new one; tell the user in one line):"]
    from .packets import clean  # CLAUDE.md text comes from the repo: flatten and cap it like a rule
    out += [f"- {clean(f, 80)}:{n} {clean(why, 160)}" for f, n, _, why in findings]
    return "\n".join(out)
