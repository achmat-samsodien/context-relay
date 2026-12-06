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

```bash
git clone https://github.com/achmat-samsodien/context-relay
cd your-project
claude --plugin-dir ../context-relay
```

Python 3.9+ only, no dependencies. The `relay` command is on Claude's PATH while the plugin is enabled:

```
relay add "<rule>" --why ... --paths "glob,glob" --tasks "kw,kw" --overrides <id> --check "<spec>"
relay list | check | drop <id> | stats | packet "<task text>"
```

## Tests

```bash
python3 -m unittest -v tests/test_relay.py
```
