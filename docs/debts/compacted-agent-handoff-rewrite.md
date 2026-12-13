# A compacted subagent is told to rewrite the parent session's handoff

**What.** A subagent that is compacted is told to rewrite the parent session's handoff. Seen at 20:15 CST on 2026-12-12, in the test-author of a review round.

**Where.** `hooks/precompact_handoff.py`, which sends the rewrite prompt to any session that compacts, subagents included.

**Decision.** `precompact-handoff`, the handoff at compaction.

**Retire.** The hook leaves subagents out of the handoff rewrite. The case that shows it is in `hooks/test_precompact_handoff.py`.

Seen: 2026-12-12 x1
