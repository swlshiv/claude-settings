# Plan: a warm hook process (hook server)

## Brief, word for word

Your brief is the file C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\warm-hook-process-brief.md. Read it whole and follow it. Read only; write nothing; start no heavy command.

## Plan, word for word

Recommendation: use exec form first, before any hook server. The hooks docs now have an `args` field on command hooks, and with it the harness starts the program directly, with no shell. That cuts each python hook from 3 process starts to 1, with no new long-lived process and no rule change. A hook server saves more, but it hangs on two questions the docs do not answer. Probe those first. Move advisory hooks only, and leave the guard as it is until the owner rules.

Sources: hooks docs, code.claude.com/docs/en/hooks.md, read today (marked "docs"). Main is 4a80e2fe69 (merge of PR 4224, the notes review batch). `claude --version` gives 2.1.334, but that is the CLI on PATH. The desktop app's bundled version is unknown.

**Premises** (source kind, verdict)
1. An http hook posts the payload to a URL and starts no process (docs). Holds.
2. `onFailure` works only on command and http hooks (survey, `docs/plans/builtin-hook-survey.md:60-61`). **Fails.** The docs now add `mcp_tool` hooks, from v2.1.328.
3. The harness always starts bash for a hook (earlier plan, `process-starts-windows-plan.md:57`). **Fails.** Exec form (`args`) starts the program with no shell (docs).
4. One Bash call starts about 14 to 15 processes, Edit or Write 9, Stop 24 (counted from code). Holds as a count. Unmeasured on this PC.
5. The suite goes red on a guard that carries `onFailure`. Holds: `hooks/test_wrappers.py:123-130` and `:207`.
6. A running session keeps the hook list it read at start (`docs/decisions/guard-hooks-fail-closed.md:12`, Oct 25 incident). **Unknown.** The docs say "Direct edits to hooks in settings files are normally picked up automatically by the file watcher."
7. Ruling 3.15 allows a waiting process whose record shows it costs less than it saves (`docs/decisions/session-messages.md:52`). Holds.
8. The guard reads per-session state. Holds:
   - env: `CLAUDE_PROJECT_DIR`, `CLAUDE_CODE_SESSION_ID`, `CLAUDE_GUARD_ROOT_PID`;
   - its own pid: `session_root_pid` walks up from `os.getpid()` (`hooks/guard_kill.py:178-202`);
   - its cwd: `hooks/guard.py:3673`.
9. One server per session can be reached over http. **Unknown, and it decides the transport.**
   - An http hook's `url` is static. The docs document no `${VAR}` in `url`.
   - Header interpolation reads only names listed in `allowedEnvVars`, from Claude Code's env. No SessionStart hook can set that env.
   - So a port or secret chosen per session may not reach the hook.
10. The antivirus scans each start (measured, brief). Holds. The cost per start is unmeasured.

**Simpler routes the facts open**
- **Exec form:** `"command": "python", "args": ["-c", "&lt;runpy of ~/.claude/hooks/X.py, ~ expanded by python&gt;"]`.
  - Gain: 3 starts become 1 per python hook. A Bash call drops to about 6, a Stop from 24 to 8.
  - Limits: the docs substitute only `${CLAUDE_PROJECT_DIR}` and the plugin placeholders. Whether `$HOME` or `~` expands is not stated. A bare `python` may resolve to the WindowsApps stub; unknown on this PC.
- **`mcp_tool` hook as the transport** (docs, "MCP tool hook fields").
  - The harness starts and stops the MCP server per session, over stdio. That needs no port, no secret and no start or stop code of ours.
  - The tool's text is read like command stdout. The guard already prints the PreToolUse JSON (`hooks/guard_core.py:2459-2463`), so its output fits.
  - Unknown: whether `input` can pass the whole payload, since `${tool_input.file_path}` is the only example. Also unknown: whether a crashed server is restarted, and how long the first call waits (`MCP_TIMEOUT`). Its tool also shows in Claude's tool list, and the guard's `mcp__` matcher (`settings.json:319`) would match it.

**1. The http hook today** (docs unless cited)
- Shape: `{"type":"http","url":…,"headers":{…},"allowedEnvVars":[…],"timeout":600}`. The default timeout is 600 s.
- Events:
  - PreToolUse, PostToolUse, Stop, UserPromptSubmit, SubagentStop and seven more take all five hook types.
  - SubagentStart, SessionEnd and PreCompact take command, http and mcp_tool.
  - SessionStart takes only command and mcp_tool. Setup takes only command.
