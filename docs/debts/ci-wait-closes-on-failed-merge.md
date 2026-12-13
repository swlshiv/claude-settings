# A failed merge call still closes the CI wait

- **What.** `scan_ci_wait` closes a CI wait when a merge or close call is made, before its result is read. A merge that then fails (a refusal, a red check, a conflict) leaves the PR open with its wait closed, so the Stop no longer asks for a check-in. Claude hits this in normal work: a `bin/merge N --confirm` that the merge tool refuses.
- **Where.** `scan_ci_wait` in `hooks/stall_watch.py`: the `merge`, `mergeany` and `undo` branch sets `wait` to None at call time, and the later `failed` event only drops the cancel row.
- **Decision.** `ci-wait-reads-run-status` (the CI wait: a merge or close that names the waited PR closes it).
- **Retire.** A case in `hooks/test_stall_watch_stop.py` shows a merge call whose result is an error leaves the wait open, so the Stop still blocks.
- **Reported.** 2026-11-29 (lane `ciw-part2`, round 1 finding F2, pre-existing).
