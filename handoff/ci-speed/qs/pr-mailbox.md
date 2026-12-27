A cloud session reaches only the repositories attached to it. `create_session` attaches its source repository alone. So the two child sessions of Dec 25, 2026 started with no access to `swlshiv/session-mailbox`, and the mail tool told one of them "unknown: auth" for about 90 minutes. The owner had to help it.

**What changes**
- **`bin/lane-start` prints one more line,** right after the lease line: attach the mailbox with `add_repo`, then keep `mail wait` running. It stands in each start, for each repository.
- **The mail tool names the cure.** In a cloud session that GitHub refused, the "mail unknown" line now says which repository to attach and with which access. That line shows at each prompt, so it also reaches a session that no lane started. A local session, another cause and an address that is not on GitHub keep the short reason.
- **The mailbox's name** stands once in hooks/shared_names.py, and a test compares it with settings.json.

**Why not the environment.** The setup script runs before the session's tools exist, and no variable or saved key gives access to a GitHub repository. The environment's Repositories list holds the mailbox (read at 03:02 CST, after both starts), and the child sessions had started without it. So the session does it itself; settings allow `add_repo` with no ask. Record session-messages holds this.

**Also here:** the owner's grant of Opus 5.6 at medium effort for the child clean-up sessions, in the model table (decision agent-model-cap) in his words, with a pointer in the repo's standing grants.

Cost: no process, no file, one line in each start.

Rules checked: agent-model-cap — no change
Rules checked: session-messages — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

Drops-lines: docs/notes/mailbox-login-needs-add-repo.md -- fixed: the mail tool's own line and the lane start's line now name the act that this note told
