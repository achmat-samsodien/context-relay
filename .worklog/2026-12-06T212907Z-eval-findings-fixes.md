# Eval findings and fixes

## Their words

- (no new messages since the last entry)

## What I did

- First validation run (1 try per case, Haiku): 3 of 8 cases passed. From traces kept with `--keep-temp` I found the root cause: inside the eval harness `relay` wasn't on PATH ("command not found"), so no rule could be saved. Fixed by having SessionStart append the plugin's `bin/` to PATH via `$CLAUDE_ENV_FILE`, with a full-path note as a fallback. Added tests.
- Fixed two wrong graders. block-repeat now passes if npm never ran. scoped-exception ignores `api()` mentioned in comments.
- Second run: 6 of 8 passed. Traces showed:
  - Claude put "until …" inside the rule text. `relay add` now splits it into the `until` field and prints `[until: …]`.
  - A piped `npm test | tail` exits 0, so the failure hook never fired. Added a PostToolUse check for clear failure markers in Bash output.
  - My fixture wrote invalid JSON. Fixed it.
- A safety check blocked my glob `rm` of the eval folders. I didn't retry it and removed only two specific stale grader files by exact path.
- 65 tests pass. Committed. Started the scored run: 3 tries per case with a no-plugin baseline, Haiku, $3 ceiling, report not published.

## Files changed

- solution/relay/{hooks,cli}.py, solution/hooks/hooks.json, solution/tests/{test_relay,test_capture}.py, solution/evals/**, .gitignore

## Where it stands

Not finished: the scored eval run is in progress.
