# Lane `lane/full-history-blobless`: a job that reads history no longer downloads every old file

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: origin/main. The work: note `full-history-blobless` (docs/notes), decision ci-checkout-cut.

**Why.** 14 checkouts of .github/workflows/checks.yml take `fetch-depth: 0`. Only job `scope` adds `filter: blob:none`: every commit, branch and folder listing comes, and git fetches an old file's contents only when a step reads them. Measured over the last 30 finished merge queue runs (read 19:03 CST Dec 26, 2026, scratchpad qs/coslow.py and coslow.txt):

| Checkout | Steps | Median | 90th percentile | Longest |
|---|---|---|---|---|
| depth 0, no filter | 390 | 54 s | 64 s | 772 s |
| depth 1 | 1596 | 4 s | 8 s | 76 s |
| `scope`, depth 0 with the filter | 6 runs read | 9 to 10 s | | |

Two of the 390 froze for over 12 minutes with no output. One of them, the debt retire check of run 52032048920, held the merge queue for 13 minutes and then worked for one second (job 160885827382). That job starts after the others, so its checkout stands on the longest path of every queue run.

**The work.**
1. Add `filter: blob:none` to each of the other 13 checkouts where it saves time. Judge each job from its log: a step that reads many old files one by one can cost more than it saves. Such a job gets one batched fetch of what it reads, or keeps the full fetch with its reason in the comment. Decision ci-checkout-cut lists each job's history reader.
2. Name the risk per job: a git command that lazily fetches needs the network and the token at that step. `persist-credentials: false` drops the token after checkout; the repo is public, so an unauthenticated fetch works here, but say what happens on a rate limit. A test that builds a clone from the checkout (`git clone --local`, `git worktree`, `git archive`, `file://`) may fail on a partial clone or fetch blobs one by one: find each one and prove it.
3. Look at the 3,700 branches that each full fetch lists: say in the plan whether a job that needs only main, the base and its own head can name its refs instead, and what that would save beyond the filter. Build it only where it is plainly simpler than the filter.
4. The other workflows with `fetch-depth: 0` (stable.yml, lane-touched-tests.yml, and the templates of skill ci-hygiene for child repos): the same question, one line each in the plan. A child repo gets the gain through the skill's snippet.

**Proof.** The branch's own CI run, started by hand on the branch (`gh api -X POST repos/swlshiv/claude-settings/actions/workflows/checks.yml/dispatches -f ref=lane/full-history-blobless`, at most two such runs in all): per job, the checkout time and the whole job time, before and after, in a table in the report. A job that gets slower goes back.

**Must stay true:** no test is dropped or skipped. Rows that skip on a shallow clone (lint/test_stale_cites.py, lint/test_ruled_store.py, lint/test_touched_tests.py, lint/test_scope_differential.py) run as they do today: compare their counts of run and skipped cases in the logs before and after.

**A test** pins it: a checkout with depth 0 holds the filter, or a comment that names why not (extend the suite that reads the checkouts today; no second reader).

**Records:** decision ci-checkout-cut in place (the measure, the filter, each exception), step 21 of skill ci-hygiene and its snippet where a sentence becomes false, and delete the note full-history-blobless.
