# 60-second demo

Two terminals, both in `relay-demo/`. Terminal A runs Claude and terminal B is a plain shell.

## Prep (off camera)

```bash
git clone https://github.com/achmat-samsodien/context-relay
# relay-demo is the sample project: src/lib/api.ts exports api(), plus scripts/ and pnpm-lock.yaml
cd relay-demo
alias relay=../context-relay/bin/relay       # run in terminal B too; inside Claude `relay` is already on PATH
git checkout . && git clean -fdq scripts     # start clean
rm -f .relay/stats.json .relay/pending_handoffs.json
relay drop raw-fetch-in-scripts              # so the exception is learned on camera (git checkout restores it)
```

Record **session 1** before you start filming, because it is what makes the scoreboard go down:

```
claude --plugin-dir ../context-relay
> add scripts/ping.ts that checks http://localhost:3000/api/ping
  (Claude reaches for api(), because the only rule it knows says to)
> no, in scripts we call fetch() directly, api() has no auth outside the app
  (Claude fixes it and offers to remember it: "yes")
/exit
```

Claude saves the exception with `--paths scripts/** --overrides use-api`, and `relay stats` shows 1 correction.

## On camera

| Time | Do | Say |
|---|---|---|
| 0:00 | B: `relay list` | "These are plain markdown rules in the repo. One is an exception I gave Claude last session: scripts call fetch(), everything else uses api()." |
| 0:08 | A: `claude --plugin-dir ../context-relay` and point at `context-relay: 3 rules loaded` | "They're loaded at session start." |
| **(a) the exception is remembered** | | |
| 0:12 | A: `add scripts/health.ts that checks /api/health` | "Same kind of request as last time. I don't repeat myself." |
| 0:20 | Show the file: it uses plain `fetch()`. Press `ctrl+o` to show the `[context-relay] Rules for scripts/health.ts` note | "Right before writing into scripts/, it got the exception, and it beat the global rule." |
| **(b) a worker gets the rules** | | |
| 0:26 | A: `use a subagent to write a migration script scripts/migrate.ts that POSTs to /api/migrate; have it quote any [context-relay] text it got` | "Subagents normally start blank." |
| 0:36 | The worker quotes the handoff and uses fetch() and pnpm | "This one started with only the rules that match its task, exception included." |
| **(c) a stale rule is flagged** | | |
| 0:42 | B: `sed -i '' 's/export function api/export function http/' src/lib/api.ts` | "Now I rename api() to http()." |
| 0:45 | A: `/exit`, then `claude --plugin-dir ../context-relay`, then point at `1 stale (use-api)` | "Each rule carries a self-check. This one now fails, so the rule is flagged with proof instead of steering Claude wrong." |
| **(d) the scoreboard** | | |
| 0:52 | B: `relay stats` | "Corrections per session: 1, then 0. The agent needs me less." |

## Reset

```bash
git checkout . && git clean -fdq scripts && rm -f .relay/stats.json .relay/pending_handoffs.json
```

## If something doesn't show

- To see the hooks firing, run `claude --plugin-dir ../context-relay --debug=hooks`, then `grep context-relay ~/.claude/debug/latest`.
- Claude gets it right in session 1, so there's nothing to correct: type the correction anyway. The scoreboard counts what you say, not what Claude got wrong.
- `ctrl+o` doesn't show the note: ask Claude "quote any [context-relay] note you got while editing".
