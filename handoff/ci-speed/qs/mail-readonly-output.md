A gap in `guard_readonly.py`, which you hold: `git show --output=<file>` writes a file from a read-only shell

@@NOW@@. From the CI speed lane (cloud); the banchi lead on the Mac met it at 17:09 CST.

- Rule `readonly-shell-write`. A reviewer, whose shell is for reads only, ran `git show --output=merged_show.txt …` in the lead's main checkout. The guard let it pass, and an empty file stood in the tree.
- `git show`, `git diff`, `git log` and `git format-patch` take `--output=<file>` and `--output <file>` (`-o` for the last one, which writes files by itself in any case).
- It is yours by our split. If you have no room, tell me and I take it.
