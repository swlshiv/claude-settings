# Lane `lane/main-run-group-merge`, fixes of review round 1 (FAIL at b8e5693d025499b16fcd0dc3e53eda064ce1a100)

Read briefs/common.md and briefs/main-run-group.md first. Where this file and that one differ, this one holds. Fix these.

1. **F1 and F2, block. One rule for which runs of a push are judged.** A push to main starts several workflows (`checks`, `branch-sweep`, and `pages`, which `merge.ignoreChecks` names). `main_run_verdict` judges one run: the one with the highest id for a commit's own push, the one with the lowest id for a covering push. Read by REST at 00:07 CST Dec 25, 2026: on 3 of the newest 34 pushes to main the judged run is `branch-sweep`, so a red `checks` run reads green, today, on main. Fix for both ways in: find the push head (the commit's own, else the covering one), then judge every run of that head whose name is not ignored, each against the run before it of the same workflow. The verdict is the worst of them: a new break, first red, did not clear, unknown, or one that is still going never hides behind another workflow's green. The line names the run that decided. The rule on "no push run from before" applies per workflow. State the order of outcomes once, in the docstring.
   Red cases: `checks` red and the sweep green, with the sweep's id higher, then lower, for a commit's own push and for a covered commit; the sweep still going while `checks` is green; the sweep red while `checks` is green.
2. **F6. A covered green wakes.** The owner ruled that a green main run wakes the session that merged (2026-12-19 15:06 CST, "approved"; decision ci-wait-reads-run-status, "The merge watch"). My first brief said the opposite for a covered merge, and that part is void. A covered commit takes the covering push's own outcome: green reads green and wakes, with the words that the run covers several merges. `superseded` stays for what it means today.
3. **F3. The head merge of a shared push** is still named as the breaker. When the push held several merges (the run before it is not on the commit's first parent), name each of them as a candidate and none as the breaker, and offer no revert of one.
4. **F4.** Confirm that the chosen head holds the commit: the commit is on main's first-parent line in the compare list, else unknown.
5. **F5.** A revert that shares its push: read the revert line from the messages of the compare list too, so that "did not clear" is not lost. When that needs more than the one compare read, say so and leave it as a note.
6. **F7.** The `--main-run` help names the compare read in its cost.
7. `no_run_can_start` in hooks/ci_wake.py reads the merge commit's own files. When they start no run but the push shares one that does, the watch must still wake. Check it, and add the case if it is silent.

The records that state the rule: decision no-merge-onto-red-main ("Main's run verdict for a merge") and ci-wait-reads-run-status ("The merge watch"). Rewrite in place, no history.

Contract: hooks/ci_wake.py is also changed by lane/ci-watch-follows-cd (`placed_segments`, `merge_ready_calls`, `merge_calls`, `triggers`, `_split_line`, `_merge_words`, `main`). Touch none of those.
