# The CI-wait-closed notice lists other pull requests' check-ins for deletion

- **What.** The "CI wait of this turn is closed" notice asked a session to delete check-ins that waited on another, still open pull request, and named a merged pull request for them. A session that obeys it loses the only wake that would merge its open pull request. Read, not tested: `scan_ci_wait` appends each new check-in to every entry of `tracked`, so one pull request's merge lists the others' check-ins too.
- **Where.** `hooks/stall_watch.py`: `scan_ci_wait`, `cancel_line`.
- **Decision.** `ci-wait-reads-run-status` (the CI wait reads the run's status).
- **Retire.** A merge's notice lists only that pull request's check-ins, with a case that pins it in `hooks/test_stall_watch.py`.

Seen: 2026-12-19 x4
