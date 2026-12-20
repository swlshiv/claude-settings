# A timing row stays for a deleted test

`.github/scripts/suite-seconds.json` keeps a row for `install.test.ps1`, which no longer exists. Pull request #4847 needs it: its commit 63594b28e6 carries `Red-run: ci-pending: install.test.ps1`, and `lint/check_red_run.py` fails a pending line whose file the table does not list. Once #4847 is on main, delete the row and this note.
