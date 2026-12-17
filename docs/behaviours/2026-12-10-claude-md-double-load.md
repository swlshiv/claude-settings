# CLAUDE.md can load twice, once imported and once discovered

## Claim

A session can load the same CLAUDE.md twice, once through an import and once through discovery,
and the two copies can differ.

## Claude Code version

2.1.334 (`claude --version` on the same machine). The desktop app has its own version. That
version is unknown.

## How measured

Observed on 2026-12-10 in a claude-settings lane session, from that session's loaded context. The
loaded context listed the root CLAUDE.md twice. One copy came through the user-level
`~/.claude/CLAUDE.md`, which imports a live pin of the file. The other came from the session's own
checkout. The two copies differed at one rule line, rule `building-guard-needs-mistake-or-grant` (a guard
needs an incident behind it).

The exact steps and the surface that ran the session were not recorded. So this is one
observation, not a repeatable measure.

The docs were read on 2026-12-10 at code.claude.com/docs/en/memory.md.

## Result

- docs say: all discovered CLAUDE.md files are concatenated into context, and imports are
  expanded into context.
- docs say: an AGENTS.md already loaded is skipped when imported or symlinked.
- docs silent: whether a CLAUDE.md gets that same skip.
- docs silent: whether a file that is both imported and discovered loads once or twice.
- measured (one observation, not a repeatable measure): the lane session's loaded context listed
  the root CLAUDE.md twice, once through the import and once from the checkout, and the two copies
  differed at one rule line, rule `building-guard-needs-mistake-or-grant`.

## Unknown

- Whether the double load repeats. One observation so far. Untested.
- Which copy of the differing line the model follows, or whether it reads both. Untested.
- Whether the double load happens in the terminal, in the desktop app, or in both. Untested.
- Whether it happens in other repos, or with a pin set up another way. Untested.
- Whether the copies still differ after the pin is updated. Untested.

## Home

None yet. No decision or record cites this entry as of 2026-12-10.
