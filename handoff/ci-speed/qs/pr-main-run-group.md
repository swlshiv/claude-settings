When the merge queue pushes several pull requests to main at once, main's run starts on the last of them. The others had no run of their own, so `merge N --confirm` and the merge watch read "unknown": 13 of 46 merges on Dec 24. The verdict also read one workflow of the push only, so a red `checks` could read green when another workflow's run was the one judged (3 of the 34 newest pushes).

- **A merge that shares its push reads that push's verdict.** The first push run that holds the commit is found with one compare read. The line names that run, and says that it is not the commit's own.
- **Every workflow of the push is judged, and the worst one decides.** The line names the run that decided. When another run of the push still goes, the line says so.
- **A covered green wakes the session that merged**, as the owner's ruling of Dec 19, 2026 asks for a green main run.
- **No single pull request is blamed for a push that held several.** Each is named as a candidate, and no revert is offered.
- **The merge watch waits for main's push run.** A merge commit always lists its own merge queue run, and that finished run ended the wait before main's run had started.
- **A revert line counts only when it reverts a commit that main held before the push**, so a lane that reverted its own work does not read as a revert of main.

Cost: one compare read more for a commit with no push run of its own, one more for a new break, and one jobs read for each workflow of the push. No file, process or timer is added.

Not covered: a revert inside the same push that broke main (note `revert-inside-own-push-unread`).

Rules checked: ci-wait-reads-run-status — no change
Rules checked: no-merge-onto-red-main — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
