# A worktree agent's background call has no stall report

**What.** The stall watch hook gives a background Bash call from an isolated worktree agent the marker prefix only, because the harness refuses every wrapped call there (629 of 635 refused since Nov 27). Such a call gets no 300 s stall report: a job that hangs is not reported. The marker half is closed (`agent_end_reap` and the sweep see the marker again). Claude hits it in normal work: every worktree agent's background call. How often such a call stalls is unmeasured; the owner leans toward measuring first.

**Windows gap.** On Windows a worktree agent's background call is left unchanged and unmarked, so it gets no shell-job keeper: TaskStop of it leaves its process tree (debt `taskstop-leaves-tree`; decision `windows-shell-job-keeper`). Whether the harness refuses a wrapped call from a worktree agent on Windows is unmeasured; on posix it refuses (measured docs/decisions/stall-watch.md).

**Where.** `hooks/stall_watch.py`, `in_agent_worktree` and its call in `hook`.

**Decision.** stall-watch (a stalled background command is reported, never stopped), section "Worktree agents get the marker only".

**Retire.** A worktree agent's background call is watched without the harness refusing it, and the marker-only form is removed.
