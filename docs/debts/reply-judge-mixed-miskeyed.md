# A mixed finding is counted under the older rule only

- **What.** A reply-judge reason that names an older and a newer rule id is keyed under the older one. A per-rule read of `roles-findings-are-debts-or-notes` or `parallelism-keep-going` misses that line, so the recheck of the notes undercounts them. An id past the reason's cut in the log cannot be found at all.
- **Where.** `rule_in` and `log_finding` in `hooks/reply_judge.py`.
- **Decision.** `reply-judge-samples-never-refuses`, the reply judge that never refuses.
- **Retire.** A per-rule read of a newer rule counts a mixed finding, and a case in `hooks/test_reply_judge.py` shows it.
