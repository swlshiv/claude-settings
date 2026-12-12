# Merge queue plan 3, on the probe facts (Plan agent, Opus, 20:30 CST Nov 28)

## Task brief (word for word)
Plan the merge queue for swlshiv/claude-settings (checkout /Users/shivinate/Developer/claude-settings; read origin/main; no writes; PR and ruleset states by `gh api` REST only).
Outcome (the owner's own measure, 16:46 CST Nov 28): "cheap, fast, efficient, accurate, effective merging". The owner approved this plan at 20:03 CST Nov 28 ("Sure" to: an Opus plan on the probe facts, cloud probe first). He expects the queue to work with the merge tool "symbiotic with some edits", not replace it.
Prior work, read all three before planning: /Users/shivinate/Developer/claude-settings-group-plans/merge-queue-plan.md (plan 1, "leave off", rejected by the owner because it treated rulings as walls), merge-queue-plan-2-outcome.md (plan 2 and its refuter: revise), merge-queue-probes.md (seven probes run today on a test repo: measured behaviour, and three unknowns: both MCP enqueue tools, a cloud session, local `gh pr merge --auto`).
Rulings are arguments, not limits. For each one the plan touches, write one line: `<decision id> protects <harm> | holds / stale: <why>`. Ones known to be in play: no status check required on main (own-all-jobs-passed-removed, Nov 15); a PR may merge onto a red main (Q5 v, Nov 20; measured since: 57 main runs after the Nov 25 fixes, 2 red); merge on a lane-lint PASS or a green PR run, whichever is first; push-skip-on-proven-tree; local and cloud sessions behave alike (owner 10:48 CST Nov 25: "nothing should ever be dependent on only one form of system"); a repo fits the shared tool, never the tool one repo (the merge tool serves child repos, some with no CI).
Measured context: PR CI median 27 min since the org move (7 runs); the `checks` job took 42.9 min on PR 4021, longest of 31 jobs; ten PRs merged today one by one, each with its own full run; a cloud session gets HTTP 403 on GraphQL (merge/merge.py).
The plan must give: (1) premises in the repo's premise form, each marked read / measured / notes with its source; (2) the first act: the cloud probe and the two other unknowns, with the exact calls, and what each result changes; (3) the design if cloud can enqueue, and the design if it cannot (local and cloud must still behave alike); (4) how each of the three probe traps is closed (red PRs merge with no required check; a skipped required check counts as passed; the admin bypass skips the queue); (5) what changes in merge/merge.py, .github/workflows/checks.yml, the ruleset code and the guards, as lanes with red tests first and the collision order against open PRs on those files; (6) what the queue buys in numbers: runs and minutes per merged PR today against a group of 5, stated as measured or unmeasured; (7) how child repos with no CI are unaffected; (8) departures from main as owner questions in the form Goal / Problem / Based on / Departs from / options with Gain and Lose / recommendation, none blocking; (9) the proof of done per lane, as one `verdict` command.
Report cap: 90 lines.

## Plan (word for word)
Recommendation: build the GitHub merge queue on claude-settings only if a ready PR can be added to it before its heavy suites run. If it cannot, the queue makes merging slower and dearer than today. The first act is one cloud-session probe and one local probe on the test repo `swlshiv/merge-queue-probe`. They answer the three unknowns, plus a fourth one that decides the speed: can a PR join the queue while its required check is still pending? In both designs the merge tool stays the one merge path. It reads whether main has a queue rule and joins the queue instead of merging. Child repos without that rule keep today's direct merge.

**1. Premises** (`premise-format`; everything read at `086b7c8a98`; REST reads 20:05-20:30 CST Nov 28)
- P1 [measured] main has no ruleset: `rulesets` and `rules/branches/main` both return []. Its classic protection requires no check, admins are not held to it, and force-push and delete are blocked. The records say a ruleset was ruled (main-branch-protection.md:9); none is live. Holds as measured.
- P2 [measured] The repo is public, `allow_auto_merge` is true and `delete_branch_on_merge` is true. Actions minutes cost $0, so "cheap" here means runner time and waiting, not money.
- P3 [read] The merge tool merges by REST `PUT pulls/N/merge` (merge.py:2323). On a refusal, `fail()` reverts the claim (merge.py:6449-6450). Holds.
- P4 [read] A cloud session gets HTTP 403 on GraphQL (merge.py:286). REST has no way to add a PR to the queue: it answers 405 (probes file, probe 1). Holds.
- P5 [read] The `all-jobs-passed` rollup runs only on a ready PR (checks.yml:3747). On a merge group it would be skipped, and GitHub counts a skipped required check as passed (probe 2b), so that trap is live. check.sh:2-3 already fails a skipped or cancelled job. Holds.
- P6 [read] Daily-only jobs would start in every merge group. The 28 `event_name != 'push'` gates (for example :1983) and the macOS and Windows-guard gates (:2036, :2107, :2369, :2886) are all true on `merge_group`. Holds.
- P7 [measured] Main since 11:13 CST Nov 25: push runs 47 green, 2 red, 15 cancelled, 2 running; the daily run was red 4 of 4. The brief's "57 runs, 2 red" holds. Merges rarely break main now, so the case for the queue rests on cost, waiting and testing the merged code, not on red-main harm.
- P8 [measured] Nov 28 CST: 13 merged PRs; the brief's "ten" fails. 14 full PR runs: 31 jobs, mean 271 job-min, median 39.9 min wall clock. The brief's 27-minute median covers another window. 3 full push runs at 244 job-min each, and 7 pushes cancelled.
- P9 [read] `Host.ruleset_names` already reads `rules/branches/<base>` (merge.py:1722-1740). Under "first-proof", the setting in .github/stamp.json, the tool reads no ruleset (merge.py:1766). Holds.
- P10 [read] No hook refuses a GraphQL `enqueuePullRequest` sent outside the merge tool: `git grep` of hooks/ finds none. `MERGE_TOOLS` names the two auto-merge MCP tools (guard_merge.py:115-116). Holds.
- P11 [notes] Probes 1-7. Source: merge-queue-probes.md. Not re-run.
- P12 [ruling] Local and cloud sessions behave alike (owner, 10:48 CST Nov 25). Home: NO HOME YET (`git grep` finds nothing; memory only).
- P13 [read] "Merge queue" already names the batch runner's ordering (runner-state-on-record.md:5), and GLOSSARY.md has no row for it. This plan says "GitHub merge queue" and "merge group", and "check", never "gate".
- P14 [read] claude-settings claims no record numbers (`kinds: []`). Banchi, degen and q_max do [notes, plan 2 P10].
- The local `gh pr merge --auto` unknown matters little. GraphQL enqueue already works locally (probe 1).

**Rulings the plan touches** (`<decision id> protects <harm> | holds / stale: <why>`)
- `own-all-jobs-passed-removed` protects merges from waiting on a slow required check | stale only if the PR side can pass fast (probes L1, L2). The queue needs a required check (probe 3).
- `no-merge-onto-red-main` (Q5 v) protects lanes from waiting hours behind a red main | holds. Its outcome is kept by putting the fix at the front of the queue (`jump:true`, probe 5); its text departs.
- `own-merge-on-lint-pass` protects merge speed against 40-minute runs | the speed is kept, because the lane joins the queue and stops waiting; the text departs.
- `push-skip-on-proven-tree` protects against running a proven tree twice | holds and gets exact: main's tip is the merge group's own commit (probe 7c).
- The local/cloud ruling (P12) protects against a merge path that only one session kind can run | holds, and it picks the design.
- `uniform-over-variants` protects the shared tool from one repo's exceptions | holds, but it binds child repos only (scope, 19:31 CST Nov 24). The queue branch follows GitHub's rule, not a repo name.
- `main-branch-protection` ruling r with the admin bypass protects recovery when a check is broken | the bypass is stale: it skips the queue (probe 6). Recovery becomes an admin ruleset PUT, which needs no CI.
- `private-repos-no-ci` protects money on private repos | holds; no queue there.
- R42 part 2 ("merge, then test, then revert") protects against the batch train that dropped lanes | stale: the GitHub merge queue now exists on the org.
- The Accepted gap in `merge-needs-current-base` (18:23 CST Nov 25) | the queue closes it.

**2. First act: probes on swlshiv/merge-queue-probe.** The owner starts the cloud session. An agent's MCP call hits `MERGE_TOOLS`, and an override does not reach an agent's call, so the owner types `override 15m` in that session if the guard refuses.
- C1: `gh api graphql -f query='mutation($id:ID!){enqueuePullRequest(input:{pullRequestId:$id}){mergeQueueEntry{position}}}' -f id=<node_id>`. Expect 403. A pass means one GraphQL route works everywhere.
- C2: `mcp__github__enable_pr_auto_merge {owner:"swlshiv",repo:"merge-queue-probe",pullNumber:N}`, once on a PR with a pending check and once on a green PR. Then read `gh api repos/swlshiv/merge-queue-probe/pulls/N --jq '.auto_merge,.merged_at'` and `gh api -X GET repos/swlshiv/merge-queue-probe/actions/runs -f event=merge_group --jq '.workflow_runs[0]|[.head_branch,.created_at]'`. Record three things: did the PR join the queue, did it wait for green, did a merge-group run start.
- C3: `mcp__ccd_pr__set_auto_merge {url,enabled:true}`, with the same reads. It may be desktop-only: unknown.
- C4: `gh api -X POST repos/swlshiv/merge-queue-probe/issues/N/labels -f 'labels[]=enq-app'`. Does the cloud proxy pass a label write?
- L1 (local, the new unknown): GraphQL enqueue, then `gh pr merge N --auto -R swlshiv/merge-queue-probe`, on a PR whose required check is pending. Does the entry wait, or is it refused? The bare-merge guard refuses the `--auto` call until the owner types an override.
- L2: `gh api -X POST repos/swlshiv/merge-queue-probe/statuses/<sha> -f state=success -f context=all-jobs-passed` while the run is still pending. Does the queue accept that status? It can only work because the ruleset pins no app id (main-branch-protection.md:36, protect.py:84).
- L3: only if C2 and C3 both fail. A label starts a workflow that joins the queue with an org GitHub App token. Creating the App is an owner act.

What each result changes:
- C2 or C3 joins the queue and starts a run: design 1.
- Both fail, but C4 and L3 pass: design 2.
- All fail: the queue stays off (Q1 b).
- L1 waits: the tool adds the PR as soon as review passes. L1 refused but L2 accepted: the tool posts that status after a lane-lint PASS. Both refused: the ready-PR run must shrink to seconds, or the queue is slower than today.

**3. Designs** (the same in both; then the difference)
- New `Host.queue_rule()` in the `ruleset_names` home (merge.py:1722). It reads `merge_queue` from `rules/branches/<base>` under every requiredChecks value, "first-proof" included.
- When the rule is there, `--confirm` runs every check it runs today. It claims numbers and heals the records page under the lock, then joins the queue instead of the PUT (:2323), and releases the lock only after that. No PUT is ever sent under a queue rule.
- New `merge --after` runs the after-merge steps for each queued PR that has now merged: ff_main :6469, afterMerge :6473, cut_branch :6475, the judges :6476-77, close_members :6484, idle_lanes :6486, the sweep :6490. It runs on the merged wake (ci_wake.py:559-562) and at the start of every `--confirm`. No watcher is added.
- Design 1 (cloud can join by MCP): locally the tool sends GraphQL enqueue with `expectedHeadOid` set. In cloud it writes a REST ticket comment naming the head, the way `lint_body` (:6506) does, and prints the one MCP call. guard_merge allows a `MERGE_TOOLS` call only on a ticket for the live head.
- Design 2 (it cannot): one REST label write, local and cloud alike, and a shared workflow joins the queue with the App token. With no App, the queue stays off, because a local-only route breaks P12.
- CI, both designs:
  - Add the `merge_group` trigger.
  - Let the rollup run on a merge group (:3747).
  - Turn the daily-only gates into an allow-list of `schedule` and `workflow_dispatch`.
  - Set BASE_SHA from `merge_group.base_sha` (:184).
  - Make ci-scope.sh scope a merge group like a PR (:40).
  - Give merge groups their own concurrency group (:30).
  - Run ci-done on merge groups (:3813).
  - Have push-skip skip a push whose sha is a green merge-group head.
  - The PR-only lint steps at :572-811 also run in the merge group.

**4. The three traps**
- Red PRs merge with no required check (probe 3):
  - protect.py `ruled_body` writes the queue rule only beside the `all-jobs-passed` check, and `differences` flags a queue rule with no check.
  - merge.py refuses to join a queue that requires no check.
- A skipped required check counts as passed (probe 2):
  - The rollup runs on merge groups, and check.sh:2-3 keeps failing a skipped or cancelled job.
  - A new lint case fails when a job in the rollup's `needs` can skip at job level on `merge_group` and scope-skips does not name it.
- The admin bypass skips the queue (probe 6): the queue rule sits in a ruleset with no bypass actor (Q2). Recovery is an admin ruleset PUT, which runs as shivinate7 locally and in cloud (main-branch-protection.md:37) and needs no CI.

**5. Lanes** (red tests first through `bin/red-run <old sha> --add <test path> -- <test command>`; test-practices P2, P3, P11; merge-practices M2 and M3 rewritten so the proof is the merge-group run, M5 the lock kept for claims, M7 the records page)
- A `ci-merge-group`: checks.yml, ci-scope.sh, push-skip.py. Red cases: the rollup skips on `merge_group`; Windows or macOS starts on `merge_group`; a merge group scopes everything; a push at the merge-group sha does not skip. It changes nothing until a queue rule exists, so it goes first. Collisions: merge 3981 ("guard loader cached", ci-scope.sh) and 3656 ("guard cases from base", checks.yml) first; both are ready. Fold or land before A the drafts that touch the same lines: 3982 (macOS jobs skip on a skipped daily, edits :2036/:2107/:2369), 3986 (a draft PR run starts no job; rollup and push-skip), 3973, 3968, 3952, 3918.
- B `queue-ruleset`: protect.py, tests in skills/project-ops/tests/test_scaffold.py (where the existing protect tests sit is unknown). Red: a queue rule with no check; a queue rule beside a bypass actor. It changes a check's verdict, so it gets a reviewer.
- C `merge-enqueue`: merge.py, test_merge.py. Red: never a PUT under a queue rule; the lock is held until the PR joins; claims come before joining; the `--after` steps and their catch-up; a 405 reply reverts nothing. It runs beside B and D. Collisions: 3975 (tool pins checked before a ready mark), 3961 (a cancelled run reruns only the failed jobs), 3959 (a local coordinator merges in its own repo). Stale drafts rebase after.
- D `guard-enqueue`: guard_merge.py, tests in lint/test_settings_matcher.py. Red: an enqueue or auto-merge mutation sent outside merge.py is refused; a ticketed MCP call is allowed (design 1). Collision: 3959.
- E `queue-records`: rewrite main-branch-protection, no-merge-onto-red-main, merge-needs-current-base, push-skip-on-proven-tree, and skills/ci-hygiene/SKILL.md:125 (still says the queue needs an org repo). It files owner rulings, so it gets a reviewer.
- F, owner act: write the ruleset with `protect.py --confirm`. The "Acts the cloud refuses" grant covers only the no-check form. Then measure 20 merges.

**6. What it buys** (today measured, P8; queue computed, unmeasured)
- Today, per merge: about 348 job-min (3,794 PR + 733 push, over 13 merges), plus the cancelled pushes' partial minutes (unmeasured). The CI path takes about 40 min; the lint path takes 8-10 min locally [read, draft-until-reviewed.md:14].
- Queue, group of 5: GitHub builds one merge group per entry, so 5 PRs cost 5 full runs plus restarts, not 1. Probe 4 ran 8 runs for 6 PRs and 7 for 6, but on 30-second toy jobs; the restart rate at 40 minutes is unmeasured.
- With a seconds-long PR run that is about 271 × 1.17-1.33 = 317-360 job-min per merge, and push runs drop to 0. With a full PR run it is about 600, more than today.
- Group size cuts merge commits and wall time, not runs. The lane waits 0 min. Main gets a PR after the queue wait plus about 40 min.

**7. Child repos with no CI.** They have no `merge_queue` rule, so `queue_rule()` reads false and the PUT path is unchanged. protect.py refuses a queue rule with no check. Their cost is one more REST GET per `--confirm`.

**8. Owner questions** (none blocking)
- Q1. GitHub merge queue on claude-settings.
  - Goal: cheap, fast, accurate merges.
  - Problem: the tool proves a PR's head, not the merged tree, and main runs again after each merge.
  - Based on: P7 and P8 (measured); probes 3-6 (notes).
  - Departs from: `own-all-jobs-passed-removed`, the text of `own-merge-on-lint-pass` and of Q5 v, and the bypass in the "Acts the cloud refuses" grant.
  - a) Queue after the probes, recommended if L1 or L2 passes. Gain: every main commit is tested, the lane does not wait, no push run, the Accepted gap closes. Lose: job-min about even; time to main at least about 40 min against 8-10 on the lint path.
  - b) Leave it off. Gain: no change. Lose: the gap and the push run per merge stay.
