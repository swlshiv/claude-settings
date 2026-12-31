---
paths:
  - ".github/**"
  - "actions/**"
  - "skills/ci-hygiene/**"
---

# CI in claude-settings

The shared CI recipe is `skills/ci-hygiene/SKILL.md`. This file holds the facts that are true only of
claude-settings' own CI. Each step number below is a step of that skill. Step 8 is `skills/ci-hygiene/merge.md`.

- **Merge queue (step 8).** An organization owns claude-settings, so its main can have a GitHub merge queue,
  and it has one.
- **Merge queue cases (step 8, observed 2026-12-13).** A queued pull request refused pushes: claude-settings
  PR 4748 did, even after it returned to draft. An UNMERGEABLE entry showed the second behaviour: PR 4778
  behind PR 4759 (`read-only-no-ask`) at 18:12 CST. A clash showed the third: claude-settings PR 4748, 16:44
  to 17:15 CST.
- **Split check (step 15).** `lint/test_windows_split.py` checks that each suite runs in exactly one job, for
  the Windows, Linux and macOS splits.
- **Split-job guard case (step 16).** The `MERGE_TESTS` gap, found in review of claude-settings PR 293 (the
  Windows merge-test slice), is the case for the pin of each suite's `if:`, `shell:` and `!cancelled()`.
- **Draft jobs (step 11).** claude-settings runs its lint jobs on a draft. Where its base has a merge queue,
  `all-jobs-passed` runs on a draft too.
- **Slice and daily runs (step 17).** Ruling R61: every macOS run takes the slice, and a push to main starts
  no macOS job. Other platforms run the full suite in the daily run. Slow legs run daily (owner item 880,
  11:53 CST Nov 15). A push runs the Linux fast jobs only. The Windows and mutation jobs skip a push run.
  Windows guard shards 2 to 5 and merge shards 2 to 10 run on the daily schedule and a manual run only.
  The Windows guard shard 1 and merge shard 1 jobs can start in two places: on a pull request when `pr_full` is not
  `false`, and in a merge queue run. A base with a merge queue sets `pr_full` to `false`. Not all their
  suites run there. The guard job runs the Windows slice on a pull request, and its shard 1 suite in a
  merge queue run. The merge job runs `merge/test_merge.py` as the Windows slice on both, never as its
  shard 1. Its two launcher suites run on both. The whole files that `QUEUE_WHOLE_FILES` in
  `lint/test_windows_split.py` names, and the prose judge and main-run shards, skip a pull request and run in
  a merge queue run. Its other whole files run on the daily and a manual run only. On both events the guard suites need
  `windows_guard`, and the merge suites need `checks_windows_merge`. `.github/scripts/ci-scope.sh` sets these flags. `lint/test_windows_split.py` checks that each suite step reads its flag. Guard shards 6 to 8 run their suite in a
  merge queue, daily or manual run. The `checks.yml` macOS jobs run on a manual run, and on a daily that
  runs, never on a pull request, a push or a merge queue run (each macOS job's `if:` names the event). The
  lane-touched-tests workflow (a separate file, not `checks.yml`) runs on a draft pull request only, with one leg for each of
  Windows, macOS and Linux that the touched tests list names. `all-jobs-passed` does not need them. The
  daily skip (the `nightly-skip` job) skips a daily only when main has not moved since the last green daily;
  a failed read runs everything. `scope` waits on that job, so nothing is cancelled.
- **Event-guarded jobs (step 19).** The five macOS jobs carry their event guard (daily and dispatch only)
  in a job-level `if:`: `shell-macos`, `shell-macos-2`, `checks-macos`, `checks-macos-b` and
  `checks-macos-sweep`. The flag term beside that guard skips no job, because the guard already makes it true. The push-off jobs are the Windows and mutation jobs, whose job-level `if:` is
  `github.event_name != 'push'`, with the records-only conditions. The Windows jobs that run on a pull
  request also carry the `pr_full` flag that `scope-skips` names. Windows guard shards 2 to 5 and merge
  shards 2 to 10 carry no `pr_full` flag. The draft guard sits on each shard's step.
- **Branch protection (the section "Before you skip a job").** On claude-settings `main`, `stamp.json` says
  `"first-proof"`: CI is live on the base, and `merge` names no check, so it reads no check name from the
  ruleset or the protection.
- **Required check (the same section, and audit item 3).** The ruleset on `main` requires `all-jobs-passed`.
  The shared removal does not apply to claude-settings (owner, 2026-12-21 19:57 CST; decision
  `main-branch-protection`; commit `0d5de4bc600`).
- **Red-main alarm (opt-in templates).** `.github/workflows/full-run-alarm.yml` runs the `ci-alarm` template
  on a scheduled or dispatched `checks` run on main.
