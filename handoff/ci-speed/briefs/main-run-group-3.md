# Lane `lane/main-run-group-merge`, fix pass after the fix check at f436331ac6

Read briefs/common.md, main-run-group.md and main-run-group-2.md first. The fix check passed at f436331ac6f9df95bb072ec01be509b767a2d45f with four small findings. F9 was then checked live and is real, so all four are fixed here, before the pull request opens. Keep the lane's commits.

**F9, the merge watch stops waiting too early (hooks/ci_wake.py `wait_for`).** With `push=True` it counts runs of every event. On a base with a merge queue, the merge commit always lists its own `merge_group` run: commit 5c30ba86e8 lists run 51725732571, event `merge_group`, completed, and no push run (REST read, 00:37 CST Dec 25, 2026). So:
- `runs` is never empty, and `cover()` is never asked;
- `push_done` is true at once, because the queue run has completed, so the wait ends before any push run of main shows. The verdict then reads "unknown, no push run", and any unknown that is not "still going" wakes the session at once.
Fix: with `push=True`, only a run of event `push` counts, in the list, in `push_done` and in the re-list. Take the event names from the reader that the merge tool uses for its runs read (events.json), not from a new literal, if that is the same question: look at what `main_run_verdict` counts as a run of the push, and count the same.
Cases: a merge commit that lists a completed `merge_group` run and no push run waits, then asks `cover()` from the second list on, then wakes with the covering push's verdict; a merge commit that lists a completed `merge_group` run while its own push run shows only at the third list waits for that push run and wakes with its verdict, never with unknown; a merge commit with both, the push run still going, waits. Build the fixture as the live commit lists it.
Then the two sentences "A merge commit that shares its push lists no run" (decision `ci-wait-reads-run-status`) and "a merge commit that lists no run" (the ci_wake.py docstring) say "no push run".

**F8, a branch commit can make a covered merge read as a revert (merge/merge_main_run.py `push_messages`).** It follows every parent, so it also reads the branch commits of each later pull request in the push. A branch commit that says `This reverts commit <x>` (a lane that reverts its own work) sets `revert` while main is red. Read a revert line only from the first-parent commits of the push, or only when the reverted commit is on main before the push: take the one that holds for a merge commit whose own message carries the revert line, for a squash, and for a revert pull request merged with its branch commit. Say in the docstring which one and why. One red case, one control.

**F10, a first red ends the watch while another workflow of the push still runs (`RUN_WORST`).** The line then says nothing about the run that still goes, so a new break there wakes nobody. Add to the line: `run N of this push is still going`, when one is. One case.

**F11, a later separate push reads as a shared push (`covering_run`).** When a commit's own push started no run, the first later push that holds it is taken, and the line says the run "covers several merges, this one among them". Word it as the first push run that holds the commit. Re-point the cases that hold the old words.

Not in this pass: a second compare read for a revert inside an own push (note revert-inside-own-push-unread).

The suite hooks/test_ci_wake.py runs only whole on this branch, and the guard refuses it to an agent. The parent session runs it on the built head. Say in the report which of its cases you expect to change.
