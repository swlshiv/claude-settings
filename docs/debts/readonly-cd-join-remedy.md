# A cd, then a semicolon, then a git write is a false alarm with a wrong remedy

**What.** Rule `readonly-shell-write` refuses a read-only agent's git write that follows a `cd` into a temp folder the same call made, when `;` or a newline sits between the `cd` and the write. Example: `mkdir -p T/new; cd T/new && git init -q; git commit --allow-empty -m x`. The `cd` succeeds, so the write runs in the throwaway folder. The refusal is a false alarm in a likely shape of normal work. Its text blames "a variable or a substitution" and says to name the folder literally, which the agent already did. The right remedy is to join the `cd` and the command with `&&`. Found in review. No incident in real work yet.

**Where.** `READONLY_GIT_REASON` and `_git_move_hit` in `hooks/guard_readonly.py`. `_walk_dirs` in `hooks/guard_core.py` counts a `cd` into a folder that does not exist yet only when the same call makes that folder, and only when `&&` or a pipe joins the `cd` to the judged command. After `;` or a newline, the command could run in the shared checkout if the `cd` failed. The pin case in `tests/guard/s42841-readonly-shell-write.py` whose name holds "known false alarm" pins this shape. Also, `dir_the_call_names` in `hooks/guard_merge.py` re-walks the command for each git write. A reviewer measured 8.9 s for 80 `mkdir && git -C x commit` pairs, against 2.0 s for 80 commits with no `mkdir` (2026-12-24, one run). That shape is unlikely.

**Decision.** `readonly-agent-moves-no-checkout` (a read-only agent moves no other session's checkout).

**Retire.** Not built. It closes when the refusal for this shape tells the agent to join the `cd` and the command with `&&`, or when the guard allows the shape: the `cd` target is made by the same call, and every step before the write is joined, so that a failed `cd` stops the call. Either way, the pin case is re-pointed to the new result. No runnable test file exists yet.

Seen: 2026-12-24 x1
