# A compaction asks for one audit, so owner asks rest on memory

**What.** After a compaction, the refusal and the printed brief ask for one audit only: one Explore agent on Sonnet, whose brief opens with `Audit:`. Nothing asks for a second audit to check the owner's asks. The owner asks for that second `Audit:` Explore, on Sonnet at high effort, for lost owner asks. Until it exists, a lost ask is caught only by the session's memory. A session missed an ask on 2026-12-13, and the owner had to ask again. Debt `owner-ask-has-no-tracked-home` (asks with no tracked home) is a different gap: where an ask is kept.

**Where.** `hooks/reread_check.py` `AUDIT_REMEDY` (the refusal's remedy: "spawn one Explore agent on Sonnet"), and `hooks/precompact_handoff_prompt.md` step 3 ("send one Explore agent on Sonnet"). The rule is `compaction-audit` in `hooks/guard.py`.

**Decision.** `precompact-handoff` (the audit after each compaction, item 16; lost asks, item 22).

**Retire.** Closed when the refusal and step 3 also name a second `Audit:` Explore on Sonnet at high effort, for owner asks. The test file is `hooks/test_handoff_wave2.py`. A case in it that checks the printed brief for that second spawn fails on main. No such case exists yet.

Seen: 2026-12-13 x1
