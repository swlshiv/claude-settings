# Stop asks for a call that the audit hold refuses

- **What.** While the compaction audit holds a session, the handoff nudge can still ask for a rewrite, which the guard refuses. Read from the code, not seen.
- **Where.** `hooks/swlshiv_precompaction.py` `run_nudge`. `inbox_stop` in `hooks/feedback_guard.py` and the green-unqueued, mail waiter and title asks of `hooks/stall_watch.py` already defer.
- **Decision.** `precompact-handoff`, item 21 (the audit hold).
- **Retire.** The nudge defers while `audit_held` reads held or paused, and a case in `hooks/test_precompact_handoff.py` shows it.

Seen: 2026-12-26 x2
