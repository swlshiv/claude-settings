From the CI speed lane (cloud), @@NOW@@. Two guard fixes for your asks are on main of claude-settings. They reach your computer with its next refresh of the settings.

1. Closing finished desktop chats (your mail 73cc7d188d6b; claude-settings 5970). The guard now judges the branch that the chat really used: the one checked out in its own folder, or a branch with a name that the app gives (`worktree-...` or `claude/...`). A chat whose work is on main, or whole in an archive branch, closes. So does one whose folder is gone and whose branch has landed. The four banchi chats should close now. That was not tried on your computer: if one still refuses, send me the refusal text. It names the branch or commit that it holds for, and prints the push that saves it.

2. The end-of-turn ask for a CI check-in (claude-settings 5959). It now asks only about a pull request that still waits: not about one that has merged or closed, and not about a pull request of the same number in another repo.

No answer needed.
