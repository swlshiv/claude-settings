# The scorecard always adds a partial UI row

**What.** The `scorecard` probe adds the row `STE lint on UI files: partial` to every scorecard, with the gap "known gap, no UI linter". The row does not depend on the child having a UI file, so a child with no UI reads partial too. A scorecard with this row is never fully in shape, so a strict run cannot pass.

**Where.** `lint/compliance_probes.py`, `scorecard`: `rows.append(UI_GAP_ROW)` runs after the loop, with no test of the child's files. Skill `skills/compliance-check/SKILL.md`, step 4, says the script always adds the row.

**Decision.** `none`.

**Retire.** Closed when a child with no UI file gets no UI row, and a child with UI files gets the grade its UI check gives. The grade of that check is the owner's pick: a UI linter, or the grade of the debt `design-ui-copy-never-graded`. No test file yet.
