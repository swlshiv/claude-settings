# Brief: PR 1 of step ready-rebuilds-generated-pages: the ready pass runs its cheap checks first

Repo swlshiv/claude-settings. Plan: `ready-rebuilds-generated-pages-plan.md`; refuter verdict (revise): `ready-rebuilds-generated-pages-plan-refuter.md`, both in this folder. This brief is the plan as revised by the refuter. PR 2 (the page rebuild) is NOT part of this brief; it waits on the owner.

## The owner's words (by Mac mail, Dec 3, 2026 CST)

- 23:35: "why is that not just mechanically done timely?"
- 23:38, on the step as put to him (the tool regenerates the pages it checks before its checks, "and runs the no-test checks such as PR body lines first"): "for sure approved i think this is a gripe other triage sessions actually have told u that uve since relayed to windows to keep inopen work"
- 23:40: "agreed" to the Sim Manager building it now.

## What to build

When `merge <pr> --ready` (and `--confirm` on a draft, which runs the same `draft_step`) runs its ready checks, the checks that run no test suite run first. If any of them does not pass, the pass stops there: the suite checks and the debt-retire check do not run, and each prints one line `not run <NAME>: a cheaper ready check failed first` (the form the clash branch of `pre_ready_rows` already prints). If all pass, the suite checks run as today.

Facts read by the planner and refuter (verify each before you lean on it):
- `merge/merge.py` `draft_step` calls `rebuild_records`, then `run_ready_checks`; `pre_ready_rows` runs the rows; `ready_job_groups` keeps only job order.
- `bin/ci-job` walks the named steps in workflow order, filters by `--step`, and keeps going after a FAIL; it already tags each step's kind and its suites (`kind[...]`, `suites[...]`).
- `pre_ready_rows` is also called by `bin/cheap-lints` and by `fast_checks` in merge.py.
- Measured on this PC, one ready pass, 23:41 to 23:46 CST Dec 3: no-suite checks about 125 s in all (the PR-body row "Rules and records move together" about 40 s in); suite checks about 170 s.

## How (the refuter's simpler route)

- One home decides what is a suite step: `bin/ci-job`. Give it an option that runs the named non-suite steps first and stops before the suite steps when any of them failed. No new config key (decision `config-lands-after-its-reader` would make that a second PR), nothing copied into merge.py.
- Open point to settle by reading ci-job, then by test: `Retired names` (`lint/test_retired_names.py`) and `Windows split guard` (`lint/test_windows_split.py`) are tree scans with `test_` names. They may stay in the suite phase; say where each lands.
- Limit the change to the ready pass: `bin/cheap-lints` and `--fast-checks` must behave exactly as today. Gate on the `draft_step` / `run_ready_checks` path, and pin the unchanged behaviour of the other two callers with a test.

## Limits

- No check accepts more than today, and every check that ran before still runs when the cheap ones pass.
- No new long-lived process, timer or log.
- Printed line forms that guard `ready-mcp-mark-guard` reads (`pass on <sha>`) do not change.

## Tests (decision test-practices: extend before add; red shown by the red-run tool)

- Extend `ClashReadFirst` in `merge/test_ready_pass.py`: a failing no-suite check makes no suite start and prints the `not run` lines; control: all no-suite checks pass, the suites run.
- Re-point `test_six_cheap_checks_share_one_ci_job_start_and_read_no_github` (`merge/test_lane_lint.py`, about line 5206) only if the count of ci-job starts changes; it must still make no `gh` call. A loosened cost pin cites the step text above, not more.
- A ci-job case for the new option: order, and the stop.
- Cases that `bin/cheap-lints` and `--fast-checks` are unchanged.

## Records

Decision `lanes-run-no-full-ci-job`, paragraph "The ready checks": one sentence on the two phases, the owner's 23:35 and 23:38 words with their times, and the cost sentence pinned the way `check_cost_pins` reads it. Fix the `pre_ready_rows` docstring line that says the checks add no ci-job start, if that stops being true.

## Done when

The new cases are red on main and green on the branch; a pass with a missing `Rules checked:` body line stops in under about a minute on this PC (measure once, state it in the record); never run `cheap-lints` in any form or a whole heavy suite to prove it.