- What is sent: a POST of the same JSON a command hook gets on stdin.
- What it reads back:
  - a 2xx with a JSON body is read under the command-hook schema;
  - a 2xx with an empty body means success;
  - plain text, a non-2xx status, a refused connection or a timeout is a non-blocking error. The tool call goes ahead (fails open).
- `onFailure: "block"` turns that failure into the same effect as exit 2. On PreToolUse that refuses the call. It has no effect on Stop and SubagentStop.
  - Under `block`, a non-empty answer that is not `{}` and not JSON with a hook field also counts as a failure. The guard's plain-text output paths are unread, so whether any would trip this is unknown.
- When several hooks match, they run in parallel. The decisions combine as deny &gt; defer &gt; ask &gt; allow.
- The suite (`hooks/test_wrappers.py:91-98`) finds entries by their `command` string, so it does not see an http entry. `guard_entry` then returns None and `case_on_failure` goes red.
- Putting `onFailure` on the guard departs from the owner's 2026-10-12 ruling (`guard-hooks-fail-closed.md:5,10`). Owner only.

**2. Fail closed without the server**
- A command entry beside an http entry saves nothing. Both run on every call (in parallel, docs), and `if` cannot test whether the server is alive.
- A small curl or bash client fails the same way and costs one more start than a native http hook.
- So the guard stays a command hook (3 starts, or 1 in exec form) until the owner rules. While it stays one, it is also the recovery path. It is the one hook that runs a process, so it can check that the server is alive, start it again lazily, and print a note. An http hook cannot start anything.
- Advisory hooks fail open by ruling (`guard-hooks-fail-closed.md:13`), so they can move with no `onFailure`.

**3. The hook server** ("hook server": GLOSSARY.md:77 lists "worker" in the Not cell for agent)
- One per session.
  - Over mcp_tool, the harness owns its life.
  - Over http, the guard's command hook starts it lazily (it descends from claude, so `session_root_pid` still works). It stops at SessionEnd, or when its parent pid dies, as `mail wait` does (`session-messages.md:59`).
- Port: over http, unsolved (premise 9). If `url` cannot interpolate, the only route is a fixed port, which means one listener per PC and a new row in `hooks/limits.json`. That departs from the brief.
- Freshness: before each call it compares the hashes of the hook sources it loaded. On a change it answers that call cold, in a child process, then exits. This keeps the guarantee of `hooks/launch_guard.py:10-14`.
- State that leaks between calls:
  - `AUDIT_SPAWN_PASSED` gets an append on every call (`guard.py:3697`);
  - `_split_segments_cached` keys on `POWERSHELL_CALL[0]` (`guard_core.py:138-140`), and the other caches sit at `guard_core.py:721,806`.
  - Advisory modules: unread.
  - Fix: reset a named list of module globals per call. A test proves two calls in a row give the same answer as two cold runs.
- Idle cost: unmeasured. It must block on its read with no timer thread, so idle CPU is near 0. Resident memory is to be measured once at idle.

