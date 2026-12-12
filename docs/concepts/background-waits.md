# Concept: background-waits

Background-waits covers how a session starts, watches, waits on or stops a background command, an agent or a CI run. That includes background-end notes and the foreground ban, Monitor and the waiter, stall and hang rules, the CI wake and the check-in caps, and wait timers. Each ruling or record that governs that work is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: stall-watch
- record: background-needs-end-note
- record: fg-bash-while-bg
- record: agents-wait-with-monitor
- record: ci-wait-reads-run-status
- record: ci-wait-cap-guard
- record: background-check-through-verdict
- record: hang-stop
- record: detached-launch-refused
- record: agent-end-reap-stops-what-a-finished-agent-left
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

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 51ec28b62f25e8a95ec329e7d6eee0e69ec0b1af

- 2026-11-16T13:39:00-06:00, store text: `Owner, page item 854 "none of these", saved 13:35:54 CST Nov 16 with the note "have consultant pick".` — store own-854-consultant-pick-keep, step ci-wait-stop-needs-checkin
- 2026-11-15T23:10:39-06:00, store text: `Owner, page item 584 (pick-overage-cache-gap), answer b (overrule the pick), saved 23:10 CST Nov 15: a second 300 s CI wait cap is used while overage shows, and…` — store own-584-b-second-300s-cap, step overage-reader-then-300s-cap
- 2026-11-15T11:57:48-06:00, store text: `Owner, page item 853 (taken-836-b-one-wait), option a "Keep: the pick stands", saved 11:57:48 CST Nov 15: the coordinator's pick of item 836 option b (the Stop …` — store own-853-a-keep-836-b-one-wait, step ci-wait-stop-needs-checkin
- 2026-11-14T20:20:00-06:00, store text: `COORDINATOR'S pick, not the owner's, taken 20:20 CST Nov 14 under the owner's 20:18 CST Nov 14 words ("Nothing can't be undone don't wait on me", relayed by the…` — store coord-836-b-one-wait-per-ready-pr, step ci-wait-stop-needs-checkin — newer ruling: own-853-a-keep-836-b-one-wait
- 2026-11-14T20:20:00-06:00, store text: `COORDINATOR'S pick, not the owner's, taken 20:20 CST Nov 14 under the owner's 20:18 CST Nov 14 words ("Nothing can't be undone don't wait on me", relayed by the…` — store coord-837-d-send-later-session-waits, step ci-wait-stop-needs-checkin
- 2026-11-13T22:25:52-06:00, store text: `Owner, saved on the waiting page 22:24 CST Nov 13, item 804, pick a: ship the CI-wait warning (PR #3346, step ci-wait-subscribes-first) now and measure its fals…` — store own-cry-wolf-gate-waived, step ci-wait-subscribes-first
- 2026-11-13T21:39:00-06:00, store text: `Owner 21:39 CST Nov 13, in runner 10's chat, relayed by runner 10 and the consultant (triage did not see it): a session should set a watcher or poll to be woken…` — store own-ci-wait-subscribe-guard, step ci-wait-subscribes-first
- 2026-11-13T14:37:00-06:00, store text: `Owner 14:37 CST Nov 13, relayed by the retrospective, on its 14:36 reframe: "i agree ensure that triage marks that".` — store own-agent-owned-processes, step agent-owned-processes
- 2026-11-13T14:09:00-06:00, store text: `Owner 14:09 CST Nov 13, relayed by the retrospective, on its 14:08 options: "B".` — store own-stall-beat-and-cpu-b, step merge-tool-beats-every-phase
- 2026-11-12T14:17:00-06:00, store text: `R57, 14:17 CST (plan 79eb441): doorbell route a, a background mail-wait; the retrospective builds it ("q2: ya C").` — store ow-30-q-max-past-rates-a, step mail-doorbell-wait
- 2026-11-12T14:14:00-06:00, store text: `**R57.` — store r57, step mail-doorbell-wait
- 2026-11-12T11:51:00-06:00, store text: `Owner 11:51 CST Nov 12, page item 557 a (hung-job-twice): a second hang turns all-jobs-passed red, labelled "hung".` — store hung-job-twice, step time-limits-end-hangs-only
- 2026-11-11T13:22:00-06:00, store text: `Rule outcomes-mechanize-rules keeps its reason and drops the blanket "never on a timer": a timer is allowed when its record shows it costs less than it saves.` — store timer-allowed-when-cheaper, step timer-rule-reason-only
- 2026-11-11T10:57:00-06:00, store text: `**R32.` — store r32, step token-spend-sources
- 2026-11-10T14:09:00-06:00, store text: `**R3.** Owner 14:09 CST Nov 10:…` — store r3, step time-limits-end-hangs-only
- 2026-11-08T06:09:00-06:00, store text: `Owner, page item 405 (stall-log-kept), pick a at 06:09 CST Nov 8: on a stall the watcher writes a marker beside the log; at job end the log stays if the marker …` — store stall-log-kept-405a, step stall-watch-quiet-lint
- 2026-11-06T12:19:00-06:00, store text: `Owner, page item 180 (stall-watch-timer-rule), pick a, saved 18:19 UTC Nov 6 (12:19 CST), routed to the coordinator 12:36 CST: run only inside a hook already st…` — store stall-watch-exceptions-180a, step watchers-plan-lanes
- record, 2026-10-18: A stalled background command is reported, never stopped, ruling text: `The session learns within minutes that a background command stalled, and diagnoses the cause.` — stall-watch, no step
- record, 2026-10-13: A background server or watcher needs an end condition at start, ruling text: `Owner, 2026-10-13 23:41 CDT: "End condition at start."` — background-needs-end-note, no step
- record, 2026-11-16: A long foreground command waits in the background while the session's agents and background commands run, ruling text: `Owner, 2026-11-16 13:47 CST:…` — fg-bash-while-bg, no step
- record, 2026-10-11: Agents wait with the Monitor tool, ruling text: `` Owner, 2026-10-11 and 2026-10-12: the `Monitor` tool, Claude Code's own wait-once tool, is allowed. `settings.json` does not list it under `permissions.deny`. `` — agents-wait-with-monitor, no step
- record, 2026-10-16: CI waits read the run status, ruling text: `` Owner, 2026-10-16 01:47 CDT ("Status read only") and 03:00 CDT ("Change them too"): no program and no agent runs `gh run watch`, in the foreground or the backgr… `` — ci-wait-reads-run-status, no step
- record, no date: A CI check-in never waits past the cache cap, ruling text: `` The guard refuses a `send_later` call that waits on CI for longer than the cap (rule `ci-wait-cap`, in `hooks/guard.py`). `` — ci-wait-cap-guard, no step
- record, 2026-11-07: A check runs through verdict, never into a filter, ruling text: `No owner ruling yet.` — background-check-through-verdict, no step
- record, 2026-11-23: A CI or lane lint step stops only on a hang, ruling text: `Owner ruling R2, 2026-11-23 10:49 CST, typed in the consultant's chat, as the consultant recorded it: "no arbitrary time limits, only hangs". "In CI or lint" is…` — hang-stop, no step
- record, 2026-11-26: The guard refuses a detached launch, ruling text: `` The `detached-launch` rule in `hooks/guard.py` refuses a command that starts a process and detaches it from the session. `` — detached-launch-refused, no step
- record, no date: Agent-end reap stops what a finished agent left, ruling text: `The goal: when an agent ends, each process it left under its own worktree stops.` — agent-end-reap-stops-what-a-finished-agent-left, no step
- record, 2026-11-06: Messages to and from sessions, in a form any harness can carry, ruling text: `Owner asks ask-mw5b3m9hl0 (2026-11-06 12:27 CST) and ask-mw5a0ekdlv (11:56 CST).` — session-messages, no step
- record, 2026-11-30: On Windows a background call's children end with its shell, ruling text: `Lane pick, step stop-kills-child-tree, 04:36 CST Dec 4, 2026.` — windows-shell-job-keeper, no step
- unknown: record time-limits-end-hangs-only has no ruling section
<!-- concept-rulings:end -->
