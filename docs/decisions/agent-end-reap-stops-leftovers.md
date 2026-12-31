# Agent-end reap stops what a finished agent left

Kind: process
Home: janitor/agent_end_reap.py

Governing record: `sweep-stops-proven-orphans` (a sweep stops only proven orphans).

## The ruling

The goal: when an agent ends, each process it left under its own worktree stops. Nothing else
stops. When the worktree is removed is in `when-a-worktree-may-be-removed`.

### The sweep takes the deepest checkout

`janitor/sweep.py` `_matching_checkout` returns the deepest checkout that holds the cwd, not the
primary checkout. Reason: no session record names an agent, so a running agent's worktree reads as
"not live".

The sweep skips each process whose cwd is under a `.claude/worktrees/*` checkout. This reaper owns
those folders (owner ruling, 2026-09-27).

### The reaper

`janitor/agent_end_reap.py` runs on SubagentStop only. The payload `agent_id` gives the target,
`<primary>/.claude/worktrees/agent-<agent_id>`, or a workflow agent's folder (below). The target must exist, have the shape
`.claude/worktrees/<name>`, and not be a primary checkout.

### A workflow agent's folder

Claude Code names a workflow agent's worktree `wf_<run>-<n>`, not `agent-<id>`. Owner, 2026-12-23 14:42 CST, relayed by the Banchi design pass session: "I see maybe workflows were never properly accounted for in the shared sweeper build".

- An agent's worktree is `agent-*` or `wf_<run>-<n>` (`sweep._is_agent_worktree`). Each rule for another finished agent's tree and its lock covers both.
- At a workflow agent's end the target is the `wf_` folder that the agent's own `.meta.json` names as `worktreePath`. That folder is the target only when the agent's transcript (`agent_transcript_path`) lies in `subagents/workflows/<run>/` of that folder's run (`workflow_tree`). The `.meta.json` lies beside the transcript. When it names no worktree or cannot be read, there is no target. The payload `cwd` is no proof: an agent can stand in a sibling's folder.
- Cost: at most one read of that small file per agent end, and none when `agent-<agent_id>` exists or the transcript is in no workflow run folder. No new process, no file written.
- Known limits of a `wf_` tree: debt `wf-tree-limits`.

The reaper stops one process only when each read below answers a confirmed yes:

1. The process cwd is inside the target, read in one batch.
2. No live session has a cwd inside the target (`git_reads.worktree_live_session`).
3. The root of its process tree inside the target is orphaned. The reaper climbs from the
   process to each live parent whose cwd is also inside the target. Then it asks
   `sweep.is_orphan` about the last one. A live parent outside the target means keep. A
   harness or a terminal is such a parent. Read 3 applies in the ending agent's own worktree too.
4. The current user owns the process.

An unreadable read means keep. The signal goes by pid through `sweep.send_signal`, once. Ownership is
judged by the checkout that holds the cwd, never by a name.

Reason for read 3: an orphaned shell stub has a dead parent, so the reaper stops the server and the stub.
On Windows, a process started by `cmd &`, with another line after it in one foreground Bash call, outlives the agent. Its parent is a live MSYS bash stub, and the tool shell above the stub is dead. `sweep.is_orphan` alone reads the live stub and keeps the server forever, so the reaper climbs to the root of the tree inside the target.
On the Mac, a `run_in_background` task of a live agent hangs from a live host outside the worktree, so read 3 keeps it. On Windows the task's env.exe has a dead parent while the task runs, so read 3 alone reads it as orphaned; read 5 keeps it.
Read 5, the agent's own running task: before a reap, the reaper reads the SubagentStop payload's `background_tasks`. When a `shell` or `monitor` task listed `running` has its id in the agent's transcript (`agent_transcript_path`) after "Command running in background with ID: " or "was moved to the background (ID: ", the reaper keeps every candidate at that stop, reason `agent-task-running`. A listed task whose transcript cannot be read, or whose payload names no transcript, means keep, reason `unreadable-subject`. No task list reads as nothing running. The phrases are read from text because agent transcripts carry no `backgroundTaskId` field (0 of 42 sampled, PR 4118 review). `LAUNCH_ID` in `janitor/agent_end_reap.py` stands apart from the merge guard's `READY_BACKGROUND_MARKERS`: the reaper needs the id after the phrase. A Monitor task's launch line is unmeasured: no real one was found, so a Monitor launch without either phrase is still reaped. Measured on 52 worktree stops: 18 would keep (PR 4118 review). Cost: at most one transcript read per stop, a whole-file read (median 1.1 MB, largest 4.5 MB), none when nothing would be reaped.
Accepted gap (owner, 2026-11-30 14:00 CST, "approved", question 14 option (a)): an agent that truly finishes while its own task runs on is kept at its stop, with any `cmd &` leftover at that stop, and on Windows nothing later reaps it. The row in ~/.claude/state/agent-end-payloads.jsonl names each kept process, so it can be found and stopped by hand. The agent's own shells have the live host as parent, so read 3 keeps them. A later agent end stops a background job's processes by the marker rule below; a foreground call's servers stay.

