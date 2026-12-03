# Ready-mark head read (question 34): brief and plan (brief written 20:16 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `git show origin/main:<path>`). Read docs/map/ first.

Outcome: a pull request is never marked ready on a head that nobody could read, and the owner gets a question on it that holds every nuance already on record, not three thin options.

The owner's words (20:14 CST Dec 2, 2026), on my question 34 with options 34d, 34a, 34b: "34 i feel like had more nuance either within ur transcript of this session here discussed w me, or in the existing record itself bc the choices seem too simple — send a plan/refute on this."

The question as asked: the ready-mark guard reads the PR head a second time (hooks/guard_merge.py about :2842-2854) and allows the mark when that read fails; case 2b of tests/guard/s43727-ready-hook-budget.py pins that. 34d: reuse the head the page rule already read (merge/merge.py about :6282; hooks/guard.py about :3211-3217 and :3868-3870), delete the second read and both allow branches; this flips case 2b, rewrites decision ready-mcp-mark-guard line 15, and retires debt ready-unread-head-allows-pass. 34a: refuse and retry on a failed read. 34b: keep. A refuter earlier refuted 34a and proposed 34d.

Read, all of it, before you plan:
- docs/decisions/ready-mcp-mark-guard.md on main, whole, and its git history (why the second read and the allow-on-failure exist).
- The debt ready-unread-head-allows-pass and the test file named above; test A6 that PR 4147 merged.
- The code at the places named above, and READY_HOOK_BUDGET (hooks/guard_merge.py about :480-488, 50 s under the 60 s hook kill in settings.json).
- The owner's earlier words on this question, on the Sim Manager's open sheet C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-open-work.md, lines 180 to 245 (the NIGHT RUN block, Dec 2 morning): his 08:52 "why would this exist given all ive been asking you to on the held lane / load management side that id want a static 50s budget here", his words near line 199 on a hook that takes so long the main session has moved on, his 09:17 "did u ask a refuter on this alrdy?", his "why would it do it this way" (and the Audit Explore's git-history read logged there), and his FIXED NUMBERS ruling at 10:27 (the only fixed time or size numbers are ones an outsider enforces on us). Quote each word for word with its time.
- docs/decisions/outsider-fixed-numbers.md and hooks/limits.json on main: is the 50 s budget a self-set number that his ruling bars, and what replaces it?
- Decisions draft-until-reviewed and pr-review-record where they touch the ready mark.

Task: list every nuance the three options hide (the budget number, what happens to a mark when a hook is slow, messages arriving during a slow hook, the page rule and the ready rule sharing one read, what a failed read means for a lane, any owner sentence that already answers part of it). Then write the question again for the owner in this form: Goal; Problem (stake); one to three Based on lines with their kind; a Departs from line (what on main, an em dash, what changes); options, each with Gain and Lose as effects on the owner; your pick first. Say which parts the owner's own words already settle, so they are not asked again. For each option: files and symbols touched, the red test, the cost in process starts and network reads per ready mark, and how it fails.

Rulings to weigh as arguments: outcomes-mechanize-rules; outsider-fixed-numbers; guard-guards-mistakes-only; verification-report-unknown-reads (a read that could not run is unknown, never clear); building-fix-cause-not-symptom.

Report, at most 40 lines.
