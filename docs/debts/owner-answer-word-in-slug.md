# An owner answer whose only ruling word sits in a slug is dropped

**What.** Two steps on `origin/roadmap` hold the owner's answer only in a slug, `owner-decisions`: `owner-gh-admin-grant` and `b7-1-count-source-answered-12-22`. `_drop_slug_or_path` removes that word, so the step lines are dropped from the past-ruling check.

**Where.** `hooks/question_form.py` (`_drop_slug_or_path`, `_step_rulings`).

**Decision.** `question-form` (step rulings and the past-ruling vetting).

**Retire.** A case in `hooks/test_question_form.py` where an owner answer whose only ruling word sits in a slug is kept. Red on the current code, green after the fix.
