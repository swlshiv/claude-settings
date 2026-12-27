# The close of the merged-draft confirm debt waits for a follow-up

- **What.** `merge N --confirm` now runs the after-merge steps of a merged pull request whose draft flag still reads true. This record stays until a follow-up pull request deletes it, because the Retire is read from the base.
- **Where.** `merge/merge_confirm.py`, `confirm`: it tests `queue_merged` before `info["draft"]`. A cloud merge role still refuses such a pull request first (note `merged-draft-cloud-refused`).
- **Decision.** `draft-until-reviewed` (every PR opens as a draft).
- **Retire.** Delete this file. The case `merge/test_merge.py::Flow.test_a_merged_pr_that_still_reads_as_a_draft_runs_the_after_merge_steps` shows the fix.

Seen: 2026-12-25 x2
