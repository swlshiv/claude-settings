# The hook `if` field filters only the config watch

## The ruling

Owner, 2026-10-21. The `if` field of a Claude Code hook filters only `config_watch`, by exact file names. The `prose_judge` suffix filter is parked. The `ste_gate` hook is removed (`ste-guard-fixes-not-nags`). A guard that silently skips is not worth the saving (`guard-hooks-fail-closed`, a guard whose script is missing refuses the call).

Reopen the suffix filters only when both are true:

- The Windows process-churn fixes have landed.
- The memory monitor runs again, and the shell starts on Edit and Write still look significant.

PR #551 was the first lane for this ruling. It was closed unmerged on 2026-10-26 and held tests only (read from the step plan; not re-read here). The lane is now step `hook-if-filters`, branch `hook-if-filters`. The owner (2026-12-03, 14:46 CST) asked to build it well, with the miss risk removed: act 0 is the probe below, and a filter is written only in a form this section proves.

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
- For `config_watch`, `Edit(*settings.json)` and `Edit(*settings.local.json)` matched in and outside the cwd for a path spelled in lower case (a case-variant path outside the cwd misses, above). The same pair is needed per tool, for Write and NotebookEdit.

(d2) NotebookEdit and MultiEdit in `if`. Measured on Pre and Post, with an all-tools handler beside the tool handlers to show which calls reach hooks.

- `NotebookEdit(...)` matches by tool name and `notebook_path`. `NotebookEdit(*.ipynb)`, `NotebookEdit(*nb.ipynb)`, `NotebookEdit(*\nb.ipynb)`, a bare `NotebookEdit` and `NotebookEdit(*)` ran on a `.ipynb` call. `NotebookEdit(*settings.json)` and `Edit(*.ipynb)` did not run on it. The tool is deferred: it exists only after a ToolSearch select.
- A NotebookEdit call on a path named `settings.json` reached no hook at all, not even the all-tools handler. The tool rejects it before hooks. So `NotebookEdit(*settings.json)` can never fire in this version, and a NotebookEdit cannot reach a settings file.
- MultiEdit is not a tool in 2.1.334. It stayed absent after the ToolSearch select, and a scripted MultiEdit call reached no hook. A `MultiEdit(...)` handler raised no settings error. Whether its name would match is unknown. It is moot here.

(e) Duplicate handlers: identity is the command plus the `if`.

- The same command with the same `if` ran once. Measured in one group, in two groups, under matchers `Bash` and `Bash|Edit`, and across two settings files.
- The same command with two different `if` values ran twice. A handler with `if` and the same command without it ran twice.

Not settled:

- Monitor, Grep, Glob and MCP tool names. Not probed.
- Edit and Write paths on PreToolUse. Not probed (Bash and Read were run on both events; Edit and Write only on PostToolUse). The other `if` events were not probed either.
- A real PowerShell session's path matching. Not probed.

Carried from the 2026-10-21 probe (Claude Code 2.1.296), not re-run: a missing hook script exits 127, and exit 127 does not refuse. The 2.1.296 claims that slash patterns never match and that every pattern is case-sensitive no longer hold inside the cwd (above).

Kind: process
Home: settings.json
