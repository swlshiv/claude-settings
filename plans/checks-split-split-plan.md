**Plan: split `checks` into `checks`, `checks-2` and `checks-3`, at about 15.3, 15.0 and 13.9 min.** A split alone repeats the PR 3973 failure. Lane lint lints CI steps only in `checks` (merge/merge.py:3870). The sibling pass drops lint CI steps from other jobs (bin/ci-job:1699-1700), and nearly every CI step in `checks` is lint-form (`python3 lint/...`, bin/ci-job:530). So shared tools must learn a declared lint family (owner question below).

**1. Premises**
- [notes] 159 steps, sum 2288 s: unknown. Re-summed from steps.tsv over 14 code runs, the per-step medians total 2559 s. Origin/main 9470aa7c3a has 155 CI steps at checks.yml:217-922.
- [read] Job at ~197-927: holds, 197-922.
- [read] Rollup needs every job: holds. needs list at checks.yml:3751-3781; a skipped job reads red (comment at :3740-3746).
- [ruling] Merge tool reads the rollup: holds (stamp.json:6 `first-proof`; merge.py:2154, 2225). But `ran_job(host, sha, LINT_JOB)` at merge.py:6375 reads `checks` alone. That is the 20:31 Nov 25 "fully run" ruling (merge-needs-current-base:11).
- [read] "ci-job runs every step": fails as worded. `--lint` runs only the lint CI steps of `checks`, plus picked suites of other jobs. lint/test_windows_split.py:2038 pins all lint-form CI steps in `checks`.
- [read] PR 3973's cause was different: a suite key that ignored env (note `suite-runs-ignores-run-args`). Here no CI step repeats, and the family read runs all three jobs.
- [read] Docs-only gates: hold. Every CI step carries its own gate, and the job-level `if` (:204) is copied verbatim.
- [read] Comment at :205-208 is stale: it cites 19.8 min from Nov 5-6, and its janitor-test reason moved to checks-rest (:1243).
- [notes] Sheet line 39 overlaps. The owner's 17:28 Nov 28 addition says "plan covers `checks` too". Its "run only the suites a change reaches" half stays open.
- [read] Simpler route: none. Cut 2 also moves lint-form CI steps and needs the same tool change.

**2. Groups** (code-run medians; setup is about 48 s per job: checkout with fetch-depth 0, setup-python 3.15, npm ci for tsc)
- `checks` 919 s: its header and setup, zizmor through "Ruling-kind records-dir input" (226-261), then "Red-run trailer" through "Case timing report suite" and its wake (630-922). It holds STE lint, Code check, "Rules and records move together" and "Opt-in CI template fixture suites".
- `checks-2` 900 s: "Refusal settle" through "Verdict runner" (262-381). This holds report_guard (265 s) and cannot-claim (138 s).
- `checks-3` 834 s: "Wait-pid" through "Mutant anchor census fixture suite" (382-629). This holds ci_job (287 s).
- Each new job copies the job header and gets an unnamed npm ci copy, which test_zero_case_runs.py:147 needs. Only `checks` keeps the pipx install. Each new job gets its own wake CI step and a provisional 60 cap (ci-job-caps rule 6).
- Expected wait is about 16 min including a ~1 min queue. Extra runner time is about 1.6 min per run; per-job billing rounding is unknown.