- Q2. Admin bypass.
  - a) One queue ruleset with no bypass (recommended). Gain: no way around the queue. Lose: recovery from a broken check is a ruleset PUT.
  - b) Probe 6's split into two rulesets. Gain: the bypass form stays. Lose: the bypass does nothing useful (probe 6).
- Q3, design 2 only: create an org GitHub App credential. Gain: one route everywhere. Lose: a credential to keep.

**9. Proof of done**
- A: `verdict pytest lint/test_all_jobs_passed.py lint/test_checks_step_scope.py lint/test_ci_scope.py lint/test_push_skip.py`
- B: `verdict pytest skills/project-ops/tests/test_scaffold.py`
- C: `verdict pytest merge/test_merge.py`
- D: `verdict pytest lint/test_settings_matcher.py`
- E: `verdict merge --lane-lint <pr>`
- F: 20 merges through the queue with no PUT, checked by `verdict gh api -X GET repos/swlshiv/claude-settings/actions/runs -f event=merge_group`.

**Deviations:**
- Possible false alarm: the read-only shell guard refused a loop that only read a scratchpad file (`< file`). A piped `cat` passed. Record it with `guard-outcome readonly-shell-write false-alarm`.
- I disagreed with my advisor on the group-of-5 cost: it put the heavy suites at 271/5 per PR. I used probe 4, which shows one run per queue entry.

