# Lane `lane/early-red-all`: each queue job can end a red queue run early

Read common.md in this folder for the repo, the commit form and the report. Its child-repo part and its list of ids do not apply here.

**The plan** is early-exit-plan.md in this folder, acts 2, 3, 4 and 6. Act 1 (the proof) is the parent session's, and must have passed: its result stands at the end of this brief. Act 5 is a later pull request.

**The refuter's changes, which bind:**
- Act 3 comes with one proof on Windows: 23 of the needed jobs run there, and class `QueueRed` of actions/ci-done-comment/test_comment.py skips on Windows. Cover the poster on Windows with a case that runs there (the poster is Python, so the case needs no bash).
- Act 6 also rewrites two stale texts: actions/ci-done-comment/action.yml ("A trial on eight jobs of claude-settings; ... not proven yet") and the comment in .github/workflows/checks.yml ("checks: write, on these eight shards only").
- "Done when" holds the suites only. Natural drops are a later reading by the parent session.

**Measured gain** (scratchpad qs/front.py, red queue runs from Dec 22 to 13:40 CST Dec 26, 2026): 129 red runs, 49 of them reached the front of the queue before they ended. A post at each red that ends at the front saves 261 minutes over 21 runs. A post at the moment a red entry becomes the front (act 5) adds 136 minutes over 24 runs. Put both in decision run-cancel, with the dates.

**Must stay true:**
- The poster can post `failure` and nothing else.
- An entry behind others posts nothing. A cancelled or skipped job posts nothing. A failed read or post warns, and the job stays red.
- No other repo changes: the input stays off by default.
- A job opts in exactly when the rollup needs it and it ends with the wake step. The test reads that from the workflow (`needs_of` in lint/all_jobs_passed_rules.py), with no copied list and no count.
- `checks: write` goes to those jobs only.

**Prior commits and rulings:** decision run-cancel (the owner's words of 01:28 CST Dec 24, 2026, cover "its first failed job"), decision ci-wait-reads-run-status.

**Act 1's result: PASS** (test pull request 5915, closed, never merged; queue run 52010930599, Dec 26, 2026, CST). The entry ahead (PR 5909) ended green at 15:51:07 and left the queue. The failing job, `Linux: guard mutation test (1 of 8)`, saw its entry at the front, failed and posted `all-jobs-passed` = failure at 15:51:19 (app id 15368, github-actions, the run's own suite 140607174219). GitHub removed the entry from the queue at 15:51:30, 11 seconds later, and built the runs of the entries behind it at 15:51:34. At that moment the run's own rollup job was still pending and `Windows: janitor sweep mutation test (1 of 2)` was still running. So a red check from one job drops the entry while the real rollup is pending: the plan's one unknown is settled. PR 5922 stood behind it with a finished green run (52011340118) and had to run again, as any entry behind a red one does today.

**Base** is origin/main. PR 5922 (janitor cases) and PR 5924 (wake text) are in the queue and touch neither the wake step nor its poster.
