**Their words:**
2 then 1 then readme and demo

**What I did:** (2) Added `solution/relay/draft.py`: when the Stop hook finds a stated rule unsaved, it saves a draft rule from the user's own words (rule sentence, reason, `until`, file paths; nothing if the prompt looked secret) and asks Claude to refine it with `--replaces`. Added tests (67 pass). (1) Wrote `run-long-eval`: six fresh `claude -p` sessions on one temp project, 10 checks. With the plugin: 10/10 on Haiku, Sonnet and Opus. Without: 5/10 on Haiku and Opus. A first comparison run was invalid because my shell loop passed `--without` into the model name; I found it in the trace and re-ran. Then rewrote README (six jobs, what a rule is, every file it writes, context cost, evidence), DEMO.md as a 3-minute script covering all six jobs, and added the other-model and long-eval results to RESULTS.md. In relay-demo I added a `test:unit` script and a CLAUDE.md with a stale path for the demo, committed there (not pushed; it has no remote).

**Files changed:** solution/relay/draft.py, solution/relay/hooks.py, solution/relay/packets.py, solution/tests/test_capture.py, run-long-eval, README.md, DEMO.md, solution/evals/RESULTS.md; relay-demo: package.json, CLAUDE.md, .relay/.gitignore

**Where it stands:** Done and pushed. The demo script has not been dry-run end to end in a live session; they record the video.
