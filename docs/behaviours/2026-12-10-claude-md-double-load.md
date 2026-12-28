# CLAUDE.md loads twice in a claude-settings checkout, under two paths

## Claim

A session in a claude-settings checkout loads the root CLAUDE.md twice: once from the live pin that
`~/.claude/CLAUDE.md` imports, and once from the checkout. The two are different paths, so Claude
Code does not merge them. One file that is both discovered and imported under the same path loads
once.

## Claude Code version

2.1.352 (`claude --version`, 2026-12-28). The first observation, on 2026-12-10, was on 2.1.334.

## How measured

Measured on 2026-12-28 with `claude -p --model haiku --session-id <id>`. The list of loaded
instruction files was read from the run's own transcript: the `instructions` attachment, which
names each file and its length. No model answer was used.

1. Same path, found twice: a folder `proj` with `CLAUDE.md` (marker line A) and `proj/sub/CLAUDE.md`
   (marker line B plus `@../CLAUDE.md`). Run from `proj/sub`.
2. Two paths, same text: run from a claude-settings worktree.

The folders must sit outside a session scratchpad: Claude Code does not load a CLAUDE.md there (see
entry `2026-12-10-claude-p-probe-memory`).

## Result

- measured: case 1 lists `proj/CLAUDE.md` once and `proj/sub/CLAUDE.md` once. The request sent to
  the model holds marker A once.
- measured: case 2 lists `claude-settings-live/CLAUDE.md` (User, 18,946 characters) and the
  worktree's `CLAUDE.md` (Project, 18,946 characters). Both load.
- measured: on 2026-12-10 the two copies differed at one rule line, because the checkout was ahead
  of the pin. They are equal when the checkout matches the pin.
- docs silent: whether two paths with equal text are merged. Measured: they are not.

## Unknown

- Which copy the model follows when the two differ. Untested.
- Whether the desktop app loads the same list as `claude -p`. This session's own context, in the
  desktop app on 2026-12-28, listed both paths too (read from its loaded instructions).

## Home

The fix, a `claudeMdExcludes` entry in this repo's project settings, is not built. Entry
`2026-12-10-claude-md-excludes` holds what the setting does.
