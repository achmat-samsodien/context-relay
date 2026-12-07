**Their words:**
How do we fix the misses

**What I did:** Read the transcripts of both misses. (1) Python test command not saved: Haiku never found a working form and the plugin learned `python3 -m venv ...` as the fix. Now setup commands (venv, pip, install) are never learned as a fix, and a failed test/build/lint command gets a hint naming what package.json or the README documents. (2) Provenance judge vote: the transcript never showed who/when/why, and the criterion demanded a successful `relay add` even when Bash was denied and the plugin kept a draft. `relay add` now prints why, applies, source and their words; the criterion accepts a kept draft. (3) A new miss showed up in a re-run: Haiku passed `--forbid` for Write and Edit, only the last was kept, so Edit was not blocked. A rule that freezes named files now always gets the full block. Added tests (85 pass). Re-ran Haiku only: remember-why 5 tries 1.00; six-session 4/4 on TypeScript and 4/4 on Python at 10/10.

**Files changed:** solution/relay/guard.py, solution/relay/cli.py, solution/tests/test_capture.py, solution/tests/test_guard.py, solution/evals/remember-why/graders/provenance.md, solution/evals/RESULTS.md, README.md

**Where it stands:** Done. Sonnet and Opus not re-run after these changes.
