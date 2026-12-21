#!/usr/bin/env python3
"""Gives each session's Bash calls their own gh login token, so no session depends on gh's shared active login.

Modes:
- SessionStart: Writes one marked line to the file Claude Code names in CLAUDE_ENV_FILE. Bash runs it before each
  Bash call. It reads the token of the owner's default gh login (or the fallback login when CLAUDE_GH_LOGIN names it)
  into GH_TOKEN, and sets CLAUDE_GH_SESSION_LOGIN to that login when the read gave a token. The line holds the read
  command, never a token.
- CwdChanged: The same write, run again when the working folder changes. It rewrites the marked line in place and
  leaves every other line of the file alone.

Claude Code runs this file at session start (settings.json wires SessionStart only; the login does not depend on the folder):

  stdin  : one JSON object, ignored (empty or broken input is fine)
  stdout : nothing
  exit   : always 0

It does nothing when CLAUDE_ENV_FILE is unset or empty, when GH_TOKEN or GITHUB_TOKEN is already set (cloud, or the
owner's own token), or when gh is not on PATH. A CLAUDE_GH_LOGIN that names neither login writes nothing and prints
one line on stderr. It never runs gh, never switches gh's active login and never reads gh's config file. It sets no
CLAUDE_GH_OWNER, which would step the gh shim aside. The Bash tool reads the env file; the PowerShell tool gets no
token from it.
"""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # a hook run through a link finds its sibling module
from shared_names import GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN  # noqa: E402  the one home of the two gh logins

MARK = "# claude-settings-gh-login"
# One line holds the export and the marker, so a rewrite drops exactly the lines that carry the marker. The read runs
# with both token variables unset, so an outer token never answers for the login. CLAUDE_GH_SESSION_LOGIN (not a secret)
# tells a reader that this block set GH_TOKEN, and for which login; a failed read leaves both it and GH_TOKEN unset.
BLOCK = ('export GH_TOKEN="$(env -u GH_TOKEN -u GITHUB_TOKEN gh auth token -u %(login)s 2>/dev/null)"; '
         'if [ -n "$GH_TOKEN" ]; then export CLAUDE_GH_SESSION_LOGIN=%(login)s; '
         'else unset GH_TOKEN CLAUDE_GH_SESSION_LOGIN; fi  ' + MARK)


def pick_login(asked):
    """The login to read, or None when `asked` (CLAUDE_GH_LOGIN) names neither login. Empty means the default."""
    if asked in ("", GH_DEFAULT_LOGIN):
        return GH_DEFAULT_LOGIN
    if asked == GH_FALLBACK_LOGIN:
        return GH_FALLBACK_LOGIN
    return None


def with_block(current, line):
    """`current` (the env file's text) with the marked line `line` in place of any older one, or None when it already
    holds exactly that line. Other lines and their line endings stay as they are."""
    rows = current.splitlines(keepends=True)
    if [row.rstrip("\r\n") for row in rows if MARK in row] == [line]:
        return None
    kept = [row for row in rows if MARK not in row]
    if kept and not kept[-1].endswith("\n"):
        kept[-1] += "\n"
    return "".join(kept) + line + "\n"


def replace(path, current, line):
    """Rewrite the marked line of the env file at `path`, which read as `current`. The new text goes to a temp file beside it
    and `os.replace` swaps it in, so a Bash call never sources half a file. If another hook changed the file since the read,
    the text is built again from the new content, up to three times; a write between that last check and the swap is the one
    case left, and the next run of this hook restores the marked line."""
    for _ in range(3):
        updated = with_block(current, line)
        if updated is None:
            return
        temp = "%s.%d.tmp" % (path, os.getpid())
        try:
            with open(temp, "w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
                handle.write(updated)
            with open(path, encoding="utf-8", errors="surrogateescape", newline="") as handle:
                now = handle.read()
            if now == current:
                os.replace(temp, path)
                return
            current = now
        finally:
            if os.path.exists(temp):
                os.remove(temp)


def main():
    try:
        sys.stdin.read()  # the event is not needed; reading it keeps Claude Code's pipe from closing on us
    except (AttributeError, OSError, ValueError):  # AttributeError: Claude Code closed the descriptor, so sys.stdin is None
        pass
    path = os.environ.get("CLAUDE_ENV_FILE", "")
    if not path or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or not shutil.which("gh"):
        return 0
    asked = os.environ.get("CLAUDE_GH_LOGIN", "")
    login = pick_login(asked)
    if login is None:
        print("session_gh_login: CLAUDE_GH_LOGIN names neither %s nor %s, so GH_TOKEN is not set"
              % (GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN), file=sys.stderr)
        return 0
    line = BLOCK % {"login": login}
    try:
        try:
            with open(path, encoding="utf-8", errors="surrogateescape", newline="") as handle:
                current = handle.read()
        except FileNotFoundError:
            current = ""
        if MARK not in current:
            # No older block to drop: an append never loses a line another SessionStart hook writes at the same time.
            with open(path, "a", encoding="utf-8", errors="surrogateescape", newline="") as handle:
                handle.write(("" if not current or current.endswith("\n") else "\n") + line + "\n")
            return 0
        replace(path, current, line)
    except OSError as err:
        print("session_gh_login: cannot update the env file: %s" % err, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
