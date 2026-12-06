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
Built from store commit 888e6c8e1b9446a8c21ce3bb83e3affcad8fd4a4

Built from records commit e05332f5e61135b88e43643778ae335c5b4fef03

- owner, 2026-11-12T15:55:00-06:00: `"for q1: c seems best but im worried a lot of tests may have been windows but never knew to tag that way? A for sure, B seems good too."` — store r62, step ci-linux-windows-once
- owner, 2026-11-08T00:38:00-06:00: `` "Windows writes no line (coordinator ruling, 2026-11-08 00:38 CST): when `uname -s` starts with MINGW, MSYS or CYGWIN, the hook writes nothing. Git Bash always has /tmp, and the incident was a cloud Linux container." `` — store session-start-tmpdir-no-windows, step notes-fix-guard-2
- record, 2026-10-19: Helper programs start with no window, ruling text: `Owner, 2026-10-19 16:20 CDT: helper programs that hooks, mods and tools start use the "no window" option.` — spawns-use-no-window, no step
- record, no date: A bare "bash" on Windows can resolve to the WSL stub, not Git Bash, ruling text: `` Python code on Windows finds `bash` and `gh` by full path before it starts either, through `resolve_program()`. `` — bare-bash-on-windows-can-resolve-to-the-wsl-stub, no step
- record, no date: A list-form subprocess call ignores a PATH shim on Windows, ruling text: `A blind-command fixture cannot shadow a real executable for a list-form subprocess call on Windows.` — list-form-subprocess-ignores-a-path-shim-on-windows, no step
- record, 2026-10-21: install.sh stays off Windows, install.ps1 is the Windows installer, ruling text: `` `install.sh` does nothing on Windows. `` — install-sh-stays-off-windows, no step
- record, 2026-10-21: Shell scripts check out with LF line endings, ruling text: `` Owner, 2026-10-21: `.gitattributes` forces LF on checkout for every file under `bin/` and `githooks/`, every `*.sh`, and `skills/impeccable/scripts/impeccable`.… `` — shell-scripts-check-out-lf, no step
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
