# Red-run none passes a new case

**What.** `Red-run: none: <reason>` passes on any commit that adds test lines. The check cannot tell a re-pointed fixture, which adds no new claim, from a new case, which needs a red run. So a test-author can skip the red run on a new case with `none`.

**Where.** `lint/check_red_run.py`, `has_trailer` and the `NONE` pattern.

**Decision.** `test-practices`, extend before add (P12). It limits `none` to a change that adds no new claim.

**Retire.** The check refuses `Red-run: none` on a commit that adds a new case. A case in `lint/test_check_red_run.py` shows it closed: a new case with a `none` trailer is refused.
