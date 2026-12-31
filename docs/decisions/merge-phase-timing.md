# The merge tool prints a timed line at the start and end of each phase

## The ruling

Coordinator, 2026-11-14 06:51 CST, folded from step `merge-tool-phase-timing`: one merge run shows where its time goes. The merge tool prints `merge: phase <name>: start` and `merge: phase <name>: done in <N> s` around each phase of `merge --confirm`. A phase that raises prints `stopped after <N> s` and the error goes on.

Each step on the `confirm` path, before and after the merge, goes through `timed_phase` in `merge/merge.py`, as do four steps of `run_main` (the body of `main`) before `confirm`. The structural case `StepsArePhases` in `merge/test_merge_phase_timing.py` refuses a new step of the `confirm` path that does not; it does not scan `main` or `run_main`. Its two lists name the calls with no phase, each with its reason. A few steps stay untimed and their time is unmeasured; the `UNTIMED` list in that file names those on the scanned path. In `run_main` these stay untimed: the pull request read, the queue rules read on a pull request that reads merged, the cloud lane's owner check, the holder check, the config read (it fetches the base), the compare of a pinned check list with the base's protection, the lease give-back and the lane closes on a rerun of an already merged integration pull request, and the local reads of the clone and the merge role. Two parts keep a timer of their own: the silent-undo scan (`undo_check`), and the mutation shards of the lane lint inside `lint-check`. A step that does not run prints no line.

Owner, 16:05 CST Dec 24 2026: "thats a gap on our concept of shared helpers, please fix". The after-merge steps had taken 143 s, 366 s and 931 s that day, and nobody could tell which step was slow.

The phases, in the order a run reaches them:

- `relayed-head` (with `--head`: whether the live head is the one the yes named), `standing-refusal` (a cloud merge's standing checks), `lint-check` (the lane lint, in the cloud or under a `none` stamp), `queue-hint` (the batch hint on a ready pull request).
- `lock` (taking the base's merge lock), `main-run` (the base's required-check list, its merge-queue rule and its newest run), `open-head` (the worktree at the head), the silent-undo scan (it prints its own start and done lines), `head-checks` (reading the head's checks), `record-claim` (the claim commit, its push and, with no required check, the wait for GitHub to show the head), `prove` (the fresh read of the base before the merge).
- `enqueue-lock` on a queue base (the lock take, the queue read, the clash check and all of `enqueue_step` in `merge/merge_queue.py`: the enqueue call, the cancel of replaced runs and the lift note) or `merge-call` (the merge request). So `enqueue-lock` is longer than the lock hold; the `enqueue-lock-*` rows of `hooks/limits.json` cite the phase as it was on 2026-12-12, the lock take alone.
- `after-merge-lock` (the wait only), `local-base` (the local base's fast-forward), `install` (afterMerge), `branch-delete`, `prose-judge`, `where-else`, `pace`, `safe-sweep`.

Each judge's check (`prose-judge`, `where-else`) runs on a thread of its own, and `pace` and `safe-sweep` run while those checks wait, so these four phases' lines may interleave. Their times overlap, so the phase times no longer add up to the whole. Their report prints once, after both checks end: prose judge, then where-else (`after_lock` in `merge/merge_after_land.py`). A check reads only its plan, built under the merge lock, so the sweep removes nothing it reads.

A run's owner calls are filed under the phase running (decision `gh-api-budget`, Attribution). In a queue run `queue_hint` makes the first `queue_rule` read, so it is filed under `queue-hint`; under the stamp value `none` the hint reads nothing, and that read, at the top of `confirm` (`queued = ...`), runs before any phase and stays `none`. So do two reads of the pull request: the one in `run_main` before `confirm` starts, and the re-read at the top of `confirm`. By the code, a live queue run therefore reads `none 2`; no live run has been read since.

Why: run `merge 3377 --confirm` ran 28 min 35 s with no progress line after a 2 s scan, and the last 11 min of the wait are unmeasured. The merge call on #3399 took 21 s. Two merges are not enough to redesign anything.

Measure over 5 merges before a redesign. A redesign of a slow phase is written here, with its numbers.

Owner, 15:50 CST Dec 24 2026: "I thought we aimed to make after merge way faster, any idea why it's still so slow". Five runs before the redesign, Dec 24 and 25, in seconds. Each figure is the `done in` line that `merge N --confirm` printed on the owner's Mac for that pull request; `whole` is the command from start to end:

| Run | prose-judge | where-else | safe-sweep | install | local-base | whole |
|---|---|---|---|---|---|---|
| #5778 | 41 | 23 | 15 | 10 | 9 | 102 |
| #5804 | 16 | 16 | 11 | 8 | 5 | 59 |
| #5822 | 13 | 13 | 4 | 7 | 5 | 44 |
| #5851 | 16 | none | 12 | 18 | 11 | 69 |
| #5857 | 9 | none | 5 | 7 | 3 | 27 |

The redesign: the two checks, the pace lines and the sweep overlap, as above. No verdict or exit code changes. Two runs since, Dec 25, read the same way:

| Run | prose-judge | where-else | safe-sweep | pace | the four, start to end | the four, added | install | local-base | whole |
|---|---|---|---|---|---|---|---|---|---|
| #5890 | 53 | 21 | 10 | 2 | 53 | 86 | 12 | 12 | 114 |
| #5880 | 33 | 19 | 5 | 1 | 33 | 58 | 9 | 4 | 70 |

So the overlap saved 33 s and 25 s. The four now take as long as the slowest judge. The whole varies more with the judge's own time than with the overlap, so compare the four, not the whole.

A clock on each line of the #5880 run shows 19 s in no phase. Of these, 14 s pass before `open-head` starts: 6 s until the tool's first line, then 8 s of the untimed reads named above.

Cost: two printed lines a phase that runs, at most 38, for a direct merge that runs every phase (`ConfirmPhases` pins the 38). An enqueue and a queue-merged pull request run fewer phases. `timed_phase` starts no thread or process and writes no file. `after_lock` starts at most one thread for each judge's check that has a plan, none without one, and joins it before the return. `merge/test_merge_phase_timing.py` pins the line count, the thread starts and the file count. A timing line that cannot be written (a closed pipe, as in `merge N --confirm | head -1`) is dropped, so it never stops a phase or leaves the lock held; the same suite pins that.

Measured: two merges, in the reason above, the three after-merge totals in the owner's 16:05 line, and the seven runs in the two tables. Unmeasured: the phases the tables do not name.

Kind: process
Home: merge/merge.py
