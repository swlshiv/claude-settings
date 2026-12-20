# A fork's step grants read main's record branch

**What.** The Opus step-grant lookup reads the record branch of the folder the spawn call runs in. From a subfolder of a fork worktree, the `record-branch` key is not found, so it reads `origin/roadmap`, main's record branch. Unmeasured.

**Where.** `hooks/override.py`, `_take_step`: it passes the call's `cwd`, not the repository root, to `step_records` in `lint/ruled_store.py`.

**Decision.** `session-tiers` (a fork's own page and record branch: a fork names its record branch in the `record-branch` key).

**Retire.** `_take_step` reads the steps from the repository root of the worktree. The check: a test runs `_take_step` from a subfolder of a fork worktree and finds the grant on the fork's record branch, not on `origin/roadmap`.
