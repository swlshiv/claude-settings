# A script file can write the handoff unread

- **What.** Rule `handoff-shell-write` refuses a shell command that puts text on the session handoff which the guard cannot read first. It passes `python3 <file>` when that script writes the handoff, because the text sits inside the script. A lane changed its handoff twice this way on Dec 24, 2026 (16:48 and 16:54 CST), before the rule refused a `sed -i`. Harm: a line that holds an owner's ask can go with no check. Nothing was lost that time.
- **Where.** `hooks/guard_handoff.py`, rule `handoff-shell-write`.
- **Decision.** `precompact-handoff` (a shell write onto the handoff is judged too).
- **Retire.** Not built. A case in `hooks/test_guard.py` refuses `python3 <file>` when the script's text names the session's handoff path and opens it to write.

Seen: 2026-12-24 x1
