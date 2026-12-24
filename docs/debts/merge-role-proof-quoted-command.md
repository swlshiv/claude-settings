# merge role proof quoted command

**What.** Guard rule `merge-role-proof` refuses a Bash call that only edits a file, when the text it writes quotes the ready command of the merge tool. Seen twice: the parent session of step cloud-parity on Dec 23, 2026, and 00:25 CST Dec 24, a python heredoc that rewrote a decision record. The Edit tool makes the same change with no refusal. To fix: read the heredoc of an interpreter as data in `hooks/guard_merge.py`, a red case first.

**Where.** `LANE_READY_REASON` in `hooks/guard_merge.py`, and the check that refuses with it in `hooks/guard.py`.

**Decision.** `session-tiers`

**Retire.** Closed when a case in `tests/guard/s13410-local-role.py` passes a python heredoc whose text quotes the ready command, and the same file still refuses a real ready mark on another pull request.

Seen: 2026-12-24 x2
