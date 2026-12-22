# Refuter cite counts on any line of a question

**What.** The refuter cite (`Refuter: <agent id>`) counts on any line of a question. `question_form.refuter_cites` runs its pattern over the whole question text. The records and the guard's remedy say the cite goes on a labelled line, Based on or Problem. A session that obeys the text puts the cite where the code does not need it. A cite on an option line backs the question with no stated rule. Read on origin/main 8853d08a8d3. A different gap, the plain forms of the cite and label lines, is in `consult-cite-line-forms`.

**Where.** `hooks/question_form.py`: `REFUTER_CITE` and `refuter_cites`. `hooks/guard_search_claim.py`: `consult_gap` (its caller, which passes the whole question text) and `CONSULT_REMEDY` (says "inside the Based on or Problem line"). The text that says labelled line: `docs/decisions/plan-refuter.md`, line 41.

**Decision.** `plan-refuter`: a question with two or more options needs a finished refuter run or a consultant send. Its cite rule is the part this debt changes.

**Retire.** This change retires it. The records say the cite counts anywhere in the question, which the code already reads. Three cases pin that and run in `hooks/test_question_form.py`: `hooks/test_question_form.py::case_refuter_cite_counts_on_an_option_line`, `hooks/test_question_form.py::case_refuter_cite_counts_on_problem_and_based_lines`, and `hooks/test_question_form.py::case_refuter_cite_none_when_absent`.
