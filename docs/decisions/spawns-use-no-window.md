# Helper programs start with no window

## The ruling

Owner, 2026-10-19 16:20 CDT: helper programs that hooks, mods and tools start use the "no window" option. Console windows came and went in the foreground, and that was very inconvenient.

Owner go, 13:26 CST Dec 10 2026 (wave 1 of the Excel subdivision), and 12:56 CST Dec 28 2026 ("that's still valuable definitely rebuild it off of today's main"): the scan that finds a start that shows a window becomes one shared module that any repo's CI can call. A shared guard for one agent's one-off windowed start is not part of this wave.

Outcome protected: the owner's screen stays still while hooks and tools run, in this repo and in each child repo.

## The design

- `hooks/_nowindow.py` is the one home of a start. It wraps `subprocess` run, Popen, call, check_call and check_output. On Windows it adds `CREATE_NO_WINDOW` to the caller's creationflags, and it replaces a console or unreadable stdin with an empty one when the caller gives no stdin and no input. A pipe or a file passes through. A no-window child cannot use an inherited console stdin, and its own subprocess calls failed with WinError 6 on the owner's PC. On other platforms it adds no creationflags and does not replace stdin.
- A PowerShell start (a `powershell` or `pwsh` program, as a list or a string) also gets `-NonInteractive` on every platform and `-WindowStyle Hidden` on Windows only. Each is added only when the caller has not passed it. Each is written before `-File`, `-Command` and `-EncodedCommand`, so it never reaches the script. The probe (Actions run 48849760252, ubuntu and macos, PowerShell 7.6.10) showed that pwsh off Windows rejects `-WindowStyle`, so this departs from the Excel kit (excel-ui-kit), which adds both everywhere. A `share_console` child on Windows with a console gets no PowerShell flag and no `CREATE_NO_WINDOW`: it stays on the caller's console. Every other start passes through as it came, `run(hang=)`, `run_until_hang`, `run_logged` and `spawn_detached` included.
- Each Node spawn passes `windowsHide: true`.
- `lint/check_no_window_spawn.py` is the one home of the scan (its CI step, `No-window spawn check`; its rows are `lint/test_no_window_spawn.py`). Scope `settings`, the default, fails on a product Python or Node spawn that goes around the helper. In both scopes it fails on a PowerShell, VBA or Python-string start that shows a window: Start-Process and its aliases without `-WindowStyle Hidden` or `-NoNewWindow`, Invoke-CimMethod or Invoke-WmiMethod of Win32_Process Create without a hidden startup, `cmd /c start` without `/b`, VBA `Shell` without `vbHide`, and PowerShell text that a Python file hands to powershell. The module docstring lists what it does not read. A file it cannot read is UNKNOWN and exits 2, in both scopes, under CI or not.
- A site that needs a window carries a marker comment with its reason: `# nowindow: <reason>`, `// nowindow: <reason>`, or a PowerShell or VBA comment. The word stands alone and an empty reason excuses nothing. In Python and Node the marker sits on the call's line or the line above; in PowerShell, VBA and Python strings it sits on a line of the start's statement. Examples: `bin/merge`, `bin/ste-changed`, `merge/launch.py` and the afterMerge call in `merge/merge_after_land.py` print straight to the terminal, and the flag could hide that output. Since the wrapper sets stdin, Python hands its child the caller's stdout and stderr; whether that output then shows is unmeasured, so these sites keep their marker. `git grep "nowindow:"` lists them all.
- A child repo calls `uses: swlshiv/claude-settings/actions/hidden-starts@stable` (scope `child`: PowerShell, VBA and Python-string text over every tracked file). It pins `@stable`, never a commit, and copies nothing (decisions `action-pins-follow-sessions` and `all-jobs-passed-pins-stable`). Its `check.sh` sets CI=true and turns the scan's UNKNOWN for an unreadable file into exit 1, so a repo not fully read is red, not clean. A bad call or a root that is no checkout stays exit 2.
- In scope `settings` the Python-string scan skips test files, mutation tests and files under a `tests/` folder: they hold the fixtures of these rules and the guard's cases.
- A hook that cannot import the helper falls back to plain `subprocess`. A missing helper must never stop a guard. The popups return, but the guard still judges. The scan falls back the same way to run `git`.
- No guard stops an agent's one-off windowed start (a start typed in a shell, not written in a tracked file). That guard is wave 2 (step excel-hidden-only) and is not built.

## Safety holes, named

- (a) `bin/verdict`, `bin/ste-changed` and `merge/launch.py` import the helper with no fallback. A copy-mode install that lands `bin/` before `hooks/` makes them fail loudly. Debt: `nowindow-bin-no-fallback`.
- (b) A fallback logs nothing, so the popups return unseen. No test loads the fallback sites with the helper removed. Debt: `nowindow-fallback-silent`.
- (c) Under the flag, Ctrl-C under `verdict` may leave orphan grandchildren. Unmeasured. Debt: `nowindow-ctrl-c-orphans`.
- (d) The scan does not read `os.system` or `os.popen`, and product code has none today. Debt: `nowindow-scan-misses-os-system`.
- (e) A clean run proves only the forms and files the module docstring names. It does not read `.sh`, `.cmd`, `.bat` or `.vbs` files, `& exe`, `[Diagnostics.Process]::Start`, a start built from joined pieces, or a Python subprocess start in a child repo (scope `child` reads Python only for PowerShell text). A start in such a form shows a window unseen.
- (f) A child that pins `@stable` takes a scan change at once. A wrong change to the scan reaches every child together.

Kind: process
Home: hooks/_nowindow.py
