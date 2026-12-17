# A test-author builds a disabled workflow step across two writes

- **What.** The merge route's write check trusts every line already on disk outside a conflict hunk, so hunk-by-hunk resolution can build a disabled test step. Edit 1 resolves hunk 1 to the lane side, which holds `if: false`. The run line sits in hunk 2. Each write alone is allowed. The same two edits in one write are refused. At commit `old` is git's merge text, so the merge commit logs `author-diff`, but nothing refuses it. A test-author resolves a multi-hunk workflow often, so Claude is likely to hit this in normal work. Test gap: no case covers an unclosed hunk, or a marker-like line inside a `run: |` block, for the follow-up PR.
- **Where.** `hooks/guard_paths.py`: `workflow_result_refused`, `without_conflict_hunks` and `workflow_step_lines`. Probed fix: strip the marker lines from `after` before `workflow_step_lines` reads the steps, so the step read sees the lane's `if: false` next to its run line.
- **Decision.** `builders-cannot-edit-tests`, builders cannot edit tests (the "Merge route" line under `test-author`).
- **Retire.** The fix lands in a new PR after the merge-workflow-route PR merges. Closes when a case for the two-write build, one for an unclosed hunk and one for a marker-like line inside a `run: |` block pass in `tests/guard/s23307-workflow-merge-route.py`, run by `hooks/test_guard.py` (`env GUARD_FAMILY=builder-refuse python3 hooks/test_guard.py`).

Seen: 2026-12-17 x1
