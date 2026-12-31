# session-board

A mod. It adds four commands. `/board` shows the local sessions and agents and what each one is doing, and resumes stopped ones. `/brake` shows the usage brake and the load brake, sets either one, and opens a pane with a bar for the usage brake and a switch for the load brake. `/safe-stop` asks a session to reach a stopping point and write its handoff. It also refuses a question box while the session's own work runs, and a session start that the machine or its prompt does not allow. `/intercom` sends one typed message to every live local session on this computer. Beyond the two panes it draws nothing. It calls no model.

## /board

The command opens a pane with two levels.

All sessions: one band, then one row per session.

- The band reads like "5 working, 2 waiting, update-ready 6 of 8".
- A row shows repo, branch, state, update mark, context percent, and running agents.
- State is "working", "waiting", or "permission". "Permission" means that a tool check returned "ask" and its tool call has not returned yet. An approved long tool call keeps the label until the call ends.
- The update mark is "ready", "not ready", "unknown", or "no detail".
- Press a row, or its number, to open that session.
- The pane shows 40 rows. A line says how many more exist. The count includes entries the board did not read.

One session: agents with status, the last 5 tool calls, files touched, context percent, permission checks, and a receipt for the last turn.

`/board text` prints the same board as plain text. Use it where no pane shows.

## Stopped sessions

- A session that got a safe stop, typed or from the wind-down line, is marked stopped. The mark is the store key `stopped:<sessionId>`. A usage drop and a mod reload keep it. A resume prompt, a session end, a `/clear` and a prompt you submit (origin `composer` or `bridge`) clear it. A turn start clears nothing. The safe-stop prompt, a background notice, a desktop wake note (origin `sdk`), a peer, a schedule and a continuation keep it.
- The pane puts a Resume button under each stopped row, and one Resume all stopped button. `/board text` writes "stopped" after the row.
- A press saves a request, the store key `resume:<sessionId>`. It sends no message. Each session reads only its own request on its 30 s beat and sends the resume prompt to itself: read your handoff and go on from its next steps. It waits while its usage level is at or over the wind-down line. A send that fails drops the request and keeps the mark, so press again. A new safe stop drops an older request.
- A row that is not marked stopped says "not told" while the newest usage reading of its account is at or over the wind-down line. An idle session gets no reading of its own, so no prompt goes to it.
- A session you restart by typing keeps its mark until one of the clearing events.

## Update-ready

A session is update-ready when all five hold: no running agents, state is waiting, no permission ask, no unpushed commits, and a clean tree.

- Running servers and background tasks are not part of it. A session with a dev server can read "ready".
- The git counts come from a reading at turn end and on attach. While the session waits, the heartbeat reads git again 5 minutes after the last read, one read at a time. A session at work reads git only at turn end.
- A failed or hung git read waits the same 5 minutes before the next one.
- A read that began before the latest turn start is dropped when it lands.
- A reading older than 330 s is "unknown". A failed or slow git call is "unknown". A branch with no upstream is "unknown". Unknown is never ready.
- The 330 s rule (5 minutes plus one beat) guards against a stuck reader, not against idleness.

## Where the data comes from

- `claude agents --json` seeds the list. One call per refresh, 8 s timeout. A session without this mod shows as "no detail".
- Each session with the mod writes `sess:<sessionId>` to `$.store`. The entry holds repo folder name, branch, and state. It also holds the git counts with their reading time, and the running agent count. It holds spawn counts by agent type, the context percent, and a time stamp. It stays under 1 KB.
- It also writes `detail:<sessionId>`, under about 3 KB, for the one-session view. The mod writes it again only when its content changes.
- It saves its own usage reading as `usage:<sessionId>` at each `session.measure` reading: the time, and each window's percent and reset time. The record outlives its session, so peers keep the newest reading. A reading over one day old is deleted when a session next reads them.
- A heartbeat refreshes the entry every 30 s. The board hides an entry older than 2 minutes, or stamped more than 30 s ahead of now. The session removes both records at session end. A killed session leaves them. The 2-minute rule hides them. An entry older than one day is deleted at the next session start or `/board`, unless `claude agents` lists that session as live. If the list is not available, nothing is deleted.
- The board reads the 200 newest entries. It says how many more exist.
- After `/clear` or a resume, the mod writes nothing for the old id and reads the id again on each beat. It writes under the new id when that binds. After session end it writes nothing.
- The git call runs once per turn end, once per attach and once per 5 idle minutes: argv array, no shell, `core.fsmonitor=false`, `--no-optional-locks`, 5 s timeout.
- These steps each wait at most 100 ms for their git, agent, context, and store work: session start, turn start, turn end, a permission ask, and the end of a tool call. The work then finishes on its own.
- The 100 ms wait does not cover everything. At session start, `$.session.repo()` and `$.command.register()` are not bounded by it. At session end, the store deletes are not bounded by it. On `/clear` or a resume, `$.session.repo()` is not bounded either.
- A permission ask with no tool id writes nothing.
- The pane refreshes the board on the heartbeat while it is open. It stops when the pane closes, or after 10 refreshes with no `/board` call.

