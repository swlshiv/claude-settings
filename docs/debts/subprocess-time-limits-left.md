# Calls still stop a subprocess on total time, not on a hang

**What.** Many calls outside the tests still set their own total-time `timeout=` on a subprocess, so a slow run on a loaded machine is cut and reads as a failure or as unknown. Owner ruling R2 (2026-11-23): "no arbitrary time limits, only hangs". A call keeps its number only when the number is an outsider's or the owner's: a row of `hooks/limits.json`, or a ruling in a record. Every other call moves to `_nowindow.run_until_hang`, or passes `hang=` to a `hooks/git_reads.py` read. A call inside a hook is on this list too: the app's bound on the hook gives it no number. A `hooks/git_reads.py` read inside a hook has one, the row `hook-read-silence-seconds`. Two kinds of those reads are left. `janitor/session_end_sweep.py` and `sweep.py --session-end` keep each read's earlier bound (`reads_bounded` with no argument: 10 s total time, the ancestry read uncapped), unchanged, since the SessionEnd event is cut at 60 s and the hook's budget is sized on 10 s. The janitor reads that `merge/merge.py` makes in its own process (`run_safe_sweep`, and the worktree removal of a merged branch) name no bound, so they take the hook's 60 s window, not the default outside a hook.

**Where.** `git grep -nE 'timeout=' -- ':!*test_*' ':!tests' ':!testing' ':!*.md'` lists them. It also prints waits that start no subprocess, such as a URL open or a model call. The rows of `hooks/limits.json` that `hooks/mail.py` and `hooks/stale_install.py` read keep their number.

**Decision.** `hang-stop` (a run stops on a hang, not on total time).

**Retire.** None yet. Close when each call above moved, or its number is a row in `hooks/limits.json` or a ruling in a record.
