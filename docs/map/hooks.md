# Hooks

The hooks under `hooks/`. The pilot map covers five files here. What each hook does is on the catalog page, which is not on main: `git show origin/pages:docs/catalog.md`, or `python3 lint/hook_catalog.py` writes a local copy. Compare the page's line 3 (`Built from commit <sha>`) with `git rev-parse origin/main`; where they differ, prefer the local copy. <!-- ste-disable-line STALE001 -->

## Code files

- `hooks/_nowindow.py` — The one home of a child process start with no console window. Each wrapper is a drop-in for the `subprocess` function of the same name.
- `hooks/prose_judge.py` — Judges an edit of a prose file under a `decisions` folder, with one model call. A model error, a timeout or an odd answer lets the edit through.
  - The judge waits at most as long as the command-hook-timeout row allows for its model call. — `hooks/limits.py: COMMAND_HOOK_ROW = "command-hook-timeout"`
- `hooks/decision_watch.py` — Judges a turn's change to a decision, a guard or a settings file, though no hook row or mod runs that judgment now, and it holds `invoke_model`, the one model call of the judges.
  - A model call waits at most 120 seconds, unless the caller passes its own wait. — `MODEL_TIMEOUT = 120`
  - A model call takes its model from its row of the model table, and a call that names no row takes the decision watch row, unless the caller passes its own model. — `DECISION_WATCH_ROW = "decision watch"`
  - A judge call that times out or fails adds one shared alert to the hook's systemMessage, led by the words Judge call failed, and a judge line to its additionalContext that asks Claude to report the failure in its reply. — `JUDGE_ALERT_HEAD = "Judge call failed"`
- `hooks/guard.py` — The guard that runs before each matched tool call, and it loads its rule modules first. A load that meets a half-installed set waits and tries again.
  - The load keeps trying for 5.0 seconds, and then it fails closed. — `_LOAD_WAIT_SECONDS = 5.0`
  - The load waits 0.25 seconds between two tries. — `_LOAD_STEP_SECONDS = 0.25`
- `hooks/lease.py` — Takes, gives back, lifts and shows a named lease held in git, one ref per lease on the remote. A read that fails or runs past its time is unknown, and it refuses, never free.
  - The read waits at most 10 seconds for all its git calls together. — `READ_BUDGET_S = 10`
  - A push waits at most 30 seconds. — `PUSH_TIMEOUT_S = 30`
