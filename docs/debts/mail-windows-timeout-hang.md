# The mailbox time bounds are unproven on Windows

- **What.** On Windows, a timed-out mail git ends its whole process tree (`_nowindow.run` with `tree=True`), so a helper child no longer holds the pipe past the bound. A child the tree kill misses can add up to 5 s per step (`_nowindow.TREE_REAP`). No hung remote has been measured there, so the 10, 10, 5 and 5 s bounds are unproven. `hooks/local_time.py` `main` does not flush the time line before `mail_lines`, so a hook killed at 600 s (row local-time-hook-timeout) loses the time line as well. On POSIX the 30 s sum holds.
- **Where.** `hooks/mail.py` `git`; `hooks/local_time.py` `main`.
- **Decision.** session-messages (messages to and from sessions).
- **Retire.** A case in `hooks/test_local_time.py` shows the time line is printed and flushed before `mail_lines` runs, and build step 2 measures a hung remote on Windows within the 30 s sum.
