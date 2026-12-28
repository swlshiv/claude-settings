# Stop asks for a call that the audit hold refuses

- **What.** While the compaction audit holds a session, the Stop asks can still ask for a call that the guard refuses: the handoff nudge asks for a rewrite, and the long-agent check-in asks for a `send_later` check-in. Seen 2026-12-27: the Stop hook asked for that check-in while the audit guard refused the call; ScheduleWakeup passed.
- **Where.** `hooks/swlshiv_precompaction.py` `run_nudge`. `inbox_stop` in `hooks/feedback_guard.py`, and the green-unqueued, mail waiter and title asks of `hooks/stall_watch.py`, already defer. The long-agent check-in (`AGENT_CHECKIN_REMEDY`, the block in `hooks/stall_watch.py` that sets `long_rows`) reads `audit_hold_agent`, which exempts only the audit agent itself, and no `audit_holds` check gates it.
- **Decision.** `precompact-handoff`, item 21 (the audit hold).
- **Retire.** The nudge defers while `audit_held` reads held or paused, and a case in `hooks/test_precompact_handoff.py` shows it. The long-agent check-in defers the same way, and a case in `hooks/test_stall_watch.py` shows a long agent's check-in is not set while the hold holds.

Seen: 2026-12-27 x3
