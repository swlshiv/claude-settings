# Bold and inline option keys are missed

- **What.** In `OPTION_KEY` of `hooks/pick_options.py` and `LABEL_RE` of `lint/report_guard.py`, a bold key at line start (`**a)** x`, `**a** x`) ends the Input Needed section. An inline `Q? a) x b) y` is not read, so a key clash is missed. The consult check reads the same keys: an inline `Pick? A) yes B) no` is a pick with no option labels, so only a `Refuter:` cite or a consultant send backs it. An inline lower-case `Pick? a) yes b) no` is not a pick at all, so the consult check passes it unread. Measured on origin/main 4db1098a379, the commit this session read.
- **Where.** `hooks/pick_options.py` `OPTION_KEY`; `hooks/question_form.py` `reply_option_texts`; `lint/report_guard.py` `LABEL_RE`, `reply_offers_a_pick` and `consult_problem`.
- **Decision.** question-form (one question form and one guard, for the chat box and the waiting page).
- **Retire.** A test with bold keys and inline keys goes red, then green.