**Next:** a refuter gets the brief and this plan (decision `plan-refuter`).

Files are in /Users/shivinate/Developer/claude-settings:
- merge/merge.py
- .github/workflows/checks.yml
- .github/scripts/ci-scope.sh
- actions/push-skip/push-skip.py
- skills/project-ops/scripts/protect.py
- hooks/guard_merge.py
- docs/decisions/main-branch-protection.md

The probe facts are in /Users/shivinate/Developer/claude-settings-group-plans/merge-queue-probes.md.

Note (added after the plan; the plan text above is unchanged): P10 line 25 is stale. `MERGE_TOOLS` in hooks/guard_merge.py now holds three entries (merge_pull_request, enable_pr_auto_merge, `APP_AUTO_MERGE_TOOL`), not two.

## Refuter verdict (Opus, 20:21 CST Nov 28): revise
**Verdict: revise.**

The input holds only the brief and the plan. I found no extra parts. My brief named no `gh` calls, so I could not re-check the REST facts in P1, P2, P7 and P8, or the open-PR collision list. Those are unknown. Code is read at `086b7c8a98`.

**Premises**
- P3, P4, P9, P10 hold. The PUT is at merge.py:2323, the GraphQL 403 note at merge.py:286, `ruleset_names` at merge.py:1722, and `MERGE_TOOLS` at hooks/guard_merge.py:115. No hook names an enqueue mutation.
- P5 holds. The rollup is gated to ready PRs at checks.yml:3747. The skip check the plan calls "check.sh:2-3" lives in actions/all-jobs-passed/check.sh:2-3.
- P6 holds. There are 28 `!= 'push'` gates, and the macOS gate at :2036 is true on `merge_group`.
- P12 holds as written. `git grep` finds no home for the 10:48 CST Nov 25 ruling.
- P14 holds. .github/stamp.json:3 has `kinds: []`, and :6 has `first-proof`.
- **Fails: the merged wake.** The plan says `merge --after` runs on "the merged wake (ci_wake.py:559-562)". Those lines are `pr_fields`, a REST field mapper. Nothing in hooks/ci_wake.py acts on MERGED. So the after-merge steps would run only at the next `--confirm`, and the last queued merge of a session never gets them. That needs a new wake, which the plan says it does not add.
- **Fails: cloud recovery.** The plan says the admin ruleset PUT works locally and in cloud (main-branch-protection.md:37). That line says whether the cloud classifier refuses a ruleset write, and whether the write needs admin, is unmeasured. So Q2 a's recovery path is unmeasured in cloud.
- Partly fails: the lane B test home. The plan calls it unknown, but `git grep` finds protect.py tested only in skills/project-ops/tests/test_scaffold.py.

