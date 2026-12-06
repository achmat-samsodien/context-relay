# Context Relay

**Claude Code's memory stops at the main agent and never checks itself. Context Relay follows the work into every worker, keeps your exceptions, and tells you when something it remembers stops being true.**

Built for the "Never say it twice" hackathon.

## The three gaps it closes

| Gap in built-in memory | What Context Relay does |
| --- | --- |
| Subagents start blank: the main session's memory isn't loaded into them | A **handoff packet** of only the matching rules is injected into every worker as it starts |
| Exceptions don't stick ("use X, *except* in `/scripts` use Y") | Rules carry **scope** (paths and task keywords) and can **override** a broader rule, so the exception wins where it applies and nowhere else |
| Nothing notices when a remembered fact goes stale | Each fact can carry a tiny **self-check** (`exists`, `absent`, `contains`, `lacks`). Failing checks are flagged at session start, with proof |

Plus a **scoreboard**: corrections per session, so you can see the agent needing you less.

## How it works

Memory is plain markdown in `.relay/rules/` (commit it, review it, edit it), loaded in layers so context stays small:

1. **Session start**: always-on rules in full, an index of scoped rules, and any stale facts.
2. **Before an edit**: the full text of rules scoped to that file, once per session.
3. **Worker spawn**: a handoff packet matched to the worker's task (task keywords, paths it mentions, overrides resolved).

Rules are learned as you work: when you correct Claude ("no, in scripts we call fetch directly"), a hook spots it and Claude offers to save a scoped rule in one line.

```markdown
---
id: raw-fetch-in-scripts
rule: Call fetch() directly in scripts
why: scripts run outside the app, api() has no auth context
paths: scripts/**
tasks: script, migration
overrides: use-api
check: contains src/lib/api.ts "export function api"
---
```

## Install / try it

In Claude Code:

```
/plugin install context-relay --marketplace achmat-samsodien/context-relay
```

Or from a clone (the plugin lives in `solution/`):

```bash
git clone https://github.com/achmat-samsodien/context-relay
./context-relay/try-plugin ~/your-project     # or: claude --plugin-dir /full/path/to/context-relay/solution
```

Python 3.9+ only, no dependencies, no model calls, no network. The `relay` command is on Claude's PATH while the plugin is enabled:

```
relay add "<rule>" --why ... --paths "glob,glob" --tasks "kw,kw" --overrides <id> --check "<spec>"
relay list | check | drop <id> | stats | packet "<task text>"
```

## What it writes, and where

Everything stays inside your project, under `.relay/`. Nothing is written anywhere else, and nothing leaves your machine.

| Path | What | Commit it? |
|---|---|---|
| `.relay/rules/<id>.md` | One rule per file: the rule, why, scope, override and self-check | Yes: it's the project's memory |
| `.relay/stats.json` | Per-session counts for `relay stats` | No (per machine) |
| `.relay/pending_handoffs.json` | Packets waiting for a subagent to start | No (per machine) |

Rules are only written by `relay add`, which Claude runs after you agree in one line. Self-checks only read files: they never run a shell.

## Tests

```bash
python3 -m unittest -v solution/tests/test_relay.py
```

See [DEMO.md](DEMO.md) for a 60-second walkthrough.
