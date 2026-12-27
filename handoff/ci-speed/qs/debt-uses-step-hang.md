# A hung third-party CI step holds the merge queue

- **What.** The hang stop covers `run:` steps only, so a third-party `uses:` step that hangs runs to GitHub's own 360-minute limit. In a merge queue run it also holds each pull request behind it, and no watcher says so: the CI watcher waits for the run to end. It happened on 2026-12-25: run 51734987376 (PR 5829), job "Linux: CI and lint tool suites", step `actions/checkout`, stood from 23:53 CST to 00:21 CST, with every other job done and seven pull requests behind it. A session saw it by hand, cancelled its own run and queued the pull request again.
- **Where.** `hooks/ci_wake.py`, the merge watch. It polls the run already, and a job's list of CI steps names a `uses:` step by its action (`Run actions/checkout@...`).
- **Decision.** `hang-stop` (a third-party `uses:` step has no hang stop) and `run-cancel` (a session may cancel a run whose latest finished CI step ended more than `HANG_SECONDS_DEFAULT` seconds ago). The owner ruled out a job cap and a step cap (23:30 CST Dec 13, 2026), so the close is a wake that names the stuck CI step, never a cap.
- **Retire.** `hooks/test_ci_wake.py`: a queue run whose only unfinished job stands in a `uses:` step past `HANG_SECONDS_DEFAULT` wakes the session once with the job, the step and the two acts (cancel, queue again). A `run:` step of the same age wakes nobody.

Seen: 2026-12-25 x1