**Simpler route**
- Probe 2 already measured the fast-PR pattern. A 13 s PR run skipped the slow job, and the merge-group run ran it for real under the same check name.
- Use that directly. On `pull_request`, `all-jobs-passed` needs only the fast jobs. The heavy suites run only on `merge_group`.
- This drops probes L1 and L2. It also drops L2's posted `all-jobs-passed` status.
- L2 opens a safety hole. The ruleset pins no app id (main-branch-protection.md:36), and no hook covers `POST statuses`, so any session could post success on a merge-group sha by mistake.
- It gives up the full CI result on the PR before review. That result then comes only from lane-lint. Whether a cloud session can run lane-lint was not checked.

**Gaps**
- No lane shrinks the PR run. Lane A only adds `merge_group`. Even if L1 or L2 passes, the full PR run (about 271 job-min) still starts on ready. That gives the plan's own about 600 job-min, not 317-360. Section 6's good case needs a lane that moves the heavy suites to `merge_group`, or cancels the PR run on join.
- The records page will conflict in groups. Each merge rebuilds docs/records.md (commit 919fe97b72 adds one line). Two queued PRs healed against the same main may conflict in their merge group, and the queue then ejects one. The plan does not handle this.
- Number claims will collide in child repos. A second PR claims against a main that does not yet hold the first PR's claim. That matters for child repos that claim numbers and adopt a queue rule (banchi, degen and q_max claim numbers).
- Lane D also needs a red case for a `statuses` write outside merge.py, if L2 stays.
- One act is not needed: "Give merge groups their own concurrency group (:30)". A `merge_group` event already falls to the `github.run_id` group with no cancel (checks.yml:30-31).
- One probe is missing for item (6). Probe 4 always ran 5 builds at once. One build at a time (`max_entries_to_build` 1) with group sizes up to 5 was never tried. That setting may cut runs per group, so "group size cuts merge commits, not runs" is unmeasured.

