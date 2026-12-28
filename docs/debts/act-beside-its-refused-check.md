# A git call beside a refused EnterWorktree runs in the old checkout

- **What.** A session sends `EnterWorktree` and a git call in one message. The `EnterWorktree` is refused, and the git call runs all the same, in the old checkout (23:44 CST Dec 24, 13:18 CST Dec 26 and 15:24 CST Dec 27, 2026).
- **Where.** The guard in `hooks/guard.py` judges each call alone. A commit that claims a refused check is stopped (decision `verified-trailer`, item 7); this shape is not.
- **Decision.** None.
- **Retire.** Not built. A case in `hooks/test_guard.py` refuses a git call whose checkout depends on an `EnterWorktree` of the same message that has no result.

Seen: 2026-12-27 x5