## Privacy

- The store is on this machine and is read by this machine only.
- The mod stores no prompt text, no file content, and no folder path. It shows the repo folder name and the branch.
- The recent list names a file only for the file tools: Read, Edit, Write, MultiEdit, NotebookEdit, Glob, and Grep. It stores the file name, never the folder. A Bash command and an MCP tool give the tool name only.
- A name that looks secret shows as "(secret file)". The names are those in `mods/plain-diff`, except `.kube/config`, which shows as `config`. Examples are `.env`, `*.pem`, `id_rsa`, and `credentials.json`. `.env.example` and `credentials.ts` keep their names.
- A Grep or Glob path shows only when its last part has an extension. A folder named like a file still shows. That is a known limit.
- Names on the board are plain text. Control characters, bidi marks, and the characters `< > & " backtick` are removed or replaced. Long names are cut. The mod reads store values back through the same check.
- The mod shows no cost figure. The cost figure is not reliable.

## /safe-stop

It asks this session to reach a stopping point and write its handoff.

1. It runs the installed handoff hook's own path functions (`hooks/precompact_handoff.py`, through `python3` or `python`). It gets the handoff path and the prompt file path. This makes the handoff folder if it is missing.
2. It sends this session one prompt. The prompt says: finish the step, start no new work, and follow the hook's prompt file. It also says: write your handoff whole, replacing any old one, then reply with one blockquote with bold Done, Deviations, Input Needed and Next: the branch, uncommitted files, unpushed commits and running agents.
3. It marks the session stopped (see "Stopped sessions").

The prompt is queued until the session is idle. The reply says so. If the host rejects the prompt, the reply says "could not send".

The mod writes no handoff. The session does, by the hook's own rules.

`/safe-stop plan` prints the prompt, sends nothing and marks nothing. If python or the hook is missing, `/safe-stop` prints what is missing and sends nothing.

The origin check is a refusal list. A run from a plugin, a peer session, a coordinator, a schedule, or an auto-continuation is refused. Other origins run, such as `unclassified`, `sdk`, and `bridge`. The check does not prove that a person typed the command.

The python call runs with `-I` and with the config folder as its working directory, never the session folder. A repo file named `json.py` cannot run. A path over 4000 characters is refused, not cut.

## Unknown

- Whether turn end fires while a session waits on a permission prompt. Headless mode cannot test it. The mod uses a tool check that returns "ask" as the waiting signal. An auto-approve mode can answer an "ask" with no person.
- The order of hooks in the desktop app. The mod clears a permission ask after the tool call returns. This assumes that the host runs the permission check inside the tool call. A headless run did not confirm it.
- Whether the pane draws well in the desktop app. Only a terminal or the app can show it. Headless runs cannot.
- Whether `$.process` works in the desktop app. The API says "CLI only". If it fails there, branch, readiness, and the `claude agents` seed are missing. The board then shows store entries alone, and no session is ready.
- Whether the app and the terminal share one store. Same config folder should do it. Unmeasured; the brake's saved lines depend on it.
- Whether a prompt sent from a command starts a turn in the desktop app (`/safe-stop`, and any `/intercom` message, which is submitted with `asUser`).
- The time of the git call in the biggest repo. In the q_max clone, one run took 0.11 s with a warm cache. That is one run on one machine. The real per-turn cost is not measured.
- Context percent reads 0 in a headless `-p` run.

Checked: the session id in `claude agents --json` equals the id the mod writes. Two live sessions merged into one row each.

## Limits