Files: /Users/shivinate/Developer/claude-settings/hooks/ci_wake.py, /Users/shivinate/Developer/claude-settings/.github/workflows/checks.yml, /Users/shivinate/Developer/claude-settings/docs/decisions/main-branch-protection.md, /Users/shivinate/Developer/claude-settings-group-plans/merge-queue-probes.md

## Sim Manager picks after the refuter (20:23 CST Nov 28, undoable)
- Take the refuter's simpler route as the design to probe: on a PR, `all-jobs-passed` needs only the fast jobs; the heavy suites run only on the merge group, under the same check name (probe 2 already showed this pattern). Drop probes L1 and L2 and the posted status (a safety hole).
- Probes still owed on swlshiv/merge-queue-probe: cloud C1 to C4 (the owner starts the cloud session); one more local probe, asked of the org-move session 20:23: one build at a time (max_entries_to_build 1) with group sizes up to 5, counting runs per merged PR.
- Open design points the build plan must answer before any lane: who runs the after-merge steps when no wake exists for MERGED (a new wake costs a process; or the next --confirm plus session end); the records page rebuilt by two queued PRs conflicting in a group; number claims in child repos that claim numbers; recovery from a broken check in a cloud session (ruleset write unmeasured there).
- Owner question to bring: heavy suites leave the PR run (pick 12).

