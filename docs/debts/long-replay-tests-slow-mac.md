# Three test cases in the guard report suite are slow on the Mac

**What.** Three cases in `lint/test_report_guard.py` took 401 s on the Mac. The Stop replay cases are slow. They run in the local suite, and CI does not run them because they are not marked long.

**Where.** `lint/test_report_guard.py`, the Stop replay cases.

**Decision.** `none`.

**Retire.** Either the cause of the slowness is fixed, or the cases are marked long so that CI runs them. The suite that shows it is `lint/test_report_guard.py`.

Seen: 2026-12-12 x1
