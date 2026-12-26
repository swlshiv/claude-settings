# A pull request that merged inside another one takes the draft step on confirm

- **What.** A pull request that merges inside another one stays a draft on GitHub. `merge N --confirm` then runs the draft step and exits 0, so its after-merge steps never run. Seen on banchi pull request 1354 (inside 1357) and 1348 (inside 1350). The reporting session read the cause as the order below. This record checked that order, not the exit code.
- **Where.** `merge/merge_confirm.py`, `confirm`. origin/main at commit 8a98e627d1 reads `info["draft"]` first, at `if info["draft"]:`, which takes the draft step. Only after it, at `if _m.queue_merged(host, info):`, does it test the merged pull request for the after-merge steps. So a merged pull request that still reads as a draft never reaches the after-merge test. The exit code of the draft step was not read here.
- **Decision.** `none`.
- **Retire.** Closed when a case in `merge/test_merge.py`, class `Flow`, beside `test_a_pr_the_queue_merged_runs_the_after_merge_tail_once`, shows that a merged pull request whose draft flag still reads true runs the after-merge steps and not the draft step. No case covers it now.

Seen: 2026-12-25 x2
