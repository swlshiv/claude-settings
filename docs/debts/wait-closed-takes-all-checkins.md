# The CI-wait-closed notice lists other pull requests' check-ins for deletion

- **What.** The "CI wait of this turn is closed" notice asked a session to delete check-ins that waited on another, still open pull request, and named a merged pull request for them. A session that obeys it loses the only wake that would merge its open pull request. Three causes, each read from `hooks/stall_watch.py`: a numbered wait's merge rows skipped the check-in's text test, so a merge of PR N listed every check-in of the wait (`owed` in `scan_ci_wait`); a PR that `pr_state` read merged listed the whole held set with no text test (the `live` branch); and every `bin/merge --confirm` counted as a merge, so an enqueue ("merge: enqueued, not merged.") listed check-ins too. Fixed by `checkin_waits_on` (one text test, both paths) and by reading the merge result for the enqueue sentence. Open: the notice that named PR 4608 after 4608 had merged has no known cause. The `live` branch is not reset at a turn start, so a wait left open on a PR merged by hand prints its line again at each later Stop until a CronDelete of the id (a ScheduleWakeup has no id); that may be it, and it is unconfirmed.
- **Where.** `hooks/stall_watch.py`: `scan_ci_wait`, `checkin_waits_on`, `cancel_line`.
- **Decision.** `ci-wait-reads-run-status` (the CI wait reads the run's status).
- **Retire.** The cases CI123, CI124 and CI125 in `hooks/test_stall_watch_stop.py` pass on a green run, and the 4608 notice is explained, or shown to come from none of the three causes.

Seen: 2026-12-19 x4
