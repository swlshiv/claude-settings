# Concept: handoff-compaction

Handoff-compaction covers handoffs, compaction, and what a session keeps across it. The subject is a session's handoff file or its compaction: when the handoff is written, read, checked and archived, when compaction fires, and what a session or role must recover afterward. Each ruling or record on that subject is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: precompact-handoff
- record: idle-resume-compacts
- record: runner-state-on-record
- record: safe-stop-queues-one-prompt
- record: hook-inputs-carry-token-counts
- record: premise-format
- record: session-tiers
- ruling: own-810-subagent-writes-handoff
- ruling: own-runner-handoff-resilient
- ruling: audit-reads-main-every-role
- ruling: handoff-owner-waits-ask
- ruling: r40
- ruling: own-recovered-label-first-b
- ruling: r46
- ruling: ow-07-archiving-step-han

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit df6a64f3d4ca0552fa3f38897dc03fa0836c2d2c

- 2026-11-15T11:34:32-06:00, store text: `Owner, page item 860 (pick-recovered-label-first-form), option b, "Accept the label-first form too": the Recovered guard in lint/report_guard.py accepts the lab…` — store own-recovered-label-first-b, step recovered-guard-remedy
- 2026-11-13T22:58:00-06:00, store text: `Owner 22:52 CST Nov 13 (relayed by the consultant; triage did not see it), item 810: the handoff is written by a subagent at the thresholds that remind the sess…` — store own-810-subagent-writes-handoff, step handoff-written-by-hook
- 2026-11-13T22:48:38-06:00, store text: `Owner 22:47 CST Nov 13, relayed by the consultant at 22:49 (triage did not see it):…` — store own-runner-handoff-resilient, step runner-queue-on-record
- 2026-11-13T11:19:00-06:00, store text: `Owner 11:19 CST Nov 13, in chat with the retrospective: every standing role (triage, batch runners, consultants, coordinators) gets the check the coordinator ha…` — store audit-reads-main-every-role, step handoff-audit-after-compact
- 2026-11-12T09:47:00-06:00, store text: `09:47 CST: the lane also leaves its handoff where it can be found: it commits it to` — store ow-07-archiving-step-han
- 2026-11-12T09:41:00-06:00, store text: `**R46.` — store r46, step handoff-lands-tracked-first
- 2026-11-11T13:05:00-06:00, store text: `**R40.` — store r40, step compact-pct-override
- 2026-11-08T12:30:00-06:00, store text: `Owner ask ask-mw864dcumn, 12:30 CST Nov 8:…` — store handoff-owner-waits-ask, step handoff-keeps-owner-waits
- record, 2026-11-24: Checkpoints keep the handoff current, ruling text: `Auto-compact drops detail.` — precompact-handoff, no step
- record, 2026-11-13: The batch runner's working state lives in one file on the record branch, sent by message to triage, ruling text: `` The batch runner's working state (merge queue order, folds and their members, gos, holds with their end events, archive pass) lives in one file, `plans/runner-s… `` — runner-state-on-record, no step
- record, no date: /safe-stop queues one prompt, ruling text: `` `/safe-stop` is a command of the session-board mod (`session-board-mod-limits`, session-board keeps small records). `` — safe-stop-queues-one-prompt, no step
- record, 2026-10-21: A premise names its source, ruling text: `A premise is a statement, not a fact.` — premise-format, no step
- record, 2026-11-02: "Child repos." — session-tiers, no step
- record, 2026-11-10: "Session roles" — session-tiers, no step
- record, 2026-11-10: "Plain names" — session-tiers, no step
- record, 2026-11-10: "Rounds are numbered by the review they answer" — session-tiers, no step
- record, 2026-11-10: "Roles are hats" — session-tiers, no step
- record, 2026-10-30: "A coordinator in another repo" — session-tiers, no step
- record, 2026-11-02: "Where a ruling lands." — session-tiers, no step
- record, no date: "Who starts which session" — session-tiers, no step
- record, 2026-10-29: "Compaction of standing sessions" — session-tiers, no step
- record, no date: "No coordinator succession" — session-tiers, no step
- record, no date: "Coordinator." — session-tiers, no step
- record, 2026-11-24: "Triage." — session-tiers, no step
- record, 2026-10-31: "A fork's own page and record branch" — session-tiers, no step
- record, 2026-10-31: "First triage makes the page" — session-tiers, no step
- record, 2026-11-03: "Lane." — session-tiers, no step
- record, 2026-11-08: "Lane model" — session-tiers, no step
- record, 2026-11-10: "Lane start and effort" — session-tiers, no step
- record, 2026-11-25: "Overlapping files." — session-tiers, no step
- record, 2026-11-07: "Batch runner." — session-tiers, no step
- record, 2026-11-13: "Rolling combine train" — session-tiers, no step
- record, 2026-11-20: "Merge alone or combine, by the situation" — session-tiers, no step
- record, 2026-10-29: "Arbiter" — session-tiers, no step
- record, 2026-10-29: "Merge grant" — session-tiers, no step
- record, 2026-11-02: "Lane the owner starts." — session-tiers, no step
- record, 2026-11-02: "Who started a session decides its merge path" — session-tiers, no step
- record, 2026-11-02: "A coordinator starts lanes" — session-tiers, no step
- record, 2026-11-12: "A lane's handoff" — session-tiers, no step
- record, no date: "Wrong session." — session-tiers, no step
- record, 2026-11-15: "Delegation duties" — session-tiers, no step
- record, 2026-11-10: "Work follows size" — session-tiers, no step
- record, 2026-11-10: "The owner talks in two places" — session-tiers, no step
- record, 2026-10-29: "Triage feeds the lanes" — session-tiers, no step
- record, 2026-10-29: "No owner step for work he signed off" — session-tiers, no step
- record, 2026-10-29: "Opus grants live on the roadmap step" — session-tiers, no step
- record, no date: "Role lease for the cloud merge role, option 96b" — session-tiers, no step
- record, no date: "Option 104b, the safety hole" — session-tiers, no step
- record, 2026-10-29: "Coordinator or batch runner" — session-tiers, no step
- record, 2026-10-30: "Trust card" — session-tiers, no step
- record, 2026-11-02: "Lane closes after records" — session-tiers, no step
- record, 2026-11-03: "Lane one topic" — session-tiers, no step
- record, 2026-11-08: "Lane step dup" — session-tiers, no step
- unknown: record idle-resume-compacts has no ruling section
- unknown: record hook-inputs-carry-token-counts has no ruling section
<!-- concept-rulings:end -->
