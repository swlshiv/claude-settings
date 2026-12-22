# The merge tool prints a timed line at the start and end of each phase

## The ruling

Coordinator, 2026-11-14 06:51 CST, folded from step `merge-tool-phase-timing`: one merge run shows where its time goes. The merge tool prints `merge: phase <name>: start` and `merge: phase <name>: done in <N> s` around each phase of `merge --confirm`. A phase that raises prints `stopped after <N> s` and the error goes on.

The phases in code (`timed_phase` in `merge/merge.py`), in order: `lock` (taking the base's merge lock), `main-run` (the base's required-check list, its merge-queue rule and its newest run), the silent-undo scan (it prints its own start and done lines), `head-checks` (reading the head's checks), `prove` (the fresh read of the base before the merge), then `enqueue-lock` on a queue base (the lock take, the queue read, the clash check and all of `enqueue_step` in `merge/merge_queue.py`: the enqueue call, the cancel of replaced runs and the lift note) or `merge-call` (the merge request). So `enqueue-lock` is longer than the lock hold; the `enqueue-lock-*` rows of `hooks/limits.json` cite the phase as it was on 2026-12-12, the lock take alone. A run's owner calls are filed under the phase running (decision `gh-api-budget`, Attribution); the early `queue_rule` read at the top of `confirm` (`queued = ...`) runs before any phase and stays `none`. So do two reads of the pull request: the one in `main` before `confirm` starts, and the re-read at the top of `confirm`. A live queue run therefore reads `none 3`, which is the right count. `debt-check` is gone (header of `merge/test_merge_phase_timing.py`, ruling R2).

Why: run `merge 3377 --confirm` ran 28 min 35 s with no progress line after a 2 s scan, and the last 11 min of the wait are unmeasured. The merge call on #3399 took 21 s. Two merges are not enough to redesign anything.

Measure over 5 merges before any redesign. This record changes no wait, no order and no verdict. A redesign of a slow phase is a new record, with its numbers.

Cost: at most two timed lines a phase and at most 10 for a run, since `enqueue-lock` and `merge-call` never both run (`ConfirmPhases` in `merge/test_merge_phase_timing.py` pins 10). It starts no thread or process and writes no file. The same suite pins the line count, the thread starts and the file count. A timing line that cannot be written (a closed pipe, as in `merge N --confirm | head -1`) is dropped, so it never stops a phase or leaves the lock held; the same suite pins that.

Measured so far: two merges, in the reason above. Unmeasured: how long each other phase takes.

Kind: process
Home: merge/merge.py
