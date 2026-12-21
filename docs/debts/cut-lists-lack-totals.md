# The merge tool cuts lists by hand and ends none of them with a total

**What.** `merge/merge.py` and `merge/merge_main_run.py` cut lists for a reader by hand: a file list "and more" (`files[:5]`), a failing-test list (`RED_TESTS_SHOWN`), a path list (`EXPRESS_PATHS_SHOWN`), a shared-file list (`PRE_READY_REPORT_FILES`), a clash list (`PRE_READY_REPORT_LINES` in `merge/merge_ready_pass.py`), a no-patch file list and a train's clash files. A reader who sees only the end of the merge tool's output takes the part for the whole. On 2026-12-12 a session did so with a report of 20 findings, and told the owner five.

**Where.** `merge/merge.py`, which `EXEMPT` in `lint/check_cut_lists.py` skips on a folder walk. `python3 lint/check_cut_lists.py merge/merge.py` names the file, so it reads it and prints each cut and their total. The other files that cut a list by hand were fixed in the change that made the check, except one: the where-else rows in `merge/merge_prose_judge.py` are cut and marked `cut-ok`, because they are evidence in a model prompt, never a list a reader sees. `merge/merge_main_run.py` marks each of its failing-test cuts `cut-ok`.

**Decision.** `cut-lists-end-with-total` (a list cut for a reader ends with its total).

**Retire.** One change to both files moves each of those places to `hooks/cut_list.py` (`render`, `joined`, `total_line`). Each text they print changes, so a test-author remolds, red then green, the cases in `merge/test_merge.py` that pin one. Then the entry leaves `EXEMPT`. Other lanes edit the file now (2026-12-12), so the change waits for them to land.
