---
name: remember
description: Save, scope, inspect or prune context-relay project rules. Use when the user corrects you, states a project rule or exception, says "remember", or asks what you remember or whether a rule is stale.
---

Context Relay stores project rules as markdown in `.relay/rules/`. Use the `relay` command (on PATH):

- `relay add "<rule>" --why "<reason>" [--paths "glob,glob"] [--tasks "kw,kw"] [--overrides <rule-id>] [--check "<spec>"]`
  - No `--paths`/`--tasks` means the rule applies everywhere. Scope it whenever it only applies somewhere.
  - An exception ("use X, except in /legacy use Y") is its own rule with `--paths legacy/**` and `--overrides <id of the X rule>`.
  - `--check` lets the rule prove itself later: `exists <glob>`, `absent <glob>`, `contains <glob> "regex"`, `lacks <glob> "regex"`, joined with ` && `. Prefer anchoring a rule to the file or symbol it is about, so a rename makes it go stale instead of silently wrong.
- `relay list`, `relay check`, `relay drop <id>`, `relay stats`, `relay packet "<task text>"`.

Keep each rule one sentence. Always confirm with the user in one line before saving.
