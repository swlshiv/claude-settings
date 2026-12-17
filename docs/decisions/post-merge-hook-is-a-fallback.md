# No installer writes a post-merge hook

## The ruling

owner, 2026-12-15 11:12 CST: no installer writes a git post-merge hook. install.sh is the one installer on every platform (decision `install-sh-stays-off-windows`).

Session pick, 2026-12-15 18:18 CST (decision `install-sh-stays-off-windows`, pick 3): the thin start of install.ps1 (`Remove-ThinPostMergeHook`) removes a post-merge hook it finds in the clone when the hook carries the marker line `# claude-settings post-merge hook`. A hook without the marker is the person's own and stays, byte for byte. A delete that fails prints a WARN line and the run goes on.

Why: a hook written on 2026-10-15, when symlinks failed, ran after merges on 2026-10-21 and copied `bin/rm` into `~/.claude/bin`, a file that must not exist on Windows. Protected by the `hook4` and `hook5` cases in `install-thin-start.test.ps1`.

## Limits

- A marked hook in a clone that install.ps1 never runs against stays until a run there.
- The old PowerShell body of install.ps1 still holds the code that wrote the hook. The thin start never reaches it, and migration step 5 deletes it.

Kind: build
Plan: docs/decisions/post-merge-hook-is-a-fallback.md#the-ruling (windows)
Home: install.ps1
