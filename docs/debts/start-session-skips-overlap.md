# A start_session brief is never checked for lane overlap

**What.** A brief sent in a `start_session` call is never checked for overlap with an open lane. Reported, not measured here: on 2026-12-16 at 18:28 and 18:35 CST, two sessions started for the same batching question with briefs that overlapped. Harm: two sessions worked one question. The overlap rule `lane-start-overlap` is not on origin/main (2a3b98514d). Its commits f00a6d4dd8 and b64f75968f sit on `origin/lane-start-overlap-check` only. There the check reads a `create_session` lane tag and a `send_message` that names a step. It does not read `start_session`.

**Where.** `hooks/start_session_audit.py` `reasons()`, the PostToolUse audit for `mcp__ccd_session__start_session` (its entry in `settings.json`). No check runs before the call. This debt is the overlap question. The prior-work question of debt `start-session-skips-prior-work` shares that reader, and stays its own debt.

**Decision.** `start-session-not-pretooluse` (start_session is judged after the call, not before). Rule `lane-start-overlap` has no decision on origin/main. `docs/decisions/session-tiers.md` line 90 was read as file overlap only; whether it covers start briefs is unverified.

**Retire.** Red cases in `hooks/test_start_check.py`. A start_session prompt that briefs a lane overlapping an open lane gets an overlap reason from `reasons()`. A brief that overlaps no open lane gets none (control). Written at close, the red case fails on the current code, because `reasons()` has no overlap reason.

Seen: 2026-12-16 x1
