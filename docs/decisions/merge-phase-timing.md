# The merge tool prints a timed line at the start and end of each phase

## The ruling

Coordinator, 2026-11-14 06:51 CST, folded from step `merge-tool-phase-timing`: one merge run shows where its time goes. The merge tool prints `merge: phase <name>: start` and `merge: phase <name>: done in <N> s` around each phase of `merge --confirm`. A phase that raises prints `stopped after <N> s` and the error goes on.

Each step on the `confirm` path, before and after the merge, goes through `timed_phase` in `merge/merge.py`, as do four steps of `run_main` (the body of `main`) before `confirm`. The structural case `StepsArePhases` in `merge/test_merge_phase_timing.py` refuses a new step of the `confirm` path that does not; it does not scan `main` or `run_main`. Its two lists name the calls with no phase, each with its reason. A few steps stay untimed and their time is unmeasured; the `UNTIMED` list in that file names those on the scanned path. In `run_main` these stay untimed: the pull request read, the queue rules read on a pull request that reads merged, the cloud lane's owner check, the holder check, the config read (it fetches the base), the compare of a pinned check list with the base's protection, on a rerun of an already merged integration pull request the lease give-back and the lane closes, and the local reads of the clone and the merge role. The silent-undo scan keeps its own timer in `undo_check`, the one second timer. A step that does not run prints no line.

Owner, 16:05 CST Dec 24 2026: "thats a gap on our concept of shared helpers, please fix". The after-merge steps had taken 143 s, 366 s and 931 s that day, and nobody could tell which step was slow.

The phases, in the order a run reaches them:

- `relayed-head` (with `--head`: whether the live head is the one the yes named), `standing-refusal` (a cloud merge's standing checks), `lint-check` (the lane lint, in the cloud or under a `none` stamp), `queue-hint` (the batch hint on a ready pull request).
- `lock` (taking the base's merge lock), `main-run` (the base's required-check list, its merge-queue rule and its newest run), `open-head` (the worktree at the head), the silent-undo scan (it prints its own start and done lines), `head-checks` (reading the head's checks), `record-claim` (the claim commit, its push and, with no required check, the wait for GitHub to show the head), `prove` (the fresh read of the base before the merge).
- `enqueue-lock` on a queue base (the lock take, the queue read, the clash check and all of `enqueue_step` in `merge/merge_queue.py`: the enqueue call, the cancel of replaced runs and the lift note) or `merge-call` (the merge request). So `enqueue-lock` is longer than the lock hold; the `enqueue-lock-*` rows of `hooks/limits.json` cite the phase as it was on 2026-12-12, the lock take alone.
- `after-merge-lock` (the wait only), `local-base` (the local base's fast-forward), `install` (afterMerge), `branch-delete`, `prose-judge`, `where-else`, `pace`, `safe-sweep`.

A run's owner calls are filed under the phase running (decision `gh-api-budget`, Attribution). In a queue run `queue_hint` makes the first `queue_rule` read, so it is filed under `queue-hint`; under the stamp value `none` the hint reads nothing, and that read, at the top of `confirm` (`queued = ...`), runs before any phase and stays `none`. So do two reads of the pull request: the one in `run_main` before `confirm` starts, and the re-read at the top of `confirm`. By the code, a live queue run therefore reads `none 2`; no live run has been read since.

Why: run `merge 3377 --confirm` ran 28 min 35 s with no progress line after a 2 s scan, and the last 11 min of the wait are unmeasured. The merge call on #3399 took 21 s. Two merges are not enough to redesign anything.

Measure over 5 merges before any redesign. This record changes no wait, no order and no verdict. A redesign of a slow phase is a new record, with its numbers.

Cost: two printed lines a phase that runs, at most 38 for a direct merge that claims a record, 16 for an enqueue with `--head` and 18 for a queue-merged pull request on a computer (by the code a cloud run on one may add `standing-refusal` and `lint-check`, so 22) (`ConfirmPhases` pins the 38). It starts no thread or process and writes no file. The same suite pins the line count, the thread starts and the file count. A timing line that cannot be written (a closed pipe, as in `merge N --confirm | head -1`) is dropped, so it never stops a phase or leaves the lock held; the same suite pins that.

Measured so far: two merges, in the reason above, and the three after-merge totals in the owner's line. Unmeasured: how long each phase takes.

Kind: process
Home: merge/merge.py
