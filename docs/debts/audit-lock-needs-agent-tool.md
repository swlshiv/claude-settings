# A session with no Agent tool stays locked by an owed audit

**What.** After a compaction the guard refuses every main-session call until an `Audit:` spawn passes. A session with no Agent or Task tool, such as an agent-less side session, cannot spawn, so the owed audit locks it and only an owner override lifts it. The hold (item 16) starts at the spawn, so it does not reach this case. Sim Manager's pick, undoable, 12:38 CST Nov 30, 2026, not an owner ruling: keep today's owed lock and file this debt.

**Where.** `hooks/guard.py` `judge` (rule `compaction-audit`, the owed branch) and `hooks/reread_check.py` `audit_pending`. Neither asks whether the session can spawn.

**Decision.** `precompact-handoff` (item 16, the audit after each compaction).

**Retire.** A session whose tools hold no Agent or Task is not held by an owed audit, or the audit has a second remedy it can run. A new case in `hooks/test_handoff_wave2.py` would show it closed: that session's Bash call after the handoff read is allowed. No such case exists yet.
