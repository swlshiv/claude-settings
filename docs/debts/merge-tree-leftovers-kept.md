# Some trees of killed merge runs stay for good

**What.** Two trees of killed merge runs in another repo are never removed. A dry-merge tree stays: its commit is a local `commit-tree` commit that no remote has. A tree killed in the middle of its checkout stays too, since it reads as dirty (read from the code, not run).

**Where.** `sweep_folder` inside `sweep_dead_trees` in `merge/merge_trees.py`; `open_merge_worktree` in `merge/merge_ready_pass.py` makes the dry merge.

**Decision.** `leftover-temp-reap` (leftover temp folders of dead runs are reaped).

**Retire.** `merge/test_merge.py::StaleMergeTrees` has a case for each of the two trees, red before the change and green after it.
