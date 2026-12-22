# A follow-up named in a reply gets no tracked home

**What.** On Dec 18 a q_max session in compassdc told the owner "Splitting them into pages is a later follow-up" (Foundry large files). The follow-up reached no todo, note, debt, step or session card, and the PR merged without it. The owner caught it on Dec 21-22. This is the reply-side case of debt `owner-ask-has-no-tracked-home` (an owner ask has no tracked home): here the work comes from the session's own reply, not from an owner ask. Seen: 2026-12-18 x1

**Where.** Three gaps.

- The rule `building-land-design-or-abandon` (a design discussed in chat lands in a spec or record, or is declared abandoned) is marked `unmechanized` in `lint/rule_mechanisms.json`. Its reason: "Nothing checks that a design discussed in chat was later landed in a spec, a decision, or declared abandoned."
- `hooks/reply_judge.py` judges the rule that makes a finding a debt or a note (`roles-findings-are-debts-or-notes`) on each Stop, but only as a note (a log line), not a refusal. It is unchecked whether it catches a follow-up phrased as "later follow-up", "a follow-up" or "for later".
- Nothing compares the follow-ups a reply names with the session's commits, records or proposed session cards before a merge or a Stop.

**Decision.** none

**Retire.** A Stop or merge check finds a follow-up named in a reply that has no home (a todo, debt, note, step or proposed session card), and refuses or flags it. Closed when `hooks/test_reply_followup_home.py` has a case that fails on main and passes after the fix, for each phrasing: "later follow-up", "a follow-up" and "for later".
