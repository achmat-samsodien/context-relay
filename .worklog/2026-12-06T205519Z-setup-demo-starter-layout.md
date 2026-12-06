# Setup, demo project, starter kit layout

## Their words

- [pasted: task brief for Context Relay, 5 steps: clone bundle and push, run tests and validate, create relay-demo with 3 rules, live-test five features, write DEMO.md; about 15 lines]
- theres 2 zip files here
- use achmat-samsodien key to work here its not fbeta work
- go
- add icon and work through steps
- fix the lstrip bug
- [pasted: submission form fields: project name, summary, description, repo link, demo video, ./check, network; 7 lines]
- this is needed for submission
- https://github.com/proxify-hackathons/never-say-it-twice-starter
- its here in starter kit copy the relevant files
- [pasted: challenge brief: six core jobs, how it's scored, what to submit; about 15 lines]
- full brief we have to nail

## What I did

- Cloned the git bundle, checked out `main` (the bundle's HEAD pointed at a missing branch), set `origin` to the person's GitHub repo, and pushed with their `achmat-samsodien` gh token. The first push failed with a 403 under another account.
- Ran the 12 unit tests and `claude plugin validate`: both passed. Generated a 512px icon with the Python stdlib to clear the ICON_MISSING warning.
- Built `relay-demo` (a tiny TypeScript app, kept outside this repo) and seeded three rules with `relay add`. Ran headless `claude -p --debug=hooks` against a copy and confirmed all five features live: session-start rules, a scoped rule before editing scripts/, the subagent handoff, the stale flag after renaming api() to http(), and `relay stats`.
- Wrote DEMO.md, a 60-second demo script.
- Fixed `lstrip("./")`, which stripped every leading dot from globs and paths, to `removeprefix("./")`, and added a test that fails on the old code.
- Drafted answers for the submission form.
- Copied the starter kit's `check`, `try-plugin`, `CLAUDE.md`, `.claude/settings.json` and `.worklog/README.md`, added `.claude-plugin/marketplace.json`, and moved the plugin into `solution/` with `git mv`. Updated README (install line, what it writes where) and DEMO.md (try-plugin, new paths). `./check`: no FAIL.

## Files changed

- solution/** (moved from the repo root), solution/.claude-plugin/icon.png, solution/relay/checks.py, solution/relay/match.py, solution/tests/test_relay.py
- .claude-plugin/marketplace.json, .claude/settings.json, .worklog/README.md, CLAUDE.md, check, try-plugin, README.md, DEMO.md

## Where it stands

Not finished. The layout matches the starter kit and `./check` passes. Measured against the six scored jobs, there are gaps (who said a rule, rules that end on a condition, learning from failures, de-duplicating rules, blocking repeated breaks, refusing secrets). I've proposed a plan and am waiting for them to approve it.
