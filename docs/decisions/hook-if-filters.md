# The hook `if` field filters three hooks, by glob forms

## The ruling

Owner, 2026-10-21. The `if` field of a Claude Code hook filters three hooks, each by a form the probe below proved, built from the constant the hook's own check reads: `config_watch` on Edit and Write, `ci_wake` on Bash and PowerShell, and `reread_check` on Read. The owner's words on 2026-12-03: "look into it yeah", and "i mean take out the risk then just build well?". Reading, not ruled: the widening to `ci_wake` and `reread_check` at 14:46 CST on 2026-12-03 is Sim Manager's reading of those words, which name neither hook. Sim Manager brings the question to the owner. The `*confirm*` form on `ci_wake` is also reading, not ruled: the owner did not rule it, and no probe ran it (see The filters). The `prose_judge` and `sim_boot_record` hooks stay unfiltered in this step. The `ste_gate` hook is removed (`ste-guard-fixes-not-nags`). A guard that silently skips is not worth the saving (`guard-hooks-fail-closed`, a guard whose script is missing refuses the call).

The `stall_watch` Windows gate (plan step 2) landed in the wrapper change merged on 2026-12-03, so it is not in this step.

Reopen a filter for `prose_judge` or `sim_boot_record` only when both are true:

- The Windows process-churn fixes have landed.
- The memory monitor runs again, and the shell starts on Edit and Write still look significant.

## The filters

A bad `if` never runs its hook and prints nothing (probe (a)), so each filter should be a form the probe measured. `Bash(*confirm*)` and `PowerShell(*confirm*)` are not (see below). The hook keeps its own in-code check. A filter that is too wide costs one start. A filter that is too narrow misses a call. Each form below is wide on purpose.

| Hook | Matcher | `if` | Built from | Unfiltered route kept |
|---|---|---|---|---|
| `config_watch` | `^Edit$` | `Edit(*.json)`, `Edit(*.JSON)` | the extension of each name in `WATCHED_NAMES` (`hooks/config_watch.py`), in both cases | Bash, PowerShell and MultiEdit: a script or `cp` changes a watched file without naming it |
| `config_watch` | `^Write$` | `Write(*.json)`, `Write(*.JSON)` | the same | the same |
| `ci_wake` | `Bash` | `Bash(*ready*)` | `READY_WORD` (`hooks/ci_wake.py`), which `ready_call`, `merge_ready_calls` and the hook's own text check read | the MCP route (`mcp__github__update_pull_request`) |
| `ci_wake` | `PowerShell` | `PowerShell(*ready*)` | the same | the same |
| `ci_wake` | `Bash` | `Bash(*confirm*)` | `CONFIRM_WORD` (`hooks/ci_wake.py`), which the hook's own text check reads | none: a merge is a shell call, and the MCP route covers `ready` only |
| `ci_wake` | `PowerShell` | `PowerShell(*confirm*)` | the same | the same |
| `reread_check` | `Read` | `Read(*.md)` | the suffix of `swlshiv_precompaction.handoff_path` | none: its own check picks the Read of the session's handoff |

Why the extension form for `config_watch`: a path outside the cwd reaches the hook as the call spelled it and matches case-sensitively (probe (d)). A name glob such as `Edit(*settings.json)` misses a call that spells the file `SETTINGS.JSON`, and the hook would never see the write. The extension in both cases covers that spelling. The hook's own name check (`WATCHED_NAMES`, `watched_paths`) still decides what it acts on, so a `.json` file that is not watched costs one start and nothing else.

Why `*ready*` for `ci_wake`: a narrow `Bash(gh pr ready *)` missed `-R o/r` before `pr`, a `.exe` path, `bash -c` and `timeout 5` (probe (c)). `*ready*` matched every shape `ci_wake.triggers` acts on. The hook's own check is now a case-sensitive test for `READY_WORD`, as the Bash `if` is, because `ready_call` reads only a lower-case `ready`. A `ready` spelled `re""ady` reaches neither the filter nor the hook's text check, and `triggers` reads quote-split text only after the check.

