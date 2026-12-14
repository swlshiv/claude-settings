# Usage brake: 88% no big work, 90% no new sessions, 92% wind-down, 95% hard stop

## The ruling

Owner, 2026-12-06 14:51 CST, typed in the usage-brake lane: "thresholds lik 85%, 88%, 90%, 92%, and 95%". At 16:09 CST he picked "Sessions only" for 90%, "No 85% notice", and "stop at 95% and override lfits probably fits right?". He also said "ya drop five_hour", for accounts that had no five-hour limit. On 2026-12-13 13:34 CST, typed in the usage-brake lane, he replaced that: "funnily enough, this specific account does have the 5 hour limit i said none of my accounts would have, are u able to see it // fix it so that even these kinds of accounts will dynamically work?" This replaces the 90/93/97 levels (owner, 2026-11-26 13:57 CST).

## The rule

The numbers in this table are the defaults, not the live numbers. The person can save other lines (see "Saved lines" below), so this table can drift from what a session enforces. `/brake` shows the lines in force.

| at | action | refuses | still passes |
|---|---|---|---|
| 88 | no big work | `Workflow` | the rest |
| 90 | no new sessions | + session starts | all Agent and Task spawns |
| 92 | wind-down | + new-work spawns; one `/safe-stop` prompt | `reviewer`, `refuter`, `Explore`, briefs opening `Round 2 of 3`, `Round 3 of 3` or `Fix check` |
| 95 | hard stop | everything | main session only: one git line, its own handoff write; the typed override lifts it |

- Wind-down: close work lands, far work is saved, committed and marked in the handoff.
- The level is the higher of the all-models `five_hour` and `seven_day` readings. Per-model windows and `spend_limit` do not count. The same four lines serve both windows: a session pick under his 13:34 CST Dec 13 words, not his ruling. A five-hour window refills often, so it can cross the wind-down line, and send its `/safe-stop` prompt, several times a day. A window whose reset time has passed sets no level, so a refilled five-hour window stops refusing before the next reading. The reading comes from the session's own `session.measure` event, the account that session runs on, never from a shell login: a `claude -p` probe on 2026-12-06 read the other account (98%, while the session's account read 61%). Measured 2026-12-13 13:49 CST, a throwaway mod in a desktop session: `rateLimits` held `five_hour` 31% and `seven_day` 8%.

## Saved lines

The four lines are the defaults. The person can save others with `/brake 88 90 92 95` (owner, three Dec 10 2026 box answers, filed as ruling `own-usage-brake-slash-command-picks`, roadmap commit f1d5edfcd6). The mod keeps them in its store under the key `brake-levels` and reads that key at each `session.measure` reading, so a save reaches every session on the machine at its next reading, and nothing is read on a tool call. A save reads it too, as does a `/brake` or `/brake usage` read-out before the first reading. The forms of the one command (owner, typed 2026-12-13 14:14 CST: "One /brake command"):

- `/brake` shows both brakes: each usage line with its number, its word and what happens there, and the load brake's mode (decision `machine-load-brake`, the modes).
- `/brake usage` shows the usage lines.
- `/brake usage 88 90 92 95`, and the older `/brake 88 90 92 95`, set all four.
- `/brake usage <word> <n>` sets one line, from the saved lines. The words are `workflows` (88), `sessions` (90), `winddown` (92) and `hardstop` (95). `wind down`, `hard stop` and `93%` are read too. The usage-brake lane relayed this form as the owner's; he approved sending it, not each word.

Any other words are refused, and a refused input saves nothing and says why.

The same reading is shown by `/brake`, `/brake usage` and `/board text`: each window's percent and reset time, the level in force, the next line and the lines in force. Lines that are not ascending numbers from 1 to 100 save nothing. A stored value that is missing, bad, out of order or unreadable gives the defaults, never no brake. The wind-down prompt marker `brake:<id>` records the line it was set under, and a crossing ends under the lower of that line and the line now, so moving the line mid-crossing sends no second prompt.

Gap, accepted (ruling `own-usage-brake-slash-command-picks`, the self-edit pick): the store file is plain JSON at `~/.claude/plugins/store/session-board_<install>.json` with no guard on it. A session at 88% to 92% can still edit that file, and so move or loosen the lines. The owner chose to add no guard. The person wakes sessions by hand, and the mod never messages or wakes another session.

Whether the desktop app and a terminal share one store file is unmeasured. Observed 2026-12-10: one `session-board_claude-settings-*.json` exists on this Mac, last written 2026-12-05.

## Why

