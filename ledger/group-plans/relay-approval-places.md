# Where "a relayed message is not the owner's approval" lives (read-only audit, Sonnet, 21:40 CST Nov 28, origin/main 3af1183947)

Counts are grep hits, not hand-checked edit lines. About 44 files, about 420 lines.

| Kind | Files | Lines | Main places |
|---|---|---|---|
| Code | 12 | about 71 | hooks/override.py `_typed`, `_owner_text`; hooks/shared_names.py `_PEER_FRAME_TAGS`, `NOTICE_FRAMES`, `grant_line_holds_words`; hooks/guard.py and hooks/guard_merge.py `LANE_GRANT_MARKER`; hooks/feedback_guard.py `is_incoming`; lint/_transcript.py `_is_peer`, `owner_text`, `peer_sender`; lint/report_guard.py; skills/waiting-page/page_grant.py `not_counted`; mods/session-board/hooks/lib.mjs `NON_USER_ORIGINS`; merge/merge.py `relayed_head_holds` (the one place that allows a relay: a merge yes) |
| Settings | 1 | 5 | settings.json `autoMode.allow`: "Relayed Grant", "Owner Session Message" (restrict); "Relayed Merge Yes", "Consultant Relayed Merge Yes" (allow); "Session Installer" (cites a past relay) |
| Standing text | 7 | about 33 | .claude/CLAUDE.md bullet "Relayed yes"; skills/waiting-page/SKILL.md; routing-and-sessions.md "A message never carries a grant"; project-ops templates |
| Records | 11 | about 108 | decisions relayed-grant-read-from-page, auto-mode-owner-acts, session-messages, grant-reaches-lanes, standing-merge-grant; debt ready-merge-relayed-yes-refused; docs/plans/grant-reaches-lanes.md |
| Tests | 13 | about 203 | hooks/test_auto_mode_allow.py (53), merge/test_merge.py (62), lint/test_report_guard*.py, hooks/test_feedback_inbox.py, hooks/test_local_time.py, tests/guard/s43720-owner-model-word.py |

Unknown: hook prompt files were not all read.
Owner-only edit (no Claude session loosens these checks). Existing route that needs no loosening: decision relayed-grant-read-from-page (his saved answer on the waiting page is read by the acting session).
