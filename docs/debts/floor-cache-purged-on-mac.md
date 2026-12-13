# macOS empties the Python floor check's cache, and the check then stops

**What.** On a Mac, the Python 3.9 floor check exits 2 and prints "cannot check". macOS deletes old files from the temp folder. It left the cache folder `floor-vermin-1.9.2-py315` with only `bin`, `include` and `lib`. The check then reads the folder as another program's and refuses to rebuild it. Seen 2026-12-12 on the owner's Mac.

**Where.** `lint/check_python_floor.py`, `refuse_foreign_folder` and `cache_dir`.

**Decision.** `lanes-run-no-full-ci-job` (the ready checks match CI). `READY_LIST_SKIPS` in `lint/test_checks_step_scope.py` skips this check until the debt closes, so a Python 3.10 call goes red only in CI.

**Retire.** A red case first, in `lint/test_check_python_floor.py`: a cache folder that holds only what is left of a venv is rebuilt. Then the check joins `merge.readyChecks` and leaves `READY_LIST_SKIPS`.
