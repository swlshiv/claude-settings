# A run-folder exit test fails its file-mode assert on Windows

- **What.** `RunFolderExit.test_symlinks_to_an_outside_folder_are_not_followed` in `lint/test_test_temp.py` fails on Windows 11 with a mode assertion. The failing assert is line 240: it expects the outside file's mode to be 0o555 (365). A run on a Windows lane on 2026-12-05 (at 0b9c321cc9) read "292 != 365" there. A builder run on PR 5435 head 5f7358bbc2 on 2026-12-22 failed with a mode assertion too. A probe on 2026-12-05, not a test run, read a file chmod'd 0o555 back as 0o444 (292), and a folder chmod'd 0o555 back as 365. So the folder assert passes and the file assert fails, whatever the exit does. The fault reads as the test's POSIX mode model. Cause not confirmed. Main: unmeasured by a run. A reviewer read the code and found that PR 5435 does not touch `lint/_test_temp.py` or this test, so the red likely sits on main too.
  Harm: a Windows session that runs `lint/test_test_temp.py` sees a red it did not cause. A different Windows red: debt `windows-stop-kills-silent-suite`.
- **Where.** `lint/test_test_temp.py`, class `RunFolderExit`, the mode asserts at lines 238 and 240. The helper is `lint/_test_temp.py`: `_is_link`, `open_up` and `remove_at_exit`.
- **Decision.** `test-temp-standard` (each test run writes only to its own run folder; `lint/_test_temp.py` is the one home).
- **Retire.** Closes when `lint/test_test_temp.py::RunFolderExit.test_symlinks_to_an_outside_folder_are_not_followed` is green on Windows. The fix direction: compare each mode assert with the mode the chmod gives on that platform, or skip the mode asserts on Windows.

Seen: 2026-12-22 x2