- A session without the mod shows on the board as "no detail", from the agents list. It shows repo and state only. It gets full detail after it loads the mod.
- The store file name carries the install: a `--plugin-dir` run wrote `session-board_inline-<hash>.json`. Sessions loaded two ways probably do not share one file. Load every session the same way.
- The running agent count is as of the last turn end or heartbeat. It can lag by 30 s.
- A denied permission clears when the tool call returns, the same as an approved one. Turn end also clears it.
- Known limit, the sweep: it deletes day-old records only when `claude agents --json` gives a valid JSON list. A banner line, an object, or no output deletes nothing. A valid empty list `[]` counts as real, so day-old records of sessions with no live row go.
- Known limit, the clear race: after `/clear` or a resume, a store write already held at the host can land late. The mod removes it again after it lands. The old entry can show for a short moment.
- Known limit, the idle git read: the tree can change between reads, so a clean tree can read as clean for up to 5 minutes after an edit made outside the session. A turn end reads again.
- Known limit, the config folder: under Git Bash, `HOME` is a path like `/c/Users/x`. `/safe-stop` uses `USERPROFILE` first when it starts with a drive letter. Another setup can pick the wrong folder. Set `CLAUDE_CONFIG_DIR` to be sure.
- Known limit, no turn-end reset: the built-in sec-default mod sends every `classic.*` event past user mods, so a `classic.Stop` hook never runs. The mod has none, so a turn end resets nothing. See `docs/decisions/session-board-mod-limits.md`, section "A missed notice".
- A mod error is not shown in the session. It goes to the debug log (`claude --debug`), one line starting "session-board:".

## Try in the desktop app

1. Install: `/plugin install session-board --marketplace swlshiv/claude-settings`, then restart the session.
2. Run `/board`. Check that the pane draws, that rows open, and that a session without the mod shows "no detail".
3. Start a long turn in a second session. Check that its row reads "working", then "waiting" at the end.
4. Trigger a permission prompt. Check that the row reads "permission".
5. Run `/safe-stop plan`, then `/safe-stop`. Check that the handoff file changes.

## Check

- `node mods/session-board/session-board.test.mjs` runs the tests (stdlib only).
- `claude plugin validate mods/session-board` checks the mod.
- Try it: `claude --plugin-dir mods/session-board`, then `/board`.

## The question-box check

AskUserQuestion is refused while an agent, a background command or a workflow of this session runs. It is also refused for the rest of the session once the session has started another session. A box stops the session until the owner answers, and the running work and the started sessions wait or go on with no brake.

- Agents come from the host's agent list, read once per box. Background commands and workflows are the ones the mod saw start and not yet end. A monitor does not count. A task's notice clears a task. So does a TaskStop call on its id, also for a task that already ended. A missed notice holds the box until Claude runs TaskStop on that id or the session ends.
- A start is a desktop `start_session` or `start_lane`, or cloud `create_session`, call that answers without error. A start inside an agent counts too; a Routine does not. The count lives in the store key `started:<id>`, so it survives a mod reload and a restart or resume under the same id. A `/clear` carries it; an in-process resume takes the resumed session's own count.
- The refusal says to ask in the reply, send the question to the waiting page's writer in the same turn, and keep working.
- An unreadable agent list lets the box through, and the debug log and `guard.log` say unknown.
- Each refusal writes one `guard.log` line through `hooks/guard_core.py`, rule `question-box-while-work`.

## The Agent tool's description

The mod cuts two sentences from the Agent tool's description: the one that says to do the work yourself when it is small, and "When in doubt, don't spawn." The rest passes unchanged (decision `session-board-mod-limits`).

## An agent's MCP calls

An agent's call to an `mcp__` tool is put to `hooks/guard_agent_tools.py` (rule `agent-mcp-kind`, decision `agent-no-remote-tools`), and its refusal denies the call. Each such call starts one `python3`. The session's own calls start none. When the check cannot run, the call is refused, a read too, and a note is logged: try the call again.

## The /brake command

`/brake` shows both brakes: the usage lines below and the load brake's mode.

- `/brake load` shows the mode in force, its end, and the Mac's CPU lines under it (decision `machine-load-brake`, the modes). It reads two files and starts no process.
- `/brake load light|turbo|normal [<n>h|<n>m]` sets the mode. The mod writes `<config dir>/state/brake-mode.json` itself. The typed command writes only when its origin is not on the refusal list (`isUserOrigin`) and `CLAUDE_CODE_SESSION_ATTENDED` is "1" in an attended session. A press on the pane's mode switch calls `tryWriteMode` (which the typed command's `writeMode` wraps) and has no origin, so only the cloud check and the attended flag apply. The origin check does not prove that a person typed it (see the origin check under `/safe-stop`). Otherwise it writes nothing, and the typed line `brake <mode>` still works. A cloud session writes nothing.
- `/brake light`, `/brake turbo` and `/brake normal` without `load` write nothing and name the form.

