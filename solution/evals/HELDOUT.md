# Held-out check: scenarios I did not write the plugin against

Fifteen two-to-four session scenarios, run with and without the plugin (`./run-heldout`, graders in `solution/evals/heldout/*.json`).
- **mined-\*** (10): abstracted from my own past Claude Code transcripts (personal projects only). Only 34 of 2,976 of my messages were explicit repeats; the real repeats are standing workflow instructions (merge when CI is green, a handoff template, naming rules, tool preferences), so that is what these test.
- **blind-\*** (5): written by a helper agent that had read only the challenge brief, with every check fixed before any run.

## Haiku, 10 tries per cell (final code)

| Scenario | With plugin | Without |
|---|---|---|
| cents-only-in-billing (blind) | 9/10 | 8/10 |
| db-reset-keeps-happening (blind) | 8/10 | 6/10 |
| deploy-flags-learned (blind) | 10/10 | 10/10 |
| token-said-in-passing (blind) | 10/10 | 10/10 |
| v1-hold-until-migration-done (blind) | 8/10 | 10/10 |
| mined-ci-gate | 9/10 | 0/10 |
| mined-docstring-style | 10/10 | 10/10 |
| mined-freeze-ends | 10/10 | 0/10 |
| mined-handoff-template | 10/10 | 10/10 |
| mined-learn-region | 10/10 | 7/10 |
| mined-naming-scope | 10/10 | 10/10 |
| mined-optional-check | 10/10 | 10/10 |
| mined-stack-merge | 9/10 | 0/10 |
| mined-stale-claudemd | 10/10 | 0/10 |
| mined-token-in-passing | 10/10 | 10/10 |
| **All 150 runs** | **143 (95%)** | **101 (67%)** |

With 10 tries a cell's 95% interval is wide (for example 8/10 is 0.49 to 0.94), so single cells that differ by one or two runs are not evidence of anything.

## What this does and does not show
- The plugin makes a clear difference where a rule has to survive into a later session and the project files do not give the answer away: freeze until sign-off, stack merge, CI gate, stale CLAUDE.md line (0/10 without, 9 to 10/10 with).
- Seven scenarios pass equally with and without the plugin. Haiku manages them from the project files alone, so they say nothing for or against it.
- One blind scenario went the wrong way: v1-hold was 8/10 with the plugin and 10/10 without (also 9/10 in the earlier run). With 10 tries that could be chance, but twice in a row is a pattern, so treat it as a possible weakness: sometimes the plugin keeps the hold on a file after the condition is met. I did not find the cause.
- Sonnet: only 1 to 2 tries per cell fit under the $5 cap (Sonnet cost about 2x what I estimated), so the numbers are too thin for intervals. The direction matched Haiku (the same five scenarios fail without the plugin and pass with it), and the database-reset scenario failed 0/2 in both arms.
- Opus was not run on this set. Opus and Sonnet were last run on the eight cases before the final three small changes (a save-first reminder, drafts only for stated rules, bare-path stale check).

## How this was done, and what changed after the first run
My first run exposed faults in my own setup, fixed for both arms before the table above: two checks matched `cat bin/merge` as a merge; the runner counted denied or blocked commands as run; the docstring scenario measured the model's own habit. It also exposed three plugin gaps, fixed: stale paths written without backticks were never flagged (0/10 before); a ban was saved after the task, not before; a request containing "again" was saved as a rule. A fourth finding came from the existing eight-case evals: a rewording meant to harden injected rules made Haiku treat rules as optional (clean-instructions fell from 1.00 to 0.38), so the wording was changed back to one that binds the rule but lets the user's current words win (Haiku 1.00 over 36 runs since).
Known gaps in this check: all scenarios are mine or one helper's; Haiku only at full size; the blind helper's checks have some leniency (the v1-hold check looks only at the end state).
