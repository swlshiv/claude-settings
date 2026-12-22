# Owner compounds read as slugs

**What.** `NOT_SLUGS` lists four owner compounds: `owner-typed`, `owner-approved`, `owner-ruled` and `owner-picked`. Any other compound, such as `owner-granted` or `owner-relayed`, reads as a slug. A step sentence whose only ruling word is one of them loses that word, so the sentence is dropped.

**Where.** `hooks/question_form.py` (`NOT_SLUGS`, `_drop_slug_or_path`).

**Decision.** `question-form` (step rulings and the past-ruling vetting).

**Retire.** A case in `hooks/test_question_form.py` where a step sentence whose only ruling word is `owner-granted` is kept. Red on the current code, green after the fix.
