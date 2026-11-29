# Merge queue for claude-settings: plan (Plan agent, Opus, 16:38 CST Nov 28)

## Task brief (as given to the Plan agent)
Decide whether and how claude-settings (swlshiv/claude-settings) should turn on GitHub's merge queue, given that its merge tool (`merge/merge.py`) merges pull requests directly today. Governing rulings: main moves only by PR through the merge tool; never merge a red PR; a PR may merge onto a red main and the red becomes the top lane; each layer proves a change once; local and cloud sessions behave alike; a repo changes to fit a shared tool, never the tool to fit one repo; the merge tool is shared by child repos, some private with no CI; no status check is required on main today; watching must cost less than what it watches. The plan states the outcome the queue buys (measured or unmeasured), 2-3 options including "leave it off" and one where the merge tool enqueues, what changes per option, the proof that replaces the lane-lint PASS or PR run, how it works with no CI, failure classes, red tests first, owner questions, and a recommendation.

## Plan (word for word)
Recommendation: leave the merge queue off on claude-settings, write that ruling down, and fix the one stale skill line. The only thing the queue would add is closing the "Accepted gap" the owner approved at 18:23 CST on Nov 25: a lane and main's new commits are not run together before the merge (`docs/decisions/merge-needs-current-base.md:13`). The queue would also reverse ruling Q5 v (a PR may merge onto a red main) and the lint-pass merge. I found no recorded break that the queue would have caught and today's tools missed.

**Premises**
- P1 [read] The merge tool merges by calling the REST merge endpoint directly (`PUT pulls/N/merge`). Source: merge/merge.py:2323 @f060d664fd. Holds.
- P2 [read] No workflow listens for `merge_group`. Source: grep of .github/workflows, checks.yml:3-17. Holds.
- P3 [notes] A probe on a test repo merged through the queue (1 entry, MERGE method, 10-minute timeout). Source: the org plan's table row "Merge queue on the org". Unknown: not re-read.
- P4 [ruling] Main moves only by PR, through the merge tool. Source: rule git-main-only-by-pr, hooks/guard_merge.py:113-116. Holds.
- P5 [ruling] A PR may merge onto a red main. Source: no-merge-onto-red-main.md:5 (Q5 v). Holds.
- P6 [ruling] Main's run skips a tree a passing PR run proved. Source: push-skip-on-proven-tree.md:7-11. Holds.
- P7 [ruling] A repo changes to fit a shared tool, never the other way round. Source: uniform-over-variants.md:5. Holds.
- P8 [read] Private repos run no CI and use `requiredChecks: "none"`. Source: private-repos-no-ci.md:15-20. Holds.
- P9 [ruling] Main requires no status check. Source: main-branch-protection.md:5. Holds on record; the live setting is unknown.
- P10 [notes] Local and cloud sessions behave alike. Source: memory `local-and-cloud-sessions-align`. Holds as a preference; no home found on main.
- P11 [read] The merge queue needs an organization-owned repo. Source: skills/ci-hygiene/SKILL.md:125. Fails, the line is stale: origin is now swlshiv/claude-settings.
- P12 [read] A cloud session gets HTTP 403 on GraphQL. Source: merge.py:286. Holds. Unknown without a probe: whether GitHub has any REST way to add a PR to the queue, and whether the GitHub MCP auto-merge tool queues a PR.
- P13 [read] The queue can gate merges with no required check. Unknown; a probe must settle it.
- Simpler route: no recorded break needs the queue. 3542 and 3596 were each blamed on one PR by their revert commits (97f6f72ad1, 5e9f66d64d). 3606 and 3805 were lane-lint passes that never ran the failing suite (lanes-run-no-full-ci-job.md:13), and the owed-suites check now covers that.

**What the queue would buy**
- How often two PRs that each passed alone broke main: none found in the records searched. 675 first-parent commits on main since Oct 28 hold 3 reverts, each with one PR to blame. The REST count is unmeasured.
- CI per merge today: a ready PR run takes 35-39 min wall-clock (draft-until-reviewed.md:14, 4 runs measured 2026-11-20). Billed minutes are free (public repo). Job-minutes unmeasured.
- A real gain if the queue were on: main's push would carry the exact commit the queue already tested, so push-skip could skip it. Today a PR's tested tree often differs from main's tree, because other PRs merged first (push-skip-on-proven-tree.md:80).

**Option A: leave it off (recommended).** Nothing changes in merge.py, the workflows, the ruleset or the guards.
- Records: a new decision `merge-queue-off` that cites the 18:23 Accepted gap and the departures listed under option B.
- Rewrite skills/ci-hygiene/SKILL.md:125 to say the repo is org-owned and the queue is off, citing that decision.
- Close item 10 of the org plan's "Not yet tested" list.
- The proof stays as today: the lane-lint PASS or the PR run, with main's run as the net.
- Repos with no CI are unchanged.
- Red tests: none, since nothing changes behaviour. Per `docs-only-prs-skip-review`, it merges on passing checks.
- Done when: lane lint passes and `grep -n "organization-owned" skills/ci-hygiene/SKILL.md` prints the new text.

