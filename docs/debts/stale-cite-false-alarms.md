# Stale cite checks raise false alarms on two prose forms

**What.** STALE009 fails a test cite that puts the constant and the file in another order, such as "In `P`, the `NAME` cases assert", where P is skills/waiting-page/tests/page.test.mjs. STALE009 also fails negated or conditional lines, such as "Nothing in the test asserts the label." Claude is likely to write both forms in normal work. A reader then learns to skip the alarms.

**Where.** lint/stale_cites.py, the STALE009 rule in its docstring and its matching code.

**Decision.** record-cites-live-code (claims about code cite live code names).

**Retire.** A case in `lint/test_stale_cites.py` shows that a test cite in the other order, and a negated line that names a live constant, each pass STALE009.
