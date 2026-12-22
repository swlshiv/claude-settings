# The argument-list check reads direct git calls only

- **What.** `lint/check_git_arg_lists.py` refuses a spread or concatenated list in a direct git `log` or `rev-list` call in `hooks`, `lint`, `merge`, `janitor` and `bin`. It reads no other command, so a call such as `node -e <big json>` or a `subprocess` call that spreads a list of files can still pass the Windows 32,767-character command-line limit. It reads no code under `actions/` or `.github/scripts/`, and no list built before the call and passed on in a variable. `hooks/test_limits.py` `copy_reads` was one such case, found by a test failing, not by the check.
- **Where.** `lint/check_git_arg_lists.py` (the verbs and the folders it reads).
- **Decision.** `shared-savings-every-surface` (rulings 1b, the helper, and 1c, the check).
- **Retire.** The check also reads non-git `subprocess` calls that spread or concatenate a list, or a debt record names why a wider read costs more than the failures it would stop.

Seen: 2026-12-22 x1
