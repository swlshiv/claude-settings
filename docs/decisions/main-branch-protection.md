# main branch protection

## The ruling

Owner, 2026-12-21 19:57 CST: the 2026-11-15 19:08 CST removal of the one status check (ruling `own-all-jobs-passed-removed`) does not apply to swlshiv/claude-settings. The `all-jobs-passed` job in `.github/workflows/checks.yml` still runs the shared action `actions/all-jobs-passed`.
Owner, 2026-12-22 15:06 CST, in chat: every repo's `main` gets a merge queue.
Owner, 2026-12-22 15:06 CST, answering waiting-page item 1259 (may a child repo with a merge queue require `all-jobs-passed`) with its Yes option: the queue's ruleset requires `all-jobs-passed`. The question named public repos; the answer covers all repos. For a repo whose queue is on, this supersedes the 2026-11-15 19:08 CST removal and the no-status-check form of ruling r. A repo whose queue is not yet on keeps both. See Merge queue, not yet on.
Owner ruling r (2026-11-11 16:43 CST) puts `main` in a ruleset. The 19:08 CST removal applies to the shared form for the other repos. See Built, not yet live, and Ruled, not yet built.
`.github/stamp.json` `merge.requiredChecks` is `"first-proof"` on `main`: the consultant's pick of 13:58 CST, Nov 24 2026, undoable and not a ruling; the owner may reverse it. A lint-passed head still merges at once under ruling `own-merge-on-lint-pass` (2026-11-15 18:21 CST, decision `merge-practices`). Decision `merge-needs-current-base` defines `"first-proof"`, and decision `private-repos-no-ci` defines `"none"`. Under `"none"` and `"first-proof"` the `merge` tool reads no check name from the ruleset or from classic protection. Under `"protection"` it reads the check names
from `main`'s ruleset first, then from classic branch protection (see Built, not yet live). Changing a repo's protection is the owner's to do, unless a grant covers it (see the
temporary grant below).
Built-today lines in this record were not re-read by the edit of 2026-11-12 11:27 CST, nor by the edit of 2026-11-15. No live setting was read.

- `all-jobs-passed` needs every job that runs on a pull request, except `ci-done`, which needs it. It fails
  when a needed job failed, was cancelled or was skipped. `lint/test_all_jobs_passed.py` goes red when such a
  job is missing from its `needs`.
- `all-jobs-passed` runs on a pull request and on a merge queue group (its `if:` admits `merge_group`; `checks.yml` at commit 0934d9fc23a). The 13 Windows shard jobs run only on a daily schedule and a
  manual dispatch (decision `windows-prs-run-marked-tests`), so they are not in its `needs`. On main their own
  job results are the verdict.
- A job that a scope flag turns off skips its steps, not the job, so it ends green, not skipped. Cost: a
  pull request that turns every flag off still starts its 7 Windows base jobs, which skip every step. No
  macOS job starts on a pull request.
- A draft PR runs `scope` and the lint jobs (`checks`, `checks-2`, `checks-3`). The heavy jobs skip, and `all-jobs-passed` skips on a draft, unless the base has a merge queue (its `if:` then admits a draft whose `draft_unqueued` is `false`; decision `draft-until-reviewed`).
- A merge needs a pull request and no approval.
- Today's classic protection has `strict` false (`strict` requires the branch to be up to date with main).
  GitHub merges a PR that lacks main's newest commit. The `merge` tool refuses it (`merge-needs-current-base`: a merge needs a green run on the current base). The refusal lifts only for a small base move (`small_base_move` in `merge/merge.py`; decision `merge-needs-current-base`). A small base move holds when main has no change since the merge base. Otherwise all four conditions must hold. Main's paths since the merge base share no path with the batch's (the records page aside). The merge of the head and main is clean. The scope turns no job on for main's paths. The lints and affected suites pass on that merge. If any one fails, the refusal says to merge main into the branch, push, and run again.
- Today's classic protection includes admins (`enforce_admins`), so it binds the owner. Bypass, below, is ruled and built in
  `protect.py`'s form. It is not live.
