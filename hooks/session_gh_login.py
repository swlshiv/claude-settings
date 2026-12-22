#!/usr/bin/env python3
"""Gives each session's Bash calls their own gh login token, so no session depends on gh's shared active login.

Modes:
- SessionStart: Writes one marked line to the file Claude Code names in CLAUDE_ENV_FILE. Bash runs it before each
  Bash call. It reads the token of one gh login into GH_TOKEN: CLAUDE_GH_LOGIN when set, else the login mapped from the owner of
  the github.com origin of the event's cwd folder, else the default login, and sets CLAUDE_GH_SESSION_LOGIN to that login when the read gave a token. The line holds the read
  command, never a token.
- CwdChanged: The same write, run again when the working folder changes. It rewrites the marked line in place and
  leaves every other line of the file alone.

Claude Code runs this file at session start (settings.json wires SessionStart only; the login comes from the event's cwd):

  stdin  : one JSON object, read for `cwd` (empty or broken input is fine)
  stdout : nothing
  exit   : always 0

It does nothing when CLAUDE_ENV_FILE is unset or empty, when GH_TOKEN or GITHUB_TOKEN is already set (cloud, or the
owner's own token), or when gh is not on PATH. A CLAUDE_GH_LOGIN that names neither login writes nothing and prints
one line on stderr. It never runs gh, never switches gh's active login and never reads gh's config file. It sets no
CLAUDE_GH_OWNER, which would step the gh shim aside. The Bash tool reads the env file; the PowerShell tool gets no
token from it.
"""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # a hook run through a link finds its sibling module
from shared_names import GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN, GH_LOGIN_BY_OWNER  # noqa: E402  the one home of the gh logins
import git_reads  # noqa: E402  the one reader of a folder's origin

MARK = "# claude-settings-gh-login"
# One line holds the export and the marker, so a rewrite drops exactly the lines that carry the marker. The read runs
# with both token variables unset, so an outer token never answers for the login. CLAUDE_GH_SESSION_LOGIN (not a secret)
# tells a reader that this block set GH_TOKEN, and for which login; a failed read leaves both it and GH_TOKEN unset.
BLOCK = ('export GH_TOKEN="$(env -u GH_TOKEN -u GITHUB_TOKEN gh auth token -u %(login)s 2>/dev/null)"; '
         'if [ -n "$GH_TOKEN" ]; then export CLAUDE_GH_SESSION_LOGIN=%(login)s; '
         'else unset GH_TOKEN CLAUDE_GH_SESSION_LOGIN; fi  ' + MARK)


# https://[user@]github.com[:port]/path, ssh://[user@]github.com[:port]/path, or scp-style user@github.com:path. The host
# must be exactly github.com: origin_slug reads no host, so a gitlab.com or lookalike origin is turned away here.
GITHUB_URL = re.compile(r"^\s*(?:[a-z+]+://(?:[^/@]*@)?github\.com(?::\d+)?/|[^/@:]*@github\.com:)", re.I)


def folder_login(folder):
    """The login for the owner of the github.com origin of `folder`, or the default login when `folder` is not a string,
    not a repo, has no github.com origin, or has an owner the map does not list. The read stops only on a hang."""
    if not isinstance(folder, str) or not os.path.isdir(folder):
        return GH_DEFAULT_LOGIN
    done = git_reads._git(folder, "remote", "get-url", "origin", hang=10)
    if done is None or done.returncode or not GITHUB_URL.match(done.stdout):
        return GH_DEFAULT_LOGIN
    slug = git_reads.origin_slug(done.stdout)
    return GH_LOGIN_BY_OWNER.get(slug.split("/")[0].lower(), GH_DEFAULT_LOGIN) if slug else GH_DEFAULT_LOGIN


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
    raw = ""
    try:
        raw = sys.stdin.read()
    except (AttributeError, OSError, ValueError):  # AttributeError: Claude Code closed the descriptor, so sys.stdin is None
        pass
    try:
        folder = json.loads(raw).get("cwd")
    except (ValueError, AttributeError):  # empty or broken input, or JSON that is not an object
        folder = None
    path = os.environ.get("CLAUDE_ENV_FILE", "")
    if not path or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or not shutil.which("gh"):
        return 0
    asked = os.environ.get("CLAUDE_GH_LOGIN", "")
    login = pick_login(asked) if asked else folder_login(folder)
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
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
