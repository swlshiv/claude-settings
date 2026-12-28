# A commit says a check passed that was refused

- **What.** A session sends a check and the commit that reports it in one message. The check is refused, and the commit runs all the same, so its `Verified:` line claims a run that never started. Seen on claude-settings pull request 5882 at 14:03 CST Dec 26, 2026 (commit 6c3f1d6f29, corrected by 4e7298de5a). A check that still runs gives the same false line: commit 185940a709 of pull request 5915 claimed the quick checks at 14:00 CST that day, and they passed at 14:06. The same shape hit the git calls beside a refused `EnterWorktree`: they ran in the old checkout (23:44 CST Dec 24, 13:18 CST Dec 26 and 15:24 CST Dec 27, 2026).
- **Where.** The guard in `hooks/guard.py` judges each call alone. Whether a hook's payload shows the other calls of one message was not read.
- **Decision.** `claims-carry-backing` (a claim needs a run behind it) covers replies, not commit messages.
- **Retire.** Closed when `hooks/test_guard.py` holds a case where a `git commit` is refused because its `Verified:` line names a command with no passing run in the session's transcript, and a case where the same commit passes once that run is there.

Seen: 2026-12-27 x5
