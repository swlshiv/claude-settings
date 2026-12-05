# A PR that changes only merge/merge.py gets no class units

- **What.** A PR that changes only `merge/merge.py` lists no `merge/test_merge.py` class units, because units come only from that test file's own changed lines. A stale case in a class that tests the changed `merge.py` code then goes red only in the ready run.
- **Where.** `reached_test_classes` in `hooks/mutate_guard.py`, called from `.github/scripts/touched-tests.py`.
- **Decision.** `draft-until-reviewed`, the draft-PR decision whose Linux leg runs the reached classes.
- **Retire.** Closes when a diff that touches only `merge/merge.py` lists the `merge/test_merge.py` classes it reaches. Runnable test, not yet written: a case in `lint/test_touched_tests.py` class `MergeClassUnits` for that diff. The gap is the `test in touched` gate in `.github/scripts/touched-tests.py`.

Seen: 2026-12-04 x1
