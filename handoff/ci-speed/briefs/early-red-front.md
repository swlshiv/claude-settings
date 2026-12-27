# Lane `lane/early-red-front`: a queue entry that is already red leaves when it becomes the front

Read common.md in this folder for the repo, the commit form and the report. Its child-repo part and its list of ids do not apply here.

**Base:** `git fetch origin main lane/early-red-all`, then branch from the head of `origin/lane/early-red-all` (pull request 5951, reviewed, not merged yet). It holds the poster `actions/ci-done-comment/early_red.py`, which this lane reuses. Keep its commits. The review reads only `origin/lane/early-red-all...<head>`.

**The gap.** A failing job posts the required check red only when its entry is at the front of the merge queue at that moment. An entry that goes red behind others posts nothing. When the entries ahead merge, it becomes the front and keeps the queue waiting until its whole run ends. Measured over red queue runs from Dec 22 to 13:40 CST Dec 26, 2026: a post at that moment saves 136 minutes over 24 runs. Decision run-cancel holds the figure and says "Not built".

**The build: act 5 of early-exit-plan.md in this folder**, with its table "Red first, front later". In `.github/scripts/cancel_closed_pr_runs.py`, after the cancel part: among the live queue branches, find the one whose base commit is on main. If its run is unfinished and a job that the required check needs has failed in the current attempt, post through the poster. `cancel-on-close.yml` gets `checks: write`.

**Must stay true:**
- The poster can post `failure` and nothing else. Use the one poster; no second one.
- No post for: a front with no failed needed job; a front run that is completed; a red entry that is not the front; a failed job outside `needs`; a cancelled or skipped job; a red first attempt whose second attempt is clean; a failed read. Each of these is a case.
- `needs` is read from the workflow (`needs_of` in lint/all_jobs_passed_rules.py, or what it reads), never copied.
- A failed read or post here never changes what the cancel part does, nor its exit code.
- A merge ahead deletes a queue branch, and that delete starts this workflow. Say how many API calls one delete adds, and keep them few: the run list and the branch reads are made already. Many deletes at once must not post twice for one group head.
- No timer, no waiting step, no new job, no log file.
- `cancel-on-close.yml` may run from a checkout of another ref: check that it reaches `early_red.py` there, and that `REQUIRED_CHECK` still has its one home.
- Its job already meets the hang stop and the permission pins of `lint/test_cancel_on_close.py`; move only the pin that this ruling changes.

**Ruling:** the owner's words of 01:28 CST Dec 24, 2026 in decision run-cancel ("at its first failed job") cover it. No new grant is needed.

**Records:** rewrite in place the "Not built" bullet of decision run-cancel, with the measured figure kept, and the cost per delete. Rewrite its line in decision ci-wait-reads-run-status only when it becomes false. Skill ci-hygiene: change it only where a sentence becomes false.
