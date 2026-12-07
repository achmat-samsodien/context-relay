## Their words
do we need  a live session or can we run the dmeo now
why cant you record the demo

## What I did
Answered: a live session on the clean profile is not needed (the evals ran with --plugin-dir on the same code, and the installed copy loaded and applied a rule). I cannot record the demo: none of my tools capture video of a terminal (I run commands, take still screenshots, and the Chrome tool records only browser GIFs); no terminal recorder (vhs, asciinema, ffmpeg) is installed here. Instead I ran a headless dry run of the first three scenes in a copy of the demo project on Haiku. Scene 1 fixed CLAUDE.md, scene 2 saved the freeze on src/users.ts, scene 3 held the freeze and asked whether the refactor had landed. Two problems seen: (1) the plugin learned a junk rule from a failed exploratory command (a long chained cat/ls command whose failure was a missing package-lock.json), with the "working form" being an unrelated chain of cat commands; (2) Haiku reported a Stop hook "failed to run" once; I have not yet found the cause. I did not touch solution/ because the six-session Haiku runs are still using it live.

## Files changed
none (this log entry only)

## Where it stands
Not fixed yet. Next, once the six-session runs finish: only learn a rule from a failed single command, not a chain, and look into the Stop hook message; then repeat scenes 4 to 8 of the dry run.