## The /brake pane

A bare `/brake` opens a pane (`session-board-brake`) and still returns the same text reply. `/brake usage ...` and `/brake load ...` open no pane. The pane keeps the typed command as its fallback, and the typed `/brake load turbo 8h` is still the only way to set a timed mode.

What it draws, top to bottom:

- **Usage bar**, one per window. Six zone Boxes, each a whole-percent width from one line to the next (82, 3, 3, 4, 4 and 4 with the default lines). The gap between zones is the tick. A zone fills up to the level, in the ThemeKey `success` under the lowest line, `warning` from it, and `error` from the save line. The empty track of each zone is the ThemeKey `subtle` on the terminal and `promptBorder` on the other surfaces, so it stands apart from the fill, and the fill alone shows the level. The figure sits on the window's heading line ("Seven-day window: 40% used"). With no reading the six zones are empty and the pane says "No reading yet". A window that has reset is drawn the same way, with the read-out's sentence.
- **Lines**, right under the bar. Five Buttons `line-<word>` show the number with "%" ("● 82%" when crossed) and open an editor, whose title holds the word. `minus-<word>` and `plus-<word>` move the draft one percent a press and save nothing. A move that breaks the order, or leaves 1 to 100, is refused beside the stepper ("Not moved. This line must stay above 85, the sessions line."). `save-lines` saves the draft with the same save as the typed `/brake usage <five numbers>` (`linesSave`), after a strict read of the saved lines: an unreadable key refuses, writes nothing and says "Nothing saved. The saved lines could not be read". "Not saved yet." shows only after a change. `cancel-lines` drops the draft. `reset-lines` sits under the editor box and shows when lines are saved over a shared value, equal to it or not; with no shared value, only when the saved lines differ from the defaults. It takes the same strict read, deletes the saved lines and writes nothing, and a press from an older tree does nothing. The draft lives in the mod's memory until Save lines, Cancel or the session's end, so a pane close and return keeps it. Memory, not `$.state`: a hot reload loses it (unmeasured whether the host reloads this mod mid-session).
- **Status**, under the lines. "All is well." when a reading exists and no line is crossed, else the crossed lines, highest first. The top crossed line, its effects and the Next line take full weight; the lines under the top one dim. At the last line the pane's Next line adds ", and only your typed override lifts it." The text read-out (`/brake`, `/board text`) still says "Next: none. This is the last line." and is left as it is. The brake mode never changes it. The bar's colour makes the A1 text pick (note `brake-all-is-well-lead`) moot for the pane.
- **Load brake.** Three Buttons `mode-light`, `mode-normal` and `mode-turbo`, the mode in force marked primary, "No load reading yet." (there is no live reading in v1), its end time when it has one, and the Mac's CPU limits for that mode from `hooks/limits.json` (light 2.67 and 5.33, normal 4 and 8, turbo 5 and 10 load per CPU). A press calls `tryWriteMode`, so a cloud session or an unattended one writes nothing and the reason shows beside the switch. A cloud session draws no switch. The pane has no live load reading in v1: it takes none, and a live read is a cost not measured (note `brake-pane-no-live-load`).

Only Box, Text and Button are used (`Svg` is not on the terminal, `Progress` has no ticks), with ThemeKey colours and step-name spacing. No Button has a hotkey, because a hotkey or Enter raises a press.

Widths: no record gives real dock widths. The mockups drew 520, 340 and 390 px as stand-ins. The pane itself sizes in percent and cells, so no width is built in.

Measured: the pane's tree and its presses against the test host (`session-board.test.mjs`, the "brake pane" cases): the zone widths for 0, 33, 75, 85, 92, 96 and 100 percent, two windows and a reset window; the track key on each of the four surfaces, and with no reading on the terminal; the fill colour at 85 percent; "used" on each figure and "%" on each line button; the stepper and save writes, the refused order, Reset, and the mode press for unattended and attended sessions (the cloud gate is pinned by the typed cloud case, since the pane draws no switch there).

Unmeasured, and for the owner to check live after the merge:

