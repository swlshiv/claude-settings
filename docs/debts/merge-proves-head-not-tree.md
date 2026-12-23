# The merge check proves the branch head, not the merged tree

**What.** A merge is checked on the branch head: its own green run or a lane-lint PASS, and a clean text merge of head and base (`git merge-tree --write-tree`; a conflict refuses). The `--ready` pre-ready run judges the head too. It merges the base in only for a base that is not the default branch. In a repo with a merge queue, the queue's run tests the merged group and drops the PR instead. PR 4868 passed the ready pass, then failed queue run 50560752948 on a suite that reached main after its review (run ID relayed, not read). In a repo without a queue, no suite runs on the merged tree, so a PR that merges cleanly onto a main that has moved can redden main. Seen Nov 24 2026 with PR 3845.

**Where.** `merge/merge_confirm.py` (the confirm path and its merge-tree check) and `merge/merge_ready_pass.py` (the `--ready` pre-ready run).

**Decision.** `merge-needs-current-base` (the clean merge check and its cost line).

**Retire.** None yet. Close when the merge runs the suites the merged tree reaches, or when the ready pass runs on the head merged with its base (`--fast-checks` already dry-merges), or when a red main after a merge is reverted first (`git-red-main-reverts`).

Fix: none built.

Seen: 2026-12-19 x2
