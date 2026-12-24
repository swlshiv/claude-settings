# A refused background command reads as exit 0 when an echo ends the call

**What.** A background call that ends in `; echo "exit $?"` reports exit 0 to the app, because the `echo` is the last command. The notice then says that the call completed. A refused `merge <pr> --review-record --post` on two pull requests read as posted for that reason. Both were posted again after a read of the output (08:43 CST Dec 24, 2026).

**Where.** Any Bash call with `run_in_background` that ends in `; echo ...` or `; true` after a command whose exit matters. Rule `pipe-hides-git-failure` in `hooks/guard.py` stops the same loss for a git write in a pipe. It does not read this shape.

**Decision.** `pipe-hides-git-failure` (a pipe hides the exit status of a git write).

**Retire.** Not built. It closes when a guard refuses a background call that ends in `; echo` or `; true` after a merge-tool call or a git write, or when the refusal reaches the session by another route. No runnable test file exists yet.

Seen: 2026-12-24 x1