The reaper stops each orphaned tree inside the ended agent's worktree, not only listeners. That stop targets
only that tree (owner ruling, 2026-09-27).

### The ended agent's unpushed commits

The reaper also pushes the ended agent's own unpushed commits to their archive ref, and leaves the tree (`sweep.archive_own_tree`; the conditions and the owner's words are in `when-a-worktree-may-be-removed`, "Unpushed commits"). It pushes no other tree's commits. That record states the cost. An agent end whose own HEAD is on a remote-tracking ref reads the network zero times for this. No new long-lived process, nothing on tool calls.

### A finished agent's processes, by marker

At a later agent end, the reaper stops the processes inside a finished agent's host-locked tree when each is the agent's own by its marker (owner ruling, 2026-10-15 19:43 CDT, narrowed by the owner 2026-11-30 14:00 CST: a finished agent whose own task still runs is kept, see read 5; coordinator picks, 2026-11-07 14:43 and 15:05 CST; coordinator 16:14 CST, option 1). The stall-watch hook puts `export CLAUDE_AGENT_ID=<agent_id>` in front of the wrapper of each background agent Bash call. A worktree agent's call gets the marker alone, with no wrapper (decision `stall-watch`, Worktree agents get the marker only). So each process the job execs holds the agent marker in its exec-time environment. A foreground call is not rewritten, because Claude Code checks permission rules on a hook's rewritten input; its processes are unmarked and keep the tree. `sweep.host_child_stops` stops a pid that holds the marker equal to the 17-hex id in the tree's basename. It also stops a pid that holds none when a marked pid in the tree descends from it (the job's `( )` subshell is a fork, so unmarked). The parent of a left-behind process is any pid: an orphan lands on PID 1, not the host. Another id, an unmarked pid no marked pid descends from, a basename that is not `agent-<17 hex>`, or a failed read keeps the tree and stops nothing. The tree rules (finish proof, unlock first, settle, relock on a survivor) are in `when-a-worktree-may-be-removed`, "A finished agent's tree".

Measured facts (Linux; macOS once): an orphaned server lands on PID 1, not on the host. Each Bash call is its own session leader, so a process group or session id cannot span calls. An export reaches exec'd children and not the call's own bash. The job's `( )` subshell is a fork, so unmarked; its exec'd children are marked. The harness sets no agent marker. The macOS read of the marker was measured for one process on Nov 29 (`hooks/proc_env.py` `entry_value`, 05:43 CST); other processes are unmeasured. Windows reads no marker, so its processes are unmarked and keep the tree.

Cost, per finished tree with a process inside: an environment read per pid listed inside, and a `ps` read per ancestor climbed from each marked pid (none for an unmarked pid; macOS adds an `lsof` batch for the cwds, in the enumeration). The hook also reads `ps` for each ancestor of its own (`_own_chain_pids`, the protected set). No timer, no file. A test pins the `ps` count.

The guard's kill rule is separate from the reaper's reads. The guard's ownership change
(`a-kill-by-pid-needs-an-owned-pid`) did not change them (owner ruling, 2026-10-10).

