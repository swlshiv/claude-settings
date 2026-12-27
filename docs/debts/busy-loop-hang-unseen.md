# A silent busy child is never stopped

**What.** The hang stop ends a step that is silent with no CPU advance, or whose lines only repeat. A child that prints nothing and keeps using CPU is neither, so nothing of ours stops it. In CI it runs to GitHub's 360-minute job limit.

**Where.** `bin/verdict`: `hang_check`. `github-job-minutes` in `hooks/limits.json` is GitHub's job limit. A silent poll loop is note `hang-stop-poll-loop`, not this debt. On 2026-12-26 a `run:` step of run 52014966133 stood 41 minutes, with no job log even after the cancel: either a lost runner or a silent busy child, and neither is proven.

**Decision.** `hang-stop` (the hang stop rule). `ci-job-caps` (the CI job caps) holds the removed caps.

**Retire.** Close when the hang stop also stops a child that stays silent for a set time, whatever its CPU, and a test on main shows that stop. No test is named yet. The fix PR names the test, or cites its run as `Retire-run:`.

## Ruling

- owner, 2026-12-13 23:30 CST: remove all time caps, and put the same hang detection on all of them.
- owner, 2026-12-13 23:39 CST: asked whether the hang check can be fixed to cover this, and said it may be a debt of ours.
