# A builder's plain run of a test script is refused as a test edit

**What.** Guard `builder-test-edit` refused a builder's plain run of a test script, named on the command line, as a test edit. Two sightings. Dec 2: `python3 lint/test_rule_audit.py RefusalCiteRepoTests` (PR 4152, builder fix ccd62115e4); `merge/test_merge.py` ran fine. Dec 3: `python3 lint/test_ci_job.py`, logged as a false alarm. The check reads a script run by name (`script_files=True`), and the Dec 2 script writes literal test paths into a temp run folder.

**Where.** `hooks/guard_paths.py`, `builder_shell_test_hit`; `hooks/guard_frozen.py`, `interpreter_write_hit`; the refusal is in `hooks/guard.py`.

**Decision.** `builders-cannot-edit-tests` (the builder test-edit rule).

**Retire.** Closed when `hooks/test_guard.py` holds a case where a builder's plain run of a test script by name passes, and that case passes.

Seen: 2026-12-03 x2
