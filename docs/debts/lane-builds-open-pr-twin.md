# A lane builds a fix that an open pull request already holds

**What.** Nothing compares a lane's planned files with the files of the open pull requests before the lane builds, so a lane can build what another session's open pull request already does. The prior-work search finds a pull request by its words only. In a cloud session it finds none: its read is `gh pr list` (read `_prior_pull_requests` in lint/search_claims.py), which uses GraphQL, and the cloud answers HTTP 403. It then prints `sources searched: 10/11` and `unknown: pull requests` (two runs, 04:15 and 04:18 CST Dec 24, 2026). The merge tool's open-PR clash check finds the twin at the ready mark, after the build and its reviews. Three cases:

- 04:29 to 05:13 CST Dec 23, 2026, lane pace-after-merge: its follow-up fix (the pace window ends at GitHub's `merged_at`) was in ready PR 5470. Cost: a build, a review round and two CI runs.
- 01:20 to 03:04 CST Dec 24, 2026, cloud lane retire-proof-queue-tree (PR 5660): its core fix, that the guard shards prove a debt close in the merge queue, was in PR 5638, opened five minutes before the lane's brief. Cost: a plan, a build and four reviews.
- 05:55 CST Dec 24, 2026, PR 5684: it starts the guard shards when a pull request closes a guard debt. Draft PR 5660 had held the same change since 02:36 CST. PR 5684 was ready first, so 5660 closed. Cost: a second build and its reviews.

A fix in two parts. In the cloud, the search reads the pull requests by REST (`gh api repos/<owner>/<repo>/pulls`), which the cloud allows. Before a lane builds, it lists the open pull requests whose changed files meet the files it plans to edit, and reads their titles.

**Where.** `lint/search_claims.py` `_prior_pull_requests`, which `bin/item-search` runs with `--prior-work`.

**Decision.** `spawn-searches-existing-builds` (a spawn gets or names the prior work).

**Retire.** `lint/test_item_search.py` holds two cases, each red first on the current code: the prior-work search reads the pull requests where `gh pr list` answers 403, and it names an open pull request whose changed files meet a file that the brief names.

Seen: 2026-12-24 x3
