# Bookkeeping phrases miss the owner

**What.** `BOOKKEEPING_PHRASE` strips `Lane: owner` and `waiting on (the) owner`. It misses `waiting for`, `waits on`, `parked for` and `blocked on the owner`. A step sentence with one of these keeps its `owner` word and counts as a ruling.

**Where.** `hooks/question_form.py` (`BOOKKEEPING_PHRASE`).

**Decision.** `question-form` (step rulings and the past-ruling vetting).

**Retire.** A case in `hooks/test_question_form.py` where each of the four phrases, alone, is no citation. Red on the current code, green after the fix.
