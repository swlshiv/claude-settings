# An agent's Bash write to the handoff owes no read

- **What.** An agent that writes the handoff with a Bash call, such as `cp`, inside the post-compaction window sets no re-read flag, so the main session is not told to read the rewrite. The 2026-11-25 incident used `cp`.
- **Where.** `agent_rewrite` in `hooks/reread_check.py` handles Write, Edit and MultiEdit only.
- **Decision.** `precompact-handoff`, rule 3 (agent rewrite).
- **Retire.** An agent's Bash write to the handoff inside the window sets the re-read flag, and a case in `hooks/test_handoff_wave2.py` shows it. The suite passes.

Seen: 2026-11-30 x1
