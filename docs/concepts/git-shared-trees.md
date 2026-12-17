# Concept: git-shared-trees

Git shared trees covers branches, worktrees, pushes, deletes and archive branches. A member implements a shared-trees rule (no destructive git, archive then delete, kill only yours, own ports and data, delete names an absolute path), or governs a branch, worktree, push or branch delete. Each ruling or record that does so is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is not kept here. CI writes it to the branch `pages`: `git show origin/pages:docs/concepts/git-shared-trees.md`.

## Members

- record: a-branch-is-redundant-by-patch-not-by-ancestry
- record: a-kill-by-pid-needs-an-owned-pid
- record: agent-worktree-discard-is-noted
- record: archive-then-delete-join
- record: default-branch-read-order
- record: lanes-start-in-tool-worktrees
- record: stale-safe-force-push
- record: stash-stack-is-a-shared-subject
- record: two-worktrees-one-branch
- record: worktree-setup-is-per-repo
- record: plain-push-asks
- record: when-a-worktree-may-be-removed
- record: session-record-gone-folder
- record: an-agent-outside-its-home-tree-must-stop
- record: brief-destructive-git
- record: merge-deletes-batch-lanes
- record: refuse-git-after-missing-cd
- record: rm-after-cd-names-absolute-path
- record: rm-on-a-variable-needs-a-guard
- record: reuse-needs-checkout-proof
- record: pointer-edit
- record: guard-linked-node-modules
- record: git-env-set-refused
- record: pipe-hides-git-failure
- record: auto-mode-owner-acts
- record: rm-path-wrapper
- record: the-janitor-is-one-machine-wide-sweep
- ruling: r45
- ruling: fast-forward-clean-start
- ruling: dead-host-lock-keeps-tree
- ruling: own-476-c-refuse-cd-missing-folder
- ruling: handed-in-push-fourth-way
- ruling: push-batch-held-is-a-refusal
- ruling: own-agent-owned-processes
- record: readonly-agent-moves-no-checkout

## Rulings

<!-- concept-rulings:begin -->
<!-- concept-rulings:end -->
