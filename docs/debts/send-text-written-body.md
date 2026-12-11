# The send reader marks a body it can read as unreadable

- **What.** When a command writes a body file and then sends it, the reader marks the body unreadable, though the heredoc, `printf` or `echo` text that wrote it is in the command. A replay of 250 real `mail send` commands from the last 5 days of local transcripts found 140 unreadable, 124 of them this pattern, 121 from one session. The relay-grant-words guard judges only the text the reader returns, so an unreadable body passes unjudged until the reader fix lands. The pick-cite, stamp-form, refs-exist and verdict-claim guards fail open on it. The fix reads the body from that text and resolves `VAR=literal` paths.
- **Where.** `hooks/send_text.py`, `_send_bodies` (the `written` set and its `--body-file` branch) and `body_unreadable`.
- **Decision.** session-messages (messages to and from sessions, and the mail send rules).
- **Retire.** A case in `hooks/test_send_text.py` shows that a heredoc, `printf` or `echo` body written earlier in the same command, sent with `--body-file "$f"` or a `VAR=literal` path, reads as its written text and not as unreadable.
