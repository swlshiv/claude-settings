# A refused cloud confirm does not name the step on record

**What.** A cloud lane that marks two pull requests ready records two steps, and the merge guard proves only the one recorded last. Its refusal does not say which step that is. A banchi session therefore blamed the deleted head branch, and left four merged pull requests (1351, 1352, 1353 and 1356) without their after-merge steps for a day. With each pull request's own step recorded first, the same confirm passed. The CI wake text adds to it: it says `run merge N --confirm`, a form that a cloud lane may not use, because the tool wants `--head` there.

**Where.** The refusal text `REPO_REASON` in `hooks/guard_merge.py`, and the green line that `hooks/ci_wake.py` prints.

**Decision.** `merge-confirm-repo` (a cloud merge acts only from a checkout that proves the session).

**Retire.** Closed when the refusal names the step on record, and the wake text prints the head. No test file yet.

Seen: 2026-12-25 x4
