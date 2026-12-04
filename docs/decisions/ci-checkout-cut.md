# A CI job fetches full history only when a step reads it

## The ruling

Owner, 17:47 CST Dec 3, 2026, typed in the Mac lane's chat: "idk why you'd be so dismissive of a gain, what's the harm in going throug hthat?" He wants the cut, because it carries to child and private repos through skill `ci-hygiene`.

A job takes `fetch-depth: 0` only when one of its steps reads history or another branch, and a comment above its checkout names that reader. Every other job keeps the default depth, one commit. Skill `ci-hygiene`, step 21, holds the rule; its audit question 16 checks it.

## The measure

From the GitHub REST jobs API: the checkout step takes 27 to 62 s per job. A PR run spends 6.6 to 11.4 min of compute on checkouts, and the full run 47205292853 spent 33.5 min. Origin holds 3550 branches, and `fetch-depth: 0` fetches every one with its full history. The saving after the cut is unmeasured until a run reports it.

## What keeps depth 0

These read history, so they stay at `fetch-depth: 0`, each with its reader named in a comment:

- `scope`: `ci-scope.sh` and `green-head.sh` read the PR base range and earlier heads.
- `checks`: the base..HEAD range, and the roadmap and stable refs.
- `checks-3`: `find_time_pinned.py` reads `origin/$BASE_REF`.
- `checks-debt-retire`: `git archive` and `check_debt_retire.py` read `origin/$BASE_REF` and the PR head.
- `mutation-report`: the action diffs the PR base.
- `stable.yml` move job: `actions/stable-mover/run.sh` tests ancestry between the head, stable and main.
- `lane-touched-tests.yml` keeps its own depth 50.

## What was cut

The other 41 checkouts in `checks.yml` run suites over the head tree and keep the default depth. A suite that builds its own fixture repo reads that repo, not the checkout's history. The check on the cut is the PR run: a suite that needs history goes red there, and the fix is to name its reader and restore depth 0, never to weaken the test.

A PR run skips the macOS and Windows jobs, so those jobs were traced by reading and not run. A dispatched full run after the merge proves them.

Kind: process
Home: skills/ci-hygiene/SKILL.md
