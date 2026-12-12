# Plan 2: cut hook process starts (for a refuter)

## Brief, word for word

Your brief is the file C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hook-starts-plan2-brief.md. Read it whole and follow it. Read only; write nothing; start no heavy command.

(The brief file sits beside this file: `hook-starts-plan2-brief.md`.)

## Plan, word for word

**Plan: cut hook process starts, second pass (Dec 4, main 4228ca096c)**

Do four cheap routes first: a fork-free python wrapper, one combined Stop entry, one combined SubagentStart entry, and git reads from files. Counted from code and one session's transcript, they cut about 13,400 of about 18,400 hook starts in that session's day. A warm server would remove at most about 2,400 more, so it does not pay now. Exec form fails: no single python name works on every platform.

**Premises** (format from decision `premise-format`)
- P1 [read] Each python wrapper forks `$(command -v)` once per candidate name. Source: settings.json:135 and every wrapper to :587. Holds.
- P2 [measured] On this PC `python3` resolves first to the WindowsApps stub, so a wrapper is 4 starts, not 3. Source: `type -a python3` in the agent shell, 11:2x CST. Holds there. Whether the hook PATH matches is unknown.
- P3 [notes] A plain Bash call is 9 starts. Holds at 3 per wrapper (:325, :335, :385, :486, :565). It is 11 with P2.
- P4 [notes] A Stop is at least 25 starts over 8 entries. Holds (:130-200). It is 33 with P2. Fact the brief missed: `reply_judge` is `"async": true` (:182).
- P5 [notes] An Agent spawn is at least 16. Holds (:325, :345, :355, :429, :438). The brief leaves out SubagentStop (:304, :313), so the total is 22, or 29 with P2.
- P6 [notes] `config_watch` on Edit and Write and `ci_wake` on Bash are filtered already. Holds (:492-544).
- P7 [notes] Exec form likely fails across platforms. Holds. `python3` is the stub here (P2). The saved docs name only `${CLAUDE_PROJECT_DIR}` and the plugin placeholders for args, so `$HOME` there is unknown.
- P8 [notes] `~/.claude/settings.json` is a symlink. Holds (hook-changes-live PC probe result, "Link kinds").
- P9 [notes] The readers the refuter named. Holds, but the list is short. Also: test_settings_matcher.py:602-621, test_stall_watch_stop.py:616, test_report_guard_correction.py:154, test_report_guard_review.py:880, test_precompact_handoff.py:805 and :3286, test_reply_judge.py:665 and :3111, testing/cost_probe.py:196.
- P10 [notes] PR 4277 carries the 600 s row. **Fails on main.** Commit 7ade954c00 is only on origin/judge-hooks-app-limit, and main still holds `reply-judge-model-seconds` 45 (limits.json:239). The PR's state is unknown, because the brief names no gh call.
- P11 [read] "More `if` filters" is a cheap route. **Fails today.** Decision `hook-if-filters` (docs/decisions/hook-if-filters.md:5-11) keeps `prose_judge` and `sim_boot_record` unfiltered until two conditions hold. The memory-monitor condition is unknown.
- P12 [notes] The guard makes 4 git starts per agent call (the Dec 3 plan). **Fails.** A per-call memo landed (git_reads.py:92-117). It is now 2 rev-parses per call (:120-146), plus 1 `git worktree list` on a write (:203).
- P13 [read] A running session keeps the hook list it read at start (`guard-hooks-fail-closed`). **Fails in part.** The PC probe picked up in-place writes and renames of project settings in 1.8 to 8.1 s. It never saw a link swap. It did not test user settings, so that case is unknown.
- P14 [read] No Stop member exits 2 or sets `continue`. Each blocks by printing `"decision":"block"` and exits 0. Holds: report_guard.py:341-350, ruling_home.py:633, reread_check.py:1045-1059, feedback_guard.py:1817-1821. stall_watch's `return 2` (:2129) is its watch mode only.
- P15 [ruling] The guard fails closed, and no guard carries `onFailure` (`guard-hooks-fail-closed`). Holds.

**1. Routes, ranked by starts saved**

Sample: one coordinator session's transcript, Dec 3 (9a5547d4). It holds about 307 distinct turn ends, 191 SendMessage calls, 140 Edit or Write, 134 Agent, 109 Bash and 71 PowerShell. Agents' own Bash calls are in other files and not counted, so these are floors. Counts use 4 starts per wrapper (P2). Per-day figures are unknown.

