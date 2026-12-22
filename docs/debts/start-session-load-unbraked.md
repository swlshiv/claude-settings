# A session start on a full machine has no live proof of its stop

**What.** Status: open. The session-board mod refuses `start_session` and `start_lane` on a full machine (decision `machine-load-brake`, the machine-load brake). Its suite shows this against a test host only. Unmeasured in the app: whether `tool.call` sees `start_session` with no start card, whether the app honours `{ deny }`, and whether `start_lane`'s own `$.mcp.call` raises a second `tool.call`, which would spend a one-act override before the second check. A session that does not load the mod starts with no stop, and gets only the flag of its own start check (`hooks/start_check.py` `flag_text`).

**Where.** `mods/session-board/hooks/register.mjs` (`startLoadRefusal`), `mods/session-board/hooks/lib.mjs` (`START_LOAD_PY`). `load_hit` in `hooks/guard_load_brake.py`, which no PreToolUse call reaches for these tools.

**Decision.** `start-session-not-pretooluse`. `start-checks-after-call`. `machine-load-brake` (the machine-load brake).

**Retire.** The "load brake" cases of `mods/session-board/session-board.test.mjs` pass, and a live check in the desktop app shows a start refused on a full machine. Until the live check, this debt stays open.
