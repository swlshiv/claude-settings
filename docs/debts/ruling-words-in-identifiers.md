# Code names count as ruling words

**What.** `RULING_WORDS` (`ruling|owner|shiv`) has no word edge, so an underscore identifier counts as a ruling word. `ruling_kind` and `past_rulings` both pass the test. A step sentence that names only code is therefore kept as a ruling.

**Where.** `hooks/question_form.py` (`RULING_WORDS`, `_ruling_test_text`).

**Decision.** `question-form` (step rulings and the past-ruling vetting).

**Retire.** A case in `hooks/test_question_form.py` where a step sentence whose only ruling word is `ruling_kind` is no citation. Red on the current code, green after the fix.
