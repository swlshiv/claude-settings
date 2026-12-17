# The red run crashes on a test that calls git ls-files

**What.** A red run crashes on a test that calls `git ls-files`, because the run's copy of the tree has no `.git` folder. The test-author sees a crash, not a red result.

**Where.** `bin/red-run`, the copy the run makes of the tree.

**Decision.** `none`.

**Retire.** The copy carries a manifest or a `git init`, so the test runs in it. The case that shows it is in `lint/test_red_run.py`.

Seen: 2026-12-12 x1
