# install.sh's linked-worktree check has small gaps

- **What.** Three gaps, found in review. Lane `install-wt-check-gaps` is fixing them.
  - `is_linked_worktree` ends each git read in `2>/dev/null || return 1`, so a git error reads as "not linked" and the refusal is skipped.
  - Its comment says a folder with no `.git` is not a linked worktree. Measured false: a folder with no `.git` inside a linked worktree gets the worktree's git dir, so the check refuses it.
  - No test covers a refusal with `GIT_DIR` in the environment, a piped install, a path with spaces, or a symlink to a worktree.
- **Where.** `install.sh`, `is_linked_worktree` (comment, then the two `rev-parse` reads) and its refusal at the `refuse` call; `hooks/test_install_src.sh`, cases `refuse_wt1` and `refuse_wt2`.
- **Decision.** `install-refuses-linked-tree`. The incident of 2026-10-14 16:40 CDT: an install from a linked worktree pointed the owner's config at that worktree.
- **Retire.** A failed git read refuses or logs one line. The comment matches the code. Each listed shape has a test.
