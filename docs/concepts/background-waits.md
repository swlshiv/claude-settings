# Concept: background-waits

Built from commit 6f498250a8fe8d52d48c219bbf0e087ad3abae60

Background-waits covers how a session starts, watches, waits on or stops a background command, an agent or a CI run. That includes background-end notes and the foreground ban, Monitor and the waiter, stall and hang rules, the CI wake and the check-in caps, and wait timers. Each ruling or record that governs that work is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: stall-watch
- record: background-needs-end-note
- record: fg-bash-while-bg
- record: long-jobs-run-in-agents
- record: agents-wait-with-monitor
- record: ci-wait-reads-run-status
- record: ci-wait-cap-guard
- record: background-check-through-verdict
- record: hang-stop
- record: detached-launch-refused
- record: agent-end-reap-stops-leftovers
- record: session-messages
- ruling: stall-log-kept-405a
- ruling: own-stall-beat-and-cpu-b
- ruling: stall-watch-exceptions-180a
- ruling: hung-job-twice
- ruling: r3
- ruling: timer-allowed-when-cheaper
- ruling: own-ci-wait-subscribe-guard
- ruling: own-cry-wolf-gate-waived
- ruling: coord-836-b-one-wait-per-ready-pr
- ruling: own-853-a-keep-836-b-one-wait
- ruling: coord-837-d-send-later-session-waits
- ruling: own-854-consultant-pick-keep
- ruling: own-584-b-second-300s-cap
- ruling: r57
- ruling: ow-30-q-max-past-rates-a
- ruling: own-agent-owned-processes
- ruling: r32
- record: windows-shell-job-keeper
- record: time-limits-end-hangs-only
- record: watching-costs-less

## Rulings

<!-- concept-rulings:begin -->
Built from store commit f43f38b4922c3a12830e931eb301615e6b43a9c5

Built from records commit 6f498250a8fe8d52d48c219bbf0e087ad3abae60