**4. Who may answer**
- mcp_tool: only the harness holds the stdio pipe.
- http: loopback only. The server compares the body's `session_id` and `transcript_path` with its own. On a mismatch it returns a 2xx deny, never a non-2xx, because a non-2xx fails open.
- A stale server of a dead session on a reused port is the mistake case. The `session_id` check covers it. Attacker forms are out of scope (decision `guard-guards-mistakes-only`, guards stop Claude's mistakes, not an attacker).

**5. Platforms**
- macOS and Linux: same shape.
- Cloud: SessionStart hooks run inside `install.sh` (`docs/decisions/cloud-start-hooks-run-fresh.md:5-10`), so a server started there must detach. mcp_tool avoids that.
- This PC:
  - Loopback from the packaged (MSIX) app: unknown, so probe it.
  - Any port file goes under `~/.claude` or Temp, which are not redirected.
  - Managed settings: no `C:\Program Files\ClaudeCode` folder (ls). A policy `allowedHttpHookUrls` set by registry or MDM is unknown.

**6. Rule sentence** (root CLAUDE.md, rule `outcomes-mechanize-rules`, which forbids a timer from starting a new long-lived process; restated at `.claude/rules/hooks.md:9`; step `timer-rule-reason-only`, which updates that sentence for ruling 3.15, is still open, `session-messages.md:62`)
- In place of "That timer starts no new long-lived process": "A long-lived process that we build is allowed only when its record shows it costs less than it saves on the machine it runs on, a test proves that cost, and each caller still judges when it is dead."
- The record states one line: processes 1 per session; process starts saved per tool call; resident memory at idle; timers 0; files written. The doorbell's cost line (`session-messages.md:66`) is the model.
- The cost test:
  - counts child starts per call with a Python audit hook on `subprocess.Popen`: 0 for advisory hooks;
  - asserts one thread at idle;
  - compares the record's numbers (the shape of `hooks/test_mail_wait.py`).

**7. Rollout** (each step measured and undone by reverting `settings.json`)
- **Step 1, probes**, one throwaway session each:
  - does `url` interpolate;
  - does a loopback http hook work from the packaged app;
  - can mcp_tool `input` pass the whole payload;
  - does the file watcher pick up hook edits (premise 6);
  - the desktop app's bundled version.
- **Step 2, exec form** for `config_watch` (`settings.json:473`), which runs on Bash, Edit and Write. 3 starts become 1. No rule change.
- **Step 3, the same hook** on the transport step 1 picks, with no `onFailure`.
- **Step 4, the other advisory hooks and the Stop group:** `ci_wake` (`settings.json:483`), and the 8 Stop entries (`:133` to `:197`).
- **The guard** only after Q2.
- Measure before and after, through `verdict`:
  - wall time per hook, from `claude --debug-file` hook lines, for 5 fixed calls;
  - starts per call, from the code count plus the audit hook;
  - Sysmon process-create counts, if IT lets us read them (unknown).
- Tests:
  - P1: assert starts per call.
  - P2 and P3: red on 4a80e2fe69 through `bin/red-run`, for the named cause.
  - P8: fixtures for a dead server, a stale server, the wrong session, and changed source.
  - P11: re-point `test_wrappers.py:91-130` so it reads http and mcp_tool entries and still pins the guard's fail-closed case.
- Merge: M3 (green run or lane-lint PASS on a head that merges clean with main), M6 (a fix check for each finding).
- Pickup: until premise 6 is measured, a running session keeps its old list. The owner copies `settings.json` to `~/.claude` by hand on this PC (memory note), although `install.ps1:10` says it is a symlink. Unresolved.

**8. Not to claim without a measure:** any cut in seconds or in antivirus CPU; that the server beats exec form; idle memory; that loopback works under the packaged app.

**Input Needed** (none blocks steps 1 and 2)
- **Q1, the rule sentence.**
  - Goal: let a hook server run.
  - Problem: root CLAUDE.md forbids a new long-lived process. Stake: all of the server's saving.
  - Based on: owner ruling, 14:20 Dec 3, "relatively stale".
  - Departs from: rule `outcomes-mechanize-rules`.
  - (a) Adopt the sentence in section 6. Gain: the server is allowed, and the record and test bind its cost. Lose: one more process kind to keep up.
  - (b) Keep the rule and stop at exec form. Gain: no new process. Lose: about 5 to 6 starts per Bash call stay.
  - Recommend (a). It keeps the test and the record.
- **Q2, the guard's failure mode.**
  - Goal: the guard leaves bash.
  - Problem: a hook that cannot start or connect fails open. Stake: every refusal the guard makes.
  - Based on: docs and ruling 2026-10-12 (`guard-hooks-fail-closed.md:5`).
  - Departs from: that ruling, if `onFailure` is used.
  - (a) Keep the command hook. Gain: fails closed today. Lose: 3 starts.
  - (b) Exec form plus `onFailure: "block"`. Gain: 1 start. Lose: a timeout refuses too, where today it allows.
  - (c) http or mcp_tool plus `block`. Gain: 0 starts. Lose: a dead server refuses every guarded call until it restarts.
  - Recommend (a) now, then (b) once step 2 is measured.
- **Q3, only if step 1 shows `url` cannot interpolate.**
  - Goal: an http transport.
  - Problem: a per-session port cannot reach the hook.
  - Departs from: the brief's "one per session, never one per PC".
  - (a) Use mcp_tool. Gain: per session, no port. Lose: its unknowns above.
  - (b) A fixed-port router per PC. Gain: plain http. Lose: one process per PC and a fixed number.
  - Recommend (a).

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\settings.json`, `...\hooks\test_wrappers.py`, `...\hooks\guard_core.py`, `...\hooks\guard.py`, `...\hooks\guard_kill.py`, `...\hooks\launch_guard.py`, `...\docs\decisions\guard-hooks-fail-closed.md`, `...\docs\decisions\session-messages.md`, `...\.claude\rules\hooks.md`. The docs text I read is saved at `C:\Users\ShivamSemwal\.claude\projects\C--Users-ShivamSemwal-Clones-claude-settings\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\tool-results\toolu_01H6QgQPJ1nfFFYDEfVc5Xyw.txt`.

## The brief file the prompt points at, word for word

# Brief for a Plan agent: a warm hook process reached over http (Dec 3)

Repo: swlshiv/claude-settings (local checkout C:\Users\ShivamSemwal\Clones\claude-settings, read main; write nothing; start no heavy command, the PC is loaded; grep narrow paths and exclude .claude/worktrees).

## Read first
C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\process-starts-windows-plan.md (an earlier plan on cutting process starts, with its brief). Its refuter's verdict (revise) added this: the repo's own hook survey says `onFailure` takes only command and http hooks (docs/plans/builtin-hook-survey.md:60-61). An http-type hook posts the payload to a URL and starts no process. So a warm server that hooks reach over http could remove almost all of the 14 to 15 process starts per Bash call on Windows, not only what runs behind the shell wrapper.

## The owner's words
- 14:12 CST Dec 3: "couldl eaving long running processes running instead on this device and having the small runs run on those long living processes rather than open close open close save us on here?"
- 14:20 CST, on the rule that a timer we build starts no new long-lived process (root CLAUDE.md, rule outcomes-mechanize-rules): "relatively stale ruling here"
- 14:46 CST, on "Say 'plan the warm hook process' and I start that plan, with your stale-rule sentence rewritten in it": "approved plan it"

## Measures (Dec 3, this PC, 24 cores)
CPU 100% at 13:20 CST, 16.8 cores busy at 14:08; the antivirus scanner alone 3.91 cores, and it scans each process start (IT's tool, not ours to change). A bare git start took 3.47 s at 13:20. Hooks time out; a guard refused an agent spawn because git was too slow. Counted from code, unmeasured on the PC: one Bash call starts about 14 to 15 processes through hooks; Edit or Write about 9; a Stop 24.

## What the plan must settle (verify against Claude Code's hook docs with the claude-code-guide knowledge you can read, and against the repo; mark each fact read, measured or unknown)
1. The http hook type as it exists today: its settings.json shape, which events take it, what the harness sends and expects back (the same JSON as a command hook?), its timeout field, and what the harness does when the URL refuses the connection, is slow, or returns an error: does the tool call go through (fail open) or stop? Can `onFailure` make it stop? The repo's suite goes red today on a guard that carries `onFailure` (docs/decisions/guard-hooks-fail-closed.md:19): say what must change and that it needs the owner.
2. Fail closed without the server: the guard must still judge when the server is dead (rule verification-recovery-independent-of-state). Options to weigh: a command-hook fallback entry beside the http entry; the harness's own failure behaviour; a tiny non-python client. Which keeps starts near zero in the normal case and still refuses when the server is down?
3. The server: one per session, never one per PC (the guard reads per-session env such as CLAUDE_PROJECT_DIR); who starts it (a SessionStart hook, lazily from the first hook call), how it stops (SessionEnd, parent death), how it picks a port with no fixed number in code, how it stays fresh when hook code changes on disk (the risk hooks/launch_guard.py:10-14 exists to stop), how module state between calls is kept from leaking (lru_cache and module globals in hooks/guard.py and guard_core.py), what it costs idle (memory, CPU), measured or to measure.
4. Who may answer: a local socket that replies "allow" is a way around every guard. How the session knows the reply came from its own server (a per-session secret in the URL or a header, a named pipe with an ACL, loopback only). Guards stop Claude's mistakes, not an attacker (decision guard-guards-mistakes-only), but a stale or wrong server answering is a mistake case: cover it.
5. Windows, macOS and cloud: does the same shape work on all three, and what differs. Cloud sessions and the MSIX packaging on this PC (a packaged app's file and registry writes are redirected; see C:\Users\ShivamSemwal\.claude\rules\this-machine-msix-appdata.md) may matter for sockets or pipes: check.
6. The rule sentence: the root CLAUDE.md says a timer we build starts no new long-lived process. Ruling 3.15 (docs/decisions/session-messages.md:52) already allows a waiting process whose record shows it costs less than it saves. Propose the exact new sentence, and what this server's record must state (process starts, memory, how often) and which test proves that cost.
7. Rollout in steps that can each be measured and undone: which single hook moves first (the PreToolUse guard is the costliest and the most dangerous; an advisory hook is safer), the before and after measure on this PC (starts per tool call, wall time per guard call), and how a running session picks up the change (running sessions keep their hook list; on this PC the owner copies settings.json by hand).
8. What must not be claimed without a measure, and the questions that are the owner's to answer (rule change, onFailure, any security trade), each in question form: Goal, Problem (stake), Based on (kind), Departs from, options with Gain and Lose.

Report: a plan of at most 80 lines, big rocks only, each claim with its file and line, or the doc it was read from, or marked unknown.
