# An honest zero-hit search of a mixed folder is refused as no test search

**What.** An honest zero-hit `bin/item-search --in lint` or `--in hooks` search over a mixed folder is refused by the case-new-searched guard. A mixed folder holds test files and other files. An uncapped search of a mixed folder whose printed hit lines name no test file is refused the same way. The refusal text does not mention mixed folders. Its working remedy is `--in` on one test file (such as `--in lint/test_x.py`) or on a folder of tests alone. A test-author in this repo hits this in normal work.

**Where.** `hooks/guard_search_claim.py`: `case_new_hit`, and `CASE_REASON` (the refusal text). `lint/search_claims.py`: `covers_store`, which `case_new_hit` calls with `by_hits` true, backs a mixed folder only through a printed hit line that is a test path. For a capped search with hits it also backs the folder through `_tree_holds`, which reads the repo tree. A zero-hit search prints no hit line and is not read from the tree, so it cannot back the folder. A test path is `hooks/guard_paths.py` `is_test_rel`. The refusal for a search with hits that name no test file is pinned by a row of `tests/guard/s43889-case-new-searched.py`.

**Decision.** `case-new-searched` (a Case trailer that says no case covers a behaviour needs a test-folder search first). The decision and the guard merged with PR 4504 (the searched-case guard). Its Limits section lists the refusal of a mixed-folder search.

**Retire.** A zero-hit search over a mixed folder is allowed, or its refusal names mixed folders and the test-file remedy. A case in `hooks/test_guard.py` (its section file `tests/guard/s43889-case-new-searched.py`) shows it closed.
