# CI cuts in steps, checks steps keep running, Windows base jobs follow scope

## The ruling

Owner, 2026-10-27 12:07 CDT (waiting page item 31, pick e), roadmap step c95: trust first, then cut CI in steps. Each step starts only past its measured bar. A miss sends the step back.

- Step 1: the full run is trustworthy. Red means broken, not out of time. It landed in app batch #725 (main commit 0fb91de, Oct 28). Its job caps were set under `ci-job-caps`; no job has a cap now (decision `hang-stop`).
- Step 2: quick checks on each branch, and the full suite on main. This is the CI shape of q_max. Its bar is in `ci-step2-bar`. Step 2 stays off in claude-settings.
- Step 3: milestone runs. The full suite runs at milestones, not on every merge. A milestone is a set number of app batches or a named milestone. The owner restated this on Nov 2 (closed item `swift-tests-ci`, see `swift-tests-at-milestones`). Step 3 is its own step, c95-milestone-runs, which holds its bar.
- Part 2 of step c95 (pull request #896) merged Oct 31 (main commit d657e1da). Step 3's bar is measured after that. It is not set in this record.

Process-only (coordinator, 2026-11-01 22:25 CST): a red run blocks the next merge until it is fixed.

Premise: no GitHub Actions minutes are billed to claude-settings. The owner confirmed this on Oct 28 13:23 CDT (waiting page item 38, pick a). Its cost is $0 here.

Kind: process
Home: .github/workflows/checks.yml

## R3: checks steps keep running after a failure

Owner, 2026-11-23 10:49 CST, "go", on the plan route.

- In the `checks` job, every step after setup carries `!cancelled()`, combined with its own `if` where it has one.
- A failed step stops none of the later steps. The job ends red, with each red step shown.
- Exempt: the checkout and setup-python steps, and a `wait-all:` step, which takes no `if:`. They carry no guard.

R3 is a process ruling.
Home: .github/workflows/checks.yml

## Lint jobs run their suites side by side

Owner, 2026-12-23 13:35 CST, "approved by Shivam".

- In each job of `BACKGROUND_JOBS` (`lint/workflow_steps.py`), each suite and check step carries `background: true`, and one `wait-all:` step comes before the red-job wake step.
- A step whose result a later step needs stays in the row: checkout, setup, installs, `uses:` steps.
- The wait step takes no `if:`, so it always runs. GitHub runs at most ten background steps at once.
- R3 holds: a red suite stops no other step.
- `checks-rest` and `checks-rest-3` stay in a row. The `project-ops brief tool suite` in `checks-rest-3` has a time limit that goes red on a busy machine (run 51472415197, both tries).

This is a process ruling.
Home: .github/workflows/checks.yml

## R4a: Windows base jobs on a pull request run with their scope flag

Owner, 2026-11-23 10:28 and 10:49 CST, option a.

- On a pull request, a Windows job's suite steps run only when its scope flag is set: `windows_guard` for the guard slice, and `pointer_windows`, `checks_windows`, `checks_windows_merge`, `checks_windows_sweep`, `checks_windows_rest` and `checks_windows_rest_2` (read by `checks-windows-rest-2`, `-3`, `-5`, `-6` and `-7`) for the others. `checks-windows-rest-7` also holds two steps that read `checks_windows_rest`, whose value `checks_windows_rest_2` repeats. The checkout and setup-python steps of `checks-windows-guard`, `checks-windows-merge`, `checks-windows-merge-state`, `checks-windows-merge-reads` and the nine `checks-windows-rest` jobs run on every ready pull request, gated on draft only. In `pointer-windows`, `checks-windows` and `checks-windows-sweep`, checkout (and setup-python where the job has it) waits on the job's scope flag. `checks-windows-sweep` also runs them when `sweep` is set. The narrow rule sets the flags, in the scope script `ci-scope.sh`. The 13 Windows shard jobs do not run on a pull request (decision `windows-prs-run-marked-tests`).
- Scheduled and dispatched runs set every Windows flag, so they run every Windows step, shards included. They are the net.
- Known gap: none for the daily skip. A push after the green daily makes the daily run every Windows shard.
- Measure (consultant, 13:26 CST, not a ruling): on the last 40 merged pull requests (3764 to 3813), the merge flag was set on 18 under the narrow rule, against 29 by imports.

R4a is a process ruling.
Home: .github/scripts/ci-scope.sh
