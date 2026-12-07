## Their words
can we fix the weak points

## What I did
Concurrency: I added a per-project lock (fcntl flock on .relay/.lock, 5 second wait then carry on) around every hook. A 6-process test keeps 60 of 60 updates; without the lock it kept 38. Generalisation: I added a Go scenario (Makefile, modules) to run-long-eval. It scored 8/10 at first; two causes were my scenario (README gave the answer away, `make` not allowed) and one was a real plugin gap: the failure hint did not read Makefiles. I fixed the hint and added a test. After that Haiku scored 10/10 twice and Sonnet 10/10; Haiku without the plugin scored 5/10. I updated README and RESULTS.md. Not fixed: the judges' unseen scenarios (I cannot test those), the rough draft fallback, and no lock on Windows. 88 tests pass and ./check passes.

## Files changed
solution/relay/store.py, hooks.py, guard.py, solution/tests/test_guard.py, test_capture.py, run-long-eval, README.md, solution/evals/RESULTS.md

## Where it stands
Done and pushed. Opus not re-run on the final code. Demo still to record.
