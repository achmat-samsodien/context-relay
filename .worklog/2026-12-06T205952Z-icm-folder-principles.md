# ICM folder principles

## Their words

- are we still using the folder Jake van Clief folder principles

## What I did

- Searched the repo: the only reference is the `store.py` docstring citing ICM ("every output is an edit surface").
- Compared the build with the principles I know: plain editable markdown, folders as the interface (`rules/`, and now `retired/`), layered loading, nothing hidden. Runtime counters are JSON and git-ignored. I told them I'm not sure of Van Clief's full list and asked for a checklist, or offered to add a short Design section to the README.
- Worker B (a Sonnet helper agent) reported it built rules that end on `until`, with 18 tests passing in its worktree. It said its worktree lacked my `store.py` fields, so a small merge conflict is expected. I haven't merged it yet.

## Files changed

- none

## Where it stands

Waiting for them on the ICM checklist or the README section, and waiting for workers A and C before I merge.
