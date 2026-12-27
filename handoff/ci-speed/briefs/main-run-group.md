# Lane `lane/main-run-group-merge`: a merge that shares its push gets its verdict

Read briefs/common.md first. Files: merge/merge_main_run.py (`main_run_verdict`), its suite (find it: the test file under merge/ that covers `main_run_verdict`), and the sentence of decision no-merge-onto-red-main (the red-main check) that lists the outcomes, if it changes. Base: origin/main.

**The mistake.** GitHub's merge queue often merges several pull requests in one push of main. The push has one run, on the last of the commits. `main_run_verdict` looks for a push run of the pull request's own merge commit, finds none, and says `unknown. no push run of that commit is among the runs read of main`. hooks/ci_wake.py then wakes the session with that line. The session reads an unknown where the answer is there.
Measured 22:58 CST Dec 24, 2026: of the 46 newest merges that one page of runs covers, 13 have no push run of their own. Example: 5c30ba86e (PR 5788) and 24f84dbc3 (PR 5814) were pushed with 493b07456 (PR 5798), whose run 'checks' was green.

**What to build.**
1. When no push run of `sha` is on the page, find the run that covers it: the oldest push run of the page whose head commit holds `sha`. One REST read is enough: `compare/{sha}...{head of the newest push run}` lists the commits that came after `sha`, and the covering run is the oldest push run whose head is in that list. A list that GitHub cut (250 commits) gives unknown, never a guess.
2. The verdict is the covering run's own, as the superseded branch does it a few lines below: that branch is the model for the words and for the outcome. A green or no-verdict covering run gives an outcome that wakes nobody (read how hooks/ci_wake.py treats each outcome). Any other verdict of the covering run is the line's outcome, and the line says that the run covers several merges, so a new break may be another pull request's.
3. A covering run that is still going reads as going, so the watcher waits for it as it waits for the commit's own run. Read `watch_merge` and `wait_for` in hooks/ci_wake.py: they list the runs of the merge commit's sha. If the wait ends at the deadline because it lists only that sha, the wait needs the same covering read. In that case the reader has one home, which both use. hooks/ci_wake.py is being changed by lane/ci-watch-follows-cd (folder reading: `merge_ready_calls`, `merge_calls`, `triggers`, `main`): touch none of those functions.
4. The blame rule stays: a revert is offered only on the evidence it needs today. A covering run never names one pull request as the breaker.
5. Every failed or odd read is unknown, with its cause.

**Cases to show red, by name:** the covering run is green; it is red with a new job; it is still going, then green; two later push runs hold the commit (the oldest counts); a cut list; a failed compare read. Controls: a commit with its own push run reads as before and costs no compare read; a commit that no push run holds stays unknown.

State the added cost in the docstring: one compare read, only when the commit has no push run of its own.
