# A CI job fetches full history only when a step reads it

## The ruling

Owner, 17:47 CST Dec 3, 2026 (id `fb-1747-1`), typed in the Mac lane's chat: "i mean, what we do here goes in effect partly to private repos and other stuff -- idk why you'd be so dismissive of a gain, what's the harm in going throug hthat?" The cut carries to child and private repos through skill `ci-hygiene`.

A job takes `fetch-depth: 0` only when one of its steps reads history or another branch, and a comment above its checkout names that reader. Every other job keeps the default depth, one commit. Skill `ci-hygiene`, step 21, holds the rule; its audit question 16 checks it.

## The measure

From the GitHub REST jobs API: the checkout step takes 27 to 62 s per job. A PR run spends 6.6 to 11.4 min of compute on checkouts, and the full run 47205292853 spent 33.5 min. Origin holds 3550 branches, and `fetch-depth: 0` fetches every one with its full history. The saving after the cut is unmeasured until a run reports it.

## What keeps depth 0

These read history, so they stay at `fetch-depth: 0`, each with its reader named in a comment:

- `scope`: `ci-scope.sh` runs `git merge-base --is-ancestor` and `git diff` over the push base, the PR head and the last green head (lines 44-45 and 293 of the script). `green-head.sh` only calls `gh api` and reads no history. Its checkout also takes `filter: blob:none`: every commit, branch and folder listing is there, and git fetches an old file's contents only when a step reads them. `tree:0` is not used, since it fetches old folder listings one by one.
- `checks`: the base..HEAD range, and the roadmap and stable refs.
- `checks-3`: `lint/test_scope_differential.py` exports the base commit and reads the commit messages since it.
- `checks-5`: `lint/test_ci_job.py` `RealChecks` runs `bin/ci-job` with `--base origin/main` on the checkout.
- `checks-6`: `lint/test_stale_cites.py` `known_commit` looks up evidence commits with `git cat-file -e`, and the rev rows read them with `git show`. A row whose commit is missing skips when the clone is shallow.
- `checks-9`: the Copied lists check reads the base..HEAD range (`lint/check_copied_lists.py`), and the Hook catalog check reads deleted records.
- `checks-10`: `lint/test_ruled_store.py` `tree_sources` reads old commits of the checkout with `git archive`, and `assertReplayFlags` skips a case when a commit is missing.
- `checks-11`: `find_time_pinned.py` reads `origin/$BASE_REF`.
- `checks-13`: `lint/test_touched_tests.py` `git_blob` reads old commits' blobs with `git show`, and skips a case when the commit is missing.
- `checks-14`: `lint/test_compliance_probes.py` `test_this_repo_is_in_shape` reads the record branch of the checkout through `compliance_probes.waiting_copy`. With the branch absent, as at the default depth, the case passes without judging the waiting copy.
- `checks-2` and `checks-8` keep `fetch-depth: 0` though no reader is known in either half left behind, because the split test wants both halves set up alike; this is a known departure from this rule.
- `checks-debt-retire`: `git archive` and `check_debt_retire.py` read `origin/$BASE_REF` and the PR head.
- `mutation-report`: the action diffs the PR base.
- `stable.yml` move job: `actions/stable-mover/run.sh` tests ancestry between the head, stable and main.
- `lane-touched-tests.yml` keeps its own depth 50. Its `run` job fetches the history only when its file list holds `lint/test_scope_differential.py`, which refuses a shallow checkout.

## The count

`checks.yml` has one checkout in each job. Depth 0 is set by `fetch-depth: 0` in `.github/workflows/checks.yml`, and the list above names the job that keeps it. Every other job keeps the default depth. A suite that builds its own fixture repo reads that repo, not the checkout's history.

A green run does not prove a suite free of history reads. A suite that skips its rows on a shallow clone, as `lint/test_stale_cites.py` does, stays green on the default depth with its rows skipped. The cut therefore rests on reading each suite for history reads and for shallow-clone skips, and the PR run only catches a suite that fails on a shallow clone. The fix for a reader found later is to name it and restore depth 0, never to weaken the test.

A PR run does not start every macOS and Windows job. The macOS jobs, Windows guard shards 2 to 5 and Windows merge shards 2 to 10 start on no pull request. The other Windows jobs start on one only when `scope` leaves `pr_full` on, which it does not on a base with a merge queue. A flag-gated job whose flag stays off was traced by reading and not run, so read which jobs the PR run started before counting it as their proof. A dispatched full run after the merge runs every job.

Kind: process
Home: skills/ci-hygiene/SKILL.md
