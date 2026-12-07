# The ready-check tests read the host's real disk

- **What.** `run_ready_checks` reads the home and temp drives before its CPU wait, and two test modules stand in only the wait. With a drive under the full floor, `merge/test_ready_pass.py` and `ReadyChecksRun` in `merge/test_merge.py` fail with an uncaught `merge.Stop`, so a full Mac turns them red with no defect.
- **Where.** `setUpModule` of `merge/test_ready_pass.py` and `merge/test_merge.py`; the read is `refuse_full_disk` in `merge/merge.py`.
- **Decision.** `machine-load-brake`, ready checks refuse at a full disk.
- **Retire.** Both `setUpModule`s stand in `merge.refuse_full_disk`, `DiskFloorFirst` keeps its own patch, and both suites pass with each drive read as 1 GB free.

Seen: 2026-12-07 x1
