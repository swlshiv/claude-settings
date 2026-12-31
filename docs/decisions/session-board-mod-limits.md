# session-board keeps small records

## The ruling

The session-board mod (`mods/session-board`, commands `/board`, `/brake`, `/safe-stop` and `/intercom`) gives one view of all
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
- A name that looks secret shows as "(secret file)". The rule copies the base-name rules of the
  plain-diff secret filter (`plain-diff-mod-limits`), so `.kube/config` shows as `config`.
- The mod shows no cost figure. The figure from `$.session.usage()` was unreliable.

Safety of the session: every host call sits in a try and a failure logs one line prefixed
"session-board:". Git reads run with no shell and no optional locks. Each hook waits a bounded time for
its work. An ask clears when its tool call returns. A git read that began before a turn start is dropped.

## The question-box check

session-board holds seven refusing rules. Rule `question-box-while-work` refuses AskUserQuestion while this session's own work runs, or once it has started another session (`questions-go-to-owner`, questions go to the owner). Rule `usage-brake` is the second (section "The usage brake" below). Rule `load-brake` is the third (section "The load brake at a session start" below). Rule `agent-mcp-kind` is the fourth: it refuses an agent's MCP call that the guard's matcher does not name (decision `agent-no-remote-tools`). Rules `lane-start-no-brief-line`, `lane-start-merge-away` and `brief-dead-name` refuse a desktop session start for its prompt (section "The prompt checks at a session start" below). Every other hook in the mod only observes, except the `tool.describe` hook (section "The Agent tool's description" below).

