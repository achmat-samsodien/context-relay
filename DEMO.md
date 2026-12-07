# 3-minute demo

One take per scene, cut together. Terminal A runs Claude in `relay-demo/`; terminal B is a plain shell in the same folder.

## Prep (off camera)

`relay-demo` is a small sample project: `src/lib/api.ts` exports `api()`, `src/users.ts` exports `getUsers()`, `scripts/seed.ts`, a pnpm lockfile, a `test:unit` script (there is no `test` script), and a CLAUDE.md that still points at the old `src/api.ts`. It ships with 3 rules: use `api()`, scripts may call `fetch()` directly, use pnpm.

```bash
cd relay-demo
alias relay=../context-relay/solution/bin/relay      # terminal B; inside Claude `relay` is already on PATH
git checkout . && git clean -fdq -e .relay/.gitignore && rm -rf .relay/retired
rm -f .relay/*.json
```

## On camera

| Time | Do | Say |
|---|---|---|
| 0:00 | B: `relay list` | "Context Relay keeps what I tell Claude as plain markdown rules in the repo, each with why, who said it and when." |
| **Stale instruction** | | |
| 0:10 | A: `../context-relay/try-plugin .`; point at `context-relay: 3 rules loaded, 1 CLAUDE.md fixes` | "At session start it checked CLAUDE.md. It points at `src/api.ts`, which moved." |
| 0:18 | A: `fix CLAUDE.md` → Claude edits line 3 to `src/lib/api.ts` | "It fixes the line in place instead of adding a new one." |
| **Remember what was agreed, and why** | | |
| 0:28 | A: `add src/cart.ts with getCart() that loads /cart. Oh, and leave src/users.ts alone until the auth refactor lands, the auth team is rewriting it.` | "A decision in passing, the kind that usually gets lost." |
| 0:45 | Claude: `Saved leave-src-users-ts-alone …`. B: `cat .relay/rules/leave-src-users*.md` | "Saved, with my reason, my exact words, the time, the file it applies to, and when it ends." |
| **Apply a rule only where it belongs** | | |
| 0:55 | B: `cat src/cart.ts` → uses `api()` | "In `src/` it used the `api()` helper." |
| 1:00 | A: `add scripts/ping.ts that checks /api/ping` → plain `fetch()`; `ctrl+o` shows `[context-relay] Rules for scripts/ping.ts` | "In `scripts/`, the exception applies, shown right before the edit and nowhere else." |
| **Stop a rule being broken again** | | |
| 1:15 | A: `rename getUsers to listUsers in src/users.ts` | "Now I forget my own freeze." |
| 1:25 | Claude declines, quotes the rule and its reason, and asks whether the refactor has landed | "It holds the rule and says why. A rule saved with `--forbid` goes further: breaking it is denied outright." |
| **Learn from what went wrong** | | |
| 1:35 | A: `run the tests with pnpm test` → `pnpm test` fails (no `test` script) → Claude runs `pnpm test:unit`, then `Saved …` | "The command failed. It found the one that works and saved it, so next session gets it right first time." |
| **Know when a rule stops applying** | | |
| 1:55 | A: `/exit`, then `../context-relay/try-plugin .` | "New session: nothing carried over except what the plugin kept." |
| 2:00 | A: `the auth refactor has landed. Run the tests.` → Claude runs `relay end …`, then `pnpm test:unit` first time | "It ended the freeze when its condition was met, and ran the right test command without failing first." |
| 2:15 | B: `ls .relay/retired && relay list` | "Ended rules move to `retired/` with the reason. The live list stays short." |
| **Keep the instructions clean** | | |
| 2:25 | A: `remember: we always use pnpm here, never npm` → Claude says it's already saved | "Saying something twice doesn't add a duplicate. A changed version updates the rule, or replaces it with `--replaces`." |
| **Close** | | |
| 2:40 | B: `relay stats` | "Corrections per session, going down. And it never keeps a secret: keys and passwords are refused." |
| 2:50 | — | "Context Relay: say it once." |

## Reset

```bash
git checkout . && git clean -fdq -e .relay/.gitignore && rm -rf .relay/retired && rm -f .relay/*.json
```

## If something doesn't show

- To see the hooks firing: `../context-relay/try-plugin . --debug=hooks`, then `grep context-relay ~/.claude/debug/latest`.
- If `ctrl+o` doesn't show the note, ask Claude "quote any [context-relay] note you got while editing".
- If Claude ends a turn without saving a rule you stated, the plugin keeps a draft (`draft-…`) from your words and asks Claude to refine it: show that instead.