Why `*confirm*` for `ci_wake`: `merge <N> --confirm` carries the word in its flag, so the glob matches each merge call. The probe ran no `*confirm*` form. Unmeasured: whether Claude Code matches `Bash(*confirm*)` and `PowerShell(*confirm*)` to a `merge 4399 --confirm` call as it matched `*ready*`. A miss means no merge watch, and nothing else shows it. The hook's own check (`CONFIRM_WORD`, case-sensitive) decides what the watch acts on, so a wider match costs one start and nothing else.

Left out, with the reason:

- NotebookEdit. A NotebookEdit on a path named `settings.json` reaches no hook at all (probe (d2)), so a notebook call cannot write a watched file. Its row leaves the `config_watch` matcher.
- A `Settings.Json` mixed-case spelling outside the cwd. Neither extension case matches it. The guard asks at PreToolUse for a write to a settings file that changes the cap, and the Stop run of `config_watch` sweeps every turn, so a miss stays visible.
- A `.MD` spelling of the handoff, which the hook compares case-insensitively. A miss shows as a Stop refusal that names the handoff.

## The counts

A handler run is one hook start. Counted from the handlers `settings.json` runs for a call, before this step and after it:

| Call | Starts before | Starts after |
|---|---|---|
| Edit or Write of a file that is not `.json` | 3 (guard, `prose_judge`, `config_watch`) | 2 |
| Edit or Write of a watched settings file inside the cwd | 3 | 4 (both extension cases match inside the cwd, so `config_watch` starts twice; one start exits at once, see "The handler pair") |
| Read of a file that is not `.md` | 1 | 0 |
| Read of a `.md` file | 1 | 1 |
| Bash with neither `ready` nor `confirm` in the command | 6 | 5 |
| Bash with `ready` and no `confirm` | 6 | 6 |
| Bash with `confirm` and no `ready` (unprobed) | 6 | 6 |
| Bash with both `ready` and `confirm` (unprobed) | 6 | 7 |
| PowerShell with neither `ready` nor `confirm` | 3 | 2 |
| PowerShell with `confirm` and no `ready` (unprobed) | 3 | 3 |

Each start costs about three process starts, which is unmeasured.

## The handler pair

Inside the cwd both `config_watch` handlers match a `.json` path of either case, and both would sweep the cwd's settings files and write the same baseline `.tmp`. Each handler therefore passes its own argument: `--ext json` for the lower handler, `--ext JSON` for the upper one. `declines` in `hooks/config_watch.py` reads it before any sweep. The lower handler acts unless the path, as the call spelled it, ends in a literal `.JSON`. The upper handler acts only if it does. So exactly one acts per call. A call outside the cwd reaches only the handler whose case matches, and that handler acts (a `SETTINGS.JSON` reaches the upper handler, which acts). A start with no `--ext` always acts. That is the Bash, PowerShell and MultiEdit handler. A start with an `--ext` value that the file does not know also acts. The two handlers stay two registrations because the probe's duplicate rule counts the command plus the `if` as the identity (probe (e)), and the added argument keeps the commands apart as well. `hooks/test_config_watch.py` runs each handler with the arguments its command passes, for `settings.json`, `settings.JSON`, `Settings.Json` inside the cwd and `SETTINGS.JSON` outside it.

## The expiry at spawn

`config_watch` starts only for a `.json` Edit or Write, so a lift past its `_agentCapUntil` deadline can stand until the next shell call or Stop. The guard reads the deadline before an Agent, Task or Workflow spawn (`lift_passed_hit` in `hooks/guard.py`, reading `lift_past_deadline` in `hooks/guard_model_cap.py`): a spawn under a model key above Sonnet (the Agent cap or the Workflow cap, `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL`) whose deadline has passed is refused under the rule `agent-model-cap`. A live deadline allows the spawn, wherever it sits.

