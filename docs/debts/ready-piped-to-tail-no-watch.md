# A piped ready call starts no watch

- **What.** A bare `gh pr ready 2>&1 | tail` starts no watch, so the Stop stays silent. An old note, `handoff-wake-misses-ready-forms` in `docs/debts/notes.md`, calls the ready form harmless. It no longer is.
- **Where.** The ready-call reader in `hooks/stall_watch.py` (`shell_calls`, `gh_pr_call`). Line numbers not read.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Close it when a case in `hooks/test_stall_watch.py` shows a piped ready call opens a wait. No such case exists yet.
