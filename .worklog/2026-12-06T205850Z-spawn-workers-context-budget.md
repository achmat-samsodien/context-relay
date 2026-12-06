# Spawn workers, context budget

## Their words

- spawn sonnet workers to build 1-7 

  how are we for context how much would our skill consume? we need to keep that at a minimum too

## What I did

- Measured what the plugin adds to context today: skill listing ~52 tokens every session, skill body ~287 tokens only when invoked, session start ~128 tokens with 3 rules, scoped-file note ~60, correction nudge ~134.
- Added the new Rule fields (by, said, until, forbid) to store.py myself and committed them, so the parallel workers don't conflict on it.
- Spawned three Sonnet worker agents, each in its own git worktree with its own files and test file:
  - A: provenance, dedupe and `--replaces`, secret guard, `.relay/.gitignore`, and a context-budget test (nudge <= 75 tokens, skill <= 300, session start <= 400 with 10 rules).
  - B: rules that end when their `until` condition is met, moved to `.relay/retired/`.
  - C: blocking a rule's `forbid` pattern on the second break, and nudging after failed Bash commands.
- They are still running. I don't know yet what they built.

## Files changed

- solution/relay/store.py

## Where it stands

Not finished: waiting for the three workers. Then I'll merge their branches, run all the tests, re-run the live checks, and report.
