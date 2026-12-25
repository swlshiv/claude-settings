# The red run crashes on a test that calls git ls-files

**What.** A red run crashes on a test that calls `git ls-files`, because the run's copy of the tree has no `.git` folder. The test-author sees a crash, not a red result. The failure line that the pending-red-runs step prints at HEAD (`judge` in `.github/scripts/pending-red-runs.py` on branch `red-runs-to-ci`) names only renames as a cause. So a new case that asserts on git output without checking its exit code gets no hint of this one. Reviewer finding F11, the round 3 nit of PR 5624 (head 980f5e6601e). Read in code, not run.

**Where.** `bin/red-run`, the copy the run makes of the tree.

**Decision.** `none`.

**Retire.** The copy carries a manifest or a `git init`, so the test runs in it. The case that shows it is in `lint/test_red_run.py`.

Seen: 2026-12-12 x1
