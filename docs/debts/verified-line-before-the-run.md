# A commit can say a check passed before it ran

- **What.** A commit's `Verified:` line can name a check that has not run yet, and no guard stops a line whose check has no run at all. A lane did this on Dec 24, 2026 in commits c818ac95fe and 89bd3fd536: each named `check_record_slugs`, which reads commits and so cannot pass before the commit. Both passed after it. Auto mode refused a third one at 18:46 CST. Harm: a reader trusts a proof that did not exist.
- **Where.** `lint/check_red_run.py`, the read of the `Verified:` line, looks at the form only.
- **Decision.** `red-run-trailer-on-test-commits` (the commit trailers).
- **Retire.** Not built. A case in `hooks/test_guard.py` refuses a commit whose `Verified:` line names a check command that the session's transcript does not show as run since its last edit.

Seen: 2026-12-24 x1
