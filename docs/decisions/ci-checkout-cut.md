# A CI job fetches full history only when a step reads it

## The ruling

Owner, 17:47 CST Dec 3, 2026 (id `fb-1747-1`), typed in the Mac lane's chat: "i mean, what we do here goes in effect partly to private repos and other stuff -- idk why you'd be so dismissive of a gain, what's the harm in going throug hthat?" The cut carries to child and private repos through skill `ci-hygiene`.

A job takes `fetch-depth: 0` only when one of its steps reads history or another branch, and a comment above its checkout names that reader. Every other job keeps the default depth, one commit. Skill `ci-hygiene`, step 21, holds the rule; its audit question 16 checks it.

## The measure

From the GitHub REST jobs API: the checkout step takes 27 to 62 s per job. A PR run spends 6.6 to 11.4 min of compute on checkouts, and the full run 47205292853 spent 33.5 min. Origin holds 3550 branches, and `fetch-depth: 0` fetches every one with its full history. The saving after the cut is unmeasured until a run reports it.

## What keeps depth 0

These read history, so they stay at `fetch-depth: 0`, each with its reader named in a comment:

- `scope`: `ci-scope.sh` runs `git merge-base --is-ancestor` and `git diff` over the push base, the PR head and the last green head (lines 44-45 and 293 of the script). `green-head.sh` only calls `gh api` and reads no history.
- `checks-2`: `lint/test_stale_cites.py` reads evidence commits of the checkout with `git cat-file` and `git show` (`known_commit`, and its rows at lines 2849-2851 and 2879-2882), and skips each row on a shallow clone.
- `checks`: the base..HEAD range, and the roadmap and stable refs.
- `checks-3`: `find_time_pinned.py` reads `origin/$BASE_REF`, and `lint/test_scope_differential.py` exports the base commit and reads the commit messages since it.
- `checks-debt-retire`: `git archive` and `check_debt_retire.py` read `origin/$BASE_REF` and the PR head.
- `mutation-report`: the action diffs the PR base.
- `stable.yml` move job: `actions/stable-mover/run.sh` tests ancestry between the head, stable and main.
- `lane-touched-tests.yml` keeps its own depth 50. Its `run` job fetches the history only when its file list holds `lint/test_scope_differential.py`, which refuses a shallow checkout.

## What was cut

`checks.yml` has 53 checkouts. Before this change 47 were at depth 0 and 6 were at the default depth (`nightly-skip`, `push-skip`, `checks-shoot`, the page job, `all-jobs-passed` and `ci-done`, so this change left them alone). The change cut 41 of the 47, and 6 stay at depth 0. The 41 run suites over the head tree and now keep the default depth. A suite that builds its own fixture repo reads that repo, not the checkout's history.

A green run does not prove a suite free of history reads. A suite that skips its rows on a shallow clone, as `lint/test_stale_cites.py` does, stays green on the default depth with its rows skipped. The cut therefore rests on reading each suite for history reads and for shallow-clone skips, and the PR run only catches a suite that fails on a shallow clone. The fix for a reader found later is to name it and restore depth 0, never to weaken the test.

A PR run does not start every macOS and Windows job. The five macOS jobs and the Windows jobs `pointer-windows`, `checks-windows` and `checks-windows-sweep` start only when `scope` sets their flag. The other 18 Windows jobs (`checks-windows-guard` to `-5`, `checks-windows-merge` to `-10`, `checks-windows-rest`, `-2` and `-3`) start on every ready PR, since their checkout `if:` is the draft guard alone. A flag-gated job whose flag stays off was traced by reading and not run, so read which jobs the PR run started before counting it as their proof. A dispatched full run after the merge runs every job.

Kind: process
Home: skills/ci-hygiene/SKILL.md
