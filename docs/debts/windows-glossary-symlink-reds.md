# Two glossary symlink cases fail on Windows

- **What.** Two cases in `lint/test_check_glossary.py` class `UncommittedTests` failed on Windows with `core.symlinks=false`. The status showed ` M` where the fixture expects ` T`.
- **Where.** `lint/test_check_glossary.py`, class `UncommittedTests` (line 928).
- **Decision.** None names this gap.
- **Retire.** Closes when a green Windows run of the Glossary fixture suite can be cited with `Retire-run:`.

The fixture fix landed in this PR: `lint/test_check_glossary.py` sets `core.symlinks=true` in the fixture repo when a link was made. On this PC, the cases `test_clean_symlink_to_file_type_change_is_read_without_unknown_in_ci`, `test_tracked_symlink_replaced_by_a_file_with_an_avoided_slug_fails` and `test_clean_file_to_symlink_type_change_is_read_without_unknown_in_ci` pass on Windows. The whole Glossary fixture suite ran 140 tests at d218d05b84: 139 passed, 1 skipped, 0 failed.
