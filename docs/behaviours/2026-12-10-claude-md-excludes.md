# claudeMdExcludes: docs read, not tested

## Claim

`claudeMdExcludes` matches CLAUDE.md paths by pattern, but whether it also stops an `@import` of
an excluded file, and how it matches Windows paths, is untested.

## Claude Code version

None. No run was made. The docs were read on 2026-12-10.

## How measured

Docs read on 2026-12-10 at code.claude.com/docs/en/settings-reference and
code.claude.com/docs/en/memory.md. No command was run.

## Result

- docs say: `claudeMdExcludes` takes glob patterns or absolute paths, matched against absolute
  file paths.
- docs say: it works at the user, project, local and managed layers.
- docs say: it cannot exclude a managed CLAUDE.md file.
- docs silent: whether it stops an `@import` of an excluded file.
- docs silent: the Windows path form it accepts.

## Unknown

- Whether an `@import` of an excluded file still loads. Untested.
- Which Windows path forms match: drive letters, forward slashes, backslashes. Untested.
- Any measured behaviour at all. No run has been made.

## Home

None yet.
