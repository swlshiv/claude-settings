# An unnamed ready call holds every push

- **What.** After a ready call on a PR with no visible branch, an unrelated push can still make the Stop block while that PR is open, when the push's repo is that PR's own or either repo is unknown.
- **Where.** `hooks/stall_watch.py`, `OpenedPRs.unnamed_ready`, used by `OpenedPRs.learn` for a push that names no PR.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Close it when a case in `hooks/test_stall_watch.py` shows an unrelated push in the same repo does not block the Stop after a ready call on an open PR with no visible branch. No such case exists yet.
