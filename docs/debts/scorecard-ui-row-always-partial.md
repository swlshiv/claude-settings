# The scorecard's UI row is always partial

**What.** The `scorecard` probe gives each child with a UI file the row `STE lint on UI files: partial`, with the gap "known gap, no UI linter". The grade does not depend on any UI check. A scorecard with this row is never fully in shape, so a strict run of a child with UI files cannot pass.

**Where.** `lint/compliance_probes.py`, `scorecard` and `UI_GAP_ROW`.

**Decision.** `none`.

**Retire.** Closed when a child with UI files gets the grade its UI check gives. The grade of that check is the owner's pick: a UI linter, or the grade of the debt `design-ui-copy-never-graded`. No test file yet.