- `protect.py` (project-ops, the script that sets a repo's `main` rule) builds the ruled ruleset: active, on the branch, deletion and non_fast_forward (force-push) blocked, and the Admin role as its one bypass actor, on pull requests only. Its code still names `all-jobs-passed` as the one required check and refuses any other name. For a repo with no queue, removing that check is builder work, not made by this edit (a repo with a queue keeps it, owner, 2026-12-22 15:06 CST): `hooks/required_check.py` (`REQUIRED_CHECK`), beside `protect.py` and `merge/merge.py`. It writes no classic protection. A new ruleset sends `strict_required_status_checks_policy` false, because the REST API requires the field. The ruling names no strict value, so that false is planned, not ruled. An update keeps the held ruleset's own strict value.
- Today, classic protection blocks force pushes and branch deletion. No repo has the shared-form ruleset yet. swlshiv/claude-settings `main` has merge queue ruleset 29362865 (lane brief; not re-read by this edit).
- The owner's 19:08 CST, 2026-11-15 report of the one check removed applies to the shared form only (see The ruling); not re-read by this edit. A new job goes in the `needs` of `all-jobs-passed`, which reports a status that the shared form does not require. Merge stops when a pinned `merge.requiredChecks` list in `stamp.json` differs from a non-empty list from the ruleset (or from classic protection, when the ruleset names no check), and names both sets. An empty or unreadable list does not stop it: the pinned list stays in force, and an unreadable one is said aloud, an unreadable ruleset included. It is not read as classic protection instead (`refuse_pinned_mismatch`, sweep row `pinned-mismatch`; roadmap step c189, the merge tool and branch protection work).
- The switch is one `protect.py` write, to a ruleset. The preview and set below write the removed one-check form, which does not apply to this repo: do not run `--confirm` for it. Preview
  `python3 ~/.claude/skills/project-ops/scripts/protect.py --repo swlshiv/claude-settings --check all-jobs-passed`,
  then the same with `--confirm`. With no ruleset on the branch it POSTs one. With a ruleset that differs from the ruled form it PUTs that ruleset in place: its other rules, its conditions and its strict value stay. A ruleset already in the form is left alone, and a ruleset that holds a queue is never edited (see Queue form). The preview names what differs, such as the checks the ruleset holds now.
  Classic protection pinned app id 15368 (GitHub Actions) (last read 2026-11-03 19:19 CST, before the 19:08 CST ruling: `checks` [{all-jobs-passed, 15368}]). The ruled ruleset body names only the check's context, with no `integration_id`, so it pins no app id. Whether GitHub pins one on its own is unmeasured. The classic write needed the
  shivinate7 login: `ssemwal-cdc` has push, not admin. A handed block (commands handed to the owner to run, decision `act-in-place`) takes its login through GH_TOKEN from `gh auth token -u shivinate7`. A cloud session acts as `shivinate7` with admin, but the auto-mode classifier refused its direct classic PATCH as a CI bypass. Whether it refuses the ruleset POST or PUT from `protect.py --confirm`, and whether a ruleset write needs admin, is unmeasured.
  The owner set the one check on 2026-10-31 by direct call (waiting-page item 101), not `protect.py`. The 19:08 CST removal does not apply to this repo. The coordinator's read-back of that setting showed strict false. No read-back has followed the ruling.
- Before every merge, read the checks yourself and refuse on red. The `merge` tool reads its checks
  from the ruleset first, then from classic branch protection (see Built, not yet live). Under `"none"` it reads none.
- Owner ruling, 2026-10-28 (waiting-page item 33 a): a rename of required checks switches branch
  protection in the merge act. The owner switches it, then the batch merges at once.
- PR #2606, the grant text that adds the ruleset move, is merged (commit 16a9f81f220, "Merge lane #2606 into batch 95", is on origin/main). A session on the owner's computer runs the move of `main` to the ruleset under the standing grant "Acts the cloud refuses".

Reason: agent rules alone did not stop red merges.

## Merge queue, not yet on

Facts, not rulings. Owner ruling: see The ruling.

- The org plan reads enterprise (`gh api orgs/swlshiv`, per the lane brief; not re-read by this edit), so a private repo can have a queue. q_max is compassdc/q_max (owner, 2026-12-22 15:16 CST: counts for this rule). REST read: private, not archived, admin true. The compassdc org plan is not shown, so private merge-queue support there is unknown. The old swlshiv/q_max is archived and takes no queue.
- A repo's queue waits until its workflow has a `merge_group` trigger and its `all-jobs-passed` job's `if:` admits `merge_group`. A skipped job satisfies a required check (decision `draft-until-reviewed`). `checks.yml` at commit 0934d9fc23a has both.
- A private repo with no hosted CI has no rollup to report. Its queue waits until it has a workflow with the rollup (decision `private-repos-no-ci`: hosted CI in a private repo only once brought to compliance, owner, 2026-12-21 21:18 CST).
- Nothing is turned on by this edit. No live GitHub setting was written or read. swlshiv/claude-settings already has queue ruleset 29362865 (see Built, not yet live).
- `protect.py --queue` writes the queue rule (see Built, not yet live). `merge/merge_host.py` reads the base's `merge_queue` rule and writes none.

## Built, not yet live

Built in `ruleset_names` and `protection_names` (`merge/merge_host.py`), and in `main` and `ruled_body` (`skills/project-ops/scripts/protect.py`). This record merges with that code. Live is still classic protection, and merge queue ruleset 29362865 on swlshiv/claude-settings (lane brief; not re-read by this edit). No repo has the shared-form ruleset yet.

- Merge tool, owner ruling c (2026-11-11 19:49 CST, "c is prob best"). The merge tool reads `main`'s ruleset first (`ruleset_names`, one read of `rules/branches/<base>`). Classic protection is read second (`protection_names`), and only when the ruleset names no check. The owner chose c over the ruling that a repo changes to fit a shared tool, never the tool to fit a repo. The step lands before any sweep removes old protection.
  - A ruleset with no check rule, or no ruleset (an empty list), hands the names to classic protection.
  - Any failed ruleset read stops the merge, an HTTP 404 included. It does not fall back to classic protection (class `RulesetFirst`: `test_an_http_404_on_the_ruleset_read_stops_the_merge`, `test_a_failed_ruleset_read_stops_and_does_not_fall_back_to_the_classic_list`). With a pinned list, it does not stop the merge: `refuse_pinned_mismatch` says so aloud, and the pinned list stays in force.
- Protect script, owner ruling r (2026-11-11 16:43 CST) and its bypass (2026-11-11 16:49 CST, "yes with bypass"). `protect.py` writes the ruled form: active, on the named branch, deletion and non_fast_forward (force-push) blocked, and the Admin role as its one bypass actor, on pull requests only. Its code still writes `all-jobs-passed` as the one required check, which the 19:08 CST ruling removes for a repo with no queue (builder work). A repo with a queue keeps it (owner, 2026-12-22 15:06 CST). On update it keeps the held ruleset's name, conditions, strict value and other rules.
  - Not set: no pull-request rule, no approval count, no strict policy of its own. Those are planned, not ruled.
  - The Admin role's actor id is 5 (`ADMIN_ROLE_ID`). UNKNOWN: not confirmed against a live ruleset. No shared-form ruleset exists on any repo yet. Verify when the sweep applies the first one.
- Queue form, `protect.py --queue`: one ruleset of its own, holding only the `merge_queue` rule, with the queue settings of ruleset 29362865 (`QUEUE_PARAMS`), and the required `all-jobs-passed` check pinned to app id 15368, as that ruleset pins it. It has no deletion or force-push rule and no bypass actor. It never edits an existing ruleset: where an active ruleset already holds a queue for `main`, it writes nothing, and refuses when no active ruleset there requires `all-jobs-passed`. It refuses, before any preview or write, unless a workflow on the default branch has a `merge_group` trigger and an `all-jobs-passed` job that runs on it. An unreadable workflow refuses. The shared ruleset's other rules are a separate act under the grant "Acts the cloud refuses". Without `--queue` the form is the one above. A ruleset that holds a `merge_queue` rule is never edited: the preview names it as left alone, and the shared ruleset is updated, or created beside it. With no shared ruleset, a queue ruleset already in the ruled form gets no write.
- `merge.requiredChecks` is `"first-proof"` on `main` (see The ruling). `"protection"` is the lane's pick, not an owner ruling. Under `"protection"` the merge tool names the ruleset's checks when it names any, and classic protection's only when it names none. So `"protection"` names one set, never both.
- Under `"protection"`, `merge/merge_host.py` refuses a base that names no required check ("no required checks are named for"). That refusal stops every merge until the code change lands (builder work, not made by this edit: `hooks/required_check.py` (`REQUIRED_CHECK`), beside `protect.py` and `merge/merge.py`). Under `"none"` it does not stop.

## Ruled, not yet built

- Owner ruling r (2026-11-11 16:43 CST), as amended by ruling `own-all-jobs-passed-removed` (2026-11-15 19:08 CST): for each repo with no merge queue except swlshiv/claude-settings, `main` moves to a ruleset that requires no status check and blocks deletion and force-push of `main`. A repo with a queue gets the same ruleset with its queue, and it requires `all-jobs-passed` (owner, 2026-12-22 15:06 CST). Cause: a classic rule with many checks failed to save (owner, 16:39 CST). In the child-repo sweep (R44), a session on the owner's computer moves each child repo's `main` to that ruleset. The code still builds the one-check form (see above). The sweep has not run.
- Bypass (owner, 16:49 CST, "yes with bypass", coordinator-relayed): the ruleset may let the repository admin
  role skip the checks on pull requests only. Under this ruling, admins are not bound by the checks there. Built in `protect.py`; not live.
- Planned form, not an owner ruling (step ruleset-pr-bypass, coordinator's plan): PR required; no status check (a repo with a queue requires `all-jobs-passed`); 0 approvals; not strict; no linear history; no signed commits. `strict` is planned false. That is not an owner ruling. Not built: `protect.py` sets no pull-request rule, no approval count, and no linear-history or signed-commit rule.
- Queue rule on each repo, required check `all-jobs-passed` (owner, 2026-12-22 15:06 CST). A session on the owner's computer writes it (standing grant "Switch on merge queues"; owner, 2026-12-22 18:48 CST, waiting-page item 1271). Live on swlshiv/banchi, the pilot: ruleset 30291961 on `main` has a merge_queue rule and requires `all-jobs-passed`. Read back by REST at 2026-12-22 23:27 CST, from the lane brief; not re-read by this edit. banchi's coordinator, unchecked: no bypass actors, and classic branch protection untouched. The merge script of banchi's demo mirror now enqueues, untested. `protect.py --queue` writes it for the next repo (built, not live).
- Old-protection removal: a session on the owner's computer may remove old protection only after step
  merge-reads-ruleset has merged and the ruleset is on. The standing grant "Acts the cloud refuses" holds that text, which PR #2606 added (merged; commit 16a9f81f220 is on origin/main).
- Old-protection read: deleted once every repo has a ruleset.

Trigger: the first live ruleset on any repo (the sweep's first apply). Then read back the Admin role's actor id, the strict value and the bypass actor, and rewrite the lines marked Built, Today and Live. Old-protection removal fires the same rewrite.

Temporary grant (owner, 2026-10-30 15:37 CDT): "changing a repo's protection is generally mine to do, but i can and am granting you protection changes as a temporary grant". The ruling above is the default, and it holds without the grant. While the grant holds, the coordinator, and the batch runner it names, may make a branch-protection write in any of the owner's repos at merge time. The write must match the gold form: no required status check (not swlshiv/claude-settings, whose `main` keeps its check); `strict` false; `enforce_admins` true. The ruleset move takes the ruleset form under PR #2606's standing-grant text. The gold form is for a repo with no merge queue. A queue rule is not this grant: the standing grant "Switch on merge queues" covers it. The grant holds until the owner withdraws it in chat. Then delete this paragraph.

Kind: process
Home: .github/stamp.json
