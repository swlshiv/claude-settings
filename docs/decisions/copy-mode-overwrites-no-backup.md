# Copy mode overwrites and keeps no backup

## The ruling

Owner: in copy mode, an installer overwrites its own old copy and keeps no backup. Exception, `settings.json`: it is a regular file the local install writes in place, never a link (owner go 02:05 CST Dec 4, fb-0205-1). A repeat install backs the file up to a new `settings.json.bak.<time>.<pid>` only when its content differs from both the source and the hash of what the last install wrote (`state/settings-last-write.sha256` under the config dir), and removes each older backup of that form. Only the newest stays. An unedited copy is overwritten with no backup. A link an older install left is removed with no backup, and the write never goes through it.

- The first local install keeps the person's own file as `settings.json.orig`. It is never removed.
- A backup from an older installer, named `settings.json.bak.<time>` with no pid, stays.
- If the backup fails, the install stops before it replaces settings.json or removes an older backup.

Skill backups: a skill backup never lands in `skills/` or any folder Claude Code scans. It goes to `backups/skills/<name>.<time>` under the config dir. Older `skills/<name>.bak.*` folders are moved there, never deleted. A cloud run links each skill through its generation (`install-hooks-whole`). An older cloud run left a skill as a real copy. The link replaces it once. A copy that matches the tree hash recorded in `backups/skill-copies/`, or the source, goes with no backup. Any other copy is backed up. The hash covers file names and contents only, and leaves out `__pycache__` folders and `*.pyc` files (`install-hooks-whole`), so a mode, empty-folder, symlink-only or runtime-file change is replaced with no backup. The move takes only folders named `<name>.bak.<14 digits>`.

Why no backup: Git Bash `ln -s` makes a copy, so each install backed up the last copy. The `.bak` entries piled up and loaded as duplicate skills.

Why the exception: each merge runs the install. A tool that edits `settings.json` would lose its edit at the next merge, so an edited file is backed up first. A running session re-reads an in-place edit within seconds but never a swapped link (measured on both platforms, n=1; owner go 02:05 CST Dec 4, fb-0205-1), so the file is written in place.

Known cost: a hand edit to any other installed copy under `~/.claude` is lost at the next install.

Kind: process
Home: install.sh
Home: install.ps1
