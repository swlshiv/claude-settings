# An installed guard looks for bin/verdict in the wrong folder

- **What.** In an installed copy, the guard's `bin/verdict` path resolves under `hooks/guard.d/`, not at the install root. The hang stop is then off. A slow git read falls back to a 10 second total cap, so under load it can read unknown. The effect under load is not measured.
- **Where.** `hooks/_nowindow.py:145` builds `VERDICT_PATH` from `__file__`. `hooks/guard-set.txt:7` ships that file into each `hooks/guard.d/<id>/` folder, so the path becomes `hooks/guard.d/bin/verdict`, which does not exist. Checked on one install: `isfile` is False. The fallbacks are `hooks/git_reads.py:79` (the 10 second cap is at `:56`) and `hooks/lease.py:164`.
- **Decision.** none. The nearest, `install-hooks-whole`, names other `__file__` paths only.
- **Retire.** A case in `hooks/test_nowindow.py` loads `_nowindow` from a copy under a `guard.d/<id>/` folder and asserts that `VERDICT_PATH` names the install root's `bin/verdict`. It is red on today's code and green after the fix. No such case exists yet.

Seen: 2026-12-30 x1
