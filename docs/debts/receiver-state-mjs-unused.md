# The session-board receiver reader has no caller

- **What.** `receiver-state.mjs` was read only by the SendMessage busy judge, which is off. Nothing calls it now. A test names its path as a real file, so it cannot be deleted without changing that test.
- **Where.** `mods/session-board/hooks/receiver-state.mjs`, and `lint/test_no_window_spawn.py` (`test_product_kinds`, `RepoScan.test_product_files_start_no_console_window`).
- **Decision.** `haiku-prompt-hooks` (the SendMessage wording judge; the busy judge is retired).
- **Retire.** A test-author re-points the two cases to another product file, the file is deleted, and `lint/check_no_window_spawn.py` passes.
