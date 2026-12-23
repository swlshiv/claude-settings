# The design probe never grades UI copy

**What.** The `design` probe prints `ui copy: known gap` as a plain line, with the count of UI files. It is no graded item. So no grade reaches the group's worst score, and a child with UI copy scores `design` the same as a child with none.

**Where.** `lint/compliance_probes.py`, `probe_design`: the `ui copy` line is appended to `lines` with no `item()` call. Skill `skills/compliance-check/probes.md`, row `ui copy`, says "never graded". Its test in `lint/test_compliance_probes.py` asserts only the text `ui copy: known gap`.

**Decision.** `none`.

**Retire.** Closed when the `design` probe grades each UI file as an item, and the scorecard shows that item. No test file yet.
