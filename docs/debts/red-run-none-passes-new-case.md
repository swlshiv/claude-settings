# A test commit with no Case trailer and `Red-run: none` passes

**What.** The check refuses `Red-run: none` beside `Case: new:`. A test commit that carries no Case trailer at all and `Red-run: none: <reason>` still passes. The missing Case trailer prints OBSERVE only, so a test-author can add a new case with `none` and say nothing about it.

**Where.** `lint/check_red_run.py`, `case_gaps` (the no-Case-trailer branch appends to `observes`, never to `fails`) and the `NONE` pattern.

**Decision.** `test-practices`, remold before add (P12); `red-run-trailer-on-test-commits`, item 10. Observe mode keeps old commits clean until the Case trailer is common.

**Retire.** A test commit with no Case trailer fails, or the owner rules the OBSERVE mode final. A case in `lint/test_check_red_run.py` shows a commit with no Case trailer and `Red-run: none` refused.
