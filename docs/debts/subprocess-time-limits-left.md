# Calls still stop a subprocess on total time, not on a hang

**What.** Many calls outside the tests still set their own total-time `timeout=` on a subprocess, so a slow run on a loaded machine is cut and reads as a failure or as unknown. Owner ruling R2 (2026-11-23): "no arbitrary time limits, only hangs". A call keeps its number only when the number is an outsider's or the owner's: a row of `hooks/limits.json`, or a ruling in a record. Every other call moves to `_nowindow.run_until_hang`, or passes `hang=` to a `hooks/git_reads.py` read. A call inside a hook is on this list too: no ruling gives it a number because the app also bounds the hook.

**Where.** `git grep -nE 'timeout=' -- ':!*test_*' ':!tests' ':!testing' ':!*.md'` lists them. It also prints waits that start no subprocess, such as a URL open or a model call. The rows of `hooks/limits.json` that `hooks/mail.py` and `hooks/stale_install.py` read keep their number.

**Decision.** `hang-stop` (a run stops on a hang, not on total time).

**Retire.** None yet. Close when each call above moved, or its number is a row in `hooks/limits.json` or a ruling in a record.
