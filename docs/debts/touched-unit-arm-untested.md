# The Linux `*.py::*` arm of the touched-tests run step has no test

**What.** The `*.py::*` arm of the Linux run step, which PR 4324 adds and main does not yet hold, passes `"$cls"` to narrow each unit to its test class. No test covers the arm. The harness `run_step` feeds it only plain files, so a mutant that drops `"$cls"` stays green. Harm: a dropped argument runs the whole suite file once per unit, a silent time cost. Source: PR 4324 (the reached merge test classes in the Linux draft leg), round 3, finding F1 (the untested arm).

**Where.** `.github/workflows/lane-touched-tests.yml`, the Linux run step's `*.py::*` arm (on PR 4324's head only). The harness is `run_step` in `lint/test_lane_touched_fetch.py`.

**Decision.** `draft-until-reviewed` (every PR opens as a draft; CI skips draft PRs, except the touched tests).

**Retire.** Extend the existing harness cases in `lint/test_lane_touched_fetch.py` with one that feeds a `*.py::*` unit through the Linux run step and fails when the `"$cls"` argument is dropped. Show that case red on the mutant first, then green on the real step.