## Revision with the owner's tournament batching (Plan agent, Opus, 20:37 CST Nov 28; asked after the owner's 20:22 question)
The revision recommends route (iii), built in stages: first build the owner's batch verdict, then put the integration PR through the GitHub merge queue once the cloud probes pass. Batching is where the measured savings come from: PR 3993 (the 26-member batch) cost about 57 job-min per member, against about 348 per lone merge today. The queue adds what batching cannot: main only ever gets a tested merged tree. Everything in my earlier plan stands except the lane changes listed at the end.

**10. Three routes on the owner's measure** (ruling `own-merge-or-combine-by-speed`, 14:12 CST Nov 15, protects against one fixed merge form when another is faster | holds; all three keep it.)

New measure of PR 3993 ("batch-nov25-consultant"; REST, 20:35 CST Nov 28):
- It opened 02:55Z and merged 11:42Z Nov 26, so 8 h 47 min from open to merge.
- 12 runs on its branch, 4 of them full: 389 job-min red, 340 and 371 cancelled, 374 green. That is 1,474 job-min, about 57 per member if all 26 landed. How many landed is unread, and so are the members' own runs.
- The final green run took 94 min, under load.

(i) Combine train alone, finished:
- **Cheap and efficient:** one integration PR run plus one push run per k members. About 57 job-min per member, measured once (PR 3993); about 348 for a lone merge today (P8).
- **Fast:** slow per batch, fast per member. Route (i) changes nothing for the lone first item, which still takes the lint path, 8-10 min.
- **Accurate:** one run tests the k lanes together, against the base as it was at build time. Main can move after that, so the 18:23 Accepted gap stays.
- **Red member:**
  - The fold drops a member that clashes with main or with the batch, by name (combine_train.py:16-20, :33, :39).
  - A member that breaks only when combined turns the whole run red. Nothing finds which member: PR 3993 had 1 red run and 2 cancelled ones, and the cause is unread.
