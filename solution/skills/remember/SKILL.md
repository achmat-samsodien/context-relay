---
name: remember
description: Save, scope or prune project rules when the user corrects you, states a rule or exception, or says "remember".
---

Confirm in one line, then run `relay add "<rule>" [flags]`:

- `--said "<their exact words>"`, `--why "<reason>"`, `--by user|claude`
- `--paths "glob,.."` / `--tasks "kw,.."`: scope (default everywhere; scope whenever you can)
- `--overrides <id>`: this is an exception to that rule
- `--replaces <id>`: retire an old rule this supersedes
- `--until "YYYY-MM-DD"` or a check spec: temporary rule
- `--check "<spec>"`: `exists|absent <glob>`, `contains|lacks <glob> "regex"`, joined by ` && `
- `--forbid '<Tool> "<regex>"'`: block that tool call
- Never store secrets; add refuses them.

Also: `relay list|check|drop <id>|stats|packet "<task>"`. One sentence per rule.
