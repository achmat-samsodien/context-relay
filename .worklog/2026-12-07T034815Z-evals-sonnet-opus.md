**Their words:**
run with higher models to test

what is a rule in this context, would it something we setup at the start or as we go along

**What I did:** Made `run-evals` take the model from `MODEL` (default haiku); a missing space broke the first attempt, which I fixed. Ran the suite once per case on Sonnet and on Opus. Sonnet: 7/8 with the plugin (learn-from-failure missed: no `relay add` run), mean gain +0.67, $1.07. Opus: 7.67/8 (remember-why missed `until` in one grader), mean gain +0.71, $2.27. Answered what a rule is.

**Files changed:** run-evals

**Where it stands:** Not finished: the two misses are single runs and need repeat runs or a look at the traces; not committed yet.
