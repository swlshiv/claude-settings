# A CLAUDE.md in a session scratchpad is not loaded

## Claim

Claude Code does not load a CLAUDE.md that sits in a session's scratchpad folder, or in any folder
laid out like one. That is why the probes of 2026-12-10, run in a scratch folder under the Windows
temp folder, saw no marker line.

## Claude Code version

2.1.352 (`claude --version`, 2026-12-28). The 2026-12-10 probes ran on 2.1.334.

## How measured

Measured on 2026-12-28 with `claude -p --model haiku --debug-file <log>`, run from a folder inside
this session's scratchpad (`%TEMP%\claude\s\<id>\scratchpad\...`). The debug log was read; no model
answer was used.

## Result

- measured: the debug log printed, for each CLAUDE.md in the scratchpad tree, `[CLAUDE.md] not
  loading <path>: it, or what it links to, is in a session's scratchpad, a folder laid out like one
  (claude/<project>/...`.
- measured: the same files copied to a folder under the home folder loaded (entry
  `2026-12-10-claude-md-double-load`).
- measured: the debug log does not list the CLAUDE.md files that do load. The run's transcript does,
  in its `instructions` attachment.
- docs silent: the scratchpad skip.

## Unknown

- Which folder layouts count as "laid out like" a scratchpad. Only the session scratchpad was tested.

## Home

Entries `2026-12-10-claude-md-double-load` and `2026-12-10-claude-md-excludes` use the probe method
this entry fixes.
