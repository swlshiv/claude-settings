# The pipe rule refuses a git write before a read or echo

- **What.** `hooks/guard_stream.py` refuses a piped git write when any later command follows it, so `commit | tail -3; echo done` is refused. The later command can be a read, an `echo`, or a `fi` or `done`, and none of them builds on the write's result. Measure the rate after merge with `guard-outcome pipe-hides-git-failure false-alarm --why "<reason>"`.
- **Where.** `if verb and last > close:` at line 922 of `hooks/guard_stream.py`.
- **Decision.** `pipe-hides-git-failure` (a piped git write is refused when a command runs after it).
- **Retire.** Count only a later command that can act on the write's result, so a read, an `echo`, or a `fi` or `done` passes. `hooks/test_guard.py` passes `commit | tail -3; echo done` and still refuses `commit | tail -3; git merge y`.