- owner, 2026-11-16T13:39:00-06:00: `"have consultant pick"` — store own-854-consultant-pick-keep, step ci-wait-stop-needs-checkin
- owner, 2026-11-15T23:10:39-06:00: `"B: Overrule it"` — store own-584-b-second-300s-cap, step overage-reader-then-300s-cap
- owner, 2026-11-14T20:20:00-06:00: `"Nothing can't be undone don't wait on me"` — store coord-836-b-one-wait-per-ready-pr, step ci-wait-stop-needs-checkin — newer ruling: own-853-a-keep-836-b-one-wait
- owner, 2026-11-14T20:20:00-06:00: `"Nothing can't be undone don't wait on me"` — store coord-837-d-send-later-session-waits, step ci-wait-stop-needs-checkin
- owner, 2026-11-13T22:25:52-06:00: `"A: Ship now, measure the false-alarm rate after (recommended by the lane)"` — store own-cry-wolf-gate-waived, step ci-wait-subscribes-first
- owner, 2026-11-13T21:39:00-06:00: `"why are u not setting a watcher and or just polling to be woken? why setting check ins"` — store own-ci-wait-subscribe-guard, step ci-wait-subscribes-first
- owner, 2026-11-13T14:37:00-06:00: `"i agree ensure that triage marks that (14:37 CST) | if the excel lesson is specific to excel ... the takeaway ... is more broad (14:36 CST)"` — store own-agent-owned-processes, step agent-owned-processes
- owner, 2026-11-13T14:09:00-06:00: `"B"` — store own-stall-beat-and-cpu-b, step merge-tool-beats-every-phase
- owner, 2026-11-12T14:17:00-06:00: `"q2: ya C"` — store ow-30-q-max-past-rates-a, step mail-doorbell-wait
- owner, 2026-11-12T14:14:00-06:00: `"keep mail only; a whole other route that's translataable anywhere"` — store r57, step mail-doorbell-wait
- owner, 2026-11-12T11:51:00-06:00: `"a"` — store hung-job-twice, step time-limits-end-hangs-only
- owner, 2026-11-11T13:22:00-06:00: `"i banned stuff that seemed buggy from anthropic and that it was never supposed to be a llarger permanent hard ban; A on keeping sessions warm too"` — store timer-allowed-when-cheaper, step timer-rule-reason-only
- owner, 2026-11-11T10:57:00-06:00: `"i also wonder when the coordinator spawns lanes if there's ways to be more token efficient (here, and elsewhere tbh -- worried i overuse tokens in some ways); Audit now; /effort medium; the first message in cloud sessions spawns is often just ;  and then they get messaged their brief rather htan it being preloaded; given my spend says i spent like thousands of dollars on like nov 8 -- i feel like u didn't properly catch where all my spend has gone. also remember, dollar savings shouldn't come at the cost of speed -- speed is more important (but it's all relative and not absolute); Finish measu"` — store r32, step token-spend-sources
- owner, 2026-11-10T14:09:00-06:00: `"time limits as a rule make little to no sense when they feel arbitrary and are not outcomes related ... I understand keeping time limits at some point for letting hung tests end; yes, that three-part form matches what I meant; , never ; : never red, never a merge refusal; retried once, then reported. 3. A total-time limit that must stay (CI billing) comes from measured green runs each time, never a number stored in code. Details, owner 14:24 CST Nov 10 (answers to triage's four points): - A check that gives a verdict (lint, tests, Retire) stops on silence, reads ; , retries once. Any other bac"` — store r3, step time-limits-end-hangs-only
- owner, 2026-11-08T06:09:00-06:00: `"a"` — store stall-log-kept-405a, step stall-watch-quiet-lint
- owner, 2026-11-06T12:19:00-06:00: `"pick a"` — store stall-watch-exceptions-180a, step watchers-plan-lanes
- waiting/answers/taken-836-b-one-wait.json (2026-11-15T17:57:48Z = 11:57:48 CST Nov 15, choice a, optionId keep-taken-836-b-one-wait, no note). Owner; filed by triage., 2026-11-15T11:57:48-06:00, store text: Owner, page item 853 (taken-836-b-one-wait), option a "Keep: the pick stands", saved 11:57:48 CST Nov 15: the coordinator's pick of item 836 option b (the Stop check keeps one wait per ready PR), taken 20:20 CST Nov 14 under his "Nothing can't be undone don't wait on me", is now the owner's own pick. It replaces the coordinator-pick status of ruling coord-836-b-one-wait-per-ready-pr; the build under step ci-wait-stop-needs-checkin stands. Cost accepted: a green line with no PR must close all waits or none, a new rule to write and test. Covers the act a names, no variant. — store own-853-a-keep-836-b-one-wait, step ci-wait-stop-needs-checkin
- record, 2026-10-18: A stalled background command is reported, never stopped, ruling text: `The session learns within minutes that a background command stalled, and diagnoses the cause.` — stall-watch, no step
- record, 2026-10-13: A background server or watcher needs an end condition at start, ruling text: `Owner, 2026-10-13 23:41 CDT: "End condition at start."` — background-needs-end-note, no step
- record, 2026-11-16: A long foreground command waits in the background while the session's agents and background commands run, ruling text: `Owner, 2026-11-16 13:47 CST:…` — fg-bash-while-bg, no step
- record, 2026-12-31: The triage holder's long jobs run in agents, ruling text: `Kind: build Plan: docs/decisions/long-jobs-run-in-agents.md#the-ruling (all) Home: hooks/guard_stream.py` — long-jobs-run-in-agents, no step
- record, 2026-10-11: Agents wait with the Monitor tool, ruling text: `` Owner, 2026-10-11 and 2026-10-12: the `Monitor` tool, Claude Code's own wait-once tool, is allowed. `settings.json` does not list it under `permissions.deny`. `` — agents-wait-with-monitor, no step
- record, 2026-10-16: CI waits read the run status, ruling text: `` Owner, 2026-10-16 01:47 CDT ("Status read only") and 03:00 CDT ("Change them too"): no program and no agent runs `gh run watch`, in the foreground or the backgr… `` — ci-wait-reads-run-status, no step
- record, no date: A CI check-in never waits past the cache cap, ruling text: `` The guard refuses a `send_later` call that waits on CI for longer than the cap (rule `ci-wait-cap`, in `hooks/guard.py`). `` — ci-wait-cap-guard, no step
- record, 2026-11-07: A check runs through verdict, never into a filter, ruling text: `No owner ruling yet.` — background-check-through-verdict, no step
- record, 2026-11-23: A CI or lane lint step never stops on time, only on a hang or a full disk outside CI, ruling text: `Owner ruling R2, 2026-11-23 10:49 CST, typed in the consultant's chat, as the consultant recorded it: "no arbitrary time limits, only hangs". "In CI or lint" is…` — hang-stop, no step
- record, 2026-11-26: The guard refuses a detached launch, ruling text: `` The `detached-launch` rule in `hooks/guard.py` refuses a command that starts a process and detaches it from the session. `` — detached-launch-refused, no step
- record, no date: Agent-end reap stops what a finished agent left, ruling text: `The goal: when an agent ends, each process it left under its own worktree stops.` — agent-end-reap-stops-leftovers, no step
- record, 2026-11-06: Messages to and from sessions, in a form any harness can carry, ruling text: `Owner asks ask-mw5b3m9hl0 (2026-11-06 12:27 CST) and ask-mw5a0ekdlv (11:56 CST).` — session-messages, no step
- record, 2026-11-30: On Windows a background call's children end with its shell, ruling text: `Lane pick, step stop-kills-child-tree, 04:36 CST Dec 4, 2026.` — windows-shell-job-keeper, no step
- record, 2026-10-21: Watching costs less than what it watches, ruling text: `Owner, 2026-10-21.` — watching-costs-less, no step
- unknown: record time-limits-end-hangs-only has no ruling section
<!-- concept-rulings:end -->
