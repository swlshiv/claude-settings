# The Stop hook does not see a background push

- **What.** `hooks/ci_wake.py` watches a `git push` with `run_in_background` to an open draft PR, but the Stop hook does not see it, since its result holds no pushed head. The forms the decision lists under "Not watched" for a background push, and a push to a ready PR, get no watch, so an earlier cover can stay in place and nothing asks for a check-in. Seen: PR 5098 at 70820e6c86, pushed in the background 2026-12-19 18:31 CST; its green run (19:04 CST) woke nobody. Modelling it in the Stop hook was tried and dropped (PR 5106, fix check at 81e32834ac): the transcript does not show which head a background push moved. Option: a GitHub Action comment on a green run, as in debt `ci-wake-dies-on-restart`.
- **Where.** `hooks/ci_wake.py` (draft watch), `hooks/stall_watch.py --stop`.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Each background push either wakes the session on its run, or leaves the Stop asking for a check-in. No runnable test file exists yet: `hooks/test_ci_wake_background_push.py`.

Seen: 2026-12-19 x1
