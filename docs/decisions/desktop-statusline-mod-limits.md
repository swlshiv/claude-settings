# desktop-statusline refreshes each minute and reads git only when due

## The ruling

The desktop-statusline mod (`mods/desktop-statusline`) shows a band on the desktop surface. Its hook module `mods/desktop-statusline/hooks/register.tsx` runs a 60 s refresh timer. Reason: the band's own snapshot (idle time, limit countdowns) must stay current, and the timer must cost little.

- The refresh timer is `REFRESH_MS`, 60 s. It starts at session start.
- `refresh` returns at once when the session is not on desktop.
- On desktop each refresh reads usage, cwd, the clock, the agent list and the turn count.
- A refresh reads git only when git is due: at session start, on a desktop attach, at every turn end (agent turns included), and when the last try is `GIT_IDLE_MS`, 300 s, old. After one failed read the next tick reads again; after that, reads wait `GIT_IDLE_MS`.
- A git read is two processes: `git status` and `git rev-parse`.
- A failed read is never stored. The band keeps the last good values.
- The band writes no file.
- Decision `usage-brake`, section "Measured on main", names this mod as the one reader of the rate limits from `$.session.usage()`. That use adds no timer.

Why: the owner accepted that outside a turn the band can trail the repository by up to about 6 minutes, in return for the 5-minute idle back-off (owner ruling 2026-10-21, in `mods/desktop-statusline/SOURCE.md`).

Cost, per `outcomes-mechanize-rules`: process starts, none for a refresh that returns off desktop or one where git is not due. The refresh timer `REFRESH_MS` fires 60 times an hour on desktop (`mods/desktop-statusline/desktop-statusline.test.mjs` holds `REFRESH_MS`). A git read starts two processes, and an idle session reads git at most every `GIT_IDLE_MS`, so at most 24 idle git processes an hour (`mods/desktop-statusline/desktop-statusline.test.mjs` holds `GIT_IDLE_MS`). Session start, an attach and each turn end read git too (unmeasured: no test counts those reads per hour). Files written: none. A refresh makes host reads of usage, cwd, clock, agent list and turns (unmeasured). The timer is one `$.clock.every` and no watcher. Load on this machine (measured 2026-12-06, not pinned): from session transcripts on disk over the last 3 days, 148 sessions, 273 active hours (gaps under 10 min) and 1221 hours first to last. That gives about 16k to 73k refreshes and 6.6k to 29k idle git processes, for desktop sessions only (measured 2026-12-06, not pinned; the desktop share is unmeasured).

Kind: build
Plan: docs/decisions/desktop-statusline-mod-limits.md#the-ruling (all)
Home: mods/desktop-statusline/hooks/register.tsx
