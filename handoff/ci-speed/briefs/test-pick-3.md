# Lane `lane/test-pick-fair`, fixes of review round 1 (FAIL at 2b4b2bf513ddc39d54f5d8cd486ec6dc52a92c05)

Read briefs/common.md first, then test-pick.md for the lane's purpose. Fix these four and nothing else.

**Contract between the test-author and the builder:** `run_in_group` in hooks/mutate_shared.py gets one more parameter, `beat: bool = True`, which it hands to `hang_wait`. Every caller of today keeps its beat. The test-author writes that change (only a test-author edits hooks/mutate_shared.py). The builder passes `beat=False` from `select` in skills/ci-hygiene/pick_check.py.

1. **F1, blocks.** `select` in pick_check.py runs through `mutate_shared.run_in_group`, which prints `verdict: still running, Ns` on pick_check's own stdout for each 120 s ($VERDICT_HEARTBEAT) that one select runs. `probe_test_pick` in lint/compliance_probes.py reads that as an unknown line kind and raises CannotRun, so real `no-rule` and `missing-test` lines are lost. The report's stdout holds report lines only. Case: a select that runs 3 s under VERDICT_HEARTBEAT=1, and the report is line for line the report of a fast one. Check the other side too: a long select that uses CPU must not read as a hang to the caller of pick_check.py (`run_until_hang` reads the CPU of the whole process tree; say where you read that).
2. **F2.** skills/ci-hygiene/SKILL.md, the `no-rule` list: "A test-author extends or writes one, or you record the gap." The probe reads no record and still grades the line as out. Say that.
3. **F3.** `NEEDS_NO_TEST` in pick_check.py and `SKIP_NAMES` in lint/find_copies.py both list lock file names, and the two lists differ. Give the names one home, `LOCK_FILES` in hooks/shared_names.py (pick_check.py already imports that module), and let both readers build on it. The union of the two lists is the list.
4. **F4.** docs/decisions/strict-run.md, the sentence on ruling `own-skills-ensure-tests-mapped`: add that `shared` does not count the suites of a `pick_only` part.
