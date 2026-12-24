# A hook module that the stall watcher loads can gain a load-time import of shared_names and break it

- **What.** `hooks/stall_watch.py` imports `hooks/own_session.py` with no guard, and must run with `shared_names.py` missing or stale (`hooks/test_stall_watch_stop.py`, the two cases on a missing and a stale `shared_names.py`). Slice 2 of the step lease readers gave `own_session.py` a load-time `from shared_names import ...`; the draft run and every local run of other test files passed, and only the merge group's full suite failed (the stall-watch cases and four guard mutation shards on a red clean layout). A change to a module the stall watcher loads is not tied to that test file when it is touched.
- **Where.** `hooks/own_session.py` and any module that `hooks/stall_watch.py` imports with no guard.
- **Decision.** `stall-watch`: if the shared names module fails to load, the check prints nothing.
- **Retire.** A check that runs `hooks/test_stall_watch_stop.py` whenever a module that `hooks/stall_watch.py` imports changes, in the draft run, so the failure shows before the merge queue.

Seen: 2026-12-20 x1
