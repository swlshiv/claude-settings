# The prog field imports guard_frozen on every python or node run

**What.** Every python or node queued run also imports `hooks/guard_frozen.py`, to read the flags of python and node that take a value. The import costs about 32 ms when cold. The reviewer measured it cold on 2026-12-13.

**Where.** `hooks/compile_queue.py`: `_prog_script` imports `guard_frozen` for the python and node families. `_prog_one` calls `_prog_script`.

**Decision.** `machine-load-brake`: the load brake, which the compile queue waits through before it asks for a slot.

**Retire.** The prog field reads python's and node's value flags with no import of `hooks/guard_frozen.py`. A case that the fix adds to `hooks/test_compile_queue_cpu.py` shows it closed: it fails on the current code and passes after the fix.

Seen: 2026-12-13 x1
