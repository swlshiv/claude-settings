# Lane `lane/dropped-start-false`: the dropped-start alarm stays silent while a run is going

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The fault.** actions/ci-alarm/dropped.sh, input `dropped-start: 'true'`. It comments "GitHub may have dropped the pull request event" on a ready pull request whose head has no real `all-jobs-passed` check run five minutes after the last update. GitHub makes that check run only when the jobs before it end. So on any run over five minutes the alarm is false. Found by banchi's cloud session (mail ab542e75eca5, 16:57 CST Dec 26, 2026), which read a live queue head: 0 such check runs with 7 jobs in progress. banchi's own copy of the fault (.github/workflows/dropped-start-alarm.yml) is mended there in pull request 1388: read it over `gh api` for the form that worked, and use one form in both.

**The harm of a false alarm:** its remedy tells the session to return the pull request to draft and mark it ready again, which throws the running CI away.
**The harm to keep stopping:** a dropped event, after which no run ever starts and nobody is told.

**The wish.** First ask for a run of the head that is not completed; then read the check runs, in that order, so that a run that ends between the two reads is still seen. Any run of the head that is queued, waiting or in progress means that the event was not dropped. A run that completed with no real check run (all skipped) reads as today.

**What the plan must settle.**
- Which workflow? The action serves any repo: `actions/runs?head_sha=<sha>&event=pull_request` over all workflows, or only the workflow that holds the check? Another workflow's run on the same head (a body check, a page build) must not hide a dropped event of the real one. How does the action know which workflow holds the check, with no new input that a repo must set? Weigh the last run of the default branch that holds the check, the check's own suite, a list of the repo's workflows.
- A run that waits for approval, or sits in a full queue for an hour: not dropped.
- Which repos use the input today (search the child clones and this repo)?
- The number 300 is not yours to change.

**Files.** actions/ci-alarm/dropped.sh, actions/ci-alarm/test_action.sh, its action.yml text. The number of reads per open pull request stands in the header: keep it true.

**Records.** decision opt-in-ci-templates-composite and skill ci-hygiene, in place, where a sentence is false after the fix.

**Done when:** red first: a head with a run in progress and no check run gets no comment. Controls: no run at all gets the comment once; only another workflow's run gets the comment; a completed run whose jobs were all skipped keeps today's answer; a failed runs read says unknown and posts nothing; a run that ends between the two reads gets no comment.