**3. Readers to change**
- bin/ci-job:43-50 and `main` (:1601): read stamp `merge.lintJobs`. Run each family job with its lint kinds kept, sharing one selector pick and `ran_suites`. Leave family jobs out of sibling passes. Default is the named job alone.
- merge.py: add `lintJobs` to the field list and validator (:2913, :3104). `ran_job` at :6375 must pass for every family job, read from the base config. The lane-lint PASS comment names the jobs it linted, and confirm checks them (closes the stale-installed-tool hole: `lint_passed` at :6633 keys on head only). Update docstrings at :190, :4428, :5499.
- .github/stamp.json: add `"lintJobs": ["checks","checks-2","checks-3"]`. Prefix `checks-3:` on Windows split guard, Hook catalog check, Record slug length, Cost line pins, Prompt rule-id lint and Mutant anchor census.
- checks.yml: all-jobs-passed and ci-done needs (:3751, :3801), the comments at :205-208 and :991-993, and the CI step bodies. lint/workflow_steps.py:15 `CHECKS_SUITE_JOBS`.
- Tests: test_windows_split.py:2038 and :2056; test_checks_step_scope.py:59-69 and :1326-1350; test_ci_job.py:1144-1199; test_all_jobs_passed.py:217; test_ci_scope.py:1840-1923 and :1994.
- Records: ci-job-caps table row (n=19, median 38.2 min, slowest 46.4 min, run 46264427148); decision lanes-run-no-full-ci-job; merge-needs-current-base:11 and :17, rewritten in place; actions/stamp/README.md:349 and :379; comments in ci-scope.sh.
- Shared with child repos: `LINT_JOB`, the bare-name default in `ready_job_groups` (:5765), and combine_train.py:403. They stay unchanged by default.
- No change: workflow-name readers (cancel_closed_pr_runs.py:23, combine_train.py:81), green-head.sh (reads `scope` and `all-jobs-passed`), ci_wake.py, hooks, and the `ci-job checks` command strings.

**4. Order** (cites test-practices P2, P3, P4, P9, P10, P11; merge-practices M3, M6)
- Test-author first. Each red case fails an assert on main, run through `bin/red-run`:
  - (a) merge: confirm, where the live rows have `checks` pass and `checks-3` skipped or missing. Main merges; expect a refusal.
  - (b) ci-job `--lint --plan` on a fixture whose family job holds a lint CI step. Main omits that CI step.
  - (c) Rollup: the real checks.yml family has 3 jobs, each in both needs lists. Main has 1.
  - (d) A confirm whose PASS comment has no jobs line is refused.
  - Control: a repo with no `lintJobs` prints the same output (P11).
- Re-point the :2038 and RealChecks pins, with one mutant per case (P9).
- Builder next: ci-job, then merge.py, then checks.yml, stamp.json and workflow_steps.py, then the records.
- Reviewer hunts for:
  - Any lint CI step absent from `ci-job checks --lint --plan --base HEAD`.
  - A moved block whose `if:` or env changed (`git diff --color-moved`).
  - Per-suite skip counts that changed between the old and new runs (pipx at test_ci_job.py:2635; node at test_test_git.py:239).
  - A head that shrinks its own `lintJobs`.
  - npm ci running three times under lane lint.

**5. A PR on the old layout**
- A finished old rollup still proves its tree, because that run ran every CI step.
- Its next push runs from the merge ref, so it gets three jobs. A drafted PR that conflicts gets no run until it re-ports.
- A re-run of an old run keeps the old layout. `ran_job` then refuses, so the fix is a push.
- An old lane-lint PASS without the jobs line is refused, so it lints again.
- Order: 3986 (hunks at :43-86 only) can land in any order. 3968 and 3982 add CI steps at old lines :421 and :505 inside the job, so they re-port after. 3973 conflicts at workflow_steps.py:15. None must land first.

**6. Owner question** (meanwhile the test-author can write the red cases)
- Q1, extend the shared tools so a repo can name its lint family:
  - (a) Opt-in `merge.lintJobs`, default `[checks]`. Recommended.
  - (b) Derive the family from every ubuntu job that holds lint CI steps. This changes child-repo cost.
  - (c) Leave the job unsplit.
  - Departs from: a merge tool that lints `checks` alone.

Files: /Users/shivinate/Developer/claude-settings-group-plans/checks-job-measure-nov29.md and /private/tmp/claude-501/-Users-shivinate-Developer-claude-settings--claude-worktrees-consultant-resume-654ca8/51025921-ebbd-462c-a096-70be485deebc/scratchpad/steps.tsv