# merge role proof quoted command

**What.** Guard rule `merge-role-proof` refuses a Bash call that only edits a file, when the text it writes quotes the ready command of the merge tool. Seen twice: the parent session of step cloud-parity on Dec 23, 2026, and 00:25 CST Dec 24, a python heredoc that rewrote a decision record. The Edit tool makes the same change with no refusal. To fix: read the heredoc of an interpreter as data in `hooks/guard_merge.py`, a red case first.

**Where.** Two checks in `hooks/guard_merge.py`, both for cloud sessions: `lane_ready_hit` (`LANE_READY_REASON`) and `role_proof_hit` (`ROLE_REASON`). `hooks/guard.py` refuses with them.

**Decision.** `session-tiers` (a session's role decides which merge acts it may run)

**Retire.** Closed when `tests/guard/s29943-lane-may-mark-ready.py` holds a case that lets through a python heredoc whose text quotes the ready command, and its cases that refuse a real ready mark still pass. The proof is a `Retire-run:` line.

Seen: 2026-12-24 x2
