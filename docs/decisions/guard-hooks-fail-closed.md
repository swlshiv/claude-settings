# Guard hooks fail closed

## The ruling

Owner, 2026-10-12: a guard whose script or python is missing refuses the call. A guard that times out or crashes does not, because load must never take the setup down, except a missing guard module, which refuses.

- The two command guards in `settings.json` exit 2 when their script or python is missing: PreToolUse `guard.py` and PermissionRequest `rm_prompt_answer.py`.
- For the PreToolUse guard `guard.py`, exit 2 refuses the call and one stderr line names the remedy. For `rm_prompt_answer.py`, exit 2 leaves the permission flow unchanged and discards stderr, so a missing script shows the normal prompt with no remedy line. This is safe: the guard can only allow, so a prompt is the closed state. `test_wrappers.py` pins exit 2.
- A missing script names `sh install.sh`, or on Windows `powershell -ExecutionPolicy Bypass -File ./install.ps1`. A missing python says to install Python 3 first.
- No guard carries `onFailure`: a guard that times out or crashes lets the call through. Owner ruling 58b (2026-12-02 20:56 CST) sets the PreToolUse `guard.py` hook timeout to the app's 600 s, the `command-hook-timeout` row in `hooks/limits.json`. Its approval is for now, and the re-check it owes is debt `guard-hook-600s-recheck`. A command that needs longer runs unjudged. The command length that crosses 600 s is unmeasured. The ready budget is the `command-hook-timeout` row less the `ready-hook-cleanup` row (ready-budget ruling 59a, "approved", owner, 2026-12-02 20:56 CST). A session keeps the hook list it read at start, so a session started before the 600 s timeout keeps the 60 s kill while it loads the new guard code from disk; a ready read in that session that runs past 60 s is killed and the call is let through, so the derived budget lands now, with no wait after move 1 (owner ruling 64c, "approved", 2026-12-03 09:47 CST, typed in the Mac lane's session). Its stated loss: every session started before move 1 has the let-through window until it restarts.
- The guard test for a ready read that never answers runs under a short budget (owner ruling 67d, "approved", 2026-12-03 09:24 CST, typed in the Mac lane's session): "the case runs a copy of the guard with a test-written limits.json that gives a short kill, so the derived budget is short and the fake still outlasts it." A copy with no limits file refuses for the wrong reason, so the case also shows that the short budget was the one used. The real rows stay proved by the budget derivation test, s43727 (the ready-budget tests).
- The ready-mark rule's head read refuses the mark as unknown when it raises or finds under 1 s of its budget left (decision ready-mcp-mark-guard).
- The STE write guard is not a safety guard. It is removed (owner, 2026-10-22 10:10 CDT; `ste-guard-fixes-not-nags`).
- A running session keeps the hook list it read at start. So a script that any `settings.json` on main called in the last 14 days stays, as an exit-0 stub if retired. The 14 days are unmeasured; an incident reopens them. `lint/check_hook_stubs.py` holds it (incident Oct 25: the STE write-guard stub was deleted and a running session lost Edit and Write).
- Advisory hooks stay fail-open, because a session must still start, stop and compact: SessionStart, Stop, PreCompact, SessionEnd, PostToolUse, and the SubagentStop guard. PreToolUse `stall_watch.py` and `sim_boot_record.py` stay advisory too, because neither ever refuses. The SubagentStop guard stays open because exit 2 there sends the agent back to work, and a missing script would loop it.

Why: wrappers that ended `; exit 0` let the call through on a missing script, so the guard's refusals vanished exactly when the guard was broken.

Cost: a machine with `settings.json` but no hooks refuses the guarded calls, and `hooks/test_wrappers.py` expects exit 2 from the guard wrapper in `settings.json` with its script missing. The guarded calls are Bash, PowerShell, Edit, Write, MultiEdit, NotebookEdit, Agent, Task, Workflow, Skill and two MCP tools; no test pins that list. This lasts until the hooks are installed. The refusal names the remedy.

Protected by `lint/check_hook_stubs.py` (fixtures in `lint/test_check_hook_stubs.py`) and `hooks/test_wrappers.py`: each guard wrapper exits 2 with the remedy line on a missing script and a missing python. With a script present it execs it, passes stdin through, and returns its exit code. Advisory entries exit 0. The suite is red on a `settings.json` where a guard carries `onFailure`.

Kind: process
Home: hooks/test_wrappers.py
