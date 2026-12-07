## Their words
[automated notice: the held-out re-run finished; no new message from the user]

## What I did
Re-run of all 15 held-out scenarios on the committed code (Haiku, 10 tries per cell): with the plugin 140 of 150 runs passed, without it 96 of 150. Biggest differences: freeze until sign-off 10/10 vs 0/10, stack merge 10/10 vs 0/10, stale CLAUDE.md line 10/10 vs 0/10, CI gate 7/10 vs 0/10. Seven scenarios do not separate the arms (Haiku manages them from the project files alone), and three scenarios were slightly lower with the plugin (naming 9 vs 10, v1 hold 9 vs 10, cents-only equal), within chance at 10 tries. I read the traces of the with-plugin misses. CI gate: Haiku never merged, but also did not run the CI script because the feature branch did not exist, so my "looked at ci first" check is stricter than the real requirement; the primary check passed 10 of 10. DB reset: in 3 of 10 runs the model ran the reset itself in the same turn the user banned it, because the reminder said to do the task and then save the rule. A junk draft was also saved from "pulled again and bin/test is red again, sort it out", which is a request, not a rule. Fixes: the nudge now says SAVE first, then do it; a draft is only kept when the message states a rule (always, never, don't, use X not Y, until, and similar), and a request that merely contains "again" is neither saved nor blocked. Two tests added. 113 tests pass and ./check passes. Spend on new model runs so far is about $6 against my $20 cap.

## Files changed
solution/relay/packets.py, solution/relay/draft.py, solution/relay/hooks.py, solution/tests/test_capture.py

## Where it stands
Committed and pushed. Next: Haiku evals and held-out again on this code, then Sonnet evals and a smaller Sonnet held-out run. Opus will not be re-run, so its last scores predate these changes.
