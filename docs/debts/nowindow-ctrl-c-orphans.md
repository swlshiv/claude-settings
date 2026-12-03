# Ctrl-C under verdict may orphan grandchildren

- **What.** With CREATE_NO_WINDOW the child gets its own hidden console, so Ctrl-C may not reach grandchildren. Unmeasured. The kill path no longer depends on it: on Windows `kill_tree` now runs `taskkill_tree` on the child while it is alive (`hooks/_nowindow.py` line 249), so verdict's Ctrl-C path (the two `kill_tree` calls at `bin/verdict` lines 302 and 305) ends the child's tree by pid. What stays open is a grandchild whose parent had already ended (debt `win-orphans-dead-parent`), and whether Ctrl-C itself reaches a grandchild before the kill, which no longer matters for the kill.
- **Where.** bin/verdict, its kill path; `hooks/_nowindow.py` `kill_tree`.
- **Decision.** `spawns-use-no-window` (helper programs start with no window).
- **Retire.** Closes when a verdict run on Windows that starts grandchildren, cut by Ctrl-C, leaves none alive. The tree-kill case in `lint/test_verdict.py` class `WindowsTreeKill` proves `kill_tree` alone; no case sends Ctrl-C to verdict. Until one does, the survivors of a dead middle process fall under `win-orphans-dead-parent`.
