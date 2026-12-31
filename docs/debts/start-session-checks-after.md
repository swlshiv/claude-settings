# A bad session start is flagged, not refused

**What.** Handoff-unread no longer refuses a `start_session` call. A PostToolUse audit flags a bad start after the session exists, and the calling session must stop it with `interrupt_session` or `archive_session`. A caller that ignores the flag leaves a session started from a brief written without the caller's handoff. The guard refused it before the call. A Haiku start is not flagged: no model reason reads a named Haiku (decision `agent-model-cap`). The owner's model name lifts the floor (owner, 2026-11-18 19:03 CST). The first-prompt block reads the owner's typed turn in the caller's transcript, not in the started session, for a model above Sonnet only (decision `start-checks-after-call`).

**Where.** `hooks/start_session_audit.py`, and the PostToolUse entry for `mcp__ccd_session__start_session` in `settings.json`.

**Decision.** `start-session-not-pretooluse` (start_session is not judged at PreToolUse). `start-checks-after-call` (the start checks run in the started session).

**Retire.** The session-board mod refuses a start before the call, with no start card (it does so for load and for the prompt, decision `session-board-mod-limits`). Closed when the mod refuses an unread-handoff start, and a case in `mods/session-board/session-board.test.mjs` shows it.
