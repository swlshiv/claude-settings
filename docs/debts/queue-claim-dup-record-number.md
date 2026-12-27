# Two queued runs can claim one record number

**What.** Under a merge queue, two queued runs can claim the same record number. The claim reads main's tip and runs unlocked. The duplicate lands as a clean git merge, which the entry-clash read cannot see. No workflow runs `actions/stamp/stamp.mjs --check`, so no check stops the duplicate. The merge tool runs that check on the base tip (`node_stamp` in `merge/merge_records.py`), but two runs can both pass it before either lands.

**Where.** `merge/merge_records.py`, `node_stamp` and the record claim under a queue. `actions/stamp/action.yml`, the stamp action, which no workflow uses. `.github/workflows/checks.yml`, which runs the stamp's own test suite and not the check on main.

**Decision.** `merge-lock` (the merge lock; the claim runs unlocked under a queue).

**Retire.** Closed when a workflow runs `actions/stamp/stamp.mjs --check` on main after each merge, so a duplicate fails there. The case `merge/test_merge.py::ConfirmHead.test_a_duplicate_number_on_main_fails_a_check` shows it closed. The case is not written yet, so the check reads red until the fix adds it. The fix is a check, not a lock: the claim stays unlocked (decision `merge-lock`).
