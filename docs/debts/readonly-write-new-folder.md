# A read-only agent's write into a folder its own call makes is refused

**What.** Rule `readonly-shell-write` refuses a read-only agent's write into its own session scratchpad when the same call makes the folder first, as in `mkdir -p D && cd D && cat > f`, with `D` in the scratchpad. The record allows that write: the refusal and the read-only write line say an agent may write its scratchpad folder. Verified in code: the shape is refused. A `cd` into an existing scratchpad folder, and a variable set in the same call (`d=D; cat > $d/f`), pass. Four refusals of Dec 22 to 24 in one session. Four more hits in other sessions' leftovers on Dec 24, shapes not recorded. A `$(mktemp -d)` folder is refused by design: with no `-p`, `mktemp` makes a folder in the shell's temp folder, which is not the scratchpad. An unset variable is refused because the guard cannot tell where it points.

**Where.** `hooks/guard_readonly.py`, `readonly_write_hit`, line 213: `dir_before_segment` gets no `made` argument, so a folder the same call creates reads as unknown, and the write falls back to `or cwd`, the checkout. Lines 207 to 208 (`outside`): an unresolved path counts as outside.

**Decision.** `readonly-agent-moves-no-checkout` (it names the session's scratchpad as a folder a read-only agent may use). The refusal text and `READONLY_WRITE_LINE` in `hooks/agent_brief.py` say the same.

**Fix (not built).** Pass the folders the call makes to `dir_before_segment`, as its `made` argument allows. Keep an unknown folder refused. Not tested: whether `mktemp -d -p <scratchpad>` passes.

**Retire.** A refusal-free case for `mkdir -p D && cd D && cat > f` with `D` in the scratchpad, added to `tests/guard/s42841-readonly-shell-write.py`. `hooks/test_guard.py` runs it green.

Seen: 2026-12-24 x2
