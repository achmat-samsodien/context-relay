## Their words
[automated notice: the Haiku and Sonnet runs finished; no new message from the user]

## What I did
Read the final runs. Haiku eight cases: all 1.00 with the plugin except clean-instructions 0.67 on one 3-try run; a 10-try re-run of that case gave 1.00 (without 0.00). Sonnet eight cases: all 1.00 with the plugin. Haiku held-out, 10 tries: 143 of 150 with the plugin, 101 of 150 without. Sonnet held-out hit the cost cap with only 1 to 2 tries per cell, so I report it as direction only. I wrote solution/evals/HELDOUT.md with the table and its limits (seven scenarios do not separate the arms; v1-hold scored lower with the plugin twice; all scenarios are mine or one helper's) and linked it from the README. Ran gitleaks: 11 history hits, all fake values in test fixtures or eval prompts (secrets fuzz test, no-secrets prompt, one capture test, one blind scenario); no real secret; generated eval reports and pycache are untracked.

## Files changed
solution/evals/HELDOUT.md, README.md

## Where it stands
Done for this step. Still open: a blind judge over kept rule files was not run; Opus not re-run on the final code; GitHub alert #1 not closed; demo video is yours to record.
