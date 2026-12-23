# ios-adblock merges by a workflow, not by the merge tool

**What.** The compliance list of 2026-12-21 19:57 CST shows 6 of 7 repos merge only through the merge tool. The seventh, ios-adblock, auto-merges in a workflow. Its row had no next step.

**Where.** The auto-merge workflow of the ios-adblock child repo.

**Decision.** `standing-merge-grant` (merges go through the merge tool under every merge check).

**Retire.** Closed when that workflow no longer merges, or it merges only through the merge tool. No test file yet.
