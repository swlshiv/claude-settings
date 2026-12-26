# A hung third-party CI step holds the merge queue

**What.** The hang stop covers `run:` steps only. A third-party `uses:` step that hangs runs to GitHub's 360-minute job limit. In a merge queue run it also holds each pull request behind it, and no watcher says so: the CI watcher waits for the run to end. On 2026-12-25 the stuck run (id 51734987376, pull request 5829) stood from 23:53 CST to 00:21 CST. Its job "Linux: CI and lint tool suites" sat in step `actions/checkout`. Every other job was done, and seven pull requests stood behind it. A session found it by hand, cancelled its own run, and queued the pull request again.

**Where.** `hooks/ci_wake.py`, the merge watch. It already polls the run. A job's step list names a `uses:` step by its action, such as `Run actions/checkout@...`.

**Decision.** `hang-stop` says a third-party `uses:` step has no hang stop. `run-cancel` says a session may cancel its own run when a job in progress finished its latest CI step more than `HANG_SECONDS_DEFAULT` seconds before the cancel, and the run is not on the default branch. Ruling: owner, 2026-12-13 23:30 CST: remove all time caps, and use hang detection on every CI item instead. So the close is a wake that names the stuck CI step and the two acts (cancel, queue again), never a cap.

**Retire.** Close when `hooks/test_ci_wake.py` holds a case where a queue run's only unfinished job stands in a `uses:` step past `HANG_SECONDS_DEFAULT`: the watch wakes the session once, with the job, the step and the two acts. A `run:` step of the same age wakes nobody.

Seen: 2026-12-25 x1
