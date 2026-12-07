**Their words:**
the where does this not work section does it apply to us in anyway

**What I did:** Answered in chat, no code changes. Compared ICM's three limits with the plugin: real-time multi-agent collaboration does not apply (one-way packet at worker start); high concurrency partly applies (I grepped guard.py and stats.py: state files are written with plain write_text, no lock, no atomic replace, so parallel sessions can overwrite each other; not tested under load); complex branching does not apply. Offered a small atomic-write and lock fix and a README limit note.

**Files changed:** none (this entry only)

**Where it stands:** Waiting for them to say whether to make the concurrency fix.