- **Still to build:** `batch_verdict` in place of `BUILD_THRESHOLD = 10` (merge.py:3367). `combine_hint` (:3401) must read reviewed drafts, not ready PRs (Design item 2). The consultant's batch-runner hat (item 3) is also unbuilt.
- **Parity:** git plus REST, so local and cloud alike (merge.py:288). Lane lint is local, as today.
- **Probes:** none.

(ii) GitHub merge queue alone, fast-PR form (the refuter's route):
- **Cheap:** per PR, one merge-group run of about 271 job-min, plus restarts (unmeasured at 40 min). The PR run takes seconds (probe 2: 13 s), and the push run is skipped.
- **Fast:** the lane waits 0 min. Main gets the PR after the queue wait plus about 40 min.
- **Accurate:** every main tree is tested as merged.
- **Red member:** the queue ejects the entry and rebuilds the groups behind it. Probe 4 wasted 1-2 runs per red entry.
- **Still to build:** lanes A-F, the fast-PR lane, a merged wake (the refuter: ci_wake.py has none), and a fix for two queued PRs whose records-page rebuilds conflict in one group.
- **Parity:** unknown until cloud probes C1-C4.
- **Probes:**
  - C1-C4.
  - One build at a time with groups of up to 5 (Sim Manager's pick, 20:23 CST).
  - Two queued PRs that each rebuilt docs/records.md.

(iii) Both: the tournament fold builds one integration PR (or leaves a lone PR), and that PR goes through the GitHub merge queue:
- **Cheap:** about 271/k job-min per member for the one merge-group run (computed, unmeasured), plus a seconds-long PR run. The push run is skipped. At k=26 that is about 10 job-min per member.
- **Fast:** the lane waits 0 min. The batch verdict picks lone or folded by speed, as ruled.
- **Accurate:** as in (ii). The records page is rebuilt once per integration PR, not once per member, so page conflicts in a group are fewer.
- **Red member:**
  - The fold still drops a clashing member by name before the PR joins the queue.
  - A red merge group ejects all k members at once. The tool must then fold again without the red member, named from the failing test's files. That step is not built.
  - Until it is built, one red member costs k members a rebuild. This is the main failure class of the route.
- **Still to build:** (i)'s items, plus (ii)'s, plus the re-fold after an ejection. `close_members_landed` (:5865, called at :6484) moves into `--after`.
- **Parity:** as in (ii).
- **Probes:** (ii)'s, plus one integration PR that holds many branch merges going through the queue. Read: are its members left open, and does main's tip equal the merge-group sha?

**Recommendation: (iii), in stages.**
- Stage 1 is (i)'s `batch_verdict`, which needs no probe. It gives the measured cost cut now, locally and in cloud alike.
- Stage 2 adds the queue once C1-C4 pass. If they fail, (i) alone stands with full parity, and the queue stays off.

**What changes in lanes A to F**
- New lane G, `batch-verdict`, runs first:
  - Changes: merge.py `BUILD_THRESHOLD` and `combine_hint`.
  - Red tests: in merge/test_combine_train.py and merge/test_merge.py, a backlog where k lane lints are slower than one batch lint plus one rebuild folds; one where they are faster merges alone; an unknown input goes alone.
  - Proof: `verdict pytest merge/test_combine_train.py merge/test_merge.py`.
  - It lands before C, since both edit merge.py.
- A: also gives the fast-PR form. On `pull_request`, `all-jobs-passed` needs only the fast jobs; the heavy suites run only on `merge_group`. This needs the owner's pick 12 (heavy suites leave the PR run). Drop the concurrency act; the refuter showed it is not needed.
- C:
  - An integration PR joins the queue like a lone PR.
  - `close_members_landed` and the idle-lane steps move into `--after`.
  - A red test: an ejected integration PR folds again without the named red member.
  - `--after` needs a merged wake in hooks/ci_wake.py, which does not exist (the refuter). It costs one wake, not a watcher, but it is still an open design point.
- E: also rewrite the session-tiers bullet "Merge alone or combine": the integration PR goes through the queue.
- Probes: add the integration-PR entry probe to section 2. Drop L1 and L2 per the Sim Manager's pick.
- B, D and F are unchanged.

**Deviation:** my first pass left out batching, because the brief left it out and I did not search session-tiers for it. A prior-work check over the decisions folder would have caught it; the memory note `prior-work-check-before-build` names that check, but no guard enforces it for Plan agents. The guard to build is queued as `step:plan-prior-work-grep`, not yet filed.

Files:
- /Users/shivinate/Developer/claude-settings/docs/decisions/session-tiers.md
- /Users/shivinate/Developer/claude-settings/merge/combine_train.py
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings-group-plans/merge-queue-plan-3.md
