# Concept: handoff-compaction

Built from commit 5e8a7d62cc099847d6f77cd18f1d95e4662eba78

Handoff-compaction covers handoffs, compaction, and what a session keeps across it. The subject is a session's handoff file or its compaction: when the handoff is written, read, checked and archived, when compaction fires, and what a session or role must recover afterward. Each ruling or record on that subject is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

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
Built from store commit c291661b06578ca1d41dbb9d13464d5855892e46

Built from records commit 5e8a7d62cc099847d6f77cd18f1d95e4662eba78

- owner, 2026-11-13T22:58:00-06:00: `"i mean cant it just have a subagent doing the handoff write for it at the thresholds that remind it to edit its handoff? and currently as a stopgap dont i have it always run a sonnet agent to check its transcript vs its handoff just like for all of u rn given the model hooks rnt working well?"` — store own-810-subagent-writes-handoff, step handoff-written-by-hook
- owner, 2026-11-13T22:48:38-06:00: `"the batch runner seems like it had amnesia post compaction im a little confused shudnt its handoff be resillient to tbis"` — store own-runner-handoff-resilient, step runner-queue-on-record
- owner, 2026-11-13T11:19:00-06:00: `"i think any of the standing roles, so triage, batch runners, consultants, cordinators, etc all ought to have the check that coordinator has for compaction"` — store audit-reads-main-every-role, step handoff-audit-after-compact
- owner, 2026-11-12T09:41:00-06:00: `"should coordinator just be responsible for all with batch runner getting a subset?; on archivals option A is best; on archivals option A is best -- with not only the tag of archive ready but it should also kinda show where it's leaving its handoff so it's referenceable if needed right"` — store r46, step handoff-lands-tracked-first
- owner, 2026-11-11T13:05:00-06:00: `"compaction: A"` — store r40, step compact-pct-override
- owner, 2026-11-08T12:30:00-06:00: `"tbh coordinators should be required to keep in their handoff memory all the items that are waiting on me on the specific session like always allows or allow once etc yanno?"` — store handoff-owner-waits-ask, step handoff-keeps-owner-waits
- Owner page answer to item 860 (choice b, widens: true), given to triage in the helper brief 11:36 CST (not read by triage in the answers record)., 2026-11-15T11:34:32-06:00, store text: Owner, page item 860 (pick-recovered-label-first-form), option b, "Accept the label-first form too": the Recovered guard in lint/report_guard.py accepts the label-first carry form as well as the bullet form. The option carried widens: true, and the owner chose it knowingly. No note. ACT COVERED: a follow-up change to the guard after PR 3456 merged (earlier today) that accepts the label-first form. Covers that guard and that act only. Lane starts are the coordinator's; triage started nothing at filing. Item owner: lane recovered-guard-remedy (session_013NEJKzx6PD7bcXBgrwfy8h) via the coordinator. Answer time 11:34:32 CST Nov 15 (2026-11-15T17:34:32Z). — store own-recovered-label-first-b, step recovered-guard-remedy
- plans/owner-rulings-2026-11-12.md@roadmap, bullet 7, 2026-11-12T09:47:00-06:00, store text: 09:47 CST: the lane also leaves its handoff where it can be found: it commits it to — store ow-07-archiving-step-han
- record, 2026-12-13: Checkpoints keep the handoff current, ruling text: `Auto-compact drops detail.` — precompact-handoff, no step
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
- record, 2026-12-21: "Lane start and effort" — session-tiers, no step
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
- record, 2026-12-22: "Role text in a brief" — session-tiers, no step
- record, 2026-11-10: "Work follows size" — session-tiers, no step
- record, 2026-11-16: "A spawner builds what the owner asks, and lands it on main" — session-tiers, no step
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
