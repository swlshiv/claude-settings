# git-mail

A mod. It watches the git mailbox of an idle session, local or cloud, and sends new mail to the session as one prompt. A watched local session needs no `mail wait`; a cloud session still runs it. The mod needs `MAILBOX_REPO`.

- On each 30 s beat of an idle session it runs `bin/mail peek`, submits any new message, then runs `bin/mail mark`. The mailbox logic is in `hooks/mail.py`.
- It stays quiet in a working turn, while a live `mail wait` of the session runs, and while the session's do-not-wake mark stands. The session-board mod writes that mark at a usage limit or a safe stop.
- Checks that fail for 5 minutes show one alert, on screen and as one prompt (decision `judge-fail-alert`, section "The mail doorbell").
- It does not read the session-board mod's store or code.

Decision `session-messages`, "Local: the mod", holds the addresses and the cost. It woke a cloud session after a short idle and not after about an hour (same record, paragraph "Cloud wake").

Install: `/plugin install git-mail --marketplace swlshiv/claude-settings`, then restart the session.