The deadline has one reader, `hooks/cap_deadline.py` (`expiry_of`, `expiry_location`, `instant_of`). `config_watch` and the guard both call it, so the field's name, the old field name (read until its end day, as on main), the misplaced deadline inside `env`, and the ISO-8601 reading are one edit. The module is stdlib only and imports no guard code, and it rides in the guard set (`hooks/guard-set.txt`) because `guard_model_cap` imports it. `config_watch` imports the whole guard when it loads, which a spawn must not pay: importing the module alone loads neither `config_watch` nor a guard module, and costs about 1.5 ms beside the `json` and `datetime` imports the guard already holds (measured on this PC, five runs, 1.5 to 4.5 ms). The two file reads of a spawn check cost about 0.06 ms (measured on this PC).

## How it goes live

`~/.claude/settings.json` is a regular file the local install writes in place from the live checkout (`claude-settings-live`), so the change is live for new sessions once `stable` includes the merge and the install runs. A running session picks up the in-place edit within seconds (measured on both platforms, n=1; owner go 02:05 CST Dec 4, fb-0205-1). Prove it live with two reads of a new session's `--debug hooks` log after the merge: `config_watch` does not start on a `.py` Edit, and it does start on a `.claude\settings.json` Edit.

## Probe facts (Claude Code 2.1.334, 2026-12-03)

Windows 11, NTFS, hooks run by Git Bash. Each fact below was measured, unless it says "docs".

Method: a throwaway project with its own `.claude/settings.json`. Each hook appends `<call label> <handler label>` to a marker file. `claude -p --setting-sources project` ran against a local stub of the Messages API (`ANTHROPIC_BASE_URL` on 127.0.0.1, a fresh `CLAUDE_CONFIG_DIR`) that replays scripted tool calls with exact inputs. A child `claude -p` inside the desktop app cannot log in, so no model ran. The debug log showed only the probe hooks loaded. Bash cases ran on PreToolUse with a handler that exits 2, so no probe command ran. File cases ran on PostToolUse.

Grammar (docs, read 2026-12-03: the hooks page, the `if` row of common fields and the Bash matching table; the hooks guide, "Filter by tool name and arguments with the `if` field"):

- One permission rule per `if`. No `&&`, `||` or list. One tool per rule.
- It runs only on PreToolUse, PostToolUse, PostToolUseFailure, PermissionRequest, PermissionDenied and PreSkillShellCommand.
- Bash, PowerShell and Monitor match the command. Read, Edit, Write and NotebookEdit match the file path. Grep and Glob match `pattern`.
- Bash: each subcommand is checked, `$()` and backticks are checked, a leading `VAR=` is stripped, and a command Claude Code cannot split runs the hook.
- The docs do not state: an invalid `if`, case, a leading `*`, Windows paths. The facts below cover them.

(a) An invalid `if`:

- A string that does not parse or names no tool never runs the hook, and prints no error. Measured with `Bash(`, `Bash(echo *`, `garbage`, `NoSuchTool(*)`, `A && B`, `A || B`, `(*hello*)`: one project per case, an unfiltered control handler beside it. The control ran and the `if` handler did not. The debug log says only `Skipping hook due to if condition "..." not matching`.
- An empty string `""` runs the hook always. Measured the same way.
- A non-string `if` (a list, a number) is a settings schema error. That one handler is dropped, a warning prints, and the control in the same file ran. Measured the same way.
- `if` on a Stop hook never runs it (docs; measured: the Stop handler with `if` did not run, the one without did).

(b) Case:

- The tool name is case-sensitive. `bash(...)`, `BASH(...)`, `edit(...)`, `EDIT(...)` and `powershell(...)` never matched. Measured: handler vs call table.
- Bash command text is case-sensitive. `Bash(*ZEBRA*)` missed `zebra`, `Bash(ECHO *)` missed `echo`, `Bash(*READY*)` missed `gh pr ready 12` and matched only `echo READY`.
- PowerShell command text is case-insensitive. `PowerShell(*READY*)` and `PowerShell(GH PR READY *)` matched `gh pr ready 12`. `PowerShell(gh.exe pr ready *)` matched `gh pr ready 12`. This needs `CLAUDE_CODE_USE_POWERSHELL_TOOL=1` in the probe. Without it the tool list holds no PowerShell.
- File paths: see (d).

