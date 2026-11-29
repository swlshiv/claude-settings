# Merge queue stage 2: build plan (Opus, 22:17 CST Nov 28)

## Task brief (word for word)
Task: write the stage 2 build plan that turns on GitHub's merge queue for swlshiv/claude-settings, now that every probe is done. Read only.

Read first, in /Users/shivinate/Developer/claude-settings-group-plans/: merge-queue-plan-3.md (plan 3, its refuter verdict, the Sim Manager picks and the 20:37 revision), merge-queue-probes.md (every probe line, including 8, 9 and the cloud probes C1 to C4 appended 22:06 CST Nov 28). Then the code on origin/main of /Users/shivinate/Developer/claude-settings: merge/merge.py (the REST merge call, `confirm`, `relayed_head_holds`, `BUILD_THRESHOLD`), merge/combine_train.py, .github/workflows/checks.yml (event gates, `all-jobs-passed`), actions/push-skip/push-skip.py, the ruleset writer protect.py, hooks/guard_merge.py `MERGE_TOOLS`. Do not switch branches.

Owner's governing words (typed by him; treat as arguments with their outcome, not walls):
- 20:29 CST Nov 28, on batching versus the queue: "I thought both are supposed to be done in parallle wasn't the goal kinda both?" Both go forward together.
- Tournament batching is his design, on main in the roles record under the bullet "Merge alone or combine, by the situation" (8 to 4 to 2 to 1 fold; no fixed count, 15:27 CST Nov 25; the count of 10 is ruled out). A lane is building `batch_verdict` in merge/combine_train.py now (branch batch-verdict), which replaces `BUILD_THRESHOLD`.
- Outcome he wants: "cheap, fast, efficient, accurate, effective merging". 20:21 CST Nov 28: "breaking things out into smaller pieces means it's easier to know what fails and then when a rerun is needed less stuff needs to be re run".
- Local and cloud sessions behave alike. A repo changes to fit a shared tool, never the tool to fit one repo; the merge tool is shared by child repos, some with no CI.
- Standing rulings the queue touches: a PR may merge onto a red main (Q5 v); never merge a PR whose own run is red; main requires no status check today (ruling own-all-jobs-passed-removed); lane-lint PASS or a green PR run is the merge proof; watching must cost less than what it watches.

Probe facts to build on (verify each against merge-queue-probes.md, and mark any you could not find): REST merge returns 405 under a queue; GraphQL enqueue works locally and is blocked in the cloud (403); the GitHub MCP auto-merge call enqueues from the cloud; with no required check a red PR merges through the queue; a skipped required check reads as a pass; an admin bypass skips the queue; one merge_group run per entry even with merge 5; a red PR in a group is ejected and the others merge with no wasted run; a heavy job can skip on the PR run and run for real in the group.

The plan states:
1. Premises, each marked measured, read, ruling or assumed, with its source.
2. The design: how the merge tool adds a PR to the queue locally and from the cloud by one code path where possible; which check is required and on which events each job runs (PR run cheap, group run full, or another split, with job-minutes from the measures in plan 3); how tournament batching and the queue work together (who folds, what a red member costs); what happens on a red main; what child repos with no CI do (the default stays off).
3. Every standing ruling it departs from, each with a Departs-from line and what protects that ruling's outcome afterwards.
4. Lanes, in order, each with files, red tests first, and the one bounded proof command; which lanes can run at the same time and which collide (merge/merge.py with the batch-verdict branch and PR 3961; checks.yml with PR 4037).
5. Rollout and rollback: how to turn it on for claude-settings only, how to turn it off in one act, what is measured in the first day (minutes per merge, queue wait, ejects).
6. Questions that need the owner, in his question form (Goal, Problem with its stake, Based on, Departs from, options each with Gain and Lose, a recommendation), only where a ruling changes; mark none blocking.

Report cap 90 lines.

## Plan (word for word)
The queue can go on for claude-settings with one GitHub act in both session kinds. Locally the merge tool turns on auto-merge by GraphQL. In a cloud session it prints one `mcp__github__enable_pr_auto_merge` call (probe C2). A local session has no GitHub MCP server (`~/.claude.json` lists only `rea`; the repo has no `.mcp.json`), so the transports differ. Batching (the 8→4→2→1 fold) runs before the queue, because the queue's own grouping saves no runs (probe 8). Three traps must close before the ruleset is written: the rollup skips on a merge group, `check.sh` refuses event skips, and rollback is not one act today. I read origin/main at `34501e1aed`. The brief named no `gh` call, so I made none.

