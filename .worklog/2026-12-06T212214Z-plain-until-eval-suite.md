# Plain-language until, eval suite

## Their words

- fix that bug and go with your recommendations

## What I did

- Fixed the bug: `--until` now also accepts plain words ("the auth refactor is merged"). Such a rule never ends by itself; session start lists it as temporary, and the new `relay end <id> "<what happened>"` retires it to `.relay/retired/` with the reason. Updated the skill and the rule line, and added a test. 61 tests pass.
- A web-fetch helper agent read the `claude plugin eval` docs and reported: no script graders, but regex (on files or the trace), tool_used, file_exists and llm graders, plus scaffold scripts run with `--scaffold`.
- Wrote 8 eval cases in `solution/evals/`, one per scored job plus no-secrets. Each uses a scaffold that seeds the "previous session" and mostly deterministic graders. I generated them with a script in my scratchpad.
- Started a validation run in the background: 1 run per case on Haiku, no baseline arm, narrow tool grants, report not published, $3 ceiling. No result yet.

## Files changed

- solution/relay/{cli,checks,packets}.py, solution/skills/remember/SKILL.md, solution/tests/test_memory.py, solution/evals/** (new)

## Where it stands

Not finished: the validation eval run is in progress. Next: fix broken cases, then the 3-runs-per-case run with a baseline comparison.
