# The reply-note recheck has no filed step

- **What.** The owner's recheck of the newer rules' notes is due a week after merge. Its step, `reply-judge-notes-recheck`, is proposed and not yet filed, so nothing surfaces the date.
- **Where.** The log-line and notes bullets of the decision below. The lines are read with `lint/guard_log_report.py`.
- **Decision.** `reply-judge-samples-never-refuses`, the reply judge that never refuses.
- **Retire.** Triage files the step, or the owner rules on the lines, and the decision then says so. No runnable test file closes it, so its close needs a `Retire-run:` cite in the PR body (decision `debt-close-runs-retire`).