**1. Premises** (premise-format; "probe N" is a line of merge-queue-probes.md; checked 2026-11-28)
- P1 [measured] REST `PUT pulls/N/merge` answers 405 under a queue. Source: probe 1. Holds.
- P2 [measured] GraphQL enqueue works locally. In a cloud session GraphQL answers 403. Source: probe 1, C1. Holds.
- P3 [measured] In a cloud session the MCP auto-merge call joins the queue: at once on a green PR, after green on a pending PR. Source: C2. Holds. Unknown: whether the call pins a head.
- P4 [measured] With no required check, a red PR merges through the queue with no run. Source: probe 3. Holds.
- P5 [measured] A skipped required check counts as a pass. Source: probe 2b. Holds, and it is live: the rollup's `if` is pull_request-only (checks.yml:3747), so it would skip on every merge group.
- P6 [measured] The admin bypass skips the queue. Source: probe 6. Holds.
- P7 [measured] One merge-group run per entry, even with merge size 5. Source: probes 4 and 8. Holds.
- P8 [measured] A red entry is ejected and the others merge with no wasted run. Source: probe 8c. Holds only at build count 1. At build 5, probe 4 wasted 1-2 runs per red entry.
- P9 [measured] A heavy job can skip on the PR run and run in the group. Source: probe 9. Holds, but only with the probe's lax rollup. This repo's `check.sh` fails any job-level skip that scope-skips does not name (actions/all-jobs-passed/check.sh:11-21).
- P10 [read] Job-minutes per merge, from plan 3 P8: PR run mean 271 job-min, push run 244, about 348 per merge today, about 57 per member for PR 3993. Source: merge-queue-plan-3.md:23,94,184. These are totals only. The split per job is unmeasured, and `checks` alone took 42.9 min (plan 3, line 8), so it is not a fast job.
- P11 [read] The merge tool merges by REST PUT (merge.py:2323). `ruleset_names` reads `rules/branches/<base>` (merge.py:1722). The after-merge steps run inside `confirm` (merge.py:6467-6490). Holds.
- P12 [read] `guard.py:7461` lets any `MERGE_TOOLS` call through on a green head (guard_merge.py:116). Under a queue, that skips the merge tool's claims and records-page heal. A hole to close.
- P13 [read] `ci_wake.py` starts a watch only on a ready mark (ci_wake.py:1-12). It has no wake for "merged", and its deadline is 3300 s (:56). Holds.
- P14 [measured] 76 of 218 first-parent commits on main since Nov 21 touch docs/records.md. Two queued entries that both heal the page may conflict. Source: `git log origin/main --since=2026-11-21 --first-parent -- docs/records.md`. Whether they conflict in a group is unmeasured.
- P15 [read] claude-settings claims no record numbers (`kinds: []`, per plan 3 P14). Child repos that claim numbers would collide under a queue.
- P16 [ruling] Local and cloud sessions behave alike (owner, 10:48 CST Nov 25). Home: NO HOME YET (`git grep` finds none).
- P17 [read] The batch-verdict branch replaces `BUILD_THRESHOLD`, at merge.py:3367 on main, with `combine_train.batch_verdict`. The verdict weighs seconds of lane lint, not merge-group minutes (origin/batch-verdict combine_train.py:153). Holds.
- P18 [assumed] PR 3961 is branch cancelled-run-reruns-failed-only and PR 4037 is branch checks-needs-cut. Unknown, because I read no PR numbers. Also unknown: whether a queue merge fires a `push` run (the probe repo had no push trigger, probe 7c), and whether a cloud session can run lane lint.
- Glossary: "integration PR" says its run is "the only CI run for the batch" (GLOSSARY.md:28). The group run departs from that. The glossary has no row for "GitHub merge queue" or "merge group", so lane E adds them.

**2. Design**
- **Joining the queue.**
  - New `Host.base_rules()`: one memoised read of `rules/branches/<base>`, which `ruleset_names` and a new `queue_rule()` share (merge.py:1722).
  - Under a queue rule, `--confirm` runs every check, claim and heal as today, then turns on auto-merge instead of sending the PUT. Locally that is GraphQL `enablePullRequestAutoMerge` with `expectedHeadOid`. In a cloud session it writes a REST ticket comment naming the head (like `lint_body`) and prints the MCP call.
  - The tool hands off only after the fast run is green on the reviewed head, so the PR joins at once.
  - Probe C5 first: the CCR REST route `PUT .../ccr/auto_merge` that the 403 reply names. If it passes, the tool itself joins the queue in both session kinds by REST, as one code path.
