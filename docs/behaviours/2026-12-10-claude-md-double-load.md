# CLAUDE.md can load twice, once imported and once discovered

## Claim

A session can load the same CLAUDE.md twice, once through an import and once through discovery,
and the two copies can differ.

## Claude Code version

2.1.334 (`claude --version` on the same machine). The desktop app has its own version. That
version is unknown.

## How measured

Measured on 2026-12-10 in a claude-settings lane session. The session loaded the root CLAUDE.md
twice. One copy came through the user-level `~/.claude/CLAUDE.md`, which imports a live pin of
the file. The other came from the session's own checkout. The two copies differed at one rule
line, rule `building-guard-needs-incident` (a guard needs an incident behind it).

The exact steps and the surface that ran the session were not recorded.

The docs were read on 2026-12-10 at code.claude.com/docs/en/memory.md.

## Result

- docs say: all discovered CLAUDE.md files are concatenated into context, and imports are
  expanded into context.
- docs say: the docs dedupe only an AGENTS.md.
- docs silent: whether a file that is both imported and discovered loads once or twice.
- measured: the lane session loaded the root CLAUDE.md twice, once through the import and once
  from the checkout.
- measured: the two copies differed at one rule line, rule `building-guard-needs-incident`.

## Unknown

- Which copy of the differing line the model follows, or whether it reads both. Untested.
- Whether the double load happens in the terminal, in the desktop app, or in both. Untested.
- Whether it happens in other repos, or with a pin set up another way. Untested.
- Whether the copies still differ after the pin is updated. Untested.

## Home

None yet. No decision or record cites this entry as of 2026-12-10.
