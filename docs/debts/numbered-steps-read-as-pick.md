# A numbered list of steps can read as a pick

- **What.** A report's Input Needed list of the owner's steps reads as a pick when it has two or more numbers and a word such as `pick`, `options` or `ways`. The pick, form and consult checks then refuse it.
- **Where.** `lint/report_guard.py` `section_offers_a_pick` (the `PICK_WORD_RE` context check).
- **Decision.** question-form (one question form and one guard, for the chat box and the waiting page).
- **Retire.** A numbered list of steps that names "options" passes; the case goes red on the old code, then green.