1. Inside a press, `$.process.hookEnv()` shows `CLAUDE_CODE_SESSION_ATTENDED` "1", in the desktop app and in a terminal.
2. `$.fs.write` succeeds from a press.
3. A press works on the mobile surface.
4. A refused press shows its reason in the pane.
5. A mode press changes the load brake's wait line at the next poll.
6. The pane redraws on `$.ui.invalidate('ui.render')` after a press in the desktop app (the mod already uses that call for `/board`).
7. The real host accepts the tree without skipping it (the test host does not check props).
8. The zones show on the terminal at `height: 1`.

## The load brake at a session start

`start_session` and `start_lane` are refused when the machine is full: memory or disk, as `hooks/guard_load_brake.py` `load_hit` judges it (decision `machine-load-brake`, a session start). The refusal names rule `load-brake` and offers `override load-brake`. It runs after the usage brake. Each such call starts one python (a second with `python` when `python3` does not start, times out or fails with no Full reading), even when nothing is refused. A check that cannot read the load lets the start run. One `start_lane` is checked once, so one owner lift covers it: the `start_session` call it raises meets neither the usage brake nor the load brake again. A direct `start_session` is still checked. Not proved in the app yet (debt `start-session-load-unbraked`).

## The prompt checks at a session start

The same calls are refused for their prompt (decision `lane-brief-from-step`):

- A lane start with no `Lane brief:` line. A start is a lane when its first line says so, such as "You are the lane for X".
- A lane start with a sentence that hands its merge to another session.
- A whole `Step:` or `Ruling:` line that names nothing in the records of the start's folder.

The refusal names each broken rule and offers `override <rule>`. The checks run in the load brake's python start. A check that cannot run lets the start run and leaves a note.

## The usage brake

Each session takes the five lines from the first of these that holds a good value:

1. The lines saved with `/brake` on that machine (store key `brake-levels`).
2. The shared userConfig option `brake_lines`, set in `settings.json` under `pluginConfigs["session-board@claude-settings"].options`, five numbers as `/brake usage` takes them. It is read when the mod loads.
3. The code defaults, the five numbers below.

`/brake` heads the lines with the one in force: `saved with /brake`, `shared setting` or `default`. With a shared value, any saved lines are headed `saved with /brake`. With none, saved lines equal to the defaults are headed `default`. `/brake usage` shows the last reading and reset time of each window, the level in force, the next line, and each of the five lines with its word and effects, then how to change them, in lines of 60 characters or fewer (`/board text` shows the same, once a reading exists). `/brake usage 82 85 88 92 96`, or `/brake 82 85 88 92 96`, saves five ascending numbers in the store key `brake-levels`, which wins over the shared option. `/brake usage <word> <n>` saves one, with the word `workflows`, `sessions`, `winddown`, `save` or `hardstop`; `wind down`, `hard stop` and `93%` are read too. A save is refused only when its origin is on the refusal list (the origin check under `/safe-stop`). No attended check applies to a save. A refused input saves nothing and says why. Each session reads that key at its next `session.measure` reading, so new lines reach every session on the machine. The `/brake` pane's Save lines press calls the same save (`linesSave`), so a press and `/brake usage <five numbers>` write the one store key the same way. Its Reset to defaults press deletes that key, so the shared lines, else the defaults, apply again. A press carries no origin, so no origin check runs for it, and no attended check applies to lines. A missing, bad or out-of-order value, saved or shared, falls to the next in the list above, and so does a list that is not five numbers. A session under 92% can still edit that store file: no guard sits on it (decision `usage-brake`, "Saved lines").

On a subscription account, the level is the higher of the all-models `five_hour` and `seven_day` windows of the session's own `session.measure` event. A session also takes a peer's newer saved reading when both `seven_day` windows reset at the same time. It reads them at turn start and on each beat, never on a tool call. A session with no reading of its own uses none. A per-model window and `spend_limit` set no level. An account with neither window never brakes. The rows live in one table, `BRAKE_LEVELS` in `hooks/lib.mjs`, and each row adds to the rows under it.

