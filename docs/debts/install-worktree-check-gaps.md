# install.sh's linked-worktree check has untested shapes

- **What.** Two refusal shapes have no test. Pull request 5054 fixed the rest: a failed git read now refuses and names git's failure (`refuse_wt6`, `refuse_wt7`), the comment matches the code, and a path with a space (`refuse_wt4`) and a symlink (`refuse_wt5`) have tests.
  - A piped install (`curl ... | sh`) run from inside a linked worktree.
  - A run with `GIT_DIR` in the environment. Decision `git-env-set-refused` bars an agent from setting it, so a test case cannot set it either; a user's shell still can.
- **Where.** `install.sh`, `is_linked_worktree` and its refusal; `hooks/test_install_src.sh`, cases `refuse_wt1` to `refuse_wt7`. Smaller leftovers: note `wt-check-leftover-nits`.
- **Decision.** `install-refuses-linked-tree`. The incident of 2026-10-14 16:40 CDT: an install from a linked worktree pointed the owner's config at that worktree.
- **Retire.** Each listed shape has a test, or a record says why it cannot have one.
