# Refuter verdict on check-before-add-plan.md (word for word; refuter done Dec 2, 2026)

**Verdict: revise.** No premise fails. But the plan leaves out one act the owner agreed to, its stemmer would over-match, and a simpler route exists for the rulings half of (b).

Extra parts in the input: none. The file holds the brief and the plan, word for word.

**Premises** (checked on origin/main 1310815e88):
- These hold: the guard's own note that a Stop hook cannot read a reply before it is shown (lint/report_guard.py:410), the Stop side (report_guard.py:4120-4141), the send side judging only when a `Sheet check:` line is present (hooks/guard_search_claim.py:1-17), the question box going to call_judge rather than guard.py (settings.json:283 vs :303), grep exit 1 backing a none (lint/search_claims.py:317-326), the plural-only stemmers (search_claims.py:63, hooks/question_form.py:2275), and the gap where a printed grep hit still backs a none (gap F5, docs/decisions/search-claim-matches-search.md:56).
- Also hold: the decision refuses a different word form (that record, :47), `Prior work: n/a` passes (spawn-searches-existing-builds.md:20), rule mechanisms (lint/rule_mechanisms.json:281, :431), the stale gripe-loop paths (docs/decisions/gripe-loop.md:5), and the 1337 notes.
- MessageDisplay holds: hooks.md lists it as display-only, with no matcher and a 10 s timeout. Whether Claude Code 2.1.319 (installed) has it: unknown.
- P4 (the owner's "next:" item) stays unknown, but the search was too narrow. It covered only sheet lines 620-800. It missed `N19: unstarted check` at claude-settings-open-work.md:449 (Roles lane queue), a likely match. That miss is the same failure as incident 1.

**Gaps:**
1. Missing act: widening the guard to more channels. The owner agreed (14:14) that a prose "none" in a send or in the question box gets checked. The plan names this only under limits and simpler routes. No design lists it as an act: no prose-none demand on the send side, and no question-box hook.
2. Missing act: `search_claims._calls`/`searches` must recognise `item-search`, read its result text (no reader does this today, see F5), and take sheet cover from the printed stores line. Without that, a ledger-only stores list never sets `s.sheet` (search_claims.py:369-371).
3. Stemmer defect: stripping `ed`, `er` and `e` with no minimum root length over-matches. For example, "need" becomes `\bne\w*`, which matches almost everything. The plan's own web finding names a 4-letter minimum, but design (a) leaves it out.
4. Act the task does not need: replacing `question_form._stem` changes how past_rulings scores matches, and that score feeds a judge. Keep the new stemmer in search_claims, or give the past_rulings change its own red test.
5. Roadmap steps are on the list of stores, but design (b) names no guard on how a step gets added (it lives on origin/roadmap). Unknown how steps are written.
6. Q2 recommends "this session", but the brief says "in the turn". The plan gives no "Departs from:" line for this.

**Simpler route:** For the rulings half of (b), past_rulings already runs before every question box (hooks/call_judge.py:441) and at Stop (report_guard.py:3803). Add the ledger gripes, notes and todo.md to its sources, and do not require a `Sheet check:` line on every box and page item. What it gives up: the search's proof is no longer written in the item text.
