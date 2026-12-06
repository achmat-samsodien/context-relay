# Spawn capture, CLAUDE.md and eval workers

## Their words

- go with your recommendations and yes let it edit claude for stale references

## What I did

- Pushed main, so new worktrees start from the latest commit, and removed the three merged worker worktrees and branches.
- Spawned three Sonnet worker agents in separate worktrees:
  - D: detect decisions as well as corrections, save-then-tell, provenance filled automatically from the last prompt (redacted), `--why` required, a Stop-hook safety net, task-scoped rules shown in the main session.
  - E: flag stale references in CLAUDE.md and lines that contradict or duplicate our rules at session start, so Claude edits the line in place (the person approved editing CLAUDE.md).
  - F: a `claude plugin eval` suite with 8 cases covering the six jobs plus no-secrets, run once to validate it.
- They are still running. I don't know their results yet.

## Files changed

- none (yet)

## Where it stands

Not finished: waiting for workers D, E and F. Then I'll merge, run the tests and the eval suite, and report.
