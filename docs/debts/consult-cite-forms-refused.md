# Backticked and bold consult cites do not count

- **What.** The consult check reads `Owner-only: <reason>` and `Refuter: <agent id>` only in plain text. Measured 2026-12-19 on origin/main 4db1098a379 by a direct call: a backticked or bold `Owner-only: meaning` exempts nothing, a bold `**Refuter:** abc123` and a backticked id after `Refuter:` cite nothing, and the plan form `Refuter: refuter haiku, ... (run abc)` reads `refuter` as the id. The consult remedy prints the backticked forms, so a writer who copies it is refused.
- **Where.** `hooks/question_form.py`, `OWNER_ONLY_LINE` and `REFUTER_CITE`. `hooks/guard_search_claim.py`, `CONSULT_REMEDY`, which prints the backticked forms.
- **Decision.** `plan-refuter` (a question with options reaches the owner after a refuter run or a consultant send reads it).
- **Retire.** A case in `lint/test_report_guard.py` shows that a backticked `Owner-only: meaning` line exempts its box, and that a plain `Refuter: <agent id>` line cites its run.

Seen: 2026-12-19 x1
