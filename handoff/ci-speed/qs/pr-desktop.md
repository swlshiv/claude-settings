A finished desktop chat could not be closed. The guard that protects unsaved work looked for a branch with the chat's label, and the app gives the branch another name (`worktree-…` or `claude/…`), or has already deleted the folder. Four finished banchi chats stayed open for that reason.

- **It now judges the branch the chat really used:** the one checked out in the chat's own folder, or the branches with the names that the app gives.
- **A chat whose work has landed on main, or stands whole in an archive branch, closes.** So does one whose folder is gone and whose branch has landed.
- **Unsaved work still stops the close.** Each refusal now names the stranded branch or commit, and prints the push that saves it, to run in that chat's own clone.
- **When git cannot be read, it stays refused** and says so.

**Limits, in decision session-tiers:** a third branch, neither checked out in the folder now nor named as the app names them, is not judged.

**Cost:** one git start in the common case, at most four, and one look at origin only when an archive copy must be compared. No file is written.

**Tests:** the guard family passes, 415 of 415, with 28 cases for this. Eight planted faults each turn a case red. The four real banchi records on the Mac were not tried here.

Rules checked: session-tiers — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
