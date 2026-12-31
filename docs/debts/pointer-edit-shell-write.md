# A shell command edits the pointer checkout

- **What.** The rule: No session edits the checkout that the global rules point at (guard `pointer-edit`). A breach that passes today: a `python3` script sent through Bash rewrites a hook file there. Met on 2026-12-30: a session changed two live hooks and reversed them at once.
- **Where.** `hooks/guard.py`, rule `pointer-edit`, which reads Edit and Write.
- **Decision.** `pointer-edit`.
- **Retire.** The guard judges a shell write into the pointer checkout. A case shows the script red.
