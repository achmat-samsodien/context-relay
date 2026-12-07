## Their words
[automated hand-backs from the secrets, injection and volume helper agents; no new message from the user]

## What I did
I reviewed and merged the four helpers' work. Secrets: I checked the new fuzz test fails on the old code (3 of 3 fail) and passes on the new, and narrowed one prose pattern that refused an ordinary rule ("the token is refreshed hourly"); of 12 ordinary rules tried, none is now refused. Injection: rule text is flattened, capped and framed as repo notes on every injection path; I also applied the same cleaning to CLAUDE.md findings, which the helper had not covered. Volume: I fixed the real problem it found. Session start with 60 rules was about 758 tokens; it now shows the 10 newest always-rules (blocking rules first) and collapses the scoped list into counts, 373 tokens, and I removed the expected-failure marker and fixed a faulty assertion in that test. README: I kept the helper's new first screen and updated the test count and limits. 111 tests pass and ./check passes. I have not re-run the model evals since these changes.

## Files changed
README.md, solution/relay/secrets.py, guard.py, packets.py, claudemd.py, solution/tests/test_secrets_fuzz.py, test_injection.py, test_volume.py

## Where it stands
Merged and committed. Next: re-run the eval cases and the three six-session runs on one model to make sure the changes broke nothing, then the demo.
