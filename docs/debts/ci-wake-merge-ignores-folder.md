# The watcher reads a merge in the wrong repo

**What.** `ci_wake.merge_calls` keeps only the number of a `merge <N> --confirm` call and drops its `-C <folder>`. The
watch then reads pull request N of the call's own repo. On 2026-12-24, `merge 97 -C "$D" --confirm`, for a clone of
swlshiv/joyous, read an old pull request 97 of swlshiv/claude-settings and woke the session twice with "main run
5d6b54006: unknown". The same gap can report one repo's red or green as another's. `merge_ready_calls` reads `-C` for
`--ready`, but a value it cannot read, such as a shell variable, falls back to the call's own folder too.

**Where.** `hooks/ci_wake.py`, `merge_calls`, `work_merge` and `merge_ready_calls`.

**Decision.** ci-wait-reads-run-status (CI waits read the run status).

**Retire.** `merge_calls` gives the folder beside the number, and the watch reads there. When `-C` holds a value that is
no folder, the hook says so and watches nothing. New cases in `hooks/test_ci_wake.py` show both, for `--confirm` and
`--ready`.

Seen: 2026-12-24 x1
