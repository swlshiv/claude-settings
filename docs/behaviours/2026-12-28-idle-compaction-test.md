# Idle compaction did not run on a desktop session idle for 69 minutes

## Claim

A desktop session with `idleCompaction` set to true in its local settings sat idle for 69 minutes.
When the next message reached it, the app resumed the session, and no compaction ran. So this test
says nothing on whether our compaction hooks run on an idle compaction.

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

## Unknown

- Why no idle compaction ran: the context may be under a minimum size, the app may stop an idle
  session's process so nothing runs while it waits, or the local setting may not reach it. Untested.
- Whether our compaction hooks run on an idle compaction. Still unknown.

## Home

Decision `precompact-handoff`, item 3, which keeps `idleCompaction` false.
