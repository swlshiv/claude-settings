# The merge tool cuts lists by hand and ends none of them with a total

**What.** `merge/merge.py` and `merge/merge_main_run.py` cut lists for a reader in ten places: a file list "and more" (`files[:5]`), a failing-test list (`RED_TESTS_SHOWN`), a path list (`EXPRESS_PATHS_SHOWN`), a shared-file list (`PRE_READY_REPORT_FILES`), a clash list (`PRE_READY_REPORT_LINES`), a no-patch file list, a train's clash files and the rows of a where-else prompt. A reader who sees only the end of the merge tool's output takes the part for the whole. On 2026-12-12 a session did so with a report of 20 findings, and told the owner five.

**Where.** `merge/merge.py`, which `EXEMPT` in `lint/check_cut_lists.py` skips on a folder walk, and `merge/merge_main_run.py`, where each of the three failing-test cuts carries a `cut-ok` marker. The other files that cut a list by hand were fixed in the change that made the check.

**Decision.** `cut-lists-end-with-total` (a list cut for a reader ends with its total).

**Retire.** One change to both files moves each of those places to `hooks/cut_list.py` (`render`, `joined`, `total_line`). Each text they print changes, so a test-author remolds, red then green, the cases in `merge/test_merge.py` that pin one. Then the entry leaves `EXEMPT`. Other lanes edit the file now (2026-12-12), so the change waits for them to land.
