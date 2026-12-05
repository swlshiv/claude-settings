# The pre-slot step list is a second reach map in prose

- **What.** The path rows of Pick 3 in the pre-slot CI step list (for example "a diff that touches `hooks/guard*.py` or `hooks/mutate_guard.py` also runs ...") say in prose which paths reach which CI steps. `suites_for_paths` in `hooks/mutate_guard.py` is the one home of the reach map in code. The two can drift apart, and a lane that follows the prose then runs the wrong steps.
- **Where.** The pre-slot CI step list, Pick 3, in the decision `lanes-run-no-full-ci-job`, and `hooks/mutate_guard.py`.
- **Decision.** `lanes-run-no-full-ci-job` (a lane runs no full CI job).
- **Retire.** Slice 2 of step `pre-slot-checks-on-final-head` moves the path rows into `hooks/mutate_guard.py`, and the decision's list names the step rows only. A case in `hooks/test_mutate_ci.py` reads each path row from the code, and the suite passes.
