# A bare "bash" on Windows can resolve to the WSL stub, not Git Bash

## The ruling

Python code on Windows finds `bash` and `gh` by full path before it starts either, through `resolve_program()`. A bare name reaches `subprocess.run` only as the last resort, when PATH holds no such program (so the start fails and names it), or in a file that cannot load the helper (see the last bullet).

- Why: `C:\Windows\System32` sits ahead of Git's `bin` on PATH and carries its own `bash.exe`, a WSL launcher. It mounts drives at `/mnt/c`, not `/c`, so a path built for Git Bash never resolves. A command then runs against a file that is not there. `shell: bash` steps in `checks.yml` do not hit this, because GitHub Actions resolves that word to Git Bash.
- The Git Bash lookup has one home, `find_git_bash()` in `hooks/git_bash.py`. On Windows it tries `%ProgramFiles%\Git\bin\bash.exe`, then the x86 and W6432 copies, then `bin\bash.exe` beside the folder that holds `git`, then a PATH scan that skips `%SystemRoot%\System32`. It never returns the WSL launcher. Off Windows it is PATH's bash.
- Callers: `resolve_program()` in `hooks/_nowindow.py` (merge's `resolve_program()` calls it for `sh()`, `block()` and `after_merge()`, and `lint/report_guard.py` for its `gh api` reads), `bin/ci-job` (each bash and sh step), `bin/ste-changed`, and `hooks/test_config_watch.py`. With no Git Bash, a ci-job step is unknown and names it. `resolve_program("bash")` returns `%ProgramFiles%\Git\bin\bash.exe`, a path that holds no file, so the start fails and names it. It never returns the launcher.
- The "python3 -c writes the path" case passes the path through `to_python_literal_path`, which turns it to forward slashes. A native Windows path crosses bash's backslash rule and then Python's string-escape rule, and `\U` from `\Users` raises a SyntaxError.
- Every non-test Python start of `gh` goes through `resolve_program("gh")`: `hooks/stall_watch.py` (with a pass-through stub when the helper is missing, so a hook never dies), `lint/check_debt_retire.py`, `lint/children.py`, `skills/project-ops/scripts/protect.py`, `skills/waiting-page/stale_pages.py` (the program is `WAITING_PAGE_GH`, default `gh`), `.github/scripts/cancel_closed_pr_runs.py` (falls back to the bare name if the helper is missing), `lint/report_guard.py`. `merge/merge.py` sends its gh calls through `sh()`, which resolves them. `bin/` has none. `hooks/test_nowindow.py` `GhStartsResolve` scans the repo's non-test Python for a bare `gh` start and fails on one.
- One exception: `actions/ci-alarm/clear_rule.py` runs on a CI runner with no checkout, so it cannot load `hooks/_nowindow.py`. It uses `shutil.which("gh") or "gh"`, which finds the full path and falls back to the bare name when PATH has none. `bash` was not checked for bare starts.

Kind: process
Home: hooks/git_bash.py
