# session-board keeps small records

## The ruling

The session-board mod (`mods/session-board`, commands `/board` and `/safe-stop`) gives one view of all
sessions and a safe stopping point, with no typing of "status?" into each one. Reason: each record is
small. It holds names and counts, no prompt and no file content. `/safe-stop` is in
`safe-stop-queues-one-prompt`.

Update-ready holds only when all five conditions hold (the owner's definition):

- No running agents.
- State is "waiting".
- No permission ask.
- No unpushed commits.
- A clean tree.

Running servers and background tasks are not part of update-ready. Unknown is never ready. Git counts are
unknown when the reading is stale or stamped ahead, when the git call failed or was slow, and when the
branch has no upstream.

Each session writes a small summary record and a small detail record to `$.store`, on a heartbeat. An idle
session reads git at a turn end, on attach, and then about every 5 minutes. A git reading counts for 330
seconds (`READ_MAX_AGE_MS`), so an idle board stays update-ready and does not show unknown. The
board hides a stale entry. The one-day sweep deletes old records and skips a session that `claude agents`
lists as live. It deletes only when that list is a valid JSON array; a valid empty list counts as real.
An unreadable check is not a death (`verification-report-unknown-reads`). Session end deletes both
records, for any reason.

Privacy:

- The mod stores no prompt text, no file content, and no folder path. The files-touched figure is a count.
- The recent list holds the tool name, plus a file name for file tools only. A Bash command and an MCP
  tool give the tool name only.
- A name that looks secret shows as "(secret file)". The rule copies the plain-diff secret filter
  (`plain-diff-mod-limits`).
- The mod shows no cost figure. The figure from `$.session.usage()` was unreliable.

Safety of the session: every host call sits in a try and a failure logs one line prefixed
"session-board:". Git reads run with no shell and no optional locks. Each hook waits a bounded time for
its work. An ask clears when its tool call returns. A git read that began before a turn start is dropped.

## The question-box check

session-board holds two guards. Rule `question-box-while-work` refuses AskUserQuestion while this session's own work runs, or once it has started another session (`questions-go-to-owner`, questions go to the owner). Rule `usage-brake` is the second (section "The usage brake" below). Every other hook in the mod observes only.

- **Agents.** The host's agent list, read once per box. A pending, running or waiting agent counts. The asking loop does not count itself.
- **Background tasks.** A background command or workflow counts. A Bash call whose result names a background task adds it, and a Workflow call adds its task. Its task notice removes it. A TaskStop call removes its task too (see "A missed notice" below). A missed notice holds the box until Claude runs TaskStop on that id or the session ends. A monitor does not count: it watches for as long as the session lives.
- **Started sessions.** A tool call that starts a session and answers without error counts: the desktop start (`mcp__ccd_session__start_session`, the guard's `SESSION_TOOL`) or the cloud start (`mcp__claude-code-remote__create_session`). Exact names only; a deny or an error result is no start. A start made inside an agent counts too. Once the count is above zero, every box is refused for the rest of the session, with no agent read: a started session may wait on this one. The count lives in the start record `started:<id>`, which `session.end` leaves. A mod reload, or a restart or resume under the same id, reads it back once. A `/clear` carries the count to the new id; an in-process resume starts at the resumed session's own count. Each start writes the record once, and a `/clear` that carries a count writes it once more. The sweep takes a start record with its board entry. With no board entry left, it takes one a day past its last write, unless its session is live or is this one. A new session in the same process starts at its own count.
- **The refusal** counts what runs and the sessions started. It says to ask in the reply instead, and to send the question to the waiting page's writer in the same turn. Then keep working on what does not depend on the answer (`questions-go-to-owner`, questions go to the owner).
- **Unknown.** An agent list that throws or takes over 3 s lets the box through. The debug log and `guard.log` each get one line that says unknown.
- **Not covered.** An agent that starts in the same response as the box, if the box is checked first. A background task that started before the mod last loaded, or that another tool started, until its notice or a TaskStop. A Routine (`create_trigger`, `fire_trigger`): its sessions do not wait on the caller. A restart under a new id. A session stopped over a day may lose its count at the next sweep, and a resume then reopens the box.

Why: Oct 26, a UI session waited on a question box while its background agents filled the disk and crashed it. Oct 27, an orchestrator with no agent or command of its own opened the box, and the lane sessions it had started waited on it.

Risk kind: incident, per `building-guard-needs-incident`. Landed 2026-10-27.

Cost, per `outcomes-mechanize-rules`: process starts, none on a box allowed after a good read, and none for a session start. Otherwise one python start per `guard.log` line, which is a refusal, or a box allowed because the list was unknown; `mods/session-board/session-board.test.mjs` pins one line per refusal. Files written: that one line (unmeasured). How often: once per AskUserQuestion call (unmeasured). No timer and no watcher; the agent list is read inside the check. `mods/session-board/session-board.test.mjs` (the "question box" cases) pins the zero starts on an allowed box and one `guard.log` line per refusal.

## The usage brake

Rule `usage-brake` refuses calls from the `tool.call` hook once the account's usage reaches the owner's lines (decision `usage-brake`: 88%, 90%, 92%, 95%, subscription accounts only, the mod and not the guard). The level is the higher of the all-models `five_hour` and `seven_day` windows from the session's own `session.measure` event. An empty list sets no level. The rows are one table, `BRAKE_LEVELS`, and each row adds to the rows under it. The numbers below are the defaults: the person can save others with `/brake 88 90 92 95`, kept in the store key `brake-levels` and read at each `session.measure` reading (decision `usage-brake`, "Saved lines"). `/brake` and `/board text` show the reading and the lines in force. A session at 88% to 92% can still edit that store file; the owner accepted that gap.

- **88%.** Refused: `Workflow`.
- **90%.** Also refused: the two session starts. Every `Agent` and `Task` spawn passes.
- **92%.** Also refused: each `Agent` or `Task` spawn, unless its type is `reviewer`, `refuter` or `Explore`, or its brief's first non-blank line begins `Round 2 of 3`, `Round 3 of 3` or `Fix check`. One `/safe-stop` prompt per crossing. The store key `brake:<id>` marks it, so a reload does not send it again. The key clears at the first reading under 92%, and `session.end` removes it.
- **95%.** Every main and agent call is refused, except, in the main session only, one `git push`, `git status`, `git add` or `git commit` line (no second command; the chaining list in decision `usage-brake` says which shapes chain, and a fd duplicate such as `2>&1` does not) and a write to the session's own handoff file. Every agent call is refused. The typed override lifts it.
- **Override.** `hooks/override.py` `take`, in one python start per refusal. The same start writes the `guard.log` line. A start that fails leaves the refusal standing.
- **Not covered.** A refusal reached an Explore agent's call in one Haiku run; workflow agents and engine forks are unmeasured (decision `usage-brake`, open points). An account whose host raises no `session.measure` reading never brakes.

Why: a subscription account that runs out mid-work loses the unsaved work (decision `usage-brake`, "Why").

Risk kind: owner ruling, per `building-guard-needs-incident`: the owner set the lines on 2026-12-06 14:51 CST and chose the mod on 2026-12-04 22:59 CST.

Cost, per `outcomes-mechanize-rules`: process starts, none while nothing is refused and no 92% crossing happens. One python start per refusal, a second with `python` when `python3` fails, which also writes its one `guard.log` line; and one for each 92% crossing's prompt, with nothing refused, as `/safe-stop` runs it (unmeasured). Files written: that line; one store key per crossing. How often: once per refused tool call (unmeasured). No timer and no watcher; the level is set by an event the host raises. `mods/session-board/session-board.test.mjs` (the "usage brake" cases) pins the zero starts while nothing is refused, at most one per refusal when `python3` runs, and one store write per crossing. The saved lines are read once from the store at each `session.measure` reading (unmeasured, not pinned by a test), with no process and no timer. A `/brake` that saves lines writes one store key, and `/brake load` with a mode writes the load brake's mode file, with no process (decision `machine-load-brake`; unmeasured).

## The heartbeat

The mod writes its entry on a timer. `HEARTBEAT_MS`, 30 s (`mods/session-board/hooks/lib.mjs`), drives `tick` in `mods/session-board/hooks/register.mjs`. Each beat reads the host's agent list and usage and writes the entry. An idle beat reads git only when `GIT_IDLE_MS`, 300 s, has passed since the last read. A turn end and an attach read git too. While `/board` is watched, a beat also refreshes the board with one `claude agents --json`. The board polls up to `MAX_POLLS`, 10 beats, after the last `/board` call, then stops. The tick keeps running.

Cost, per `outcomes-mechanize-rules`: process starts, none on an idle beat. The beat fires every `HEARTBEAT_MS`, which is 120 beats an hour (`mods/session-board/session-board.test.mjs` holds `HEARTBEAT_MS`). Each beat makes host reads of the agent list and usage, and one store write (unmeasured: no test counts the reads or the write). An idle session reads git at most every `GIT_IDLE_MS`, which is at most 12 git processes an hour (`mods/session-board/session-board.test.mjs` holds `GIT_IDLE_MS`). A turn end and an attach read git too (unmeasured: no test counts those reads per hour). `claude agents --json` starts at session start and on each board refresh, while `/board` is watched, for up to `MAX_POLLS` beats after the last `/board` call (`mods/session-board/session-board.test.mjs` holds `MAX_POLLS`). Files written: none. No watcher. One `git status` ran in about 0.02 s real in this repo, 2026-12-06, 3 runs (measured, not pinned). Load on this machine (measured 2026-12-06, not pinned): from session transcripts on disk over the last 3 days, 148 sessions, 273 active hours (gaps under 10 min) and 1221 hours first to last. That gives about 33k to 146k beats and 3.3k to 14.7k idle git reads (measured 2026-12-06, not pinned).

## A missed notice

Owner ruling, waiting-page item 117, 2026-11-01 11:53 CST (picks a and b):

- (a) The mod has no `classic.Stop` handler. It once reset the tracked set from the Stop input's `background_tasks` at each main-loop turn end. The built-in plugin sec-default sends every `classic.*` event past user mods, so that handler never ran. The same reroute is in `decision-watch-mod-limits` (the decision-watch mod's record, section "The event is turn.complete"). The mod still listens on `turn.complete` and others; only `classic.*` is lost.
- (b) A tracked task clears when a TaskStop call answers without error. The id comes from the output `task_id`, else the input `task_id`, else the input `shell_id`, else the output message "Successfully stopped task: <id>" (the text `hooks/stall_watch.py` reads). An `isError` or `is_error` result is no answer.
- A TaskStop on a task that already ended fails with "No task found with ID: <id>" (measured by the coordinator, 2026-11-01 12:10 CST). That failure also clears the id, thrown or as an error result, because no task has it. Any other failure keeps the task.

Evidence for (a), all read outside this repo: the sec-default README, "Where it is seated" (marketplace copy `mods/sec-default/`); the installed binary string `classic.*",(n,r,o)=>o.to(r,"append")`; and in a cloud session the host's own notice "session-board: its classic.Stop hook was skipped". The limit holds on every surface where the CLI seats sec-default (Team or Enterprise orgs). On the owner's desktop and terminal it is unmeasured.

What protects the gap now: a task's notice, or a TaskStop on that id (an ended task too). A missed notice holds the box until one of those runs or the session ends. A box refused for a stale task is a false alarm; the refusal names the task count.

Protected by `mods/session-board/session-board.test.mjs`: "register: adds no classic.* hook", and the TaskStop cases (output `task_id`, `shell_id`, message id, `is_error`, "No task found" thrown and as a result, any other failure keeps the task).

Cost: no process start, no file, no timer. The clear runs inside the `tool.call` handler already running.

Kind: process
Home: mods/session-board/hooks/lib.mjs