(c) A leading `*` and Bash shapes:

- `Bash(*zebra*)`, `Bash(* zebra 12)`, `Bash(*)`, `Bash()` and a bare `Bash` all match. `*` may come first and spans spaces. `Bash(zebra *)` missed `echo one && echo zebra 12`, so the command name must come first.
- `Bash(*ready*)` matched each of these `gh pr ready` calls: plain; `gh -R o/r pr ready 12`; `/usr/bin/gh.exe pr ready 12`; `cd x && gh pr ready 12 --repo o/r`; `echo "it's ready"; gh pr ready 12`; `bash -c 'gh pr ready 12'`; a heredoc then `gh pr ready 12`; a newline-separated `echo a` then `gh pr ready 12`; `GH_REPO=o/r gh pr ready 12`; `timeout 5 gh pr ready 12`; `gh pr ready 12 2>&1`; `gh pr ready 12 & gh pr ready 13`.
- `Bash(gh pr ready *)` missed `-R o/r` before `pr`, the `.exe` path, `bash -c` and `timeout 5`. Do not use a narrow `gh pr ready *` filter.
- Text after an unquoted `#` is not matched: `Bash(*ready*)` did not run for `echo ok # gh pr ready 12`. Quoted text is matched: it ran for `echo 'a & gh pr ready 12'`.
- A command with a heredoc body runs every `if` handler, whether it matches or not. This is the fail-safe path.
- `bash -c 'echo inner yak'`: `Bash(*yak*)` matched, `Bash(echo *)` did not. `FOO=bar echo quokka`: `Bash(echo *)` matched.
- A newline splits a command: `Bash(echo *)` matched `echo a` then `gh pr ready 12`.
- PostToolUse matches Bash like PreToolUse. The same 12 `gh pr ready` shapes and the same handlers (`*ready*`, `gh pr ready *`, `*READY*`, the heredoc and comment cases) gave the identical handler set per call, on a PostToolUse handler. Measured in a second project: the calls succeeded because a fake `gh` that only logs came first on PATH and the real `gh` dir was dropped from PATH (13 fake calls, equal to the 13 `gh` commands that ran; no real `gh`).

(d) Paths. Tool paths reach the hook as backslash text, even when the call gave forward slashes (stdin `file_path` read back).

- Inside the cwd, a pattern is matched like a gitignore glob against the cwd-relative path. It is case-insensitive. Bare names (`file.txt`, `settings.json`, `settings.local.json`), `**/x`, `sub/**` and `./sub/x` matched. `*` does not cross `/`: `*/file.txt` missed `sub/dir/file.txt`, `**/file.txt` matched. `.claude/settings.json` matched only the cwd's own file.
- A backslash pattern (`*\file.txt`, `*\.claude\settings.json`, `*sub\dir\file.txt`) matched inside and outside the cwd. It is case-sensitive: `*\settings.json` missed `Settings.JSON`. A doubled `\\` matched like a single one.
- Outside the cwd, only suffix and backslash globs matched (`*.md`, `*\note.md`, `*settings.json`, `*settings.local.json`). Bare names, `**/x` and slash globs never matched. These are case-sensitive: `*.MD` missed `note.md`.
- `*settings.json` does not match `settings.local.json`. The local file needs its own pattern, such as `*settings.local.json`.
- PreToolUse matches Read paths like PostToolUse. Sixteen Read handlers (suffix, backslash, bare name, `**/x`, `sub/**`, `docs/*.md`, upper and lower case) ran on both events in one project against seven Read calls, three outside the cwd. Each call gave the identical handler set on Pre and on Post.
- A case-variant path outside the cwd misses a lowercase suffix. A call with `SETTINGS.JSON` on an on-disk `settings.json` outside the cwd ran `Edit(*SETTINGS.JSON)`, `Edit(*.JSON)` and `Edit(*\SETTINGS.JSON)`, and did not run `Edit(*settings.json)`. The hook receives the path as the call spelled it, not as the disk spells it. Measured on PostToolUse Edit. The same variant inside the cwd ran `Edit(*settings.json)` and `Edit(settings.json)`.
- An `Edit(...)` rule did not fire for Write, and the reverse.
- `Edit(//C:/...)` and a relative backslash pattern (`sub\dir\file.txt`) never matched.
- For `config_watch`, `Edit(*settings.json)` and `Edit(*settings.local.json)` matched in and outside the cwd for a path spelled in lower case (a case-variant path outside the cwd misses, above). The build uses the extension in both cases instead (see "The filters").