The steps cost less at each level than one wall at 90%. A seven-day window can hold a 95% stop for days, so the override matters.

Measured 2026-12-06 (Haiku probes, one run each): a mod's `{ deny }` refuses a main-session call and a call inside an Explore agent. Measured 2026-12-06 17:46 CST in this desktop session: a throwaway mod's `session.measure` read `seven_day` 68%, resetting 2026-12-12 19:00 UTC; `get_usage` for the same session read 69%, same reset. In that one reading the mod matched the session's own account, one point apart (the shell login read the other one). Unmeasured: workflow agents and engine forks; how often an account runs out mid-work.

## Where the brake lives

Question 14.Q2 (where the brake lives) is closed. It was put to the owner at 22:49 CST Dec 4. Its option (a) read "Session-board mod only". Option (c) was mod plus guard.

Owner, 2026-12-04 22:59 CST, quoted exactly:

> "approved that for the mac the mod is the way to go"

The owner chose "Session-board mod only". On the Mac, the brake lives in `mods/session-board`. It does not live in the guard (`hooks/guard.py`).

## Scope

Owner, 2026-12-04 23:13 CST, answers owner page item 540 (usage-brake). Quoted exactly:

> "i had said alrdy on this some accounts have no usage limits as they pay by token others are subscription based thats all"

The brake applies to subscription accounts only. Token-billed accounts have no limit and never brake.

## Build (not ruled, unmeasured)

Built in `mods/session-board`. These are design picks, not owner rulings. Each one agrees with the ruled levels above. The type file read for the picks is `mods/types/claude-code.d.ts` of the claude-code-plugins marketplace (not tracked in this repo).

- Lines: `BRAKE_LEVELS` holds the defaults. `brakeRows` in `lib.mjs` builds the rows in force from the saved lines at each reading; `/brake` is in `register.mjs`.
- Table: one list, `BRAKE_LEVELS` in `mods/session-board/hooks/lib.mjs`. A level is a row (`at`, the refusal text, a test for the calls it stops). Each row adds to the rows under it, and the refusal text is built from the row, so it never names a stale number. A new level is a row, not a branch.
- Read: the `session.measure` event of the session itself. Its `rateLimits` list holds windows `{ kind, percentUsed, resetsAt }`. The level is the higher of the `five_hour` and `seven_day` windows. Per-model windows and `spend_limit` are ignored. An empty list, or no reading yet, means no brake: a token-billed account never brakes, and a subscription account is free until its first reading.
- At 88%: `tool.call` returns `{ deny }` for `Workflow`.
- At 90%: also for the two session starts (`SESSION_START_TOOLS`). Every `Agent` and `Task` spawn passes.
- At 92%: also for each `Agent` or `Task` spawn, unless its `subagent_type` is `reviewer`, `refuter` or `Explore`, or its brief's first non-blank line begins `Round 2 of 3`, `Round 3 of 3` or `Fix check`, so open work can land. The mod sends the session one queued prompt, the `/safe-stop` text (`safeStop` in `mods/session-board/hooks/register.mjs`), once per crossing. Close work lands. Far work is saved, committed and marked in the handoff. The store key `brake:<id>` marks the crossing, so a mod reload inside it sends nothing. The marker clears at the first reading under 92%. A jump from 80% to 96% is one crossing and sends one prompt.
- At 95%: all agents stop. `tool.call` returns `{ deny }` for every call, the main session's and each agent's, except, in the main session only, one `git push`, `git status`, `git add` or `git commit` line and a write to the session's own `handoffs/<id>.md`. Every agent call is refused, `git push` included. The command must not chain a second command. `chainsCommands` in `mods/session-board/hooks/lib.mjs` reads a command as chaining when:
  - Outside quotes: `;`, `|`, `&`, a backtick, `$(`, a line break (`\n` or `\r`), or a `<` or `>` redirect. A fd duplicate does not chain: `>&N`, `<&N` or `>&-`, such as `2>&1` or `>&2`.
  - Inside double quotes: a backtick or `$(`. Nothing else.
  - Inside single quotes: nothing.
  - A `#` that opens a word starts a comment. The comment hides the rest of its line. The line break that ends it still chains.
  - An unclosed single or double quote.
  - A backslash makes the next character plain, outside quotes and inside double quotes.
  `(`, `)`, `{` and `}` are not in the list.
  So at 95%, a `$(` or a backtick inside double quotes, a line break outside quotes, and a file redirect each make the command chain, so it is refused. A heredoc commit message (`git commit -m "$(cat <<'EOF' ... EOF)"`) is refused. Commit with a plain `-m` instead.
