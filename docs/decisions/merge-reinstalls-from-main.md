# Each merge reinstalls from the main checkout

## The ruling

1. The links in `~/.claude` point at one pinned checkout. It is a worktree of the clone. It holds main's commit on a detached HEAD,
   and no branch. No lane, review or merge work runs in it. The frozen-path guard refuses a file write or a shell write (redirect,
   `tee`, `sed -i`, `cp`, `mv`, `rm`) into the pin and into the stamped worktree the pin link points at. In any locked pin it also refuses the
   git verbs that `pin_hit` reads, such as `commit`, `switch`, `reset` and `add`. Other verbs pass, for example `stage`, `bisect`,
   `update-ref`, `symbolic-ref`, `submodule` and `sparse-checkout`, and it cannot see a path a script builds in a variable.
   After a `cd` into the pin, other commands that change files (such as `dd`, `touch`, `rsync`, `perl -pi`, `sort -o`, `unlink` and
   inline `python3 -c`) still pass on some files of the pin, such as CLAUDE.md and `bin/merge`. These are files that no name an override opens links to.
   owner, 2026-12-30 16:52 CST: the guard is not widened to refuse those commands.
   `merge/install_from_main.sh` runs inside the merge tool, not as an agent tool call, so that refusal does not touch it.
2. This repo's `merge.afterMerge` runs `merge/install_from_main.sh` after each merge. The script moves the pinned checkout to
   origin's `stable` commit, which follows each green push run of main (decision `stable-branch`, the stable branch follows each
   green push run of main), then runs the install from it. With no `origin/stable`, or with `CLAUDE_SETTINGS_REF=main`, it moves the
   pin to local `main` (decision `stable-fallback-warn`, the fallback warns). Local `main` still fast-forwards to origin's `main`. It never installs from the checkout that
   ran the merge, because that is often a temporary worktree.
3. The move never exposes a mix (owner ruling 2026-10-15). The new main is checked out in a fresh worktree `<clone>-live-<commit>`, and `<clone>-live` becomes a link to it by one rename. An old worktree stays while a process that started from it is alive. The next move after that process ends removes the worktree. The reason for the wait is that a tool fixes its folder when it starts and can wait for hours in a queue. A process holds a worktree when its command names that folder. A command that names `<clone>-live/`, or a `bin`, `hooks`, `janitor`, `lint` or `skills` folder of the config dir, holds the worktree that was live when it started, listed in `state/pin-holds` of the config dir. With no `ps` list, a move removes nothing. On Windows, Git Bash `ps` sees no native process, so only the newest two worktrees stay there. Without link rights the pin is switched in place. The script takes the install lock the installers take (`install-hooks-whole`), reads main's commit only once it holds the lock, and holds the lock through the install. Cost of the held worktrees, not pinned by a test: at most two `ps` lists and two small writes per move, nothing per tool call, and their disk.
4. Only that script moves the pinned checkout. A branch switch in any other checkout changes no live setting.
5. The install makes the pinned checkout when it is missing. Where the OS refuses symlinks, the install copies instead.
6. When the step cannot move or install, it fails loudly. It prints one line that says the install did not run and names what to
   do. It exits non-zero, so the merge tool reports FAILED. The merge stays. A merge run from a worktree made before this
   change cannot find the script, so the tool reports FAILED. The installer fetches origin's main and fast-forwards local main to
   it (owner ruling 2026-11-11 14:19 CST: 'the installer fetches and uses origin's main'). A local main that holds commits origin
   lacks, including unrelated history, is refused: one 'install not run' stderr line, exit 1, nothing installs, the pin does not
   move. Only a failed or impossible fetch (offline, no origin remote) warns and installs local main, as before.
7. The app rewrites the linked `settings.json` when it saves a setting, and no session may write in the pin to clear that. When
   that file is the pin's only tracked change and parses as a JSON object (the target commit's copy too), the script saves the
   app's file as a new copy beside it, restores it, moves the pin, and prints one WARN line per top-level key that differs from the
   target commit (added, changed or removed; key order ignored). The key reaches main by PR. The first copy is `settings.json.bak`;
   a later save never overwrites one and takes `settings.json.bak.2`, `.3`. Each move carries every copy into the new pin tree
   before the old tree can be pruned, and a line names a copy's path only where the copy exists. Any other tracked change, a file
   that is not a JSON object or does not parse, or a copy that cannot be written, refuses as in item 6. The SessionStart hook says
   "behind stable by N commits" for a pin detached behind `origin/stable`, and names a `settings.json` change that is more than
   a key reorder (incident 2026-11-22: the app added `switchModelsOnFlag`).

Open: the SessionStart refresh lock carries no owner id, so a refresh child that outlives 10 minutes can
remove a newer start's lock (debt `refresh-lock-untested`).

Reason: a merge that adds a file must reach `~/.claude` with no hand install. Links to the clone itself would follow its
checked-out lane branch, so unreviewed hooks would go live.

Kind: build
Plan: docs/decisions/merge-reinstalls-from-main.md#the-ruling (all)
Home: merge/install_from_main.sh
