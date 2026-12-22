# No wait for checks after a push

- **What.** A session can report a push as done before its checks finish. The `merge-checks` guard rule (`hooks/guard.py`) stops only a merge. A push to an open draft PR now starts a watch, and the Stop hook (`hooks/stall_watch.py`) blocks until a check-in is set; neither makes the report wait for the checks.
- **Where.** `hooks/ci_wake.py` starts a watch on a push to an open draft PR (`draft_calls`, decision `ci-wait-reads-run-status`, "The draft watch"). The gap left: `hooks/stall_watch.py --stop` waits for a check-in to be set, and the checks may still be running. A push to a ready PR or to main starts no watch, by design, because those expect no pushes.
- **Decision.** `claude-md-shrink` (CLAUDE.md drops the prose of a rule that a guard or check enforces).
- **Retire.** A hook holds a report that names a push until the push's checks finish, or the owner accepts the gap.