- **Required check.** `all-jobs-passed`, in one ruleset that also holds the queue rule, with no bypass actor. It pins the Actions app id 15368, so a posted status cannot satisfy it.
- **Which jobs run on which event.**
  - PR run (fast): scope, the two skip jobs, and a new `pr-lint` job holding the PR-only steps now inside `checks` (for example checks.yml:569-574).
  - Group run (full): today's PR job set, scoped by `merge_group.base_sha` (checks.yml:184, ci-scope.sh:40,53).
  - Daily-only jobs run only on schedule or dispatch (gates at :2036, :2107, :2369, :2883, :3071 and the shards in the same form), so a red daily never ejects an entry.
  - The scope job reads the ruleset (one REST GET). Heavy jobs skip on pull_request only while it reads a queue rule. A failed read means a full PR run.
- **Job-minutes per merge** (computed from P10).
  - Lone PR: about 271 for the group run, plus a small fast run (unmeasured), plus a push run of about 0 (push-skip skips a group-head sha). Today: about 348.
  - Batch of k members: about 271/k per member.
  - The lane waits 0 min. Time to main is the queue wait plus about 40 min, against 8-10 on today's lint path.
- **Batching with the queue.** The batch runner folds first; the queue only tests and lands. Settings: merge size 1, build count 5 (the parallelism today's PR runs have).
- **What a red member costs.**
  - A lone PR: its own group run, plus 1-2 rebuilt runs behind it at build 5.
  - An integration PR: all k members are ejected. Lane I then queues the fold's two halves as new integration PRs and repeats, about log2(k) extra runs to isolate one red member. That serves the owner's 20:21 words ("smaller pieces").
- **Red main.** Every main commit is a tested group commit, so a merge-caused red needs a job outside the group, or drift. A red that drifts into every group ejects every entry.
  - Protectors: the fix jumps the queue (`jump:true`, probe 5), and turn-off is one act.
  - Parity gap: a cloud session cannot jump, since jump is GraphQL only.
- **Child repos.**
  - No queue rule means `queue_rule()` reads false and the PUT path is unchanged. The cost is the memoised GET, already read under every setting but "none".
  - The tool refuses to join a queue that has no required check (P4), or one in a repo whose stamp claims kinds (P15). The default stays off.

**3. Departures**
- Departs from: `own-all-jobs-passed-removed`, which kept merges from waiting on a slow required check. Afterwards the required check on the PR is the fast run, and the slow run happens in the queue, where nobody waits.
- Departs from: `own-merge-on-lint-pass` and M3 (lane-lint PASS or green run merges). The PASS now joins the queue; it no longer merges. The lane still waits 0 min, but time to main grows by about 30 min.
- Departs from: Q5 v (`no-merge-onto-red-main`), which kept lanes from waiting behind a red main. Afterwards: tested main commits, a jump for the fix (local only), and one-act turn-off.
- Departs from: ruling r's admin bypass and the "Acts the cloud refuses" grant, which covers only the form with no check. Recovery from a broken check becomes the turn-off act below. In a cloud session that act is unmeasured (refuter, main-branch-protection.md:37).
- Departs from: GLOSSARY "integration PR" (the only CI run). Its PR run becomes the fast run.
- Holds, stronger: "never merge a PR whose own run is red". Watching stays cheap: one wake per entry (lane H).

**4. Lanes.** Each starts with red runs through `bin/red-run` (test-practices P2, P3), and tests each rule on the cases it allows (P11). Merge practices used: M2 (the main run stays judged), M3 (rewritten in lane E), M7 (rebuild the page, never union).
- **G, batch-verdict.** Already building. It lands first on merge.py.
- **A1, ci-merge-group** (changes nothing until a queue rule exists).
  - Files: checks.yml (the `merge_group` trigger, the `if` at :3747 and :3815, the daily-only allow-list, BASE_SHA), ci-scope.sh, push-skip.py.
  - Red cases: the rollup skips on a merge group; a daily-only job starts on a merge group; a merge group is not scoped; a group-head push does not skip.
  - Order: after checks-needs-cut, which edits the same rollup rules.
  - Proof: `verdict pytest lint/test_all_jobs_passed.py lint/test_ci_scope.py lint/test_push_skip.py`.
- **A2, fast-pr-split.**
  - Files: checks.yml (the scope output that reads the ruleset; the heavy jobs' `if`; the `pr-lint` job), check.sh and action.yml (an `event-skips` allowance, valid on pull_request with the queue on only).
  - Red cases: the allowance passes on a merge group; the allowance passes with the queue off.
  - It changes a check's verdict, so it gets a reviewer.
  - Proof: `verdict bash actions/all-jobs-passed/test_action.sh`.
- **B, queue-ruleset.**
  - File: protect.py, which gets a `--queue` form.
  - Red cases: a queue rule with no check; a queue rule with a bypass actor; a check with no app id.
  - Gets a reviewer.
  - Proof: `verdict pytest skills/project-ops/tests/test_scaffold.py`.
- **C, merge-enqueue.**
  - File: merge.py.
  - Red cases: no PUT is sent under a queue rule; the lock is held until the PR joins; a queue with no check, or in a repo that claims numbers, is refused; a green run whose suite job was skipped by event is no proof on the PUT path (this is the second half of one-act rollback); `merge --after` runs the steps at :6467-6490 and `close_members_landed`.
  - Order: after G and cancelled-run-reruns-failed-only; all three share test_merge.py.
  - Proof: `verdict pytest merge/test_merge.py`.
- **D, guard-enqueue.**
  - Files: guard.py:7461 and guard_merge.py.
  - Red cases: under a queue, a `MERGE_TOOLS` call with no ticket for the live head is refused; `gh pr merge --auto` is refused; a GraphQL enqueue or auto-merge mutation sent outside merge.py is refused.
  - Proof: `verdict python3 hooks/test_guard.py`.
- **H, merged-wake.**
  - Files: ci_wake.py and the hook matcher at settings.json:429.
  - Red cases: an enqueue starts one watch, which wakes once on MERGED or on leaving the queue and then runs `merge --after`. If the 3300 s deadline passes first, it wakes "unknown, still queued", and the next `--confirm` runs `--after`.
  - Proof: `verdict pytest hooks/test_ci_wake.py`.
- **I, eject-refold.**
  - File: combine_train.py.
  - Red case: an ejected integration PR builds its two halves.
  - Order: after G and C.
  - Proof: `verdict pytest merge/test_combine_train.py`.
- **E, queue-records.**
  - Files: main-branch-protection, no-merge-onto-red-main, merge-needs-current-base, push-skip-on-proven-tree, merge-practices M3, the session-tiers bullet, skills/ci-hygiene/SKILL.md:125, and two GLOSSARY rows.
  - Gets a reviewer.
  - Proof: `verdict merge --lane-lint <pr>`.
- **Can start now in parallel:** A1 (once checks-needs-cut lands), B, D, H, E.
- **Collisions:** merge-405-reads-main touches merge.py, guard.py, checks.yml and ci-scope.sh. Its state is unknown.

**5. Rollout and rollback**
- Before the write, run probes C5, L4 (local `enablePullRequestAutoMerge`), the REST `auto_merge` field after an eject, two queued PRs that each heal records.md, and the push run on a queue merge, all on swlshiv/merge-queue-probe.
- Turn on: lanes A1, A2, B, C, D and H merged. Then the owner runs `protect.py --repo swlshiv/claude-settings --queue --confirm` (lane B's new form); it writes the ruleset on claude-settings only.
- Turn off, one act: delete that ruleset. The next PR run is full again (A2's read), and the PUT path refuses fast-only runs (lane C).
- First day: job-min per merge and fast-run minutes (REST jobs), queue wait (enqueue to merged), ejects and their causes, and wasted runs at build 5.

**6. Owner questions** (none blocking; meanwhile lanes A1, B, D, H and E build)
- **Q1. Turn on the GitHub merge queue on claude-settings.**
  - Goal: "cheap, fast, efficient, accurate, effective merging".
  - Problem: main is tested only after a merge, and each merge costs about 348 job-min.
  - Based on: P1-P10.
  - Departs from: `own-all-jobs-passed-removed`, `own-merge-on-lint-pass`, Q5 v, and the heavy suites leaving the PR run (pick 12).
  - a) Queue, fast PR run, full group run. Gain: every main tree is tested, about 271 or 271/k job-min, the lane waits 0. Lose: time to main grows from about 10 to about 40+ min; a cloud fix cannot jump.
  - b) Queue with a full PR run. Gain: suites still run before review. Lose: about 600 job-min per merge.
  - c) Leave it off and batch only. Gain: no departure. Lose: the untested merged tree and the push run per merge stay.
  - Recommend a.
- **Q2. A queue ruleset with no bypass.**
  - Goal and Problem: probe 6, the bypass skips the queue.
  - Based on: probe 6.
  - Departs from: ruling r's bypass, and the grant's no-check form.
  - a) No bypass. Gain: the queue cannot be routed around. Lose: recovery is a ruleset delete, unmeasured in a cloud session.
  - b) Keep the bypass. Gain: nothing useful. Lose: the hole stays.
  - Recommend a, and his word for the write, which the grant does not cover.

