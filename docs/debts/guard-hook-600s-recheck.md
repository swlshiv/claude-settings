# The guard hook's 600 s kill needs a re-check

- **What.** Owner ruling 58b (2026-12-02 20:56 CST, relayed by the session that holds the gripe lists): "approving this for now with follow ups/re-check as a debt". The PreToolUse guard hook's kill goes from 60 s to the app's 600 s. The approval is for now. This debt holds the re-check it owes: a probe of how a long hook delays the calls around it.
- **Where.** `settings.json`, the PreToolUse `guard.py` command's `timeout`, and the `command-hook-timeout` row in `hooks/limits.json`, which move 1 (the row and settings change) adds.
- **Decision.** `guard-hooks-fail-closed` (the guard hooks' rules, including the PreToolUse timeout).
- **Probe.** In a scratch project, `.claude/settings.json` holds one PreToolUse hook. On a marker, the hook sleeps, then refuses with its start and end times. Send one reply with two calls, the second a write. The owner queues a message during the sleep. Record the delay of the result and the delay of the queued message. The probe measures delay only, not a safety hole: a refusal is that call's own result, and each sibling call runs its own guard. Cost: two files and two hook starts.
- **Readings.** Unfilled. The probe run fills both lines. At close, the readings move into `docs/decisions/guard-hooks-fail-closed.md`.
  - Result delay: unfilled.
  - Queued message delay: unfilled.
- **Retire.** Closes when both readings are filled and moved into `docs/decisions/guard-hooks-fail-closed.md`, and `hooks/test_guard_600_probe.py` asserts each one reads as a number of seconds there. The Retire check is the lane's pick, not the owner's ruling: 58b owes a re-check and does not say how it closes.
