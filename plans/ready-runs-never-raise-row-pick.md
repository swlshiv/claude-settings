# Pick: step:ready-runs-never-raise, the Deny-checks readyChecks row

Question (from guard-split, 21:34 CST Dec 5, 2026, word for word in substance):
Measure: `python3 hooks/test_checks_never_raise.py` at its default count passes in 1877.3 s on the Windows PC (1 sample, head f06609d7e1). Linux CI took 456 s (run 47372062971). A ready pass today takes 142-747 s. So the `checks-hooks:Deny checks never raise suite` row in .github/stamp.json readyChecks would add about 31 min to every ready pass that reaches it. A COUNT env override cannot help: the ready pass runs the CI step's own command and cannot set env; lowering the count only on Windows would weaken the test (barred).

Options:
(a) Drop the row. The suite stays a Linux CI proof only; the miss goes as an incident line on step:pre-slot-checks-on-final-head. Gain: no 31-min cost per ready pass. Lose: a deny check that raises shows red only on the ready run's CI.
(b) Keep the plan: a test-author adds the COUNT env override (default 1000, no behaviour change); a lane picks a bound later. Gain: a knob for later. Lose: no use until the pass can set env.

Prior pick (18:47 Dec 5, Sim Manager): hold the row until the suite gets a COUNT bound.
Session lean: (a), with the lane.

## Refuter result (a784fbe0a9465d821, opus, 21:36 CST)
AGREE (a). Cost premise holds: the row runs the suite on every ready pass, even when the diff touches no guard code. "Cannot set env" is partly true: bin/ci-job reads a step's own env block (bin/ci-job:677-682), but that env also applies on CI, so a COUNT knob cannot cut the ready pass alone; (b) buys nothing. (a)'s loss is overstated: lane lint (`bin/ci-job --lint`, selector `hooks/mutate_guard.py --lint-suites`, mutate_guard.py:5473-5510) runs the suite at full count when the diff reaches a module it imports (guard, guard_core, guard_kill, guard_shared_tree; test_checks_never_raise.py:144-150), within LINT_SECONDS 3600 s (merge/merge.py:2974). Unknown: whether the selector picks the suite for a diff touching only a family module (guard_<family>.py loaded by name via _FAMILY_MODULES, hooks/guard.py:599-605). Act change: before filing the incident line, run `--lint-suites` once on a diff touching only one guard_<family>.py; if picked, no incident line; if not, teach the selector about family modules (cheaper than the row or the knob).

## Taken
(a) with the refuter's act change: the Sim Manager's pick, not an owner ruling (21:36 CST Dec 5).
