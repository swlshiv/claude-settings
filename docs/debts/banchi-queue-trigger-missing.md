# Banchi's checks do not yet run on a merge queue

**What.** Banchi's merge queue waits on two gaps. First, its workflow has no `merge_group` trigger. Second, its checks job reads an empty diff base. Decision `main-branch-protection` says a repo's queue waits until its workflow has a `merge_group` trigger and its rollup job admits merge groups. Nothing on main or the roadmap records the empty diff base. The pilot also waits on the open waiting-page item 1271, which is not part of this record.

**Where.** The checks workflow of the banchi child repo.

**Decision.** `main-branch-protection` (a repo's queue waits until its workflow admits merge groups).

**Retire.** Closed when banchi's checks run on a merge group and read a real diff base. No test file yet.
