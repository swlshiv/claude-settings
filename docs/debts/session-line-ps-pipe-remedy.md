# A piped PowerShell body is refused and the remedy does not say why

**What.** A PowerShell here-string that holds the session line, piped to `gh pr create --body-file -`, is refused. The guard does not read a pipe. The remedy says the body is read from text in the call, which the here-string is, so it does not name the pipe as the cause. Seen at `4d99089e59`.

**Where.** `hooks/guard_merge.py`, `PR_SESSION_LINK_REASON` and `_shell_create_lacks_line`.

**Decision.** `pr-create-session-link` (a pull request body names its session).

**Retire.** Not yet built. Write the case first, red on the current code: either the piped here-string is read and allowed, or the refusal names the pipe.
