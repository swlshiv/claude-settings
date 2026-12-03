# A worktree agent's background call has no stall report and no reap marker

**What.** Since 2026-11-29 02:33 CST the stall watch hook skips a background Bash call from an isolated worktree agent, because the harness refuses every wrapped call there (629 of 635 refused since Nov 27). Such a call gets no 300 s stall report and no `CLAUDE_AGENT_ID` marker. A job that hangs is not reported, and a process it leaves behind is missed by `agent_end_reap` and the sweep. Claude hits it in normal work: every worktree agent skips it. How often a skipped call stalls or leaves a process is unmeasured; the owner leans toward measuring first. The probe that measures stalls and leftovers for skipped calls is what retires or keeps this debt.

**Where.** `hooks/stall_watch.py`, `in_agent_worktree` and its call in `hook`. `janitor/agent_end_reap.py` reads the marker the skip no longer writes.

**Decision.** stall-watch (a stalled background command is reported, never stopped), section "Worktree agents are skipped".

**Retire.** A worktree agent's background call is watched and marked without the harness refusing it, and the skip is removed. The cases 15a and 15b in `hooks/test_stall_watch.py` are re-pointed to want the rewrite, red then green.
