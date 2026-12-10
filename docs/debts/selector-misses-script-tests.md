# The selector maps no test to some scripts that tests run

- **What.** `candidates()` maps no test to some scripts that a test runs, where neither the test's name nor the selector's read of Python tests finds the link, such as some extensionless files and shell scripts. So a draft PR that edits only `bin/duo-fold` runs no test, though `lint/test_duo_fold.sh` runs that script. The same holds for `actions/ci-alarm/alarm.sh`, `actions/all-jobs-passed/wiring.sh`, `actions/stamp/suite_watchdog.mjs` and `testing/SharedRead.ps1` (each read as no pick on the draft-run-skip branch, 2026-12-09). Claude meets it when a fix edits one such script alone.
- **Where.** `candidates` in `.github/scripts/touched-tests.py`.
- **Decision.** `draft-until-reviewed`, the draft-PR decision whose draft run takes the selector's pick.
- **Retire.** Closes when a diff that edits only `bin/duo-fold` selects `lint/test_duo_fold.sh`. Runnable test, not yet written: a case in `lint/test_touched_tests.py` for that diff.

Seen: 2026-12-09 x1
