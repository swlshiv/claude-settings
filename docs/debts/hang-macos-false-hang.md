# A healthy macOS step can read as a HANG

**What.** On macOS the hang check cannot read a reaped child's CPU. A step whose child burned CPU and exited, with the parent now asleep, shows no CPU advance and no new pid, so the check stops the tree as a HANG. The five CI steps that set `VERDICT_HANG_SECONDS` include macOS steps (the shell-macos install suite and the checks-macos guard fixture slice), so a working step can go red. One false HANG is on record, in a test and not in one of those steps: `test_hang_stop_reaped_children_are_work` in `lint/test_verdict.py`, at a limit of 2 s, went red on macOS shard 2 of CI run 51314980260, attempt 1 (05:15 CST Dec 23, 2026). The process table at the stop held only the idle parent, at 0.0 s of CPU: no short child was alive at that sample. The branch's next run, 51319976881, passed the same file on macOS. A false HANG in one of the CI steps is unmeasured.

**Where.** `bin/verdict`: `hang_check`, the branch taken when `reaped_readable` in `hooks/_nowindow.py` is false. Test: `lint/test_verdict.py`, case `test_hang_stop_reaped_children_are_work`.

**Decision.** `hang-stop` (the hang detector and its macOS limit).

**Retire.** None yet. Close when counted macOS HANG lines in CI runs with the switch set show none false, or when the macOS branch reads reaped CPU.

Fix: none built; the time it takes to fix is not sized yet.

Seen: 2026-12-23 x2 (commit `69e2ed2519a`; one false HANG is on record, and a debt with no Seen line counts as 1, `raised_debt` in `lint/check_record_slugs.py`)
