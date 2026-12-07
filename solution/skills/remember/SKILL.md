---
name: remember
description: Save, scope or prune project rules when the user corrects you, states a rule, decision or exception, or says "remember".
---

Save first, then tell: run `relay add` as its own command (never chained with && or ;): `relay add "<rule>" --why "<reason>" [flags]`, then say one line: "Saved <id> (relay drop <id> to undo)". Don't ask permission. Their words and time are recorded automatically.

- `--why` is required
- `--paths "glob,.."` / `--tasks "kw,.."`: scope (default everywhere; scope whenever you can)
- `--overrides <id>`: this is an exception to that rule
- `--replaces <id>`: retire an old rule this supersedes
- `--until`: temporary; a date, a check spec, or the condition itself (`--until "redesign merged"`). When it's over: `relay end <id> "<what happened>"`
- `--check "<spec>"`: `exists|absent <glob>`, `contains|lacks <glob> "regex"`, joined by ` && `
- `--forbid '<Tool> "<regex>"'`: block it. Edit/Write: matches path or written text; keep narrow
- `--by claude` if it was your call. Never store secrets; add refuses them.

Also: `relay list|check|drop <id>|stats|packet "<task>"`. One sentence per rule.
