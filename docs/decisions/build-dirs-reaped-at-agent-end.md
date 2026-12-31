# Build folders are reaped at agent end

## The ruling

Owner, 2026-10-11: the agent-end reap also deletes build folders. The low-disk build guard is deferred to debt
`build-disk-guard`.

`janitor/agent_end_reap.py` (SubagentStop) deletes build folders: `native/build`, `.build`, `DerivedData`, and each name in the
`buildDirs` list of `.claude/janitor.json`. The three defaults always apply. `buildDirs` adds names and cannot remove a default.

Build folders follow the worktree's 30-minute idle clock. When an agent ends, its own tree keeps its build
folders, because a finished agent is often resumed there and would rebuild from nothing. A later agent end reaps them. The reap
deletes a folder only when each check gives a confirmed yes. Any read that cannot tell means keep.

1. The tree is another agent's worktree (`agent-*` or `wf_<run>-<n>`, decision `when-a-worktree-may-be-removed`), not the ending agent's own tree and not a primary checkout.
2. The tree is idle 30 minutes or more (`sweep.worktree_idle_seconds`, read before any `git status`). Its newest dirty or
   untracked file is also idle that long (`edit_idle`), because the admin-file clock misses edits not yet staged or committed. A deleted file counts by the own
   mtime of its nearest existing parent folder. `git status -z --untracked-files=normal` lists the paths, so a repository's
   `status.showUntrackedFiles` cannot hide new files. Build folders and trash names do not count. An unreadable read, or a walk the
   deadline cut short, keeps.
3. The tree holds no lock other than a Claude agent lock (`sweep.AGENT_LOCK_RE`). A person's lock, an empty reason or unknown
   text keeps. An agent lock does not keep, live or stale: the live host holds one on every agent tree all session, so it says
   nothing about activity. If an agent lock kept build folders, every build folder would stay until the session ends. That is the disk-full failure this record
   exists to prevent. An agent lock does not keep build folders (owner, 2026-10-28, the owner's waiting-page
   item 35 a): the harness holds a lock on every agent tree all session.
4. No live session has a cwd inside the tree (`git_reads.worktree_live_session`).
5. No process has a cwd anywhere in the tree. This is read again after the edit read and just before the pass, so a build started during the hook keeps. The
   reap stops no process there. A build runs from the worktree root and writes
   into the folder, so a cwd check on the folder alone could delete live builds (likely risk, 2026-10-27).
6. The reap never follows a link. A link named as a build folder is kept.

- The worktree stage runs the build pass on each tree it keeps (dirty, unpushed, and so on). A tree it removes whole needs no pass.
- The pass shares the stage's deadline. The hook sets none: `janitor/agent_end_reap.py` `handle` passes `math.inf` to `reap_worktrees`, which passes its deadline to `reap_build_dirs` as `stop_at`. So the stage ends when its queue is done (decision `hang-stop`). A caller that sets a deadline keeps the folders of a tree the deadline does not reach.
- Each tree's row in the payload log carries `buildDirs` (folders renamed) or `buildDirsKept` (why not).
- Delete in two steps. The reap renames each proven folder to a sibling trash name in the same worktree. Then a detached child
  deletes the trash, and the hook does not wait. Trash that a child left behind follows the same checks: a later reap or the janitor deletes it.
- A name with `/` matches one path under the worktree root. A bare name matches at any depth under the worktree, and the search
  does not cross a link.
- A `buildDirs` value that is not a list of strings deletes nothing, defaults included. `sweep.read_optout` is the one reader of
  `.claude/janitor.json`.
- Windows deletes the same as macOS and Linux (owner, 2026-10-12). `sweep.is_link` is the one link test.
- The build-folder scan has no bound of its own. `reap_build_dirs` gives `sweep.scan_worktree` no bound but `stop_at`. `build_keep` passes its deadline to `edit_idle`, which returns None when `_newest_under` raises on the deadline, and `build_keep` keeps a tree on None (`janitor/agent_end_reap.py`). The app's own limit for SubagentStop applies: `settings.json` gives the SubagentStop entry that runs `janitor/agent_end_reap.py` no `timeout` field, so row `command-hook-timeout` (600 s, the app's command-hook limit) applies, as decision `hang-stop` says for an entry with no field.
- The sweep deletes leftover trash only in registered, non-primary worktrees directly under `.claude/worktrees`.

Reason: native agents built the iOS app in their own worktrees. The disk filled and `native-check` failed with ENOSPC. The daily
janitor skips registered worktrees, so this reap is the only tier that frees their build folders. Governing records: `agent-end-reap-stops-leftovers` (the process reap; its checks apply here, and the app's own limit for SubagentStop applies),
`janitor-one-machine-wide-sweep` (its `huskNames` key covers unregistered folders only, so it is not reused),
`sweep-stops-proven-orphans`.

Kind: process
Home: janitor/agent_end_reap.py
