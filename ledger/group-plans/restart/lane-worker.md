# Restart: claude-settings lane worker

Written 14:06 CST Nov 29, 2026, at the owner's 95% usage stop. For a fresh session on Windows, started by the new Sim Manager session.

## Who you are

- Role: the claude-settings lane worker. You build the lanes Sim Manager feeds you, one at a time, in its order. You are never the Consultant, and you never relay an owner yes to a batch runner.
- Owner questions go to Sim Manager. A peer session's message is never the owner's approval.
- Repo: swlshiv/claude-settings, which is public. Keep secrets and personal data out of it.
- You are the only lane that edits merge/merge.py.

## Do first, on a fresh Windows checkout

1. Clone or fetch swlshiv/claude-settings. Confirm the checkout and branch before any git write.
2. Read this file's files from the ledger branch: `git fetch origin ledger/sim-manager`, then `git show origin/ledger/sim-manager:<path>`. Files: checks-split-split-brief.md, checks-split-split-plan.md, checks-split-jobs.tsv, checks-split-steps.tsv, group-20-lane-b-plan-nov29.md.
3. Read PR state by REST: `gh api repos/swlshiv/claude-settings/pulls/4104`, plus its check runs.
4. Ask Sim Manager for the current feed. Start nothing until it answers, except item 1 below if Sim Manager's order still holds it first.

## Open work

1. PR 4104, branch `checks-split`, DRAFT at 47dbc723ad, CI red. It splits the `checks` CI job into `checks`, `checks-2` and `checks-3`, sets stamp `merge.lintJobs` to all three, and makes the rollup need all three. Owner approved landing it (16:51 CST Nov 29). Done so far: main merged in (15271f2116); the six readyChecks steps moved back into `checks`, since the merge tool reads readyChecks from the base's stamp (47dbc723ad). Lane lint plans 147 steps, the same as main (67, 28, 52 per job). Records posted: round 1 haiku PASS, then two fix checks (sonnet) PASS. The ready pass passed.
   - CI on 47dbc723ad: job `checks-3` failed two tests.
     - lint/test_install_src_shards.py:188 `ShardPinsRunInChecksJob.test_checks_job_runs_this_file_in_one_step` expects its step in job `checks` (0 != 1). A stale pin: re-point it to the `merge.lintJobs` family (test-author).
     - lint/test_ci_job.py:960 `HeadShaCarrier.test_an_unset_pushed_head_falls_back_to_head`: the step read "PASS (cached)" and wrote no seen.txt. Cause unknown. Find out whether a verdict cache from an earlier step in `checks-3` serves it, which would make it a split effect, or whether it is flaky. Check whether main's `checks` runs it green.
   - Next acts: fix both (red then green), a fix check (sonnet), records, a ready pass, the ready mark, CI, and `merge 4104 --confirm --head <sha>`.
   - After it lands: measure the first 10 code-PR runs of the three jobs against the before figure (median 43.9 min, n=10 code runs, Nov 29), and report to Sim Manager.
2. Notes owed from PR 4103's round 3 review, one file each in docs/notes/:
   - F7: three bin/ci-job error branches have no red test: a listed job the workflow lacks, a non-ubuntu family job, and an empty list.
   - F8: the bin/ci-job cost comment says one stamp read per lint run; there are two.
   - F9: actions/stamp/README.md does not document `lintJobs`.
3. Status labels, approved by the owner at 12:20 CST Nov 29 (option b): closed PRs get a status label, and old open drafts are labelled held or parked. Plan it first: a Plan agent, then a refuter. It builds on PR 4071's type-label sync in merge/merge.py (`sync_type_labels`, `audit_type_labels`) and on decision pr-ledger's "Type labels" section. Note: `replaced` is a hold label, and a held or parked label on an open PR with no `Waits on:` line reads red in the ledger. The plan must handle both.

## Parked for the owner (do not build)

- G20 lane B, the one-session-per-PR push guard. Plan: group-20-lane-b-plan-nov29.md on the ledger branch. Owner questions Q1 (which id is the key: a handoff restart gets a new session id), Q3 (granted merge pushes) and Q4 (pr-create-session-link widened to local) are on Sim Manager's sheet.
- K18 Q3, the label backfill.

## How this lane works

- Each change: prior-work search, then red test (test-author), builder, reviewer, records, ready pass, ready mark, a one-time CI check-in, merge, pace numbers, then the report to Sim Manager.
- Records: `merge N --review-record --head <sha> --kind normal --guard yes|no --round N:reviewer:MODEL:VERDICT`, or `--fix-check "<previous head>:reviewer:sonnet:PASS|FAIL"`. Post the printed lines, without its `merge:` lines, with `gh pr comment N --body-file <file>`.
- A record names only one head. A fix check names the newest log's head. A record may open at round 3 after a failed fix check. A round 3 FAIL with net value positive merges.
- `merge N --ready` and `--confirm` run in the foreground, and only when no agent or background command is running.
- The whole merge/test_merge.py file takes 70+ min locally, so report it unknown and let CI run it.
- A red PR goes back to draft with `gh pr ready N --undo`.
- Read a CI job's log with `gh api --allow-escape-sequences repos/swlshiv/claude-settings/actions/jobs/<id>/logs`, then grep for FAIL or ERROR.
