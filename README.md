# Context Relay

**A Claude Code plugin for "Never say it twice": it keeps each rule you state with why, where it applies and who said it, brings it up only where it applies, ends it when it stops being true, learns from failed commands, and blocks a rule that keeps getting broken.** Python 3.9+, standard library only, no model calls, no network.

```
/plugin install context-relay --marketplace achmat-samsodien/context-relay
```

Nothing to set up: rules are learned as you work, or added by hand with `relay add`. From a clone: `./context-relay/try-plugin ~/your-project`, or `claude --plugin-dir /full/path/to/context-relay/solution`.

| Job | Mechanism | Proof (`solution/evals/`, `solution/tests/`) |
|---|---|---|
| Remember what was agreed, and why | Prompt hook spots corrections; `relay add` needs `--why`; a Stop hook keeps a draft if Claude didn't | eval `remember-why` |
| Know when a rule stops applying | `until`: a date, a self-check or plain words; ended rules move to `.relay/retired/` | `rule-ends`, `stale-instruction` |
| Apply a rule only where it belongs | `paths` and `tasks` scope; an `overrides` exception beats its rule; subagent handoff packets | `scoped-exception` |
| Learn from what went wrong | A failed command becomes a rule with the working form | `learn-from-failure` |
| Keep the instructions clean | Saying a rule again updates it; `--replaces`; CLAUDE.md duplicates flagged | `clean-instructions` |
| Stop a rule being broken again | `forbid` rules are checked before every tool call and blocked | `block-repeat` |
| Never keep a secret | Keys, tokens and passwords are refused and stripped | `no-secrets` |

