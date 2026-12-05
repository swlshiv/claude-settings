# A timed-out model call can wait on Windows with no bound

**What.** On Windows, after a model call times out, its wait can run with no bound if an orphan child still holds the call's pipe. The hook then ends at the app's 600 s cut with no verdict and no judge-call line. No run has shown it yet, so the rate is unmeasured.

**Where.** `hooks/decision_watch.py` `_run_model` (line 787) calls `_nowindow.run` without `tree=True`. Only the tree path bounds the reap, to `TREE_REAP` (5 s, `hooks/_nowindow.py` line 77): `run` (lines 68-74) takes that path only when `tree=True`.

**Decision.** `outsider-fixed-numbers`, section Judge limits. It names the hold of a stuck judge call up to the row's limit, not this reap.

**Why a debt.** Windows is the daily machine, and a judge call runs on every Stop, so a timeout is likely in normal work. The gap is the one F11 of the PR 4326 round 1 review names, so it stays in this record and gets no second one.

**Retire.** Retired when `_run_model` passes `tree=True` and a timed-out call's wait is bounded, as `hooks/test_decision_watch.py` shows.
