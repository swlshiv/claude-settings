# A lane builds a fix that an open pull request already holds

**What.** Nothing reads the open pull requests before a lane builds, so a lane can build what another session's open pull request already does. The prior-work search reads the repo's own stores only. The merge tool's open-PR clash check finds the twin at the ready mark, after the build and its reviews. Two cases:

- 04:29 to 05:13 CST Dec 23, 2026, lane pace-after-merge: its follow-up fix (the pace window ends at GitHub's `merged_at`) was in ready PR 5470. Cost: a build, a review round and two CI runs.
- 01:20 to 03:04 CST Dec 24, 2026, lane retire-proof-queue-tree (PR 5660): its core fix, that the guard shards prove a debt close in the merge queue, was in PR 5638, opened five minutes before the lane's brief. Cost: a plan, a build and four reviews.

A fix: before a lane builds, it lists the open pull requests whose changed files meet the files it plans to edit, and reads their titles.

**Where.** `bin/item-search` with `--prior-work`, and the hits block that `spawn_search_check` in `hooks/guard_brief.py` adds to a brief. Neither names a pull request.

**Decision.** `spawn-searches-existing-builds` (a spawn gets or names the prior work).

**Retire.** `lint/test_item_search.py` holds a case, red first on the current code, where the prior-work search names an open pull request whose changed files meet a file that the brief names.

Seen: 2026-12-24 x2
