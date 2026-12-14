# Busy loops with no output are never stopped

**What.** The hang stop acts only when a step has no new output and no CPU advance, so a silent busy loop is never stopped. Job time caps were the only other net. The owner has ruled that all time caps go (see Ruling), which leaves GitHub's job limit as the only net in CI.

**Where.** `bin/verdict`: the functions `hang_seconds`, `hang_check` and `hang_stop` (the wait loop). `bin/ci-job` `hang_default`, and `hooks/_nowindow.py` `HANG_SECONDS_DEFAULT` (600 s, the default for each step that sets none). The job caps (`timeout-minutes` in `.github/workflows/*.yml`) and the step caps that `hang-stop` lists. `github-job-minutes` in `hooks/limits.json` is GitHub's job limit, 360 minutes. Lane lint and its touched tests have no time cap now. The open note `hang-stop-poll-loop` names the same gap for a silent poll loop.

**Decision.** `hang-stop` (the hang stop rule). Its job caps bullet names the busy-loop net. `ci-job-caps` (the CI job caps) holds the caps.

**Retire.** Close when the hang stop also stops a step that stays silent for a set time, whatever its CPU, and a test on main shows that stop. No test is named yet. The fix PR names the test, or cites its run as `Retire-run:`.

**Fix.** In progress on branch `hang-stop-silent-limit`, not yet on origin. The fix makes `bin/verdict` stop a child that is silent for a set time, whatever its CPU. It would close the case in note `hang-stop-poll-loop` too.

## Ruling

- owner, 2026-12-13 23:30 CST: remove all time caps, and put the same hang detection on all of them.
- owner, 2026-12-13 23:39 CST: asked whether the hang check can be fixed to cover this, and said it may be a debt of ours.
