**Their words:**
Do it

Opus is overkill for now keep going stop at 80% session usage

Run the opus tests

**What I did:** Built the three edge items. (1) Every rule file now states where it applies and where it came from in words (`applies:`, `source:`). (2) Added a Python scenario to `run-long-eval` (`ts` or `py`), and ran both on Haiku, Sonnet and Opus, 3 times each. Each failure was read from transcripts and fixed in the plugin: a rule typed as a plain-words end condition is now noticed when the user reports it; a learned test command is cleaned of pipes and ignores `pip install`; a copied "plain words:" prefix and a trailing reason are stripped from `--until`; a "No module named" failure is now caught; a rule that freezes named files now becomes a real block; forbid breaks are denied from the first attempt. (3) Updated README (rule format, evidence) and RESULTS.md. When they said Opus was overkill I stopped it and ran Haiku and Sonnet; their next message asked for the Opus tests, so I ran those: Opus 1.00 on all 8 cases and 10/10 on all six six-session runs. 83 tests pass, ./check passes. I cannot see the session usage meter, so I could not stop at 80% by the number; I kept the work short instead.

**Files changed:** solution/relay/store.py, cli.py, guard.py, hooks.py, packets.py, solution/skills/remember/SKILL.md, solution/tests/test_capture.py, test_guard.py, run-long-eval, README.md, DEMO.md, solution/evals/RESULTS.md

**Where it stands:** Done and committed. Known: Haiku misses saving the test command on the Python project about 1 run in 3. Demo video still to record.
