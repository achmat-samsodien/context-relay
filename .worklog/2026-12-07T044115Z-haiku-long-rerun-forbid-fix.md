**Their words:**
yeah do the test

any other improvements that can give us an edge over competition?

**What I did:** Re-ran the Haiku suite (3x) and the six-session eval on Haiku, Sonnet and Opus. Two misses, both read from transcripts. Haiku remember-why: chained commands were denied, the plugin kept a draft, but my graders only counted `relay add`; the Stop message now spells out what the draft kept (rule, why, paths, until) and the graders accept a kept draft. Haiku six-session: Haiku saved `--forbid 'Write "src/.*"'`, which blocked a correct src/orders.ts three times. Fixed: Edit/Write forbids now match the path or the text written, apply only inside the rule's paths, and `relay add` refuses one so broad it matches any new file. Also fixed path matching when the project path goes through a symlink (macOS /var vs /private/var). 75 tests pass. Re-ran: Haiku suite 1.00 on all 8 (+0.76); six-session 10/10 on all three models. My first commit attempt was denied by the permission check; I retried without the session attribution line, which their global instructions forbid. Answered the edge question with recommendations.

**Files changed:** solution/relay/draft.py, solution/relay/hooks.py, solution/relay/packets.py, solution/relay/guard.py, solution/relay/cli.py, solution/relay/match.py, solution/skills/remember/SKILL.md, solution/tests/test_guard.py, solution/evals/remember-why/graders/*.md, README.md

**Where it stands:** Committed. Sonnet/Opus suites not re-run after the forbid change. Edge improvements proposed, waiting for them.
