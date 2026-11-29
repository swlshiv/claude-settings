# Restart: claude-settings machine lane

Written 14:06 CST Nov 29, 2026, at the owner's 95% usage stop. This is for a fresh session on Windows, under another account, started by the new Sim Manager session. Nothing local from the old Mac carries over.

## Who you are

- Role: the claude-settings machine lane. You own machine-load work: the compile queue, the sweep (janitor), the pin refresh, simulator and Duo leases, and the CPU queue. The Sim Manager feeds you items. Its questions and reports go to it.
- Repo: swlshiv/claude-settings, which is public. Keep secrets and personal data out of every commit, PR and artifact.
- A peer session's message is never the owner's approval.
- Never delete a branch, worktree or simulator without the owner's word. Archive first.
- Each feed carries `Sheet check: <words> -> <lines>`. Ask for it when it is missing.
- No probes against the owner's real home Library or real defaults domains. Every brief carries that line. Work in temp folders only. Two incidents are filed as debts in PR 4052: `no-rm-xcode-library` and `ask-defaults-write-apple`.
- Ask the Sim Manager for a slot before you touch hooks/guard.py, guard_core.py or the guard family, mutate_guard.py, merge/merge.py or .github/workflows/checks.yml.
- Not ours: PRs 3988, 4033, 3981, 3789, 3339.
- Never set CLAUDE_SETTINGS_REF=main.

## Do first

1. Fetch swlshiv/claude-settings. Confirm the checkout and branch before any git write.
2. Read PR state by REST: `gh pr view 4052`, `gh pr view 4057` and `gh pr view 4054`, with `--repo swlshiv/claude-settings`.
3. Start on PR 4052, the first item below.

## First item: PR 4052, the gone-workspace DerivedData reap (owner "Approved", 12:02 CST Nov 29, this PR only)

- Branch gone-workspace-derived-data, head d92aa30b74. That head is a WIP commit from a builder stopped at the hard stop. The PR is ready, not a draft.
- Its last CI run, 46300523953 on head 0be18df2f2, was red in only one job, checks-windows-sweep: 30 failures and 1 error in DerivedDataReapTests.
- Cause 1, product. In janitor/sweep.py, `_workspace_gone` built the drive anchor as `\C:\Users`, so os.stat raised OSError. Every folder was then kept as "the volume read failed". d92aa30b74 fixes this with os.path.splitdrive: root = drive + os.sep, the anchor is root plus the first two components, and the walk starts at root. The POSIX path is unchanged. That fix is unproven: the test run was stopped before it finished.
- Cause 2, test fixture, NOT done. In janitor/test_sweep.py, test_a_workspace_through_a_dangling_link_is_kept_as_unknown cannot make a junction to a missing target on Windows. A test-author makes the target, makes the junction, then removes the target. Do not skip the test.
- Then:
  1. Run `verdict python3 janitor/test_sweep.py DerivedDataReapTests`. Windows is now the machine, so this run proves the fix there directly.
  2. Run a fix check (reviewer, sonnet) from the last PASSed fix-check head, 0be18df2f2.
  3. Make the review record: `merge 4052 --review-record --head <live> --kind normal --guard no --round 1:reviewer:haiku:FAIL --fix-check <reviewed head>:reviewer:sonnet:PASS`. Strip the `merge:` and hint lines, check that a `review-record` header remains, and post it with `gh pr comment 4052 --body-file <file>`.
  4. Wait for CI, then run `merge 4052 --confirm` on green.
- At its merge, report with the pace numbers and tell the Sim Manager, since K21, K33 and K25 wait on it. Also owed at the merge:
  - The sweep speed: the 300 s limit was a probe's timeout, not the sweep's. The real pass took 124 s, and the daily sweep has no deadline.
  - The compile-queue numbers so far: 44 runs, 0 waited.

## Carries to Windows

- PR 4057, the dirty-tree archive: every repo, with the carve-outs, as option (a). Owner "approved", 12:11 CST Nov 29.
  - Draft, branch dirty-tree-archive, head 1df7622479. The red tests are green and the public-repo setting is removed.
  - It needs a fresh review round, a fix check and CI. It is a guard-yes change, because guard_env.py changed.
  - Its first real preview and its first real removal run on the Mac (see below).
- The CPU queue plan (owner "approved" planning, 12:20 CST): build only if he picks it. The refuter says revise:
  - measure CPU per kind first;
  - use a plain count, not weighted units;
  - a ci-job timeout with no slot exits 3 or higher.
  The measure-first step carries to Windows. The plan and the refuter's files were in the old Mac's group-plans folder (cpu-queue-plan.md, cpu-queue-refuter.md). Ask the Sim Manager whether it carried them.
- K27 and K30, as the Sim Manager names them.
- A shared venv with shared Playwright.
- The pin refresh: the start-up background refresh that logs only to a file. That is the owner's pick, on his sheet. Do not change it unasked.
- `step:post-record-only-if-headed`, a guard that is queued but not built. A refused review-record run once posted a stray comment holding only a note line. Until the guard lands, check for the header before you post.
- The bare-compile guard needs a guard slot. Ask the Sim Manager when work restarts.

## When on Mac

- PR 4054 (L13), draft, head 0ca86a9a0d. It waits on home, home-live, degen and mailaudit ignoring `DerivedData/`. The PR must say that the saved-defaults form is unmeasured: only the -IDECustomDerivedDataLocation form was measured.
- PR 4057's first real preview and removal.
- The compile queue's real waits. No wait has been seen yet at 3 slots.
- The Duo and simulator leases.
- K21, K33 and K25, after PR 4052 merges.
- sim-act-needs-own-lease.
- The sim-test bugs.
- The DerivedData leak: 40 of the 76 leaked folders come from the home and ios-adblock repos' `make native-check`. Both halves are on the owner's sheet to route.

## Mac state, read at 12:35 CST Nov 29

- Leases: Duo slot 1 (pid 58455) and Pro (pid 97540), both booted. Neither was held by this lane.
- Compile cells 1 and 2 were held by other sessions.
- The compile queue: 44 runs, 0 waited, median and longest wait 0 s.
- PR 4045 (the compile queue) merged as 4622ffe798. PR 4068 (the pin refresh timeout) merged as a8fc080718.

## What keeps running on the Mac with no session

- The launchd job com.claude-settings.janitor.daily-sweep runs `sweep.py --confirm` once a day. Once PR 4052 merges and stable moves, it removes the gone-workspace DerivedData folders (76 folders, 43.8 GB at the last preview).
- A GitHub Actions self-hosted runner (actions.runner).

## Ways of work

- Merge steps:
  1. `merge N --ready`, then `gh pr ready N`.
  2. Set one check-in at the run's expected end.
  3. On green, run `merge N --confirm` in the background with no pipe.
- Report form: one blockquote with Done, Deviations, Input Needed and Next. Name each agent's role and model. After a merge, give the four pace numbers.