(d2) NotebookEdit and MultiEdit in `if`. Measured on Pre and Post, with an all-tools handler beside the tool handlers to show which calls reach hooks.

- `NotebookEdit(...)` matches by tool name and `notebook_path`. `NotebookEdit(*.ipynb)`, `NotebookEdit(*nb.ipynb)`, `NotebookEdit(*\nb.ipynb)`, a bare `NotebookEdit` and `NotebookEdit(*)` ran on a `.ipynb` call. `NotebookEdit(*settings.json)` and `Edit(*.ipynb)` did not run on it. The tool is deferred: it exists only after a ToolSearch select.
- A NotebookEdit call on a path named `settings.json` reached no hook at all, not even the all-tools handler. The tool rejects it before hooks. So `NotebookEdit(*settings.json)` can never fire in this version, and a NotebookEdit cannot reach a settings file.
- MultiEdit is not a tool in 2.1.334. It stayed absent after the ToolSearch select, and a scripted MultiEdit call reached no hook. A `MultiEdit(...)` handler raised no settings error. Whether its name would match is unknown. It is moot here.

(e) Duplicate handlers: identity is the command plus the `if`.

- The same command with the same `if` ran once. Measured in one group, in two groups, under matchers `Bash` and `Bash|Edit`, and across two settings files.
- The same command with two different `if` values ran twice. A handler with `if` and the same command without it ran twice.

(f) The final filters, run through the same harness against the matchers and `if` forms `settings.json` carries, on a call per row (Claude Code 2.1.334, 2026-12-03):

- A matcher `^Edit$` and a matcher `^Write$` (an anchored regex) started their handlers, the same as a matcher `Edit` and `Write` did.
- Inside the cwd, an Edit of `settings.json`, of `SETTINGS.JSON` and of `settings.local.json` ran both `Edit(*.json)` and `Edit(*.JSON)`. A Write of `settings.json` ran both `Write` forms. The match is case-insensitive there, so the handler with each case ran: two starts.
- Outside the cwd, an Edit of `settings.json` ran only `Edit(*.json)`, and an Edit of `SETTINGS.JSON` ran only `Edit(*.JSON)`. A Write of `SETTINGS.JSON` ran only `Write(*.JSON)`.
- An Edit of `app.py`, a Write of `n.txt` and a Read of `app.py` started neither the `config_watch` handlers nor the `Read(*.md)` handler. A Read of `n.md` started `Read(*.md)`.
- A Bash `ls` started the unfiltered `config_watch` handler and not `Bash(*ready*)`. A Bash `echo gh -R nosuch/nosuch pr ready 12` started both.

Not settled:

- Monitor, Grep, Glob and MCP tool names. Not probed.
- Edit and Write paths on PreToolUse. Not probed (Bash and Read were run on both events; Edit and Write only on PostToolUse). The other `if` events were not probed either.
- A real PowerShell session's path matching. Not probed.

Carried from the 2026-10-21 probe (Claude Code 2.1.296), not re-run: a missing hook script exits 127, and exit 127 does not refuse. The 2.1.296 claims that slash patterns never match and that every pattern is case-sensitive no longer hold inside the cwd (above).

Kind: process
Home: settings.json
