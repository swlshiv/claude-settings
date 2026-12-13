# A gh pr checkout passes the tree-switch reason

- **What.** `gh pr checkout N` switches the tree to another pull request's head, the same act as the Dec 1, 2026 09:43 CST incident. But the tree-switch reason of rule `fg-bash-while-bg` passes it while this session's own background run uses the tree. `shell_hit` returns early when the call holds no `git` word. Claude runs `gh pr checkout` in normal review work.
- **Where.** `hooks/guard_stream.py` `shell_hit` and `_tree_moves`.
- **Decision.** `fg-bash-while-bg` (the tree-switch reason). Found by the round 2 reviewer of PR 4165.
- **Retire.** Closes when a `gh pr checkout` in a tree where this session's own background shell job runs is refused, pinned by a row in `tests/guard/s43502-fg-bash-while-bg.py`.