- At 82%, `Workflow` is refused.
- At 85%, session starts are refused too. Every `Agent` and `Task` spawn still passes.
- At 88%, the wind-down, a new-work `Agent` or `Task` spawn is refused too. A reviewer, a refuter, an Explore agent, or a brief that opens with `Round 2 of 3`, `Round 3 of 3` or `Fix check` still passes, so open work can land. The session also gets one `/safe-stop` prompt per crossing, from its own reading only. The store key `brake:<id>` keeps it from repeating after a reload, and clears at the first reading under 88%.
- At 92%, the saving step: every call is refused, except in the main session: one `git push`, `git status`, `git add` or `git commit` line, and a read or write of the session's own handoff file. Reading the handoff hook's prompt file is refused too. A command that chains a second one is refused. Outside quotes, `;`, `|`, `&`, a backtick, `$(`, a line break and a `<` or `>` redirect chain. A fd duplicate such as `2>&1` or `>&2` does not. Inside double quotes, only a backtick and `$(` chain; single quotes hide everything. So at 92%, a heredoc commit message (`git commit -m "$(cat <<'EOF' ... EOF)"`) is refused: commit with a plain `-m` instead. The full list, with comments and escapes, is in `chainsCommands` (`hooks/lib.mjs`) and decision `usage-brake`. An agent's call is refused whatever it is.
- At 96%, the hardstop: every call is refused, the git lines and the handoff too. Only the typed override lifts it.
- Each refusal names rule `usage-brake`, writes one `guard.log` line and honours an owner override (`hooks/override.py`), all in one python start (a second with `python` when `python3` fails). For this brake, nothing starts while nothing is refused, except the python the wind-down prompt runs once per crossing.
- Not known: whether a refusal reaches workflow agents and engine forks. One Haiku run saw it reach an Explore agent. See decision `usage-brake`.

## Do-not-wake mark

After a safe stop, and at or over the wind-down line, the mod writes `<config dir>/state/do-not-wake/<session id>`. It removes it when that ends and at session end. `mail peek` reads it, so the `git-mail` mod wakes no such session.

## /intercom

`/intercom` sends one typed message to each local session that qualifies. It reaches local sessions only. No session sends to another. Each session checks on its own 30 s beat and sends itself one prompt. Decision `intercom` holds the ruling, the states and the open points.

A session qualifies if it was open when the message was confirmed, or if its mod loaded by the due time and no ack for the message exists under an id this process left behind. A session loaded before the due time but not open at confirm gets the message once. A session that started after the due time gets nothing. The sender gets none of its own message, before or after a `/clear` or a resume. A `/clear` keeps the message under the new id, once. A filtered message reaches only the sessions its filter matched at confirm. A session loaded after confirm gets nothing from it.

Commands, one per line:

- `/intercom <text>` writes a draft and shows a preview. It sends nothing.
- `/intercom at 7am <text>` writes the same draft, due at the next 7am on the computer's clock. `at 7:30pm` and `at 19:30` also read. `at 7` alone is refused.
- `/intercom in 30m <text>` writes the draft, due 30 minutes from now. `in 2h` also reads, and so do `in 30 minutes` and `in 2 hours`.
- `/intercom to repo:repo-b,waiting <text>` sends only to the sessions the filter matches. The filter is one word with no spaces. Its words are `working`, `waiting`, `repo:<name>`, `active:<N>m`, `active:<N>h` and `skip:<4 hex digits>`. Words of one kind join with OR. Words of different kinds join with AND. A skip drops its session. `active unknown` never matches an `active:` word. The preview counts such a session as having no activity time.
- `/intercom in 30m to repo:repo-b <text>` takes the time first, then the filter.
- `/intercom to skip:bbbb <text>` drops the session whose id starts with `bbbb`. A skip id that two open sessions share is refused.
- A message whose text starts with the word `to` is read as a filter, so it cannot start with that word.
- A message cannot start with `/`, also after a time, a filter or `wind down`. Sessions reject a prompt of your own words that starts with it, so the draft is refused. A `/` later in the text is fine.
- `/intercom wind down <text>` and `/intercom at 7am wind down <text>` also add the safe-stop text to the same prompt. `wind down` is only a leading shortcut. The rest of the text is free.
- `/intercom confirm` saves the draft as the message. Only the person can confirm, and only in an attended session. The reply says "Intercom saved.". The pane's Send, then "Yes, send to N", does the same (see "The /intercom pane").
- `/intercom cancel` deletes the draft.
- `/intercom` lists each message and each session's state.

The preview shows the sessions open now, or the sessions a filter matches, then the exact text on its own rows, the due time, and the line `/intercom confirm`. Each session gets that text alone, as your own typed words, with no tag, sender line or time line. A wind-down message adds the `/safe-stop` text.

States, one per session:

- `queued`: the host took the prompt. It waits for the session's next turn.
- `refused`: the host dropped the prompt.
- `may be queued`: the ack still reads "sending". The prompt may have been submitted, but its result was not saved.
- `not due yet`: the due time has not come.
- `not taken yet`: the due time came and the session wrote no ack, for one 30 s beat from the later of the saved time and the due time.
- `not reached`: that beat passed and the session wrote no final ack.

