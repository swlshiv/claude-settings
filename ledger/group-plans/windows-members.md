# windows: members

Source: Sonnet audit, 09:04 CST Nov 29 2026, of origin/main 97240a5c5f and origin/roadmap 38366d1a5f.

Purpose: Windows support, its shells, and console windows.

Test: a ruling belongs here when Windows is its subject, or the subject of a whole ruled section of the record. That covers Windows itself, its shells (Git Bash, PowerShell, WSL, cmd), its console windows, and its CI jobs. A ruling that names a platform only as scope stays out.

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
