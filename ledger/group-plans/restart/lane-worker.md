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

1. PR 4104, branch `checks-split`, draft at 2ada151a7f. It splits the `checks` CI job into `checks`, `checks-2` and `checks-3`, sets stamp `merge.lintJobs` to all three, and makes the rollup need all three. Round 1 review (haiku) passed, and its record is posted.
   - Gate (decision config-lands-after-its-reader): `stable` must hold PR 4103's reader, merge d161a76ce6. Check with `git merge-base --is-ancestor d161a76ce6 origin/stable`.
   - Next acts: merge main into checks-split with a plain merge (no rebase, no force push), so the branch takes PR 4103's final reader. A fix check (reviewer sonnet) on the merge's conflict edits only, then the record, a ready pass (`merge 4104 --ready`), the ready mark, CI, and `merge 4104 --confirm --head <sha>`.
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