- Where it refuses: `tool.call`, not `tool.check`, because only `tool.call` carries `agentId` (type file, `AgentLoop`). The refusal names rule `usage-brake`. It sits inside the mod's one `tool.call` hook: the host refuses a whole module that registers one event twice without a matcher, or passes `$` to an inner function. Measured 2026-12-13 00:49 to 00:51 CST, Haiku probes: the older two-hook mod did not load, and the one-hook mod loaded and refused `Read`, `Bash` and `Write` with the lines set to 1, 2, 3 and 4. The mod's test host is a fake and checks only the first of those two limits.
- Override: `hooks/override.py` `take` is the one home. A refusal runs one python start that calls `take`, writes the `guard.log` line and prints the override offer. A timed override or a scoped one lifts; a one-act blanket override never reaches an agent's call (`_take_override`). A python that cannot start leaves the refusal standing.
- Platform: no switch. Python finds the config folder itself when the mod has none.
- Cost: no process start while nothing refuses and no 92% crossing happens. A refusal starts python once, and a second time with `python` when `python3` fails (unmeasured); the same start writes its `guard.log` line. Each 92% crossing starts python for the handoff paths, as `/safe-stop` does, with nothing refused (unmeasured; two starts when `python3` fails), and writes one store key (unmeasured). It deletes the key at the first reading under the lower of the line saved at the crossing and the current wind-down line (unmeasured). No timer. `mods/session-board/session-board.test.mjs` (the "usage brake" cases) pins the zero starts while nothing refuses, at most one start per refusal when `python3` runs, and one store write per crossing.

Departs from: the earlier build note read the override file directly and claimed zero process starts. The build asks `hooks/override.py` instead, so the override rules stay in one home, and pays one python start per refusal. It also sends the 92% prompt to every session, update-ready ones too, where the note said non-update-ready only: the session cannot know that a reload left its handoff current, and the prompt is cheap. It reads `session.measure` only, not `$.session.usage()` on the 30-second beat, and it refuses in `tool.call`, where the note said `tool.check`.

Open points:

- Whether a mod's `deny` reaches calls inside agents. Measured for an Explore agent only: one Haiku run on 2026-12-06 refused the inner `Read` and the mod log showed `agentId` set (null in the main session). The output was in a scratch folder and is not kept; one run, so a repeat is owed. Other agent types: unmeasured.
- Whether a workflow's agents and the engine's own forks pass through `tool.call` at all. The type file says they carry ids no agent list names. Unmeasured.

Clash, settled at build: decision `session-board-mod-limits` (the mod's limits record) said session-board's other hooks only observe. It now names `usage-brake` as the second guard. The figure from `$.session.usage()` is not read for this; the `session.measure` event is.

## Unmeasured

- Whether a cloud session or a terminal hook can read the percentages. Unmeasured.
- Where the host gets the `rateLimits` it puts in `session.measure`. This repo does not show its source. Unmeasured.

## Measured on main

Measured at main commit `7639443c62`, all tracked files, for `rateLimits`, `percentUsed`, `five_hour` and `seven_day`:

- One reader: the desktop status line mod, `mods/desktop-statusline/hooks/register.tsx`. Its `refresh` reads `$.session.usage()` and maps `usage.rateLimits` to `percentUsed`. If `isOnDesktop` does not hold, it returns early. It reads on the desktop surface only.
- Its warnings fire at 80% and 95% (`WARN_AT`). They are separate from the brake's levels.
- Two other mods call `$.session.usage()` for context fill, not rate limits: `mods/session-board/hooks/register.mjs` and `mods/token-weather/hooks/token-weather.mjs`.
- `mods/desktop-statusline/desktop-statusline.test.mjs` mocks an empty `rateLimits` list. It reads no percentage.

## Handoff case

Rulings go to a tracked home at once (decision `precompact-handoff`, the precompact handoff decision, item 5). This record is the tracked home for the usage brake ruling.

At Stop, the Stop guard `hooks/feedback_guard.py` refuses a ruling homed only in the handoff (test `case_guard_ruling_homed_to_handoff_blocks`, `hooks/test_feedback_inbox.py`). The guard rules `handoff-sections` and `handoff-checked-stamp` in `hooks/guard.py` check handoff section names and premise stamps, not a ruling's home. <!-- glossary-ok: the guard's fixed rule id, as hooks/guard.py names it -->

## When this record changes

This record changes when a probe in the open points returns a result. It also changes when the owner rules on a build pick.

Kind: build
Plan: docs/decisions/usage-brake.md#the-ruling (all)
Home: mods/session-board
