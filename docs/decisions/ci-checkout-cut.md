# A CI job fetches full history only when a step reads it

## The ruling

Owner, 17:47 CST Dec 3, 2026 (id `fb-1747-1`), typed in the Mac lane's chat: "i mean, what we do here goes in effect partly to private repos and other stuff -- idk why you'd be so dismissive of a gain, what's the harm in going throug hthat?" The cut carries to child and private repos through skill `ci-hygiene`.

A job takes `fetch-depth: 0` only when one of its steps reads history or another branch, and a comment above its checkout names that reader. Every other job keeps the default depth, one commit. Skill `ci-hygiene`, step 21, holds the rule; its audit question 16 checks it.

A checkout with depth 0 also takes `filter: blob:none`, or its comment says `no blob filter: <reason>`. `lint/test_push_skip.py` holds this.

## The measure

Checkout step, 30 merge queue runs, read 2026-12-26: depth 0 with no filter, median 54 s, 90th percentile 64 s, longest 772 s; depth 1, median 4 s; `scope` with the filter, 9 to 10 s.

With the filter, draft run 52049370444 against the median of 12 draft and ready runs, 20:09 to 21:28 CST 2026-12-26:

- Checkout step of each filtered job: 9 to 11 s, before 50 to 62 s. All checkouts of one run in sum: 237 s, before 695 s.
- The logs show no fetch fault. No suite skipped a test that queue run 52047598850 ran, save the four `RealRecords` cases of `lint/test_hook_catalog.py`, which skip on every PR run by design.
- One step got slower: "Hook stub check" (`lint/check_hook_stubs.py` reads old `settings.json` versions one by one with `git show`) took 25 s, before 1 s. Its job did not get longer by it, since the check runs beside longer suites. No job goes back to the full fetch.
- Merge queue run: pull request 5980 in its queue run 52056566141 (started 22:25 CST Dec 26, 2026): checkouts in sum 515 s, against a median of 1,029 s over 24 queue runs. The run itself took 19 min 20 s, no shorter, because its longest jobs hold no long checkout: "Linux: janitor and mutation suites" (18 min 16 s) and "Windows: Stop-hook guard 1/3" (17 min).

## What keeps depth 0

These read history, so they stay at `fetch-depth: 0`, each with its reader named in a comment:

- `scope`: `ci-scope.sh` runs `git merge-base --is-ancestor` and `git diff` over the push base, the PR head and the last green head (lines 44-45 and 293 of the script). `green-head.sh` only calls `gh api` and reads no history.
- `checks`: the base..HEAD range, and the roadmap and stable refs. It takes no filter (see "Reads of old files").
- `checks-3`: `lint/test_scope_differential.py` exports the base commit and reads the commit messages since it.
- `checks-5`: `lint/test_ci_job.py` `RealChecks` runs `bin/ci-job` with `--base origin/main` on the checkout.
- `checks-6`: `lint/test_stale_cites.py` `known_commit` looks up evidence commits with `git cat-file -e`, and the rev rows read them with `git show`. A row whose commit is missing skips when the clone is shallow.
- `checks-9`: the Copied lists check reads the base..HEAD range (`lint/check_copied_lists.py`), and the Hook catalog check reads deleted records. It takes no filter: it keeps the same checkout as `checks`, its other half (`lint/test_windows_split.py`). The cost of that is unmeasured.
- `checks-10`: `lint/test_ruled_store.py` `tree_sources` reads old commits of the checkout with `git archive`, and `assertReplayFlags` skips a case when a commit is missing.
- `checks-11`: `find_time_pinned.py` reads `origin/$BASE_REF`.
- `checks-13`: `lint/test_touched_tests.py` `git_blob` reads old commits' blobs with `git show`, and skips a case when the commit is missing.
- `checks-14`: `lint/test_compliance_probes.py` `test_this_repo_is_in_shape` reads the record branch of the checkout through `compliance_probes.waiting_copy`. With the branch absent, as at the default depth, the case passes without judging the waiting copy.
- `checks-2` and `checks-8` are the first halves left after a split, and no reader is known in either one. They still keep `fetch-depth: 0`, because the split test wants both halves set up alike. This is a known departure from this rule.
- `checks-debt-retire`: `git archive` and `check_debt_retire.py` read `origin/$BASE_REF` and the PR head.
- `mutation-report`: the action diffs the PR base.
- `stable.yml` move job: `actions/stable-mover/run.sh` tests ancestry between the head, stable and main.
- `branch-sweep.yml`: `actions/branch-sweep` reads branch ancestry.
- `pr-body-records.yml`: the check diffs the base and the head.
- `record-free.yml`: a suite may read history. It takes no filter: `testing/record_free.py` clones the checkout, and those clones could not fetch a missing old file.
- `lane-touched-tests.yml` keeps its own depth 50. Its `run` job fetches the history only when its file list holds `lint/test_scope_differential.py`, which refuses a shallow checkout.

