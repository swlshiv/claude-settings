# Concept: windows

Windows covers Windows support, its shells, and its console windows. A ruling belongs here when Windows is its subject, or the subject of a whole ruled section of the record. That covers Windows itself, its shells (Git Bash, PowerShell, WSL, cmd), its console windows, and its CI jobs. A ruling that names a platform only as scope stays out. Each ruling or record that governs these is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: spawns-use-no-window
- record: bare-bash-on-windows-can-resolve-to-the-wsl-stub
- record: list-form-subprocess-ignores-a-path-shim-on-windows
- record: install-sh-stays-off-windows
- record: shell-scripts-check-out-lf
- record: agent-powershell-tool
- record: wsl-allow-list
- record: post-merge-hook-is-a-fallback
- record: windows-prs-run-marked-tests
- record: ci-cut-in-steps
- record: rm-path-wrapper
- record: windows-temp-sweep
- ruling: session-start-tmpdir-no-windows
- ruling: r62
- record: windows-shell-job-keeper

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 8827775f4527ca87a002dc5d655d7feff5d7e7e9

- 2026-11-12T15:55:00-06:00, store text: `**R62.` — store r62, step ci-linux-windows-once
- 2026-11-08T00:38:00-06:00, store text: `Coordinator ruling, 2026-11-08 00:38 CST: when uname -s starts with MINGW, MSYS or CYGWIN, hooks/session_start.sh writes nothing to CLAUDE_ENV_FILE.` — store session-start-tmpdir-no-windows, step notes-fix-guard-2
- record, 2026-10-19: Helper programs start with no window, ruling text: `Owner, 2026-10-19 16:20 CDT: helper programs that hooks, mods and tools start use the "no window" option.` — spawns-use-no-window, no step
- record, no date: A bare "bash" on Windows can resolve to the WSL stub, not Git Bash, ruling text: `` Python code on Windows finds `bash` and `gh` by full path before it starts either, through `resolve_program()`. `` — bare-bash-on-windows-can-resolve-to-the-wsl-stub, no step
- record, no date: A list-form subprocess call ignores a PATH shim on Windows, ruling text: `A blind-command fixture cannot shadow a real executable for a list-form subprocess call on Windows.` — list-form-subprocess-ignores-a-path-shim-on-windows, no step
- record, 2026-10-21: install.sh stays off Windows, install.ps1 is the Windows installer, ruling text: `` `install.sh` does nothing on Windows. `` — install-sh-stays-off-windows, no step
- record, 2026-10-21: Text files check out with LF line endings, ruling text: `` Owner, 10:34 CST Dec 7, 2026 (question 118 on the Sim Manager's list, option g, which keeps `*.cmd` and `*.bat` CRLF; typed in the Sim Manager's chat, relayed w… `` — shell-scripts-check-out-lf, no step
- record, no date: An agent runs PowerShell with the PowerShell tool, ruling text: `With Claude Code's PowerShell tool.` — agent-powershell-tool, no step
- record, no date: WSL runs only a fixed list of test commands, ruling text: `The guard allows a WSL command only when every condition holds:` — wsl-allow-list, no step
- record, 2026-10-22: The post-merge hook exists only while symlinks fail, ruling text: `` Owner, 2026-10-22: `install.ps1` writes its git post-merge hook only when it installs a copy, not a link. `` — post-merge-hook-is-a-fallback, no step
- record, 2026-11-24: A ready pull request runs marked Windows tests in its guard and merge slices, ruling text: `Question: which Windows tests does a ready pull request run?` — windows-prs-run-marked-tests, no step
- record, 2026-10-27: CI cuts in steps, checks steps keep running, Windows base jobs follow scope, ruling text: `Owner, 2026-10-27 12:07 CDT (waiting page item 31, pick e), roadmap step c95: trust first, then cut CI in steps.` — ci-cut-in-steps, no step
- record, no date: "Fail-open." — rm-path-wrapper, no step
- record, no date: "Line endings." — rm-path-wrapper, no step
- record, 2026-11-30: On Windows a background call's children end with its shell, ruling text: `Lane pick, step stop-kills-child-tree, 04:36 CST Dec 4, 2026.` — windows-shell-job-keeper, no step
- unknown: record windows-temp-sweep has no ruling section
<!-- concept-rulings:end -->
