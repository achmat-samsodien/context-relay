## Their words
i got a alert for leaked secrets from github

## What I did
I listed the repo's secret scanning alerts with the samsodien token (read only). There is one open alert: a Google API Key, found in commit 8937d41, file solution/tests/test_secrets_fuzz.py line 19. That is the invented placeholder I wrote for the secrets test; it is not a real key, and no real credential was in that commit. The current files no longer contain it (fixed in 41b9dbe), but the old commit still does. I did not close the alert or change any repo setting, and did not rewrite history.

## Files changed
none

## Where it stands
Waiting on the user: whether to close the alert as a false positive (used in tests).
