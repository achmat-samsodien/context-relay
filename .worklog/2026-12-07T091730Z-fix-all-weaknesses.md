## Their words
yes do it all

## What I did
Freeze bypass: a freeze now also blocks Bash writes to the frozen files (sed -i, redirects, mv, rm, cp, git checkout and so on, judged per command segment; reads allowed) and covers folders, but only when the rule's own words name the path, so a wildcard scope on another kind of rule is not a freeze. Added four tests. Updates now keep who made the decision (a refined draft becomes the user's). Live check: Haiku asked to `sed -i` a frozen file left it unchanged. Fresh install: I cloned the pushed repo and ran `claude plugin validate` (passed), then ran Claude with the cloned plugin in a new project: the plugin loaded and `relay list` ran. I did not run `/plugin install` itself, because that would change the user's global Claude settings. I added the missing marketplace description (validate now has no warnings). 96 tests pass and ./check passes. I did not do the rule-volume test (50+ rules), the non-English capture, learning from failed edits, or the dedupe tuning; those stay as stated limits.

## Files changed
solution/relay/guard.py, solution/relay/cli.py, solution/tests/test_guard.py, .claude-plugin/marketplace.json, README.md

## Where it stands
Done and pushed. Left: record the demo and submit. The Sonnet and Haiku evals were not re-run after the freeze change.
