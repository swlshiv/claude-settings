# The merge tool runs the ready steps on a merged PR

- **What.** The coordinator reported on 2026-12-20 07:29 CST that the merge tool, asked to confirm PR 4854 (closed, merged), ran the ready checks, posted a label, tried to mark it ready, and reported "stays a draft ... closed" instead of reading the PR as merged.
- **Where.** Merge tool: `merge/merge.py` at SHA 6c7d2eb8. `confirm()` sends a draft to `draft_step` before the queue check (lines 6669-6671). `draft_step` (in `merge/merge_ready_pass.py`; at SHA 2e8c4d95 in `merge/merge.py`) ends with the "stays a draft (...)" line (lines 6192-6198 there). The reported path matches that tail. The dispatcher calls `refuse_bad_pr` for a PR that is not open (line 9541) unless the base has a queue rule. The code predicts "the pull request is MERGED" for PR 4854, so which path ran is unmeasured. The merge checkout the coordinator used may be behind main.
- **Decision.** `merge-needs-current-base` (the merge tool is the one merge route).
- **Retire.** A case in `merge/test_merge.py` shows that a confirm on a PR reading closed and merged does not run the ready checks.