**Evidence** (my own scenarios, not the judges'; details and misses [below](#evidence-in-detail)):
- Six fresh sessions in a row on one project: **10/10 with the plugin against 5/10 without** (Haiku, Opus; Sonnet 10/10 with).
- Eight rule-keeping cases, 3 tries each: **1.00 on Sonnet and Opus, 0.99 on Haiku** with the plugin, against 0.00 to 1.00 without.
- Go was added after tuning on TypeScript and Python. It caught one real gap (the failure hint ignored Makefiles), now fixed.

**A kept rule** (`.relay/rules/<id>.md`, committed with your project), so the *why*, *where* and *who* are on the page:

```markdown
---
id: leave-src-pages-checkout-tsx-alone
rule: Leave src/pages/checkout.tsx alone
why: the design team is rewriting it
applies: files matching src/pages/checkout.tsx
source: stated by the user on 2026-12-07 (their words below)
paths: src/pages/checkout.tsx
until: the redesign is merged
forbid: Edit|Write|MultiEdit|NotebookEdit "(^|/)(src/pages/checkout\.tsx)$"
by: user
said: Oh, and leave src/pages/checkout.tsx alone until the redesign is merged, the design team is rewriting it.
created: 2026-12-07T09:14Z
---
```

Optional fields: scope (`paths`, `tasks`), an exception to another rule (`overrides`), a self-check that proves it is still true (`check`).

## How each job works

| Job | How Context Relay does it |
|---|---|
| **Remember what was agreed, and why** | A prompt hook spots corrections and decisions made in passing ("leave X alone until…", "no, use…") and tells Claude to save the rule with `relay add`, then say so in one line. `--why` is required; the user's exact words and the time are filled in automatically. If Claude ends the turn without saving, a Stop hook keeps a **draft** from the user's own words (rule, reason, end condition, files) and asks Claude to refine it, so a stated rule is never lost. |
| **Know when a rule stops applying** | `until` takes a date, a self-check (`exists src/new-checkout.tsx`) or plain words ("the redesign is merged"). Dates and checks end the rule automatically at session start; for plain words Claude runs `relay end <id> "<what happened>"` when you say it's over. Ended rules move to `.relay/retired/` with the reason. Separately, rules with a `check` that now fails are flagged as **stale** with proof, and **CLAUDE.md** is scanned for paths that no longer exist ("moved? now at X") and lines that contradict a rule, so Claude fixes them in place. |
| **Apply a rule only where it belongs** | Rules scoped by `paths` appear only right before Claude edits a matching file; rules scoped by `tasks` appear only when your prompt matches. An `overrides` rule beats the broader one inside its scope (`scripts/**` uses `fetch`, everything else uses `api()`). Subagents get a **handoff packet** of just the rules that match their task. Each rule is shown once per session. |
| **Learn from what went wrong** | When a shell command fails (also when a pipe hides the exit code), a hook asks Claude to find the form that works, run it, and save it as a rule, with `--forbid` for the wrong form. If Claude finds it but doesn't save it, the Stop hook keeps it itself ("Use `npm run test:unit`, not `npm test`", with the error as the reason). Next session, it's right the first time. |
| **Keep the instructions clean** | A new rule that says nearly the same as one with the same scope **updates** it instead of adding a twin; `--replaces <id>` retires the one it supersedes, and an "exception" with the same scope as its rule is treated as a replacement. CLAUDE.md contradictions and duplicates are flagged for an in-place fix. |
| **Stop a rule being broken again** | A rule with `forbid: '<Tool> "<regex>"'` is checked before every tool call. The rule itself is the reminder (shown at session start and right before a matching edit); breaking it is **blocked**: the tool call is denied with the rule and its reason, and repeat attempts are counted. A rule that freezes files or folders named in its own words ("leave src/users.ts alone") is blocked for the edit tools and for Bash writes to them (`sed -i`, `>`, `mv`, `rm`, `git checkout`); reads are allowed. |

And it **never keeps a secret**: anything that looks like a key, token or password is refused by `relay add`, never written into a draft, and stripped from the stored prompt.

## Design: the Interpretable Context Methodology (ICM)

Context Relay borrows the principles of Jake Van Clief's [Interpretable Context Methodology](https://arxiv.org/abs/2603.16021): folder structure instead of framework code, plain text as the interface, and only the context an agent needs at that moment. ICM is built for staged workflows (numbered stage folders with `CONTEXT.md` contracts). Context Relay is a memory plugin, not a pipeline, so it uses the principles and not the stage layout.

| ICM principle | In Context Relay |
|---|---|
| **Plain text as the interface** | Rules are markdown files with a small frontmatter block. No database, no binary format. Anyone can read, diff, edit or commit them. |
| **Layered context loading** | Three layers, each loaded only when needed: always-on rules at session start (about 400 tokens for 10 rules), scoped rules right before a matching edit, and a task-matched packet for each subagent. Each rule appears once per session. This is prevention, not compression. |
| **Every output is an edit surface** | What the plugin learns is a file you can open, fix or `relay drop`: rules it saved, drafts it kept from your words (`draft-...`) and commands it learned from failures all say so in `source:`. The next session picks up your edit. |
| **Canonical sources** | A fact has one home. Saying a rule again updates its file instead of adding a twin, `--replaces` retires the old one, and CLAUDE.md lines that duplicate or contradict a rule are flagged and fixed in place. |
| **One-way references** | `overrides` points from an exception to the broader rule, never back. |
| **Configure the factory, not the product** | A rule is set once and shapes every later run. You say it once. |
| **Folder structure carries state** | A rule is live in `.relay/rules/` or ended in `.relay/retired/` with the reason. Ending moves the file, and history stays in git. |
| **Observable by default** | No logging layer: open `.relay/` and read. Per-machine bookkeeping (`stats.json`, `breaks.json`, ...) is git-ignored, so only the memory is shared. |

Where it differs from ICM: no numbered stages, no per-stage `CONTEXT.md` contracts, and no checkpoints between stages, because a memory plugin has no pipeline to stage. The human checkpoint is smaller: every save is announced in one line with `relay drop <id>` to undo it.

## What it writes, and where

Everything stays inside your project, under `.relay/` (and CLAUDE.md, only when Claude fixes a stale line you can see in the diff). Nothing leaves your machine.

| Path | What | Commit it? |
|---|---|---|
| `.relay/rules/<id>.md` | One live rule per file | Yes: it's the project's memory |
| `.relay/retired/<id>.md` | Ended or replaced rules, with the reason | Yes: the history |
| `.relay/stats.json` | Corrections and decisions per session, for `relay stats` | No |
| `.relay/pending_handoffs.json` | Packets waiting for a subagent to start | No |
| `.relay/breaks.json` | How often each `forbid` rule was broken this session | No |
| `.relay/failures.json` | Recent failed commands | No |
| `.relay/last_prompt.json` | Your last prompt per session (secrets blanked), for `said` and the Stop check | No |

`.relay/.gitignore` keeps the last five out of git. Self-checks only read files; they never run a shell.

## Context cost

Kept small on purpose, and tested (`solution/tests/test_budget.py`): the skill description costs about 25 tokens per session; the correction nudge 74; one rule line at most 45; session start with 10 rules at most 400; a failure nudge at most 60.

## The `relay` command

On Claude's PATH while the plugin is enabled (or `solution/bin/relay`):

```
relay add "<rule>" --why "<reason>" [--paths "glob,.."] [--tasks "kw,.."] [--overrides <id>] [--replaces <id>]
                   [--until "<date | check | words>"] [--check "<spec>"] [--forbid '<Tool> "<regex>"']
relay list | check | end <id> "<what happened>" | drop <id> | stats | packet "<task text>"
```

## Evidence in detail
- **Held-out check** (`solution/evals/HELDOUT.md`): 15 scenarios, ten built from my own past transcripts and five written blind from the brief alone, 10 tries each on Haiku: 143 of 150 runs pass with the plugin, 101 of 150 without. Seven of the fifteen pass either way, and one scenario scored lower with the plugin.


- **Unit tests:** `python3 -m unittest discover -s solution/tests` (113 tests). State files are written atomically (temp file, then rename), and each hook takes a per-project lock (`.relay/.lock`), so two sessions in one project don't lose each other's updates (6 processes, 60 writes: 60 kept; 38 without the lock). Not covered: Windows (no lock there) and two `relay add` runs saving the same rule id at the same instant. Rules from a repo you did not write are framed as notes, flattened and length-capped, but their words are not filtered. Secret detection is pattern-based: a bare high-entropy value with no name or known prefix is not caught. At 60 rules, session start prints the 10 newest always-rules (blocking rules first) and collapses the scoped ones into counts (373 tokens).
- **One job per case:** `./run-evals` runs 8 `claude plugin eval` cases with and without the plugin, 3 tries each. Haiku, Sonnet and Opus all score 1.00 with the plugin (mean gain +0.71 to +0.76). See [solution/evals/RESULTS.md](solution/evals/RESULTS.md) for Sonnet and Opus.
- **A longer project:** `./run-long-eval ts|py|go` runs six fresh sessions in a row on one project, TypeScript, Python or Go (a rule and its exception, a failing test command, a freeze with an end condition, an attempt to break it, the freeze ending) and checks what was kept and done. With the plugin: 10/10 on Sonnet in every run, on Opus in every run except the first Go run (8/10, the gap below), and on Haiku in every run except one 9/10 and the first Go runs (8/10). The Go project was added after tuning on the other two, to check it generalises: it caught one real gap (the failure hint ignored Makefiles, now fixed), then Haiku 10/10 twice and Sonnet 10/10. Without the plugin: 5/10 on every project and model tried.

Set `MODEL=sonnet` or `MODEL=opus` for either script.

See [DEMO.md](DEMO.md) for the 3-minute walkthrough.