## Reads of old files

With `filter: blob:none` every commit, branch and folder listing is there, and git fetches an old file's contents only when a step reads them. `tree:0` is not used, since it fetches old folder listings one by one.

- `git archive`, `git diff` and `git worktree add` fetch all the files they miss in one request. So no step batches by hand. On git 2.43.0, each `git archive` of an old commit made only one fetch. The count on the runner's git is unmeasured.
- A command that walks history and reads file contents fetches many times: a loop of `git show` or `git cat-file`, `git blame`, `git log -p`. On a 6-commit fixture, git 2.43.0, `blame` and `log -p` made 5 fetches each.
- Base readers, on a failed read: the debt retire check (`close_retire`) is unknown, and falls back to the fork point only when the base tip lacks the debt file. `base_strings` in `lint/check_copied_lists.py` returns no lists: that can only add a refusal, never a pass; its CI step runs in `checks-9`, which keeps the full fetch. `listed_long_files` in `lint/check_red_run.py` judges no file on a failed read; its CI steps run in `checks`, which keeps the full fetch.
- The token is gone after checkout. The repo is public, so a fetch works without it. On a rate limit or an outage git exits non-zero, and the step must go red or unknown, never pass. Checkout's retry does not cover it: rerun the job, and if it repeats, the job goes back to the full fetch.
- One single fetch took 0.5 to 0.7 s from a cloud container, not from a runner. GitHub's limit for fetches with no token is unknown.

`checks` keeps the full fetch. Its Silent undo check reads old files through `git cat-file --batch`, one fetch each. Measured on 2026-12-26 from a cloud container, on the heads of merged pull requests:

| Merge commits on the branch | Fetches | Time with fetches | Time with the files already there |
|---|---|---|---|
| 0 (3 heads) | 0 to 10 | 0.5 to 7 s | |
| 1, 3, 5 | 4, 22, 28 | 3, 17, 23 s | |
| 11 | 134 | 101 s | |
| 14 | 104 | 74 s | 11 s |
| 41 | 471 | 299 s | 80 s |

The filter saves about 45 s, so a branch with many merges would lose more than it gains.

## The count

`checks.yml` has one checkout in each job. Depth 0 is set by `fetch-depth: 0` in `.github/workflows/checks.yml`, and the list above names the job that keeps it. Every other job keeps the default depth. A suite that builds its own fixture repo reads that repo, not the checkout's history.

A green run does not prove a suite free of history reads. A suite that skips its rows on a shallow clone, as `lint/test_stale_cites.py` does, stays green on the default depth with its rows skipped. The cut therefore rests on reading each suite for history reads and for shallow-clone skips, and the PR run only catches a suite that fails on a shallow clone. The fix for a reader found later is to name it and restore depth 0, never to weaken the test.

A PR run does not start every macOS and Windows job. The macOS jobs, Windows guard shards 2 to 5 and Windows merge shards 2 to 10 start on no pull request. The other Windows jobs start on one only when `scope` leaves `pr_full` on, which it does not on a base with a merge queue. A flag-gated job whose flag stays off was traced by reading and not run, so read which jobs the PR run started before counting it as their proof. A dispatched full run after the merge runs every job.

Kind: process
Home: skills/ci-hygiene/SKILL.md
