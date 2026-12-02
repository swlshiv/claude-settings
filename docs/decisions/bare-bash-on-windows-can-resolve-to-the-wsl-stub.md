# A bare "bash" on Windows can resolve to the WSL stub, not Git Bash

## The ruling

Python code on Windows never hands `subprocess.run` a bare `"bash"` or `"gh"`. It resolves the program by its full path.

- Why: `C:\Windows\System32` sits ahead of Git's `bin` on PATH and carries its own `bash.exe`, a WSL launcher. It mounts drives at `/mnt/c`, not `/c`, so a path built for Git Bash never resolves. A command then runs against a file that is not there. `shell: bash` steps in `checks.yml` do not hit this, because GitHub Actions resolves that word to Git Bash.
- The Git Bash lookup has one home, `find_git_bash()` in `hooks/git_bash.py`. On Windows it tries `%ProgramFiles%\Git\bin\bash.exe`, then the x86 and W6432 copies, then `bin\bash.exe` beside the folder that holds `git`, then a PATH scan that skips `%SystemRoot%\System32`. It never returns the WSL launcher. Off Windows it is PATH's bash.
- Callers: `resolve_program()` in `hooks/_nowindow.py` (merge's `resolve_program()` calls it for `sh()`, `block()` and `after_merge()`, and `lint/report_guard.py` for its `gh api` reads), `bin/ci-job` (each bash and sh step), `bin/ste-changed`, `hooks/test_config_watch.py`, and `lint/test_cheap_lints.py` (the two tests import `to_python_literal_path` from the same file). With no Git Bash, a ci-job step is unknown and names it. `resolve_program("bash")` returns `%ProgramFiles%\Git\bin\bash.exe`, a path that holds no file, so the start fails and names it. It never returns the launcher.
- A test that puts a native path into a `python3 -c "..."` step under bash passes the path through `to_python_literal_path` (one definition, in `hooks/git_bash.py`, beside `find_git_bash()`), which turns it to forward slashes. Both `hooks/test_config_watch.py` (its "python3 -c writes the path" case) and `lint/test_cheap_lints.py` (the probe workflow's `probe.log` path) import it. A native Windows path crosses bash's backslash rule and then Python's string-escape rule, and `\U` from `\Users` raises a SyntaxError.
- Scripts already shell out with a bare `"gh"` outside these homes, listed under Known gaps. A new one carries the same risk and fails silently.
- Known gaps, checked 2026-12-02 (`gh` only; `bash` not checked). A bare `"gh"` in non-test Python that reaches a subprocess: `hooks/stall_watch.py:1496`, `lint/check_debt_retire.py:177`, `lint/children.py:109`, `skills/project-ops/scripts/protect.py:38`, `skills/waiting-page/stale_pages.py:613` (the program is `WAITING_PAGE_GH`, default a bare `gh`), `.github/scripts/cancel_closed_pr_runs.py:154`, and `actions/ci-alarm/clear_rule.py:573` (a stdlib-only script; its comment says it cannot load `hooks/_nowindow.py`). `lint/report_guard.py` and `merge/merge.py` have none: `merge/merge.py` sends its gh calls through `sh()`, which resolves them. `bin/` has none.

Kind: process
Home: hooks/git_bash.py
