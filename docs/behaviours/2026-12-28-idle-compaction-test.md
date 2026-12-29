# Idle compaction did not run on a desktop session idle for 69 minutes

## Claim

A desktop session with `idleCompaction` set to true in its local settings sat idle for 69 minutes.
When the next message reached it, the app resumed the session, and no compaction ran. Its context
was most likely under the docs' minimum size for idle compaction, so none was due.

## Claude Code version

2.1.358 (the `version` field in the test session's transcript).

## How measured

Measured on 2026-12-28 under the owner's go (owner, 2026-12-28 14:59 CST: "sure go test").

1. A side session in its own claude-settings worktree wrote `{"idleCompaction": true}` into
   `.claude/settings.local.json`. User settings keep it false.
2. It ended its turn at 15:12 CST and stayed idle.
3. At 16:19 CST another session sent it one message.
4. Its transcript was read record by record: compaction boundaries, the idle-compaction notice, and
   hook records. Its handoff and digest files were listed.

## Result

- measured: no `compact_boundary` record, and no "summary written while you were away" notice, at
  any point in the transcript.
- measured: the next record after the idle gap is a `SessionStart:resume` hook (22:20:57 UTC). The
  app resumed the session; it did not compact it.
- measured: no PreCompact, PostCompact or `SessionStart:compact` hook record, and no handoff file
  for the session.
- measured: the session was small: its token reminders fell from 15,000,000 to 14,868,189 tokens
  left, about 132,000 tokens spent in all. Its context size at the idle gap was not read.
- read: the one idle compaction in our logs (2026-10-26, Claude Code 2.1.308) ran in a session that
  recorded no hooks at all, so it does not answer the question either.

- read (Claude Code docs, settings reference, hooks and env vars pages, read 2026-12-29): idle
  compaction runs only in a local interactive session (terminal, VS Code, desktop local or SSH),
  never in a cloud session. It waits for about 1 hour with no request, on the 1-hour cache, with
  the computer awake, and for a context of at least about 200,000 tokens.
  `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS` lowers that, to no less than 100,000.
- inferred: the test session spent about 132,000 tokens in all, so its context was under the
  200,000 minimum. That explains why no idle compaction ran.
- read (same docs): PreCompact and PostCompact fire on an idle compaction, with trigger `auto`.
  The docs say nothing on `SessionStart:compact`.

## Unknown

- Whether `SessionStart:compact` fires after an idle compaction. Untested: a retest needs a
  session over the minimum context.

## Home

Decision `precompact-handoff`, item 3, which keeps `idleCompaction` false.
