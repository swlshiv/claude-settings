# A refused cloud confirm does not name the step on record

**What.** A cloud lane that marks two pull requests ready records two steps, and the merge guard proves only the one recorded last. Its refusal does not say which step that is. A banchi session therefore blamed the deleted head branch, and stopped trying on four merged pull requests (1351, 1352, 1353 and 1356), which stayed without their after-merge steps. On each pull request's own branch, with its own step recorded first, the same confirm passed. The wake texts add to it. Both say `run merge N --confirm`, a form that a cloud lane may not use, because the tool wants `--head` there.

**Where.** The refusal text `REPO_REASON` in `hooks/guard_merge.py`. The two wake texts: the green line (`NEXT_STEP_SUFFIX` in `hooks/shared_names.py`), and the line `PR N merged as <sha>` that `hooks/ci_wake.py` prints after a merge through the queue.

**Decision.** `merge-confirm-repo` (a cloud merge acts only from a checkout that proves the session).

**Retire.** Closed when the refusal names the step on record, and both wake texts print the head. No test file yet.

Seen: 2026-12-25 x4
