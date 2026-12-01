# Unreadable-pid verdict is inline at six janitor sites

- **What.** Six janitor sites each decide that a pid this user cannot read is no holder.
  Each one drops the unreadable list that `processes_in` returns.
  The merge tool keeps its own verdict for the same question.
  Its holder check, `held_by_live_process`, keeps a folder for an unreadable pid that sits below
  the folder's owner.
  So a change to the janitor's rule would not reach the merge cleaners on its own.
  Owner question 20 (open) sets the merge tool's caller modes.
  Cause: Sim Manager's pick at 00:11 CST Dec 1, 2026 keeps the one home in `held_by_live_process`.
  A `janitor/sweep.py` home would have put two climb functions in one file.
  `sweep.py` already has `_descends_from`, where an unreadable parent reads False.
  The merge tool's `_descends_from` reads None there instead.
  Harm: a rule change lands in one tool and not the other.
  Likely to be hit in normal work: yes, whenever either rule changes.
- **Where.** `janitor/sweep.py`, on main at c6b368930d. The six sites, by function and line:
  `decide_worktree` (986), `_live_process_inside` (2242), `_busy_reasons` (2252),
  `_restore_cut_short` (2924), `husk_verdict` (3162) and `trash_verdict` (3363).
  The other home is `held_by_live_process` in `merge/merge.py` (line 3277).
  Both sides call `processes_in` in `janitor/sweep.py` (line 2599).
- **Decision.** `shared-savings-mandate`, the owner's mandate for one shared home per capability.
  Rule `building-one-home-per-capability` says the same.
- **Retire.** One function in one file decides "an unreadable pid holds?" for the six janitor sites
  and for `held_by_live_process` alike.
  Closed by a runnable test in `merge/test_merge.py` that calls that one function from both sides.
  No such test exists yet.