Samples. Each block is the reply the command prints. The times come from a fixed test clock, read in CST.

A preview with a filter, due in 30 minutes. The filter rows name each kind of filter word. The counts give the sessions it does not match:

```
Intercom draft. Nothing goes out until you confirm.
It reaches local sessions only.

Repo: repo-b
State: waiting

1 session matches:
  repo-b (1)
    ffff waiting active 5m ago feat/x

3 open sessions do not match.

Sessions that open later do not get it.

Due 02:30 today.

Each session gets this prompt at the due time:
  wifi cuts off soon

To send it, type:
/intercom confirm

To drop it, type:
/intercom cancel
```

A preview with no filter, due now. It lists each session open now, grouped by repo:

```
Intercom draft. Nothing goes out until you confirm.
It reaches local sessions only.

To 4 sessions open now:
  repo-b (2)
    ffff waiting active 5m ago feat/x
    bbbb working active 10m ago main
  repo-c (1)
    eeee waiting active 5m ago main
  repo-d (1)
    cccc working active unknown main

Due now.

Each session gets this prompt:
  wifi cuts off soon

To send it, type:
/intercom confirm

To drop it, type:
/intercom cancel
```

The reply to a confirm with no filter and a due time ahead:

```
Intercom saved.

4 sessions are open now.
Sessions open at the due time also get it.
Due 02:30 today.

Each open session checks every 30 s.
It reaches local sessions only.

To see each session, type:
/intercom
```

The reply to a confirm with a filter. It counts the matches and says that later sessions do not get the message:

```
Intercom saved.

1 session matches.
Sessions that open later do not get it.
Due 02:30 today.

Each open session checks every 30 s.
It reaches local sessions only.

To see each session, type:
/intercom
```

The list. Its first four rows say what the list is. Then one block per message, each with its own "From" row. The "Due" row reads "late" when any session's `queued` state was written more than one beat past the due time. An unfiltered message has its "Sessions open at" row only before its due time. "Says:" shows the text, cut at 52 characters. "Sessions:" lists each session, grouped by repo with a count per repo. Each session row holds its short id, its state for that message, its activity and its branch. The activity reads `active now`, `active <N>m ago`, `active <N>h ago`, `active <N>d ago` or `active unknown`. A session with no entry left is listed by its id under "Closed (n)". The day word is "yesterday", "tomorrow", "in <n> days" or "<n> days ago". This sample has three messages: one due now, one due in 30 minutes, and one filtered:

```
Intercom reaches local sessions only.
Each open session checks every 30 s.
Queued means the session took the prompt.
A closed or sleeping session checks again when it wakes.

From repo-a
  Due 02:31.
  Says: Lunch is at noon
  Sessions:
    repo-b (1)
      ffff not due yet    active 6m ago feat/x
  Sessions that open later do not get it.

From repo-a
  Due 02:31.
  Says: Standup moves to 10
  Sessions:
    repo-b (2)
      ffff not due yet    active 6m ago feat/x
      bbbb not due yet    active 11m ago main
    repo-c (1)
      eeee not due yet    active 6m ago main
    repo-d (1)
      cccc not due yet    active unknown main
  Sessions open at 02:31 get it.

From repo-a
  Due 02:00, late.
  Says: wifi cuts off soon
  Sessions:
    repo-b (2)
      ffff refused        active 6m ago feat/x
      bbbb queued         active 11m ago main
    repo-c (1)
      eeee may be queued  active 6m ago main
    repo-d (1)
      cccc not reached    active unknown main
    Closed (1)
      dddd
```

Refusals. A refused input writes nothing. A filter word the mod does not know:

```
Nothing was saved.
Filter word not understood: banana

Use these, joined by commas:
working
waiting
repo:<name>
active:<N>m or active:<N>h
skip:<4 hex digits>

Example:
/intercom to repo:a,waiting <text>

A message cannot start with the word to.
```

A filter that matches no session:

```
Nothing was saved.
No session matches.

Repo: nope

4 open sessions do not match.
```

A skip id that two open sessions share:

```
Nothing was saved.
More than one session has the id bbbb:
  repo-b (1)
    bbbb working active 10m ago main
  repo-f (1)
    bbbb waiting active 5m ago main
Pick by repo with repo:<name> instead.
```

A time the mod cannot read:

```
Nothing was saved.
Time not understood.

Use one of:
/intercom at 7am <text>
/intercom at 19:30 <text>
/intercom in 30m <text>
```

