## Their words
fix rough drafts and the opus

## What I did
Drafts: I probed the draft parser on nine sentences and found five faults: only the first rule in a message was kept, a rule split at a semicolon lost its first half, filler words ("but please", "from now on") stayed in, directories like src/ were not turned into a scope, and exceptions ("scripts/ may use raw fetch") were dropped. I fixed all five in solution/relay/draft.py and hooks.py (a message can now keep up to 3 drafts) and added tests (90 pass, ./check passes). Opus: I started the Opus runs on this final code in the background (eight cases at three tries, then the TypeScript, Python and Go six-session runs). Results are not in yet.

## Files changed
solution/relay/draft.py, solution/relay/hooks.py, solution/tests/test_capture.py

## Where it stands
Drafts fix committed and pushed. Opus runs in progress; I will record them in RESULTS.md when they finish.
