# Merge capture and CLAUDE.md work

## Their words

- (no new messages since the last entry. Workers D and E reported back.)

## What I did

- Worker E (Sonnet) reported a CLAUDE.md scan for stale references and lines that contradict or duplicate rules, injected at session start. I merged it, then ran it on real CLAUDE.md files on this machine and found false positives: placeholders, files that live in subfolders, dotted keys and hostnames. I fixed the scan to skip those and to report "moved? now at X" when exactly one file with the same parent and name exists elsewhere. Added a test.
- Worker D (Sonnet) reported:
  - decision detection
  - save-then-tell nudge
  - provenance filled from the last prompt
  - `--why` required
  - a Stop-hook safety net
  - task rules in the main session

  I merged it and resolved an import conflict in hooks.py.
- I ran two live sessions with try-plugin settings. A decision mentioned in passing was saved unprompted, with why, scope, by, said and created. Claude fixed the two flagged CLAUDE.md lines in place. The scripts rule reached the main session on a migration task.
- 60 tests pass, `./check` says "All good", and main is pushed. I removed the worker worktrees.

## Files changed

- solution/relay/{claudemd,hooks,stats,packets,cli,store}.py, solution/hooks/hooks.json, solution/skills/remember/SKILL.md, solution/tests/{test_claudemd,test_capture,test_budget,test_relay}.py

## Where it stands

Capture and CLAUDE.md work is done and verified live. Waiting for them to choose how to do the eval suite. Open idea: allow a plain-text `until` (like "auth refactor merged") that Claude asks about, since that condition can't be checked automatically.
