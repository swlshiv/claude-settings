# The queue's whole-tree suite list is coarse

**What.** A merge queue run on a code change adds every suite of `WHOLE_TREE_SUITES` to its picks, whatever the diff changes. A code run whose diff holds a path that is not `.py` runs every suite, because the selector can miss a data file that product code reads and no suite names. A map from each folder or data read to the suites that depend on it would let the queue skip more. A records-only run already leaves out the suites that no record can turn red (`RECORD_FREE_SUITES`).

**Where.** `hooks/mutate_guard.py`, `WHOLE_TREE_SUITES` and `lint_suites_main`. `.github/scripts/ci-scope.sh`, the `suites` block.

**Decision.** `push-skip-on-proven-tree` (a queue run picks its suites from the diff).

**Retire.** Closed when a queue run on a change to one data file beside code leaves out a suite that reads neither. The case `lint/test_ci_scope.py::SuitesOutput.test_a_data_file_picks_only_its_readers` shows it closed. The case is not written yet, so the check reads red until the fix adds it.
