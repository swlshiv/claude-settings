# A builder's test-script run is refused as a test edit

**What.** Guard `builder-test-edit` refuses a builder's Bash call that writes no test file. It reads the python or node script that the call runs by name (`script_files=True`), and that read goes wrong in two ways.
1. The script is a test script run by name. Two sightings, Dec 2 and Dec 3: `python3 lint/test_rule_audit.py RefusalCiteRepoTests` (PR 4152, builder fix ccd62115e4), and `python3 lint/test_ci_job.py`, logged as a false alarm. The Dec 2 script writes literal test paths into a temp run folder. `merge/test_merge.py` ran fine.
2. A heredoc rewrites the script, then the call runs it. The guard still reads the old copy on disk. Dec 24: three builders refused in one evening, each wrote no test file. An old script at that path named a test file. Verified in code: `_script_file_hit` appends the disk copy (`_read_script(path)`, line 2697) for every run, even when a heredoc of the same call writes that path first. Probe: a heredoc that writes harmless text over a disk copy that names a test path is refused.

**Where.** `hooks/guard_paths.py`, `builder_shell_test_hit` (the `script_files=True` call, line 695). `hooks/guard_frozen.py`, `interpreter_write_hit` and `_script_file_hit` (line 2671). The refusal is in `hooks/guard.py`.

**Decision.** `builders-cannot-edit-tests` (the builder test-edit rule).

**Fix (not built).** Judge the text the command writes to the path: the last heredoc body that writes it before the run. Read the disk copy only when no heredoc of the same command writes that path.

**Retire.** Closed when `hooks/test_guard.py` holds two passing cases: a builder's plain run of a test script by name, and a heredoc that rewrites a script over a disk copy that names a test path.

Seen: 2026-12-24 x5
