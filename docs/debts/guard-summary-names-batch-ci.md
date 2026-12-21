# The guard's merge-checks summary named a batch CI refusal

**What.** The `merge-checks` row in `hooks/guard.py` (line 183, in the guard's module docstring) no longer says a merge is denied "while another ready PR on the base runs CI". Commit bfd9e58474c reworded it. The row now says another ready PR's CI holds no merge (line 184).

**Where.** `hooks/guard.py`, the `merge-checks` row of the guard's module docstring (line 183).

**Decision.** none

**Retire.** Done in bfd9e58474c: the row names only the refusals the guard still makes, a pending or red check on the head, or a check that could not be read. Check: `hooks/test_guard_merge_summary.py::MergeChecksRowTest.test_row_names_own_head_refusals_and_not_another_ready_pr`. Red on the old text and green after the fix.