Files:
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/merge/combine_train.py
- /Users/shivinate/Developer/claude-settings/.github/workflows/checks.yml
- /Users/shivinate/Developer/claude-settings/actions/all-jobs-passed/check.sh
- /Users/shivinate/Developer/claude-settings/actions/push-skip/push-skip.py
- /Users/shivinate/Developer/claude-settings/skills/project-ops/scripts/protect.py
- /Users/shivinate/Developer/claude-settings/hooks/guard.py
- /Users/shivinate/Developer/claude-settings/hooks/ci_wake.py

**Deviations:** I ran `git fetch origin main`, which wrote FETCH_HEAD. That was a ref write a read-only agent should not make. No branch moved.

**Next:** a refuter gets the brief and this plan (decision `plan-refuter`).

## Owner note, 22:22 CST Nov 28
On the plan's three departures: "Ya cuz idk if u told that refuter/plan about how there's also the stable branch yanno?" The brief left out the `stable` branch (sessions install from it; it moves only on a green main). Sent to the refuter at 22:23 as tests 8 and 9. Any later plan brief on merging names `stable` as a premise.

## Refuter verdict (Opus, 22:23 CST Nov 28): revise (written before the stable-branch tests 8 and 9; those follow)
1. Job-minutes are a wash for a lone PR: plan 3 computed 317 to 360 job-min per merge at build count 5 with rebuilds, against today's 348; the saving comes from batching (lane G), not the queue. Rewrite Q1's problem line.
2. Add option d, the fast variant: the admin bypass (pull_request mode) sits on the queue rule; the merge tool keeps REST-merging lone lint-PASS PRs in 8 to 10 min and sends only integration PRs to the queue. Keeps own-merge-on-lint-pass, Q5 v and ruling r. Gives up: lone-PR main trees stay tested after merge, as today (2 red of 57 main runs). Unknown: whether a cloud REST merge carries the admin bypass (one probe call). The only forced departure is own-all-jobs-passed-removed.
3. Lane A2 needs no check.sh or action.yml edit: check.sh:13-21 already passes a skipped job when scope-skips names it and its scope flag is "false".
4. Smallest slice for a one-day trial: A1, B, a minimal C (local GraphQL enqueue only), a short E recording the trial grant. Defer A2, D, H, I. Name who runs `merge --after` and the refold by hand.
5. Rollback is not one act: deleting the ruleset leaves auto-merge armed on queued PRs, which may then merge on fast-only runs. Probe: arm two PRs, delete the ruleset, observe. Until then turn-off is "delete the ruleset, then disarm each armed PR".
6. Run probe C5 before lane C; the one-code-path claim is unknown. Fallback alike in both: a label write plus a workflow enqueue with an App token (unknown whether that starts a merge-group run).
7. Collisions missed: lane E rewrites the roles record (batch-verdict edits it) and no-merge-onto-red-main.md; A1 and A2 both edit the checks.yml rollup and must follow checks-needs-cut in sequence; batch-verdict edits docs/map/merge.md; branch merge-405-reads-main overlaps A1, C, D by file, state unknown.
8. Time to main today is 8 to 10 min only at idle; 30 to 120 min under load (draft-until-reviewed.md:14). The queue path is wait plus about 40 min in every case. Q1 states both.
Premises that fail: the ruleset GET is new for claude-settings (it is first-proof, merge.py:344-346); without lane H the local install lags main after every queue merge.

## Refuter, after the stable-branch tests (22:25 CST Nov 28): revise, firmer
- With `stable`, a red main never reaches sessions (stable.yml:3-5). Harm left: the fix-or-revert lane and noise on PR runs branched from a red main: 2 red of 57 main push runs since Nov 25. That does not justify three ruling departures plus about 30 min more on every merge (13 a day). The full-queue option (Q1 a) is not justified.
- Batching plus `stable` already gives both outcomes: the cost cut (about 57 job-min per member, measured on PR 3993) and a red main kept from sessions. Recommended: the queue for integration PRs only, lone lint-PASS PRs keep merging by REST; one forced departure (own-all-jobs-passed-removed).
- New gap: stable.yml moves `stable` only after a green push or schedule run, never a merge-group run; push-skip.py reads only pull_request and push runs. Lane A1 needs a red case: a queue merge's push run skips on the group proof and still moves stable.
- Measure time to `stable`, not time to main: that is when sessions get a change. Neither side's time to stable is measured.
- The queue would not fix the daily run (red 4 of 4), since daily-only jobs stay out of the group.
