# claudeMdExcludes also stops an @import of the excluded file

## Claim

A CLAUDE.md that `claudeMdExcludes` matches is not loaded, whether Claude Code finds it by walking up
the folders or through an `@import` from another CLAUDE.md.

## Claude Code version

2.1.352 (`claude --version`, 2026-12-28).

## How measured

Measured on 2026-12-28 with `claude -p --model haiku`, under the owner's yes to probe this (owner,
2026-12-28 13:04 CST). The loaded files were read from the run's own transcript, the `instructions`
attachment, and the request sent to the model. No model answer was used.

1. A folder `projB` with `CLAUDE.md` (marker line A), and `projB/sub/CLAUDE.md` (marker line B
   plus `@../CLAUDE.md`).
2. `projB/sub/.claude/settings.json`: `{"claudeMdExcludes":["**/projB/CLAUDE.md"]}`. The project
   settings are read from the folder the run starts in, so the file goes there, not in `projB`.
3. Run from `projB/sub`.

## Result

- measured: the `instructions` attachment lists only `projB/sub/CLAUDE.md`. The request sent to
  the model holds marker B once and marker A zero times. So the import of the excluded file did
  not load it.
- measured: a pattern with forward slashes and `**` matched a Windows path
  (`C:\Users\...\projB\CLAUDE.md`).
- measured: a `claudeMdExcludes` in a parent folder's `.claude/settings.json` was not read when the
  run started in a child folder that is not a git repo.
- docs say: it takes glob patterns or absolute paths, at the user, project, local and managed
  layers, and cannot exclude a managed CLAUDE.md.

## Unknown

- Backslash patterns and drive-letter absolute paths. Untested.
- Whether the parent-folder settings are read when the folders are one git repo. Untested.

## Home

Entry `2026-12-10-claude-md-double-load` (the double load in claude-settings checkouts).
