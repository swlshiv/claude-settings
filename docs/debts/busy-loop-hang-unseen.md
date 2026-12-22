# A silent busy child is never stopped

**What.** The hang stop ends a step that is silent with no CPU advance, or whose lines only repeat. A child that prints nothing and keeps using CPU is neither, so nothing of ours stops it. In CI it runs to GitHub's 360-minute job limit.

**Where.** `bin/verdict`: `hang_check`. `github-job-minutes` in `hooks/limits.json` is GitHub's job limit. A silent poll loop is note `hang-stop-poll-loop`, not this debt.

**Decision.** `hang-stop` (the hang stop rule). `ci-job-caps` (the CI job caps) holds the removed caps.

**Retire.** Close when the hang stop also stops a child that stays silent for a set time, whatever its CPU, and `lint/test_verdict.py::T.test_hang_stop_busy_silent_child_is_not_stopped` is re-pointed to expect that stop.

## Ruling

- owner, 2026-12-13 23:30 CST: remove all time caps, and put the same hang detection on all of them.
- owner, 2026-12-13 23:39 CST: asked whether the hang check can be fixed to cover this, and said it may be a debt of ours.
