# The CI-wait-closed notice lists or drops the wrong check-ins

- **What.** The "CI wait of this turn is closed" notice can still list a check-in that waits on an open pull request, which loses its only wake, or drop one that could be deleted. Each case below is unfixed.
- **Listed, though it may still be needed.** A PR written as "PRs 1111", "PR: 1111" or a bare "1111" reads as no PR, so "PR 4217 and 1111" is listed on a merge of 4217. A check-in that names no PR is listed on every numbered-wait merge (stall check-ins too). On a wait with no number, `names_pr` reads a bare number in the input JSON as the merged PR, so a cron field or a `ScheduleWakeup` delay such as 270 counts. A bare `gh pr merge` counts as a merge of the numbered wait's PR, though the current branch may be another's. The cloud `AUTO_MERGE_LINE` (`merge/merge.py`) merges nothing but counts as a merge (cloud sessions stay out of merges, so the reach is low).
- **Dropped, so it fires later.** After a bare `gh pr merge`, a check-in that names the PR that really merged is not listed. A check-in that names two PRs both merged by hand, or one merged before this session, is not listed. "CI4217 and PR 1111" is not listed on a merge of 4217 (decided: a letter-glued number does not name a PR, low harm).
- **No check-in asked.** A queued or backgrounded merge closes its PR's wait, so the Stop asks for no check-in for it.
- **Tests and comments.** CI126 does not pin that "PR-1111" or "PR_1111" alone is dropped on a merge of 4217. The CI125 comment "counts as a merge whatever its result says" is stale. Comments in `bin/verdict`, CI125 and `EnqueueLine` cite the old home of `QUEUED_LINE`.
- **Where.** `hooks/stall_watch.py`: `scan_ci_wait`, `checkin_waits_on`, `cancel_line`.
- **Decision.** `ci-wait-reads-run-status` (the CI wait reads the run's status).
- **Retire.** A green case in `hooks/test_stall_watch_stop.py` pins each listed, dropped and no-check-in case above as fixed or as decided.

Seen: 2026-12-19 x4
