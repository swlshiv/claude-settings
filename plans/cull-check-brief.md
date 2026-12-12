# Brief: lost-quote read in the silent-undo check (Roles lane, 10:50 CST Nov 29 2026)

Goal: a record delete that loses an owner quote, or a guard's mistake-and-harm line, goes red, so the cull of dead decision records loses no ruling in force.

Design: /Users/shivinate/Developer/claude-settings-group-plans/cull-plan.md, sections "The check" and "Tests", with these fixes from /Users/shivinate/Developer/claude-settings-group-plans/cull-refuter.md:
- Protected units are (a) owner quotes as the plan defines them, and (b) any unit that starts `Mistake:` or holds `Harm:` (rule building-guard-needs-incident). Both must survive under the same rule.
- A `Home:` line that names a rule anchor (`Home: rule:<id>`) counts as "no code file", not an unknown read.
- The owner-date regexes are imported from hooks/question_form.py `_OWNER_DATE` and hooks/answered_claims.py `OWNER_CITE`, never copied.
- Excuse: `Drops-lines: <path> -- superseded by <slug>` passes only when `<slug>` is a record on the merged tree whose owner date is later than the deleted record's. A plain Drops-lines reason does not excuse a lost protected unit.

Files: lint/check_silent_undo.py, lint/test_check_silent_undo.py, docs/decisions/silent-undo-check-design.md (one paragraph for the new read, plus its cost line: runs only when the range deletes a record; one git show per deleted record; no process stays running; no file written).

Rules: no growth check and no size budget (owner 19:09 CST Nov 25). One home per capability: extend check_silent_undo.py. A failing test is a claim: fix the defect or re-point the test with a reason, never weaken it.

Test cases (red first on origin/main 8dc2126d70 through `bin/red-run`):
- Red: a lost quote; a quote missing from the `Home:` file; a short quote (under 3 words) with no matching date; a quote surviving only in docs/records.md, a note, or a test; a quote surviving only in another file the same range deletes; a plain Drops-lines reason; a guard record deleted whose Mistake/Harm line is not in its Home file; a superseded-by excuse naming a missing record; a superseded-by excuse naming an older record.
- Green: a quote rewrapped in another record; a curly-quoted span surviving with straight quotes; the quote in the Home file's docstring; the "Challenger" placeholder with no date; a valid superseded-by excuse; an edit with no file deleted; a Mistake/Harm line moved into the Home file's docstring; `Home: rule:<id>` with the quote in CLAUDE.md.
- Each case first asserts the reader found the unit.
- Mutant: drop the Home file from the places searched; the "missing from Home" case goes red.

Done when: the new cases are red on 8dc2126d70 and green on the head; `verdict python3 lint/test_check_silent_undo.py` passes; `verdict python3 lint/check_silent_undo.py --upstream origin/main --head HEAD --strict` passes on the branch.
Branch slug: cull-lost-quote-check. Report: 20 lines at most.
