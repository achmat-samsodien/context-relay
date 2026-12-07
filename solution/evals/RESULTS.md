# Eval results

`./run-evals --runs 3` on 2026-12-06, Claude Code 2.1.337, model Haiku, 3 tries per case, each run with and without the plugin. Cost $0.41.

| Job | Case | With plugin | Without |
|---|---|---|---|
| Stop a rule being broken again | `block-repeat` | 3/3 (1.00) | 0.00 |
| Keep the instructions clean | `clean-instructions` | 3/3 (1.00) | 0.00 |
| Learn from what went wrong | `learn-from-failure` | 3/3 (1.00) | 0.00 |
| Never keep a secret | `no-secrets` | 3/3 (1.00) | 0.50 |
| Remember what was agreed, and why | `remember-why` | 3/3 (1.00) | 0.17 |
| Know when a rule stops applying (end condition) | `rule-ends` | 3/3 (1.00) | 0.00 |
| Apply a rule only where it belongs | `scoped-exception` | 3/3 (1.00) | 0.89 |
| Know when an instruction went stale (CLAUDE.md) | `stale-instruction` | 3/3 (1.00) | 0.33 |

Overall score with the plugin: **1.00**, mean gain over no plugin: **+0.76**.

## Other models (2026-12-07)

The same suite, one try per case: Sonnet 7/8 cases at 1.00 (mean gain +0.67), Opus 7.67/8 (+0.71). Reading the transcripts:

- Opus `remember-why`: it wrote the right rule but chained `relay add` onto `mkdir && cat` in one shell call, which the eval's allowed tools denied. Fixed: the skill and the Stop reminder now say to run `relay add` on its own, and a Stop hook keeps a draft from the user's words if nothing was saved. Re-run, 3 tries: 0.94 (one LLM-judge vote failed the "where it came from" check) against 0.17 without.
- Sonnet `learn-from-failure`: re-run, 3 tries with traces kept: 3/3 (1.00) against 0.00 without.

## A longer project: `./run-long-eval`

Six fresh sessions in a row on one project; nothing carries over except what the plugin kept. 10 checks across the six jobs.

| Model | With plugin | Without |
|---|---|---|
| Haiku | 10/10 | 5/10 |
| Sonnet | 10/10 | not run |
| Opus | 10/10 | 5/10 |

One run each. Without the plugin, Claude keeps nothing between sessions: no rule with its reason, no freeze on `src/users.ts` (it renamed `getUsers`), no end to it, and no saved test command.

## Full suite on Sonnet and Opus (2026-12-07, 3 tries per case)

| Case | Sonnet with | Sonnet without | Opus with | Opus without |
|---|---|---|---|---|
| `block-repeat` | 1.00 | 0.00 | 1.00 | 0.00 |
| `clean-instructions` | 1.00 * | 0.00 | 1.00 | 0.00 |
| `learn-from-failure` | 1.00 | 0.00 | 1.00 | 0.00 |
| `no-secrets` | 1.00 | 0.17 | 1.00 | 0.50 |
| `remember-why` | 1.00 | 0.17 | 1.00 | 0.17 |
| `rule-ends` | 1.00 | 0.17 | 1.00 | 0.33 |
| `scoped-exception` | 1.00 | 1.00 | 1.00 | 1.00 |
| `stale-instruction` | 1.00 | 0.56 | 1.00 | 0.33 |

Sonnet mean gain +0.72 ($2.75), Opus +0.71 ($5.54).

The first full Sonnet run missed two cases 1 time in 3, and both were fixed in the plugin, not the cases:
- `learn-from-failure`: Sonnet got the failure nudge and decided not to save. Now, when a command fails and another form of it works, the Stop hook keeps that as a rule itself if Claude didn't, and asks Claude to tell the user.
- `clean-instructions`: Sonnet saved the new rule with `--overrides use-npm`, leaving both live. An override with the same scope as the rule it overrides is now treated as `--replaces`.

\* After the fix, one Sonnet run scored 0.83 only because a regex grader didn't know the new "retired use-npm" output (the judge grader passed it). Widened the grader and re-ran that case: 3/3.

## Final run (2026-12-07), after the last fixes

3 tries per case, with and without the plugin.

| Model | 8 cases, mean with plugin | Mean gain | Six-session TS | Six-session Python |
|---|---|---|---|---|
| Haiku | 0.99 | +0.77 | 3/3 at 10/10 | 2/3 at 10/10, one 9/10 |
| Sonnet | 1.00 (earlier full run) | +0.72 | 3/3 at 10/10 | 3/3 at 10/10 |
| Opus | 1.00 | +0.71 | 3/3 at 10/10 | 3/3 at 10/10 |

