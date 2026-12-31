#!/usr/bin/env python3
"""Gives each session its own gh login token, so no session depends on gh's shared active login.

At SessionStart it picks one gh login: CLAUDE_GH_LOGIN when set, else the login mapped from the owner of the github.com
origin of the event's cwd folder, else the default login. It runs `gh auth token -u <login>` once, writes the token to
`<CLAUDE_ENV_FILE>.gh-token` (mode 0600), and writes two lines to the file Claude Code names in CLAUDE_ENV_FILE:
`export GH_TOKEN="$(command cat <token file> 2>/dev/null)"` and `export CLAUDE_GH_SESSION_LOGIN=<login>`. Claude Code puts
the env file's lines into each shell's command line, which a process listing shows, so no line holds the token.
The PowerShell tool ignores an env file with a non-plain line, so a PowerShell call gets neither variable and its gh
uses gh's own active login. Older lines of this hook, and any line with the old `# claude-settings-gh-login` marker, are
dropped on a rewrite; every other line stays. Cost: one `cat` per Bash call, one token file per session.
A `export GH_TOKEN=<value>` line with a literal value (no `$` or backtick) is removed before anything else, so no early
exit leaves a token in the command line. The login line goes with it when no other `export GH_TOKEN=` line remains.

Claude Code runs this file at session start (settings.json wires SessionStart only; the login comes from the event's cwd):

  stdin  : one JSON object, read for `cwd` (empty or broken input is fine)
  stdout : nothing, and never the token
  exit   : always 0

It does nothing when CLAUDE_ENV_FILE is unset or empty. Apart from that removal, it writes nothing when GH_TOKEN or
GITHUB_TOKEN is already set (cloud, or the owner's own token) or when gh is not on PATH. A CLAUDE_GH_LOGIN that names
neither login adds nothing and prints one line on stderr. A token that is empty, holds a character outside letters, digits, `_`, `.` and `-`, or comes from a
failed or hung gh adds nothing. It never switches gh's active login and never reads gh's config file. It sets no
CLAUDE_GH_OWNER, which would step the gh shim aside: the shim reads a covered repo through an App whatever token is set.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # a hook run through a link finds its sibling module
from shared_names import GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN, GH_LOGIN_BY_OWNER  # noqa: E402  the one home of the gh logins
import _nowindow  # noqa: E402  run_until_hang: no console window, stops only on a hang
import git_reads  # noqa: E402  the one reader of a folder's origin

OLD_MARK = "# claude-settings-gh-login"
OWN_PREFIXES = ("export GH_TOKEN=", "export CLAUDE_GH_SESSION_LOGIN=")
TOKEN_OK = re.compile(r"[A-Za-z0-9_.-]+")


# https://[user@]github.com[:port]/path, ssh://[user@]github.com[:port]/path, or scp-style user@github.com:path. The host
# must be exactly github.com: origin_slug reads no host, so a gitlab.com or lookalike origin is turned away here.
GITHUB_URL = re.compile(r"^\s*(?:[a-z+]+://(?:[^/@]*@)?github\.com(?::\d+)?/|[^/@:]*@github\.com:)", re.I)


def folder_login(folder):
    """The login the map gives the github.com origin of `folder`, by its owner/name key first and then its owner, or the
    default login when `folder` is not a string, not a repo, has no github.com origin, or matches no key. The read stops
    only on a hang."""
    if not isinstance(folder, str) or not os.path.isdir(folder):
        return GH_DEFAULT_LOGIN
    done = git_reads._git(folder, "remote", "get-url", "origin", hang=10)
    if done is None or done.returncode or not GITHUB_URL.match(done.stdout):
        return GH_DEFAULT_LOGIN
    slug = (git_reads.origin_slug(done.stdout) or "").lower()
    if not slug:
        return GH_DEFAULT_LOGIN
    return GH_LOGIN_BY_OWNER.get(slug, GH_LOGIN_BY_OWNER.get(slug.split("/")[0], GH_DEFAULT_LOGIN))


def pick_login(asked):
    """The login to read, or None when `asked` (CLAUDE_GH_LOGIN) names neither login. Empty means the default."""
    if asked in ("", GH_DEFAULT_LOGIN):
        return GH_DEFAULT_LOGIN
    if asked == GH_FALLBACK_LOGIN:
        return GH_FALLBACK_LOGIN
    return None


def read_token(login, gh):
    """The token of gh login `login`, or None when gh fails, hangs, or prints an empty or non-plain token. Both token
    variables are dropped from the child's env so an outer token never answers for the login. The token is never printed."""
    env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    try:
        code, out, stopped = _nowindow.run_until_hang([gh, "auth", "token", "-u", login], hang=10, env=env,
                                                      stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None
    token = out.rstrip()
    if code or stopped or not TOKEN_OK.fullmatch(token):
        return None
    return token


def write_token(path, token):
    """Put `token` in the file at `path`, readable by its owner only (Windows ignores the mode). The temp file is made
    with that mode, so the token is never in a wider file, and `os.replace` swaps it in."""
    temp = "%s.%d.tmp" % (path, os.getpid())
    if os.path.exists(temp):
        os.remove(temp)
    try:
        with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="ascii", newline="\n") as handle:
            handle.write(token + "\n")
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.remove(temp)


