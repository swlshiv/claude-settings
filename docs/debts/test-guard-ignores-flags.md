# The guard suite ignores its command line, so a help flag runs all of it

- **What.** `hooks/test_guard.py` reads no command-line argument, so `python3 hooks/test_guard.py --help` starts the whole suite. Claude hit it on 2026-12-24 07:23 CST, when it asked for the shard options during a merge. The run held the call until it was stopped.
- **Where.** `hooks/test_guard.py`: the family and the shard come from the environment only (`GUARD_FAMILY`, `GUARD_SHARD`).
- **Decision.** `guard-split-by-family`.
- **Retire.** `python3 hooks/test_guard.py --help` prints the environment names and exits with no case run, shown by a case.

Seen: 2026-12-24 x1
