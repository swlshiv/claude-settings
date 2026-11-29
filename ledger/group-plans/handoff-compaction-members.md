# handoff-compaction: members

Source: Sonnet audit, 09:06 CST Nov 29 2026, of origin/main fa5d36d and origin/roadmap.

Purpose: handoffs, compaction, and what a session keeps across it.

Test: the subject is a session's handoff file or its compaction. That covers:
- when the handoff is written, read, checked and archived
- when compaction fires
- what a session or role must recover afterward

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
