# The two guard-crash printers are not compared

- **What.** The guard holds the guard-crash refusal text twice, by the owner's go. No test compares the two printed texts. Drift is caught only by the fragments "run install.sh" and "No override lifts" in two cases' `carries`. Other words can change without a test failing. The two texts match today: checked on origin/main, both are the same 440 characters. Claude edits refusal text in normal work, so this is a debt.
- **Where.** `_print_crash_refuse` in `hooks/guard.py` (about line 653) and `_family_crash_refuse` in `hooks/guard_pages.py` (about line 15). The fragment cases are `tests/guard/s25354-port-question.py` (about line 257) and `tests/guard/s25539-page-stale.py` (about line 222).
- **Decision.** `guard-split-by-family` (one module per rule family: the family copy exists so no guard module imports the printer from another), and `guard-hooks-fail-closed` (a guard with a missing part refuses the call: the loader's copy must not depend on any guard module).
- **Retire.** A section file in `tests/guard/` that runs both printers and compares the printed text, run by `hooks/test_guard.py`. The two fragment cases stay as they are.

Seen: 2026-12-09 x1
