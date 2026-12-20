# A piped ready call starts no watch

- **What.** A bare `gh pr ready 2>&1 | tail` starts no watch, so the Stop stays silent. The Stop trusts the watcher, so this form is not harmless.
- **Where.** The ready-call reader in `hooks/stall_watch.py` (`shell_calls`, `gh_pr_call`). Line numbers not read.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Close it when a case in `hooks/test_stall_watch.py` shows a piped ready call opens a wait. No such case exists yet.
