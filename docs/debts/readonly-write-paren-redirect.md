# A descriptor duplicate before a `)` reads as a file

- **What.** A read-only agent's shell call (a reviewer or Explore, for example) is refused though it writes nothing when a `)` follows a descriptor duplicate, as in `x=$(git status 2>&1)`, `out=$(python3 -c "print(1)" 2>&1)`, `(ls 2>&1)` and `(cd /tmp && ls >&2)`. The refusal's target is `1`. Verified in code: `readonly_write_hit` returns `1` for `x=$(git status 2>&1)` and for `(ls 2>&1)`, and passes `ls 2>&1`. A reviewer meets this often, and the refusal's remedy (write to your scratchpad) misleads.
- **Where.** The read-only shell rule (`readonly-shell-write`) in `hooks/guard_readonly.py`: `_redirect_targets` (line 116), which `readonly_write_hit` calls. `hooks/guard.py` re-exports the name only.
- **Decision.** `guard-guards-mistakes-only` (a guard stops Claude's mistakes, not an attacker's; a false alarm is spent).
- **Retire.** Strip a closing `)` from a descriptor-duplicate target, and add refusal-free cases for those four commands to `tests/guard/s42841-readonly-shell-write.py` (the read-only shell section file). `hooks/test_guard.py` (the guard test suite, which runs that folder's section files) runs them green.

Seen: 2026-12-24 x3
