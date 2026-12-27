# Lane `lane/stuck-queue-wake`: a queue run that one dead job holds wakes its session

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The harm.** One job that never ends holds the front of the merge queue, and every pull request behind it. No watcher says so; GitHub lets a job stand for 360 minutes. A session found each case by hand:
- Dec 25, 2026: run 51734987376 (pull request 5829), step `actions/checkout`, 28 minutes, seven pull requests behind it.
- Dec 26, 2026: run 52014966133 (pull request 5928), job 160826038100 on Windows, a `run:` step ("Session start notice suite", normally 8 to 12 minutes) from 16:06 to 16:47 CST, when its session cancelled it. Three pull requests stood behind it. The run's other 74 jobs had ended by 16:17 CST. The job's log was never uploaded, not even after the cancel (the jobs API answers BlobNotFound), so the runner itself was probably lost. bin/hang-shell runs on that runner, so it cannot stop such a step.

**The debt.** docs/debts/ci-uses-step-hang.md. Its Retire line says that a `run:` step of the same age wakes nobody. The second case shows that this is wrong: a lost runner stops the hang stop too. Rewrite the record in place (pull request 5935 sets its count to x3 at the same time: join by keeping the higher count).

**The wish.** The merge watch in hooks/ci_wake.py, which polls the run already, wakes the session once when its queue run is held by one job that looks dead. The wake names the job, its step, since when, and the two acts: cancel the run (the exact `gh api` command, which rule `run-cancel` allows then), and queue the pull request again with the merge tool's `--confirm --head <sha>`.

**When is a job "dead"?** Settle it in the plan. The session's lean: every other job of the run ended more than `HANG_SECONDS_DEFAULT` seconds ago, and the last one still stands in the same step. In five full runs of Dec 26 the longest job led the next by less than a minute, so that does not fire on a healthy run; check that on at least twenty more finished queue runs over the REST API, and give the count of false wakes. It needs no new number: the owner's ruling (Dec 13, 2026, 23:30 CST: no time caps, hang detection instead) stands, and this only wakes, it stops nothing.

**Also settle:** a session whose own entry stands behind the stuck one: does its watch see that its run is green and the queue does not move? If a cheap read tells it (the front entry's run), its wake names the front pull request, its session (the `Session:` line of the text) and the run, and says to mail that session, not to cancel. If that costs a new poll or a new process, leave it out and say so.

**Cost.** No new process, no new timer, no more than the reads that the watch makes now, plus one jobs read when only one job is unfinished. The record states it and a test proves it.

**Files.** hooks/ci_wake.py and hooks/test_ci_wake.py. Hands off hooks/stall_watch.py (lane ci-wait-right-repo edits it now).

**Records.** docs/debts/ci-uses-step-hang.md retired or rewritten by its line; decision ci-wait-reads-run-status and decision hang-stop, in place, where a sentence is false now (a lost runner is not covered by the hang stop).

**Done when:** red first: the Dec 26 shape (one `run:` step, all other jobs ended long ago) and the Dec 25 shape (a `uses:` step) each wake once, with the job, the step and both acts. Controls: two unfinished jobs wake nobody; a last job that moved to a new step within the window wakes nobody; a failed jobs read wakes nobody and says unknown in the log; a second poll wakes nobody again.

**Added 16:53 CST, from the session of pull request 5928:** it asked for the cancel at 16:42 CST and the run ended only at 16:48. A live runner ends a cancelled job within seconds and uploads its log; this one did neither, which fits a lost runner. The other reading is debt `busy-loop-hang-unseen` (a silent busy child is never stopped by the hang stop). Neither is proven. The wake must not depend on which one it was. Add this sighting to that debt in one sentence, with both readings. The session of 5928 corrects row run-cancel-gh-api-cloud in hooks/route_rows.json itself: do not touch it.
