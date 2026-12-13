# strip_redirections returns a plain str

`strip_redirections` (hooks/guard_core.py) drops the PowerShell or POSIX script type that `is_powershell` reads, so a backtick in a PowerShell refspec is kept when the function is handed the typed text directly. The hook verdicts read the same on main and on PR 4798. Decision: `guard-guards-mistakes-only`. Seen by the round 1 review of PR 4798, 2026-12-13.