**Option B: the merge tool adds PRs to the queue instead of merging.** Blocked on probe 0.
- Act 0 (probe on the org's test repo): whether GitHub has any REST way to add a PR to the queue; whether the cloud proxy passes GraphQL; whether an admin's `PUT pulls/N/merge` skips the queue; whether the queue merges with no required check; which login merges locally.
- merge.py: add a `Host.enqueue` step that replaces the PUT at merge.py:2323 when the stamp key `merge.queue` is true. Split `confirm` (merge.py:6207-6493): the lock, claim and page heal run before the PR joins the queue; the after-merge steps (`after_merge`, `cut_branch`, `idle_lanes_after_merge`) move to a new run started when GitHub reports the PR merged. The new key defaults off, as `requiredChecks: "none"` does.
- checks.yml: add `merge_group:`. Keep the 28 `event_name != 'push'` gates and the macOS gates (checks.yml:2028, :2099) from starting on `merge_group`. Feed BASE_SHA from `github.event.merge_group.base_sha` (checks.yml:184), and teach ci-scope.sh:40,44 the new event. Let `all-jobs-passed` run on `merge_group` (checks.yml:3739); otherwise it skips, and a skipped required check reads as a pass.
- push-skip.py:206: accept a green `merge_group` run on the pushed commit.
- Ruleset: protect.py `ruled_body` adds a merge-queue rule and brings back `all-jobs-passed` as the required check. It drops or narrows `BYPASS` (protect.py:31), or the tool's own PUT skips the queue.
- Guards: hooks/guard_merge.py:116 `MERGE_TOOLS` names the new way to add a PR to the queue.
- Records to rewrite: main-branch-protection, merge-needs-current-base, no-merge-onto-red-main, push-skip-on-proven-tree, draft-until-reviewed, ci-hygiene step 8.
- Proof: a green queue run on the exact commit main gets. It replaces both the lane-lint PASS and the PR-run proof.
- Failure classes: a red main fails every queue entry, so the queue stalls until the fix lands; two queued PRs claim the same record number; two rebuilt `docs/records.md` files clash in a group; a claim push removes the PR from the queue; a skipped rollup reads as green; main's run proves a tree twice; a cloud session cannot add PRs to the queue at all (P12); throughput: one entry at a time at about 37-minute runs is about 39 merges a day against today's about 22, so bursts would wait hours.
- Red tests first, through `bin/red-run`: a new class in merge/test_merge.py (a queue branch never PUTs; a red main still adds the PR to the queue); lint/test_checks_step_scope.py (no Windows, mutation or macOS job on `merge_group`); lint/test_all_jobs_passed.py (the rollup runs on `merge_group`); actions/push-skip test_push_skip.py (a `merge_group` proof skips main's run); lint/test_ci_scope.py (a `merge_group` run scopes from its base).

**Option C: no GitHub queue. The merge tool tests the head merged with main's tip when main has moved.**
- merge.py: after `holds_base`, when main moved and the reach overlaps, run the reached suites on the merge-tree of the head and main's tip. This brings back the "small-move suite run" removed earlier (merge-needs-current-base.md).
- Workflows, ruleset and guards unchanged. Works in cloud sessions and in repos with no CI (local suites).
- Cost: one local lint run when main has moved, about 8-10 min at idle (draft-until-reviewed.md:14).
- Red test: a test_merge.py case where main moved, the merge is clean, and a reached suite is red, so the tool refuses.

**Owner question (not blocking)**
- Goal: main never breaks from two PRs that each pass alone, without slowing merges.
- Problem: the queue closes the 18:23 Nov 25 Accepted gap, but only by reversing three standing rulings.
- Based on (read): merge-needs-current-base.md:13, no-merge-onto-red-main.md:5, merge.py:286. Based on (measured): no two-PR break in the records searched; the REST count is unmeasured.
- Departs from: Q5 v (a red main would stall every queue entry); `own-merge-on-lint-pass` (2026-11-15 18:21); `own-all-jobs-passed-removed` (2026-11-15 19:08; a required check comes back).
- a) Leave it off. Gain: no change, cloud parity kept, merges stay fast. Lose: the Accepted gap stays.
- b) Queue, with the tool adding PRs to it. Gain: main gets only tested commits, and main's push run skips. Lose: three rulings, cloud parity unless the probe passes, hours of wait at bursts.
- c) The tool tests against main's tip. Gain: closes most of the gap with no GitHub change. Lose: about 10 min per merge when main has moved, and it departs from the 15:36 Nov 23 ruling that a busy main never forces a second run.
- Recommendation: a. Try the queue first in a child repo with simple CI, as the org plan suggests.

## Refuter verdict (Opus, 16:41 CST Nov 28): revise
- Option A holds, but the question is already ruled: restart-plan R42 part 2 (owner pick A, 13:43 CST Nov 11), "merge, then test, then bisect and revert"; push-skip-on-proven-tree cites "main moves with no merge queue".
- Open no new record (one record per question). Add one line to decision merge-needs-current-base; fix the ci-hygiene skill line, kept general for every repo.
- The plan's done check passes on the old text; grep for the R42 cite instead. A record that files an owner answer needs a reviewer read.
- Decision private-repos-no-ci may be stale: the org gives private repos 50,000 Actions minutes (org plan item 8).
- Unknown, option B only: whether the GitHub auto-merge tool queues a PR.