| Route | Cut per call | Sample | Risk |
|---|---|---|---|
| A. Fork-free wrapper | 2 per python hook run | about 8,800 | low |
| B. Combined Stop entry, 7 synchronous members | 12 per Stop, after A | about 3,700 | medium |
| C. Fold `config_watch` Bash/PowerShell into the guard's spawn check | 2 per Bash or PowerShell call | at least 360 | medium; a guard change |
| D. Guard git reads by file | 2 git per agent guard call, 1 per write | unknown | medium |
| E. Combined SubagentStart (`agent_brief` + `local_time --agent`) | 2 per spawn | about 270 | low |
| F. Combined `call_judge` + `blind_brief` | 2 per spawn | about 270 | medium; both can deny |
| G. `if` filters on `prose_judge` / `sim_boot_record` | 2 per call | none until P11 holds | `BASH_GUARD` (sim_boot_record.py:43) has 10 alternatives, but one `if` holds one pattern |
| H. Exec form | — | dropped (P7) | A already takes 4 to 2 of its 4 to 1 |

- **Route A detail:**
  - A cuts Bash 11 to 7, Stop 33 to 17, an Agent spawn 29 to 15, and SendMessage 8 to 4.
  - It changes settings.json strings only.
  - No command-string reader changes. These all still match the `g=` line: `LAUNCH_RE` (test_wrappers.py:255), `CALL` (check_hook_stubs.py:24), `CMD_PATH` (hook_catalog.py:82).
  - The PATH walk uses builtins only and keeps today's order: names outer (`python3`, then `python`), PATH folders inner. A folder-first walk would pick `/c/Python314` over the python3 hooks run today.
  - It keeps the `*/WindowsApps/*` skip, restores `IFS`, sets `set -f`, and stays POSIX so dash runs it.
  - Unknown, needs a probe: does `[ -x "$d/python" ]` find `python.exe` under MSYS?
- **Bash gets no combined entry.** `stall_watch` and `sim_boot_record` already exit inside bash at 1 start each (MSYSTEM=MINGW64). Moving them into python raises their cost.
- **Route D** answers the owner's 09:26 ask directly. `_read_common_dir` reads `.git`, then `gitdir`, then `commondir`. `clone_worktrees` reads `<common>/worktrees/*/gitdir`. Either falls back to git when a file is unclear, never to "clear".

**2. Combined Stop entry**
- **Members, in this order:** `reread_check --stop`, `stall_watch --stop`, `config_watch`, `ruling_home`, `precompact_handoff --nudge`, `feedback_guard`, `report_guard`. Local reads go first; the slow gh and git readers go last.
- **`reply_judge` stays its own async entry.** A synchronous entry would make every Stop wait on its model call. So Stop goes from 8 entries to 2.
- **Members run one after another, not in threads.** `sys.argv`, `sys.stdin` and `sys.stdout` are process-wide (`declines(sys.argv[1:])` at config_watch.py:737, the `--nudge` read at precompact_handoff.py:1953).
  - Each member runs as `runpy.run_path(path, run_name="__main__")`, with argv, stdin and stdout swapped and `SystemExit` caught.
  - Restore `sys.path` and drop the modules each member added. Otherwise report_guard.py:222 takes another hooks folder once `shared_names` is loaded, and stall_watch imports report_guard first (:2102).
  - The cost of that reset is re-imports, which are unmeasured. For example, config_watch loads the whole guard (:744).
- **Merging outputs:**
  - Block if any member blocks.
  - Join the reasons in member order. Join `systemMessage` and `additionalContext` with newlines.
  - Fit the joined text through `hook_text.fit`, because the field caps (limits.json:129, :144) apply to the joined text.
  - Always exit 0 (P14).
  - A member that raises prints one stderr line naming itself and gives no output, which is what a crashed hook does today.
  - How the harness itself joins two Stop blocks is unknown. Probe it with the `hook-if-filters` stub harness, and copy that join.
- **Failure mode:** every member is advisory (`guard-hooks-fail-closed`), so the entry uses the advisory wrapper. `ADVISORY_EVENTS` (test_wrappers.py:79) covers it unchanged.
- **Time:** today the members run in parallel, each cut at its own 10 to 80 s. Combined, they run in series under one cut, and a hang starves the members after it. That is Q-A. The wall-time cost is unmeasured.

**3. Warm server**

After A to F, these starts are left per call:

| Call | Left | Of which advisory |
|---|---|---|
| Bash | 5 (guard 2, stall_watch 1, sim_boot_record 2) | 3 |
| Agent spawn | 11 | 6 |
| Stop | 5 (2 entries at 2 each, plus the model call) | 4 |

- The guard stays a command hook until the first plan's Q2 is answered, so a server can take only the advisory starts: about 2,400 of about 5,000 left in the sample.
- Against that it needs a rule change, a transport that works per session (still unknown), fresh code on every call, a state reset between calls, and an idle cost nobody has measured.
- It does not pay now. Keep the first plan's Q1 to Q3 parked until the measures after A to F show hook starts still drive the load.

**4. One home**
- New script `hooks/combined_entry.py`, holding one `MEMBERS` constant per event. This is the brief's own term. Avoided names: "runner" (the batch runner already uses it), "gate" (a Not-cell name for guard, GLOSSARY.md:38), "worker" (a Not-cell name for agent, :77).
- `hook_catalog.registrations` (hook_catalog.py:294) yields one row per member.
- `check_hook_stubs` adds the `MEMBERS` scripts to the set HEAD must hold.
- Every reader in P9 calls `registrations` instead of parsing command strings.
- The wrapper string stays the existing advisory form.

