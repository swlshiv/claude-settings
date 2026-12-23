# A session start on a full machine has no live proof of its stop in the desktop app

**What.** Status: open. The session-board mod refuses `start_session` and `start_lane` on a full machine (decision `machine-load-brake`, the machine-load brake). Its suite shows this against a test host only. Measured at 20:44 CST Dec 22 2026 (`claude -p` with Haiku and a stub `ccd_session` server): a Full reading refused `start_session` and `start_lane`, a reading that was not Full started both, and `start_lane` was checked twice, which the mod now does once (`takeLanePass`; measured the same way at 21:09 CST Dec 22 2026). Measured in the desktop app on 2026-12-20 (the error result in the transcript of session `ac8394a6`, 18:28:50 UTC): the app honoured this handler's `{ deny }` of `start_session` for `usage-brake`. Still unmeasured in the app: whether `start_session` shows no start card, a Full-reading refusal, and whether the inner call reads `next.origin.plugin` `start-lane`; under another name `start_lane` is checked twice again. A session that does not load the mod starts with no stop, and gets only the flag of its own start check (`hooks/start_check.py` `flag_text`).

**Where.** `mods/session-board/hooks/register.mjs` (`startLoadRefusal`), `mods/session-board/hooks/lib.mjs` (`START_LOAD_PY`). `load_hit` in `hooks/guard_load_brake.py`, which no PreToolUse call reaches for these tools.

**Decision.** `start-session-not-pretooluse`. `start-checks-after-call`. `machine-load-brake` (the machine-load brake).

**Retire.** The "load brake" cases of `mods/session-board/session-board.test.mjs` pass, and a live check in the desktop app shows a start refused on a full machine. Until the live check, this debt stays open.
