# The read-only shell guard refuses a reviewer's setup command and a scratchpad write

**What.** The read-only shell guard refuses a reviewer's setup command. It also refuses a write into the scratchpad folder. A reviewer cannot finish its setup without a manual step.

**Where.** `hooks/guard_readonly.py`, the read-only shell rule.

**Decision.** `none`.

**Retire.** A reviewer's setup command and a write into the scratchpad pass the guard. The case that shows it is in `hooks/test_guard.py`.

Seen: 2026-12-12 x1
