# Stop asks for a call that the audit hold refuses

- **What.** While the compaction audit holds a session, a Stop hook can still ask for a write or a merge, which the guard refuses, so the ask can repeat each turn. Seen 2026-12-25: the green-unqueued ask (`merge N --confirm`) and the mail waiter ask (a background `mail wait`) looped. Seen 2026-12-26: the mail waiter ask and the cloud busy-title rename, in one Stop. Read from the code, not seen: the handoff nudge's rewrite.
- **Where.** `hooks/stall_watch.py` `other_checks`; `hooks/swlshiv_precompaction.py` `run_nudge`. `inbox_stop` in `hooks/feedback_guard.py` already defers.
- **Decision.** `precompact-handoff`, item 21 (the audit hold).
- **Retire.** Each such Stop ask defers while `audit_held` reads held, and a case in `hooks/test_stall_watch_stop.py` shows it.

Seen: 2026-12-26 x2