The reap reads every process's cwd in one batch call (`sweep._read_all_cwds_macos`). A failed or empty
read returns None, which means keep. The batch read has no bound of ours. On a hang, the app's own limit for SubagentStop ends the hook (decision `hang-stop`, no time limits, only hangs). Owner ruling, 2026-12-15 11:05 CST: time limits in `janitor/sweep.py` that are like this one do not stay. The batch timeout of 2026-10-10 no longer exists. That timeout was added for this reason: when the 60 s hook cap was in force, a reap that hit it sent no signal and left a server running.

Scratchpad orphans are reaped at session end by `janitor/session_end_sweep.py`, not at agent end (owner ruling, 2026-10-26). Reason: the session and its agents share one scratchpad, and no agent marker existed then. An agent-end reap would stop live servers of the session or of a sibling lane. The session-end reap stops a process only when its parent is init, its exec environment holds exactly `CLAUDE_CODE_SESSION_ID=<payload session_id>`, and its cwd is inside the realpath of the payload `scratchpad_dir`. No `scratchpad_dir` stops nothing. A failed read keeps. The agent-end reap keeps the reads above and covers the ending agent's tree only.

## The worktree stage

After the process stop, the stage judges the repo's other agent trees (`when-a-worktree-may-be-removed`, "Agent-end reap"). One stage runs per repo: a second agent end skips it and still stops its own processes. It writes its cursor after each kept tree, so the app's hook limit loses no place, and it runs no patch read. A squash-merged tree on no live remote head waits for the daily run.

Cost per agent end: that record states it (at most one lock file per repo, at most one push-state read per stage, at most one cursor write per kept tree).

## The payload log

The payload log is `state/agent-end-payloads.jsonl` under the config dir. Each agent end writes a `started` row, then a `done` row. The `done` row replaces the `started` row when that row is still the last line. Writes take the lock file `<log>.lock`. Measured on b0c87cb (PR 322 review): 13 of 120 rows were lost at 3 writers with a shared temp name and no lock.

Cap: the last 200 rows (`MAX_LOG_LINES` in `janitor/agent_end_reap.py`).

Reader: `hooks/daily_note.py` (`agent_end_failures`), at the first startup of each Central day. It prints one line that counts the runs whose day is in the window and that have a `started` row with no `done` row, or a row with an `error`. A run whose rows the cap cut is not counted. `janitor/prove_agent_end_reap.py` reads the last row of the log in its own empty temp config dir.

Cost: each agent end rewrites the log twice, through a temp file and a replace, and takes the lock file (unmeasured). The log starts no process: its writer is the SubagentStop hook that already runs. The note reads the log once a day (unmeasured).

## The token log

Owner approved, 22:39 CST Dec 13 2026, "yes": one token line written when an agent ends, because transcripts are deleted after 30 days by default.

The token log is `state/agent-end-tokens.jsonl` under the config dir. Each SubagentStop with a readable agent transcript that holds usage appends one JSON line (`janitor/agent_end_reap.py` `log_tokens`): `at` (end time), `agent` (agent id), `type` (agent type), `round` (from the brief, as the guard's `marker_scan` reads it: `fix-verifier` for either form of the fix verifier marker, else the N of a `Round N of 3` marker, else null, so a `Try N of 3` brief logs null; the guard reads `Round N of 3 (fix check)` as round N, and the log writes `fix-verifier`), `model` (the last one used), `new_tokens` (input, cache write and output, summed once per message) and `peak_context` (the largest input, cache write and cache read of one message). The line holds no brief text and no path. An agent that stops again, after a resume or a blocked stop, gets another line whose counts include the earlier ones: read the last line per `agent`. A failure writes nothing and leaves the reap and exit 0 alone.

Reader: the owner, or triage, when sizing agent windows.

Cost: per agent end, at most one extra whole read of the agent transcript and at most one append of about 170 bytes. No new process, nothing on tool calls. Measured on one computer: 34448 agent transcripts over 103 days, a mean of 334 a day, so about 57 KB a day. The file has no size cap and never rotates.
