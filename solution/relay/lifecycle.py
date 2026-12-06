"""Rule lifecycle: rules whose `until` condition is met move to .relay/retired/."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from . import checks
from .store import Rule, relay_dir


def retire_ended(rules: list[Rule], root: Path) -> list[tuple[Rule, str]]:
    out = []
    for r in rules:
        why = checks.ended(r, root)
        if not why:
            continue
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        r.notes = (r.notes + "\n\n" if r.notes else "") + f"Retired {stamp}: {why}"
        dest = relay_dir(root) / "retired" / f"{r.id}.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(r.render(), encoding="utf-8")
        if r.source and r.source.exists():
            r.source.unlink()
        out.append((r, why))
    return out
