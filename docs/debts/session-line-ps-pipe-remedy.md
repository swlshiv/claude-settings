# A piped body is refused and the remedy does not say why

**What.** A PowerShell here-string that holds the session line, piped to `gh pr create --body-file -`, is refused. The guard does not read a pipe. The remedy says to add the line, which the body already holds, so it does not name the pipe as the cause. A body file that the same call writes first (`printf ... > f && gh pr create --body-file f`) is refused too; there the remedy does say the file must exist before the call runs, so only the pipe is unnamed. Seen at `4d99089e59`, and again at `8969f6be71` (round 1 of the bundle, finding F1).

**Where.** `hooks/guard_merge.py`, `PR_SESSION_LINK_REASON` and `_shell_create_lacks_line`.

**Decision.** `pr-create-session-link` (a pull request body names its session).

**Retire.** Not yet built. Write the case first, red on the current code: either the piped here-string is read and allowed, or the refusal names the pipe.
