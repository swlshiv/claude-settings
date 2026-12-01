# Two mod timers have no cost record

**What.** Two mod timers run with no Cost line in any record. The session-board 30 s heartbeat starts a `claude agents --json` process on each beat while the board is watched (at most 10 beats per `/board` call), and it reads git at most every 300 s when idle. The desktop-statusline 60 s refresh starts `git status` and `git rev-parse` at most every 300 s when idle, plus at each turn end and attach. A CPU read on 2026-12-01 found the per-session CPU burn most likely the app's, not these timers (cause unmeasured). The git-read cost per turn and the `claude agents --json` cost on large lists are unmeasured. Tests use a fake host, not the desktop app. Fix: none, since measuring it needs the Mac.

**Where.** `mods/session-board/hooks/register.mjs`: the heartbeat at line 216, `tick` (278), `refreshAll` (259), `refreshBoard` (446), `readAgents` (423). The 30 s value is `HEARTBEAT_MS` in `mods/session-board/hooks/lib.mjs` (line 4), and the 300 s git back-off is `GIT_IDLE_MS` (lib.mjs line 16). `mods/desktop-statusline/hooks/register.tsx`: `REFRESH_MS` (line 14), `GIT_IDLE_MS` (line 15), `refresh` (109). Line numbers are aids; the symbols are the cite.

**Decision.** `session-board-mod-limits`, the session-board mod's limits. It names the heartbeat and the 5-minute git read, with no Cost line for the beat. No decision records the desktop-statusline refresh. `usage-brake` names that mod only as a usage reader, so that part is none.

**Retire.** Each timer's record gets a Cost line that states its process starts, files written and how often. Each count is backed by its code constant or marked unmeasured, and its code span is held by the mod's test file, per decision `cost-line-pinned`. The desktop-statusline timer gets its own record. Runnable: `mods/session-board/session-board.test.mjs` and `mods/desktop-statusline/desktop-statusline.test.mjs`. Both pass today, so they close nothing until a test goes red without the new Cost lines.

## Ruling

Sim Manager, relaying the owner, 12:44 CST Dec 1, 2026: file the two missing cost records as one debt.