**5. Tests** (test-practices P1, P2, P3, P4, P8, P11, P12)
- **A:** add rows to `case_launcher` (test_wrappers.py:309): a real `python.exe` only, and alias first. Add a text row "no subshell fork" beside `ci_no_cat_case` (:831). It is a proxy (P1), because the stand-in log sees programs, not forks. Red on 4228ca096c through `bin/red-run`.
- **B, the starts-per-Stop assert:** extend `stand_in_run` (:679) to run every Stop row with a logging python stand-in. Want 2 python starts; main gives 8, so it is red.
- **B, verdict equality:** for each member, compare its verdict run alone with its verdict inside the entry, on these fixtures:
  - a block, a message only, silent;
  - a crash, a `SystemExit`, a missing member;
  - two members that both block (both reasons survive);
  - reasons near the field cap (P8).
- **B, mutants:** a mutant that drops a member turns that member's case red (P3).
- **B, re-points:** S10 (test_stall_watch_stop.py:616) and `STOP_SCRIPTS_AFTER_SWAP` (test_settings_matcher.py:617), each red then green.
- **C:** a spawn after an unasked cap write reverts before the spawn; the control is no write and no revert.
- **D:** an audit hook on `subprocess.Popen` asserts 0 git starts for an agent Bash call. Fixtures: a `.git` file, a missing `commondir`, a drive-form path, `GIT_DIR` set.
- **Merge:** M3 (a clean merge with main, plus a green run or a lane-lint PASS), M6 (a fix check per finding), M7 (one file per note).

**6. Rollout**

Each step is one PR. Undo it by reverting settings.json (D: revert the code).
1. Route A.
2. `combined_entry.py` lands unused, so the install has it in place before any settings row names it.
3. The Stop switch.
4. Route E, then route F.
5. Route C, after Q-B.
6. Route D, at any time.
- **Measure** each step through `verdict`: the `--debug-file` hook lines for 5 fixed calls (Bash, Edit, Agent, SendMessage, Stop), the wall time per Stop, and the stand-in start counts.
- **What a running session sees:** per P13, project settings reload in seconds. The user-settings link case is unknown. Without step 2 first, a session could load the new list before the script exists, and the advisory wrapper would skip all 7 Stop checks in silence.
- Step `hook-changes-live` (queued, Mac lane) changes how changes reach running sessions again.

**7. Not to claim without a measure:** seconds or antivirus CPU saved; the wall time of a serial Stop; that the hook PATH matches P2; any per-day count; the cost of the re-imports.

**Input Needed** (neither blocks routes A, B step 2, D or E)
- **Q-A, time limits inside the combined Stop entry.**
  - Goal: one process per Stop.
  - Problem: one entry has one timeout. Stake: the Stop wall time, and the verdicts of the members after a hung one.
  - Based on: read, settings.json:136-200; ruling, `outsider-fixed-numbers`.
  - Departs from: settings.json Stop rows — 7 timeouts (10, 80, 20, 20, 30, 60, 10 s) become one.
  - (a) Recommended. The entry takes the `command-hook-timeout` row (600 s). Fast members run first, and each keeps its own inner limits. Gain: no new number, and it matches the direction of the unmerged PR 4277. Lose: one hang can hold a Stop for up to 600 s and fail every later member open.
  - (b) Keep each old number as a per-member deadline in `MEMBERS`. Gain: today's limits. Lose: it moves hand-written numbers into code, and a deadline hit still drops the later members.
  - (c) No combined Stop; route A only. Gain: no risk. Lose: 12 starts per Stop stay.
- **Q-B, fold `config_watch` on Bash and PowerShell into the guard's spawn check.**
  - Goal: 2 fewer starts per shell call.
  - Problem: this is the second layer against a cap write. Stake: an agent spawned under an unasked cap.
  - Based on: read, config_watch.py:31-37 ("restore happens before the next tool call can spawn one").
  - Departs from: settings.json:482-487 and the "unfiltered route kept" row of `hook-if-filters`. The revert moves from after each shell call to before each spawn.
  - (a) Recommended. Fold it, with Stop still sweeping. Gain: every spawn still sees the reverted file. Lose: a guard change, so it gets the guard review rounds.
  - (b) Keep the row (2 starts after A). Gain: no change. Lose: 2 starts per shell call stay.

**Next:** send this plan, with its brief, to a refuter (decision `plan-refuter`).

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\settings.json`, `...\hooks\test_wrappers.py`, `...\hooks\git_reads.py`, `...\hooks\config_watch.py`, `...\lint\report_guard.py`, `...\lint\hook_catalog.py`, `...\lint\check_hook_stubs.py`, `...\hooks\hook_text.py`, `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hook-changes-live-pc-probe-result.md`.