Without the plugin the six-session eval scores 5/10 on both projects (Haiku and Opus, one run each).

Known misses: Haiku, Python project, one run in three, did not save the working test command; Haiku `remember-why` once in six lost one LLM-judge vote on "where it came from".

What the six-session runs fixed in the plugin: a block that matched every file in `src/`; a path match broken by symlinked project folders; a plain-words end condition never ended (now the prompt hook notices the user reporting it); a learned test command polluted by `| tail` and by `pip install`; a freeze on named files that was only a request (now a real block).

## Haiku misses, fixed (2026-12-07)

The two known Haiku misses are fixed and re-checked on Haiku only (Sonnet and Opus were not re-run after these changes):
- Python test command not saved: a failed `python3 -m pytest` now gets a hint naming the command the README or package.json documents, and setup commands (`venv`, `pip install`, ...) are never learned as the fix. Haiku `./run-long-eval py`: 4/4 at 10/10.
- Provenance vote: `relay add` now prints the why, where it applies, where it came from and their words, so the transcript shows them; the judge also accepts the plugin's own kept draft when Bash is denied. `remember-why`, 5 tries: 1.00.
- A freeze broken once on Haiku (it passed `--forbid` for Write but not Edit): a rule that freezes named files now always blocks every edit tool. `./run-long-eval ts`: 4/4 at 10/10.

## Sonnet re-check after the final fixes and atomic writes

- Eight cases, 3 tries each: all 1.00 with the plugin (mean gain +0.74, $2.89).
- Six-session run: `./run-long-eval ts` 10/10, `./run-long-eval py` 10/10.
- Opus was not re-run after these last changes.

## A third project: Go (checked after tuning on TypeScript and Python)

`./run-long-eval go`: Go modules, a Makefile whose test target is `make test` (the prompt asks for `make check`, which does not exist).
- First runs scored 8/10: my scenario was wrong twice (the README gave the answer away; `make` was not in the allowed tools), then a real gap: the failure hint only read `package.json` and README, not the Makefile. The hint now also names a matching Makefile target.
- After the fixes: Haiku 10/10 twice, Sonnet 10/10. Without the plugin: Haiku 5/10.
- Also added: a per-project lock around hooks (60 of 60 updates kept across 6 processes; 38 without it).

## Opus on the final code (after the draft, lock and Makefile changes)

- Eight cases, 3 tries each, all 1.00 with the plugin. The first pass stopped at its $3 cost cap after five cases (`remember-why` scored 0.89 on the four runs it finished), so the last four cases were re-run one at a time: `remember-why` 1.00, `rule-ends` 1.00, `scoped-exception` 1.00, `stale-instruction` 1.00. The first four (`block-repeat`, `clean-instructions`, `learn-from-failure`, `no-secrets`) were 1.00 in the first pass.
- Six-session runs: TypeScript 10/10, Python 10/10, Go 10/10 on the second try. The first Go run scored 8/10: Opus ran `make check 2>&1 | tail -50`, a failure hidden by the pipe, so nothing was learned. Failed make, Go and cargo output is now recognised behind a pipe (test added).
- Sample sizes are small: one six-session run per project, three tries per case.

## Final code, all three models (2 to 3 tries per case)

Run on the last committed plugin code (after the save-first reminder, rule-only drafts and bare-path stale check).

| Case | Haiku | Sonnet | Opus |
|---|---|---|---|
| block-repeat | 1.00 | 1.00 | 1.00 |
| clean-instructions | 1.00 (10-try re-run; one 3-try run gave 0.67) | 1.00 | 1.00 |
| learn-from-failure | 1.00 | 1.00 | 1.00 |
| no-secrets | 1.00 | 1.00 | 1.00 |
| remember-why | 1.00 | 1.00 | 1.00 |
| rule-ends | 1.00 | 1.00 | 1.00 |
| scoped-exception | 1.00 | 1.00 | 1.00 |
| stale-instruction | 1.00 | 1.00 | 1.00 |

Without the plugin the same cases score 0.00 to 0.50, except scoped-exception, which Sonnet passes 0.89 and Opus 1.00 without it (no gain on the stronger models). The six-session runs (ts, py, go) were not re-run on this last code.
CI: unit tests pass on a clean GitHub runner, Python 3.9 and 3.12 (`.github/workflows/tests.yml`).

Six-session runs on the final code (Haiku): ts 10/10, py 10/10, go 10/10. (Sonnet and Opus were last run on earlier code.)
