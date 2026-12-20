# The guard probe keeps the desktop session id

**What.** `hooks/probe.py` drops `CLAUDE_CODE_SESSION_ID` and `CLAUDE_CODE_REMOTE_SESSION_ID` from the guard's env and keeps `CLAUDE_CODE_HOST_SESSION_ID`. So from a desktop shell, a draft pull request create with no session line probes as `deny pr-create-session-link`, though the probe says its verdict is for a call with no session id. Seen at `4d99089e59`.

**Where.** `hooks/probe.py`, `SESSION_ENV`.

**Decision.** `pr-create-session-link` (a pull request body names its session).

**Retire.** Not yet built. Write the case first, red on the current code: with the host id set, the probe allows a draft create with no session line.