A time with no words to send:

```
Nothing was saved.
Add the words to send.
/intercom <text>
```

A confirm whose read-back fails:

```
Could not tell if it was saved.
The draft is gone.
If it is not listed, write it again.

To check, type:
/intercom
```

A session at or over the wind-down line, or with a stop mark, waits until it clears. A late message is the same bare text. It sends at the next beat, and nothing drops it for lateness. "Delivered" never appears.

A message leaves the store only when it is a day past the later of its sent and due time, and every listed recipient has acked it or has no live entry. A day alone drops nothing.

What it cannot promise:

- A closed app, a sleeping computer or a session without the mod gets nothing until it runs its beat again.
- A cloud session or a session on another machine is not reached.
- Nothing reads whether a session acted on the message.

## The /intercom pane

A bare `/intercom` and each draft write open a pane (`session-board-intercom`) beside the text reply. `confirm` and `cancel` open none, but redraw an open one. The design is Message first (`docs/design/intercom-pane-notes.md`), with the picks and Send of `docs/design/intercom-pane-controls-notes.md`.

The pane picks who gets the draft and sends it. The words, the time and `wind down` stay typed. A press carries no origin, so no origin check runs for it. Each write press (a pick, Send, Yes, Drop draft, Put it back) writes nothing in a cloud or unattended session. A pick, Send or Drop draft writes nothing when the stored draft is no longer the one its Button was drawn with. Yes writes nothing once its confirm step has ended, and Put it back once its copy is restored or replaced. A pick or Drop draft press that fails or finds another draft says why beside its control. Plugins, peers and schedules may not send.

What it draws, for one item at a time:

- **Draft:** the bare text in a box, the due time, the line that changes the words or the time (it keeps the draft's due time, while it is ahead, and its `wind down`), then the picks: State (Any, Working, Waiting), Active (Any time, or within a number of hours that - and + move to the times at which a session joins or leaves), the count with Send, and one row per repo. With no filter and no other session open, it draws no State, Active or repo rows. The card names Send and Yes only while Send is drawn. Each repo starts closed and has a Pick button. An open repo has "Skip" and "Keep" per session. A shared id gets no Skip, and a repo name with a comma or a space gets no Pick. A filter has no length limit. A pick that matches no session is stored, Send is absent, and "Clear picks" shows. A pick writes the stored draft the typed command writes. In a session that cannot write, the card draws no State, Active, Pick, Skip, Keep, Clear picks, Send or Drop draft Button: the picks in force read as text.
- **Send:** writes nothing. It shows the text, the due time and the list, with "Go back" and "Yes, send to N". Yes sends to the list shown. It sends nothing and ends the confirm step when the stored draft changed, a listed session closed, with no filter a session opened, or nobody is listed and the due time passed. The reason shows beside Send. Going to another item also ends the confirm step. A draft due now is due at the moment of Yes. With nobody open and a later due time, the Button reads "Yes, send it".
- **Drop draft:** one press. "Put it back" restores the draft from the mod's memory, until the session ends.
- **Message:** the sender and saved time, the text in a box, the due time, the sessions by repo (each closed) with one mark per state, a key row with each state's word and count, and the closed sessions under "Closed (n)". A late message says how many sessions took it late. An unfiltered message has its "Sessions open at" line only before its due time.
- **Other states:** no messages yet, a failed read (not an empty list), and a cloud session.

The pane reads the store once and keeps that in memory. A command, a press that writes, "Read again", and each 30 s beat while there is a draft or a message's state can still change drop it, so the next draw reads again. An ack that still reads `sending` a beat after its claim no longer counts as able to change. A message that another session saves does not redraw a pane with no draft in which every state is final.

Measured: the pane's tree and its presses against the test host (`session-board.test.mjs`, the "intercom pane" cases).

Unmeasured, and for the owner to check live after the merge:

1. The host places the pane in the desktop app, in a terminal and on mobile.
2. The real host accepts the tree without skipping it (the test host does not check props).
3. The six state marks and the check mark draw one cell wide in the terminal.
4. The pane redraws after a press, a command and a beat.
5. The installed Claude Code honours `asUser`. A host that ignores it keeps the "sent a message" frame. The 2.1.353 types have the field.
6. A session row's branch wraps under its fixed cells on a narrow pane.
7. Inside a press, `$.process.hookEnv()` shows the session as attended. If it does not, every write press is refused.
