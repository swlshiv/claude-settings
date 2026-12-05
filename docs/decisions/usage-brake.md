# Usage at 90% is cautious, 93% starts wind-down, 97% is a hard stop

## The ruling

Owner, 2026-11-26 13:57 CST, the newest words on the thresholds. Quoted exactly:

> "ya make it basically 90% is cautious, 93% is the wind down beginning, 97% hard stop"

On close items the owner said: "This should be resumed to land". On the new-work line he said: "this should be 90%".

Far work: owner, 2026-11-26 13:47 CST: "those that are far get their stuff saved/committed and marked as a handoff part of their agenda". Its 94% start is replaced by the 13:57 words.

It replaces the earlier numbers.

## The rule

- At 90% usage, cautious. Start no new work.
- At 93%, wind-down begins.
  - Work close to main: resume it to land.
  - Work far from main: save and commit it. Mark it in the session's handoff as part of its agenda.
- At 97%, hard stop. All agents stop.

## Why

The gap from 93% to 97% leaves room to land close work and save far work before the hard stop.

Unmeasured: how often an account runs out mid-work, and how much unsaved work each time is lost.

## Where the brake lives

Question 14.Q2 (where the brake lives) is closed. It was put to the owner at 22:49 CST Dec 4. Its option (a) read "Session-board mod only". Option (c) was mod plus guard.

Owner, 2026-12-04 22:59 CST, quoted exactly:

> "approved that for the mac the mod is the way to go"

The owner chose "Session-board mod only". On the Mac, the brake lives in `mods/session-board`. It does not live in the guard (`hooks/guard.py`).

## Scope

Owner, 2026-12-04 23:13 CST, answers owner page item 540 (usage-brake). Quoted exactly:

> "i had said alrdy on this some accounts have no usage limits as they pay by token others are subscription based thats all"

The brake applies to subscription accounts only. Token-billed accounts have no limit and never brake.

## Build notes (not ruled, unmeasured)

Not built. These are design picks, not owner rulings. Each one agrees with the ruled thresholds above.

- Read: `rateLimits` comes from one of two places.
  - The `session.measure` event. session-board does not listen for it today. The desktop status line mod does (`mods/desktop-statusline/hooks/register.tsx`). The host types file `claude-code.d.ts` is not tracked in this repo.
  - Or `$.session.usage()` on the 30-second beat (`HEARTBEAT_MS` in `mods/session-board/hooks/lib.mjs`, run by `$.clock.every` in `mods/session-board/hooks/register.mjs`). Unmeasured.
- Empty scope: an empty `rateLimits` means no brake. Unmeasured. It fails open for a subscription account before its first reading.
- At 90%: start no new work. The build's `tool.check` returns `deny` for `Agent`, `Task`, `Workflow` and `start_session`.
- At 93%: wind-down. The build sends each non-update-ready session one queued prompt, reusing the `/safe-stop` text that `safeStop` sends in `mods/session-board/hooks/register.mjs`. Close work lands. Far work is saved, committed and marked in the handoff, which parks it. Update-ready is defined in `mods/session-board/README.md`.
- At 97%: all agents stop. The build's `tool.check` returns `deny` for the main session's tools, except push and handoff writes. Whether that stops agent calls is open (see Open points).
- Override: the owner's override is read from `<config>/state/override/<session>.json`, the path `hooks/override.py` names for a once or timed override.
- Cost: zero process starts (unmeasured). One store write per threshold crossing (unmeasured).

Open points:

- Whether a mod's `deny` reaches calls inside agents. Unmeasured.
  Probe: a test `tool.check` returns `deny` for one tool name. An Agent then calls that tool. The probe records whether the inner call is refused.
- Whether a mod may read `<config>/state/override/<session>.json`. Unmeasured.
  Probe: on the Mac, give a test session id a test override file at that path. A session-board hook reads it. The probe records whether the read returns the file's text.

Clash, settled at build: decision `session-board-mod-limits` (the mod's limits record) says session-board's other hooks only observe, and that the figure from `$.session.usage()` was unreliable. Its one guard is `question-box-while-work`. The build's `deny` rules would add guards to the mod. The build either rewrites that record, or reads the `session.measure` event instead of `$.session.usage()`.

## Unmeasured

- Whether a cloud session or a terminal hook can read the percentages. Unmeasured.
- Where the host gets the percentages. The value comes through the engine's `$.session.usage()`. This repo does not show its source. Unmeasured.

## Measured on main

Measured at main commit `7639443c62`, all tracked files, for `rateLimits`, `percentUsed`, `five_hour` and `seven_day`:

- One reader: the desktop status line mod, `mods/desktop-statusline/hooks/register.tsx`. Its `refresh` reads `$.session.usage()` and maps `usage.rateLimits` to `percentUsed`. If `isOnDesktop` does not hold, it returns early. It reads on the desktop surface only.
- Its warnings fire at 80% and 95% (`WARN_AT`). They do not fire at 90%, 93% or 97%.
- Two other mods call `$.session.usage()` for context fill, not rate limits: `mods/session-board/hooks/register.mjs` and `mods/token-weather/hooks/token-weather.mjs`.
- `mods/desktop-statusline/desktop-statusline.test.mjs` mocks an empty `rateLimits` list. It reads no percentage.

## Handoff case

Rulings go to a tracked home at once (decision `precompact-handoff`, the precompact handoff decision, item 5). This record is the tracked home for the usage brake ruling.

At Stop, the Stop guard `hooks/feedback_guard.py` refuses a ruling homed only in the handoff (test `case_guard_ruling_homed_to_handoff_blocks`, `hooks/test_feedback_inbox.py`). The guard rules `handoff-sections` and `handoff-checked-stamp` in `hooks/guard.py` check handoff section names and premise stamps, not a ruling's home. <!-- glossary-ok: the guard's fixed rule id, as hooks/guard.py names it -->

## When this record changes

This record changes when a probe in the open points returns a result. It also changes when the owner rules on a build note, or when the clash is settled at build.

Kind: build
Plan: docs/decisions/usage-brake.md#the-ruling (all)
Home: mods/session-board