def token_line(path):
    """The env-file line that reads the token at run time, so the line holds only a path. Forward slashes: Git Bash."""
    return 'export GH_TOKEN="$(command cat %s 2>/dev/null)"' % shlex.quote(path.replace(os.sep, "/"))


def with_lines(current, lines):
    """`current` (the env file's text) without this hook's older lines, plus `lines` at the end, or None when that is
    already the text. Other lines and their line endings stay as they are."""
    rows = current.splitlines(keepends=True)
    kept = [row for row in rows if not row.startswith(OWN_PREFIXES) and OLD_MARK not in row]
    if kept and not kept[-1].endswith("\n"):
        kept[-1] += "\n"
    updated = "".join(kept) + "".join(line + "\n" for line in lines)
    return None if updated == current else updated


def without_literal(current):
    """`current` without the `export GH_TOKEN=` lines that hold a literal value, or None when it has none. The login line
    goes too when no `export GH_TOKEN=` line is left: it marks that this hook set GH_TOKEN."""
    token_prefix, login_prefix = OWN_PREFIXES
    rows = current.splitlines(keepends=True)
    kept = [row for row in rows if not row.startswith(token_prefix) or "$" in row or "`" in row]
    if len(kept) == len(rows):
        return None
    if not any(row.startswith(token_prefix) for row in kept):
        kept = [row for row in kept if not row.startswith(login_prefix)]
    return "".join(kept)


def read_env(path):
    """The env file's text with its line endings, or "" when there is no file."""
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as handle:
            return handle.read()
    except FileNotFoundError:
        return ""


def replace(path, current, rewrite):
    """Rewrite the env file at `path`, which read as `current`, to `rewrite(current)`; None means no change. The new text goes to a temp file beside it
    and `os.replace` swaps it in, so a Bash call never sources half a file. If another hook changed the file since the read,
    the text is built again from the new content, up to three times; a write between that last check and the swap is the one
    case left, and the next run of this hook restores the lines."""
    for _ in range(3):
        updated = rewrite(current)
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
    if not path:
        return 0
    try:
        replace(path, read_env(path), without_literal)  # before every exit below, so none leaves a token in the file
    except OSError as err:
        print("session_gh_login: cannot update the env file: %s" % err, file=sys.stderr)
    if os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or not shutil.which("gh"):
        return 0
    asked = os.environ.get("CLAUDE_GH_LOGIN", "")
    login = pick_login(asked) if asked else folder_login(folder)
    if login is None:
        print("session_gh_login: CLAUDE_GH_LOGIN names neither %s nor %s, so GH_TOKEN is not set"
              % (GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN), file=sys.stderr)
        return 0
    token = read_token(login, shutil.which("gh"))
    if token is None:
        print("session_gh_login: gh gave no usable token for %s, so GH_TOKEN is not set" % login, file=sys.stderr)
        return 0
    token_path = os.path.abspath(path) + ".gh-token"
    lines = [token_line(token_path), "export CLAUDE_GH_SESSION_LOGIN=" + login]
    try:
        write_token(token_path, token)
        current = read_env(path)
        if not any(row.startswith(OWN_PREFIXES) or OLD_MARK in row for row in current.splitlines()):
            # No older lines to drop: an append never loses a line another SessionStart hook writes at the same time.
            with open(path, "a", encoding="utf-8", errors="surrogateescape", newline="") as handle:
                handle.write(("" if not current or current.endswith("\n") else "\n") + "".join(l + "\n" for l in lines))
            return 0
        replace(path, current, lambda text: with_lines(text, lines))
    except OSError as err:
        print("session_gh_login: cannot update the env file: %s" % err, file=sys.stderr)
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
