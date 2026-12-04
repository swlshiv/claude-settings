# A kill name built at runtime passes the kill guard

**What.** The kill guard reads the literal words of a command. A `pkill` or `killall` name that a command builds at runtime, through `.split()`, `shlex.split` or a join, passes the guard. Claude is likely to hit this in normal work.

**Where.** `hooks/guard_kill.py`: `KILL_COMMAND_WORDS`, and the command word that `resolve_command` (imported from `hooks/guard_core.py`) reads from the literal tokens. The pid reads (`_kill_pids`, `parent_filter_pids`) read the same tokens.

**Decision.** `a-kill-by-pid-needs-an-owned-pid` (the kill guard's decision; `hooks/guard_kill.py` cites it).

**Retire.** Closed when `hooks/test_guard_kill.py` holds a case where a `pkill` or `killall` built with `.split()`, `shlex.split` or a join is refused, and that case passes.
