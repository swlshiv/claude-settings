# standin other module silent

**What.** a test that replaces a function in another module is outside the test's paired product module, so the check is silent. Example: `sys.modules["git_reads"]._process_start_ms = ...` in `janitor/test_sweep.py` at line 1500 (`_git` is replaced the same way). A family split makes the same hole: lint/check_standin_signatures.py pairs `merge/test_merge_prose_judge.py` with `merge/merge_prose_judge.py`, so its git stand-ins on `merge` are not judged. The other half of the hole: it reads the calls in `merge/merge.py` only, so a call that a moved family makes, such as `take_merge_lock` in `merge/merge_confirm.py`, asks nothing of a stand-in. A test file named for no product file, such as `merge/test_merge_review_rounds.py`, is not read at all.

**Where.** `lint/check_standin_signatures.py`: it judges a stand-in only against the test's paired product module.

**Decision.** standins-accept-callers-keywords.

**Retire.** A case in `lint/test_standin_signatures.py` fails while a stand-in on a module other than the paired one, with a narrower signature than the function it replaces, passes the check.

Seen: 2026-12-23 x3
