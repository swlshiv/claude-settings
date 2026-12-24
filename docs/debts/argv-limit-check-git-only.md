# The argument-list check reads direct git calls only

- **What.** `lint/check_git_arg_lists.py` refuses a spread or concatenated list in a direct git `log` or `rev-list` call in `hooks`, `lint`, `merge`, `janitor` and `bin`. It reads no other command, so a call such as `node -e <big json>` or a `subprocess` call that spreads a list of files can still pass the Windows 32,767-character command-line limit. It reads no code under `actions/` or `.github/scripts/`, and no list built before the call and passed on in a variable. `hooks/test_limits.py` `copy_reads` was one such case, found by a test failing, not by the check.
- **Where.** `lint/check_git_arg_lists.py` (the verbs and the folders it reads).
- **Decision.** `shared-savings-every-surface` (rulings 1b, the helper, and 1c, the check).
- **Closed already.** The measured risk, the `ruff` and `shellcheck` file lists in `actions/code-check/code_check.py` (717 paths, 21,812 characters), is cut into chunks through `hooks/cmdline_chunks.py`. The check also reads the extensionless Python scripts in `bin/`.
- **Still unread.** Non-git `subprocess` calls, lists built before the call and passed on, test files, `.github/scripts/` and `mods/`. A plan and a refuter (2026-12-22) found no measured failure there. They estimated a wider git read at about 40 more `# bounded:` comments (2 exist today, in `lint/check_red_run.py` and `lint/check_silent_undo.py`); the 40 is unmeasured.
- **Retire.** A failure appears in one of those places, and the fix adds its read; or the process-start helper `hooks/_nowindow.py` counts a command line over the limit and the check reads it.

Seen: 2026-12-22 x1
