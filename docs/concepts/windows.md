# Concept: windows

Windows covers Windows support, its shells, and its console windows. A ruling belongs here when Windows is its subject, or the subject of a whole ruled section of the record. That covers Windows itself, its shells (Git Bash, PowerShell, WSL, cmd), its console windows, and its CI jobs. A ruling that names a platform only as scope stays out. Each ruling or record that governs these is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is not kept here. CI writes it to the branch `pages`: `git show origin/pages:docs/concepts/windows.md`.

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
<!-- concept-rulings:end -->