- **Agents.** The host's agent list, read once per box. A pending, running or waiting agent counts. The asking loop does not count itself.
- **Background tasks.** A background command or workflow counts. A Bash call whose result names a background task adds it, and a Workflow call adds its task. Its task notice removes it. A TaskStop call removes its task too (see "A missed notice" below). A missed notice holds the box until Claude runs TaskStop on that id or the session ends. A monitor does not count: it watches for as long as the session lives.
- **Started sessions.** A tool call that starts a session and answers without error counts: a tool in `SESSION_START_TOOLS` (`mods/session-board/hooks/lib.mjs`): the desktop start (`mcp__ccd_session__start_session`, the guard's `SESSION_TOOL`), the start-lane start (`mcp__start-lane__start_lane`) or the cloud start (`mcp__claude-code-remote__create_session`). Exact names only; a deny or an error result is no start. A start made inside an agent counts too. Once the count is above zero, every box is refused for the rest of the session, with no agent read: a started session may wait on this one. The count lives in the start record `started:<id>`, which `session.end` leaves. A mod reload, or a restart or resume under the same id, reads it back once. A `/clear` carries the count to the new id; an in-process resume starts at the resumed session's own count. Each start writes the record once, and a `/clear` that carries a count writes it once more. The sweep deletes a start record together with its board entry. When no board entry is left, the sweep deletes the record once it is a day past its last write, unless its session is live or is this one. A new session in the same process starts at its own count.
- **The refusal** counts what runs and the sessions started. It says to ask in the reply instead, and to send the question to the waiting page's writer in the same turn. Then keep working on what does not depend on the answer (`questions-go-to-owner`, questions go to the owner).
- **Unknown.** An agent list that throws or takes over 3 s lets the box through. The debug log and `guard.log` each get one line that says unknown.
- **Not covered.** An agent that starts in the same response as the box, if the box is checked first. A background task that started before the mod last loaded, or that another tool started, until its notice or a TaskStop. A Routine (`create_trigger`, `fire_trigger`): its sessions do not wait on the caller. A restart under a new id. A session stopped over a day may lose its count at the next sweep, and a resume then reopens the box.

Why: Oct 26, a UI session waited on a question box while its background agents filled the disk and crashed it. Oct 27, an orchestrator with no agent or command of its own opened the box, and the lane sessions it had started waited on it.

Risk kind: incident, per `building-guard-needs-mistake-or-grant`. Landed 2026-10-27.

Cost, per `outcomes-mechanize-rules`: process starts, none on a box allowed after a good read, and none for counting a session start. Otherwise one python start per `guard.log` line, which is a refusal, or a box allowed because the list was unknown; `mods/session-board/session-board.test.mjs` pins one line per refusal. Files written: that one line (unmeasured). How often: once per AskUserQuestion call (unmeasured). No timer and no watcher; the agent list is read inside the check. `mods/session-board/session-board.test.mjs` (the "question box" cases) pins the zero starts on an allowed box and one `guard.log` line per refusal.

## The Agent tool's description

The mod's `tool.describe` hook cuts two sentences from the Agent tool's description, each on its own if present: the one that begins "Do the work yourself when it is a handful of tool calls", and "When in doubt, don't spawn." (`AGENT_CUT_SENTENCES` in `mods/session-board/hooks/lib.mjs`). All other text passes unchanged, and no rule is added. A sentence that the host rewords passes through.

Why: owner ruling, 2026-12-30 19:10 CST, waiting-page item 1472, option a (step `items-get-own-agent`): a mod that already runs cuts the two sentences.

Cost, per `outcomes-mechanize-rules`: process starts, none. Files written: none. How often: when the host asks for the Agent tool's description (unmeasured). `mods/session-board/session-board.test.mjs` (the "agent description" cases) pins the cut and the pass-through.

## The usage brake

Rule `usage-brake` refuses calls from the `tool.call` hook once the account's usage reaches the owner's lines. The lines are: 82 no `Workflow`, 85 no session starts, 88 wind-down, 92 saving step, 96 hardstop. They apply to subscription accounts only. The mod applies them, not the guard. Decision `usage-brake` holds what each line refuses, the saved lines, the peer readings, the stop mark, Resume and the override. A session under 92% can edit the mod's store file; the owner accepted that gap.

- **Override.** `hooks/override.py` `take`, in one python start per refusal. The same start writes the `guard.log` line. A start that fails leaves the refusal standing.
- **Session end.** `session.end` removes the crossing marker `brake:<id>`.
- **Not covered.** A refusal reached an Explore agent's call in one Haiku run; workflow agents and engine forks are unmeasured (decision `usage-brake`, open points). An account whose host raises no `session.measure` reading never brakes.

Why: a subscription account that runs out mid-work loses the unsaved work (decision `usage-brake`, "Why").

Risk kind: owner ruling, per `building-guard-needs-mistake-or-grant`: the owner set the five lines on 2026-12-13 21:47 CST and chose the mod on 2026-12-04 22:59 CST.

Cost, per `outcomes-mechanize-rules`: process starts, none while nothing is refused, no 88% crossing happens and no resume request waits. One python start per refusal, a second with `python` when `python3` fails, which also writes its one `guard.log` line; and one for each 88% crossing's prompt, with nothing refused, as `/safe-stop` runs it, and one for each Resume, for the handoff path, with a second when `python3` fails (unmeasured). Files written: that line; one store key per crossing; one `usage:<id>` key per reading; the stop mark and resume keys (unmeasured). How often: once per refused tool call (unmeasured). No timer and no watcher; the level comes from an event the host raises, or from a saved reading taken at turn start and on the heartbeat. `mods/session-board/session-board.test.mjs` (the "usage brake" cases) pins the zero starts while nothing is refused, at most one per refusal when `python3` runs, and one store write per crossing. The saved lines are read once from the store at each `session.measure` reading (unmeasured, not pinned by a test), with no process and no timer. A `/brake` that saves lines writes one store key, and `/brake load` with a mode writes the load brake's mode file, with no process (decision `machine-load-brake`; unmeasured).

## The load brake at a session start

Rule `load-brake` refuses `start_session` and `start_lane` from the `tool.call` hook when the machine is Full. Decision `machine-load-brake` (a session start) holds what it refuses and the ruling. One `start_lane` is checked once, so one owner lift covers it: the `start_session` call it raises meets neither the usage brake nor the load brake again. A direct `start_session` is still checked. The mod knows that call by its arguments and, where the host names one, by `next.origin.plugin` `start-lane` (`takeLanePass` in `mods/session-board/hooks/lib.mjs`).

Risk kind: owner ruling, per `building-guard-needs-mistake-or-grant`: ruling `own-overloaded-start-is-stopped`, 2026-12-21 20:36 CST (relayed).

Cost, per `outcomes-mechanize-rules`: process starts, at most one `python3` start per local `start_session` or `start_lane` call, after the usage brake lets it pass, and at most one `python` start more when `python3` does not start, times out or exits nonzero with no Full reading. None on any other tool. A run for a prompt with no `Step:` or `Ruling:` text in its head (the first 30,000 characters, 20,000 on Windows) is stopped at 10 s, as the mod's `startRefusal` reads it (commit 1ddea90b5da). A run for a prompt with one is stopped at the ten minutes the app allows, and `python` is not tried after that stop. Files written: none on a start that is not Full, one `guard.log` line per Full reading (unmeasured). How often: once per local session start (unmeasured). No timer and no watcher. `mods/session-board/session-board.test.mjs` (the "load brake" cases) pins the one `load_hit` start per call and the zero starts for other tools.

## The prompt checks at a session start

The mod refuses `start_session` and `start_lane` with `{ deny }`, before the call, when the prompt breaks `lane-start-no-brief-line`, `lane-start-merge-away` or `brief-dead-name` (decision `lane-brief-from-step`). No PreToolUse hook matches the tool. The checks run in the load brake's python start (`START_LOAD_PY`), and one `start_lane` is checked once. A check that fails leaves a note and silences no other check. A record read the hang stop ends passes the name, with no note.

Risk kind: owner ruling, per `building-guard-needs-mistake-or-grant`: the owner's pick of option d on card 1474, 19:10 CST Dec 30, and his lane-start ruling of 2026-12-30 23:01 CST (decision `lane-brief-from-step`).

Cost, per `outcomes-mechanize-rules`: process starts, none beyond the load brake's one `load_hit` run (the "start checks" cases in `mods/session-board/session-board.test.mjs` pin it). A prompt with a `Step:` or `Ruling:` line reads git, and fetches for a name its step or ruling store lacks (unmeasured). That run has no total time of ours: each git start stops on a hang (decision `hang-stop`), inside the ten minutes the app allows `$.process.run` (`APP_PROCESS_MAX_MS`). The log gets a line for each broken rule (unmeasured). How often: once per local session start (unmeasured). No timer and no watcher.

## The heartbeat

The mod writes its entry on a timer. `HEARTBEAT_MS`, 30 s (`mods/session-board/hooks/lib.mjs`), drives `tick` in `mods/session-board/hooks/register.mjs`. Each beat reads the host's agent list and usage and writes the entry. It also reads the session's own resume request. In a session with a usage reading of its own, it also reads the saved readings (decision `usage-brake`). An idle beat reads git only when `GIT_IDLE_MS`, 300 s, has passed since the last read. A turn end and an attach read git too. While `/board` is watched, a beat also refreshes the board with one `claude agents --json`. The board polls up to `MAX_POLLS`, 10 beats, after the last `/board` call, then stops. The tick keeps running.

Cost, per `outcomes-mechanize-rules`: process starts, on an idle session at most one git read per `GIT_IDLE_MS`, one `claude agents --json` while `/board` is watched, and python for the handoff path on the beat that sends a resume (unmeasured). The beat fires every `HEARTBEAT_MS`, which is 120 beats an hour (`mods/session-board/session-board.test.mjs` holds `HEARTBEAT_MS`). Each beat makes host reads of the agent list and usage, writes of its own store entries, and the store reads of saved usage readings, the resume request and the intercom keys (see "The intercom command"; unmeasured: no test counts the reads or the write). An idle session reads git at most every `GIT_IDLE_MS`, which is at most 12 git processes an hour (`mods/session-board/session-board.test.mjs` holds `GIT_IDLE_MS`). A turn end and an attach read git too (unmeasured: no test counts those reads per hour). `claude agents --json` starts at session start and on each board refresh, while `/board` is watched, for up to `MAX_POLLS` beats after the last `/board` call (`mods/session-board/session-board.test.mjs` holds `MAX_POLLS`). Files written: the mod's store only; a beat also deletes old `usage:<id>` keys, and a sent resume deletes its two keys. A delivering beat also writes its intercom ack keys (see "The intercom command"). No watcher. One `git status` ran in about 0.02 s real in this repo, 2026-12-06, 3 runs (measured, not pinned). Load on this machine (measured 2026-12-06, not pinned): from session transcripts on disk over the last 3 days, 148 sessions, 273 active hours (gaps under 10 min) and 1221 hours first to last. That gives about 33k to 146k beats and 3.3k to 14.7k idle git reads (measured 2026-12-06, not pinned).

## The intercom command

`/intercom` sends one typed message to each session that qualifies (decision `intercom`, section "The rule"). Route A is the mod's store, read by each session on its own beat.

Cost, per `outcomes-mechanize-rules`: process starts, none. No timer is added: the 30 s heartbeat is the clock, and the due time is a value in the store. On each beat with no intercom key in the store, the mod lists the store keys once, pinned in the absolute by `mods/session-board/session-board.test.mjs` (the case that begins "intercom cost: a beat with no intercom message"). On a delivering beat, the case that begins "intercom cost: a beat that delivers" in `mods/session-board/session-board.test.mjs` pins the key list, the `store.get` of each intercom key, and that no process starts. A delivery writes its ack at most twice: `sending` before the submit, then `queued` or `refused` after it, and that case pins the bound. The usage readings list their own keys on a beat for a session that holds its own reading; that cost is the usage brake's, not intercom's. Off the beat, `store.keys` also runs at session start, at each board read, and at each `/intercom` draft or confirm, for the sweep and the recipient list. The session activity time `act` is saved in the session's own entry, which the mod already writes at turn start and turn end. The test `intercom activity: a turn start and a turn end each write the session's act time, and a beat between them keeps it` pins that write (branch `intercom-groups`). The `/intercom` pane reads the store again for itself. It reads when a bare `/intercom` or a draft opens it, and after each command and each "Read again" press. It also reads on the beat while it is open, if it holds a draft or a message's state can still change (a claim that still reads `sending` after a beat no longer counts). Such a read lists the store keys and gets the draft, each message, ack and listed session entry, and, with a draft, the recipient list and the hook env. It starts no process and writes nothing. A write press in the pane reads the hook env and writes the draft or the message. With the pane closed, the beat reads nothing more. Files written: the mod's store only. How often: once per beat, every 30 s. Per-call cost: unmeasured. At head ddf06efe40, the intercom cases pass when the file runs from a scratch copy; two question-box cases fail there because the repo's guard files are not in the copy (checked 2026-12-19).

## A missed notice

Owner ruling, waiting-page item 117, 2026-11-01 11:53 CST (picks a and b):

- (a) The mod has no `classic.Stop` handler. It once reset the tracked set from the Stop input's `background_tasks` at each main-loop turn end. The built-in plugin sec-default sends every `classic.*` event past user mods, so that handler never ran. This is a read of the marketplace copy of sec-default; the installed app's copy is unchecked. The mod still listens on `turn.complete` and others; only `classic.*` is lost.
- (b) A tracked task clears when a TaskStop call answers without error. The id comes from the output `task_id`, else the input `task_id`, else the input `shell_id`, else the output message "Successfully stopped task: <id>" (the text `hooks/stall_watch.py` reads). An `isError` or `is_error` result is no answer.
- A TaskStop on a task that already ended fails with "No task found with ID: <id>" (measured by the coordinator, 2026-11-01 12:10 CST). That failure also clears the id, because no task has it. This is so when the failure is thrown and when it comes as an error result. Any other failure keeps the task.

Evidence for (a), all read outside this repo: the sec-default README, "Where it is seated" (marketplace copy `mods/sec-default/`); the installed binary string `classic.*",(n,r,o)=>o.to(r,"append")`; and in a cloud session the host's own notice "session-board: its classic.Stop hook was skipped". The limit holds on every surface where the CLI seats sec-default (Team or Enterprise orgs). On the owner's desktop and terminal it is unmeasured.

What protects the gap now: a task's notice, or a TaskStop on that id (an ended task too). A missed notice holds the box until one of those runs or the session ends. A box refused for a stale task is a false alarm; the refusal names the task count.

Protected by `mods/session-board/session-board.test.mjs`: "register: adds no classic.* hook", and the TaskStop cases (output `task_id`, `shell_id`, message id, `is_error`, "No task found" thrown and as a result, any other failure keeps the task).

Cost: no process start, no file, no timer. The clear runs inside the `tool.call` handler already running.

Kind: process
Home: mods/session-board/hooks/lib.mjs
