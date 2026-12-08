# An honest zero-hit search of a mixed folder is refused as no test search

**What.** An honest zero-hit `bin/item-search --in lint` or `--in hooks` search over a mixed folder is refused by the case-new-searched guard. A mixed folder holds test files and other files. The refusal text does not mention mixed folders. Its working remedy is `--in` on one test file (such as `--in lint/test_x.py`) or on a folder of tests alone. A test-author in this repo hits this in normal work.

**Where.** `hooks/guard_search_claim.py`: `case_new_hit`, and `CASE_REASON` (the refusal text). `lint/search_claims.py`: `covers_store` reads a folder only through its hit lines, so a zero-hit search cannot back it. A test path is `hooks/guard_paths.py` `is_test_rel`.

**Decision.** `case-new-searched` (a Case trailer that says no case covers a behaviour needs a test-folder search first). The decision and the guard come from PR 4504 (branch case-new-searched-cases), which is not merged yet. The Where lines name code that is on that branch only.

**Retire.** A zero-hit search over a mixed folder is allowed, or its refusal names mixed folders and the test-file remedy. A case in `hooks/test_guard.py` shows it closed.
