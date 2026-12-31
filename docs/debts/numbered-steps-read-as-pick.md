# A numbered list can read as a pick

- **What.** A numbered Input Needed list reads as a pick when it has two or more numbers and a pick word such as `pick`, `options`, `ways` or `A or B`: owner steps, or evidence lines under such a question. The pick and form checks refused it before; the consult check now refuses it too.
- **Where.** `lint/report_guard.py` `section_offers_a_pick` (the `PICK_WORD_RE` context check) and `consult_problem`.
- **Decision.** question-form (one question form and one guard, for the chat box and the waiting page).
- **Retire.** A case in `lint/test_report_guard.py` where numbered owner steps name "options" passes; it goes red on the old code, then green.
