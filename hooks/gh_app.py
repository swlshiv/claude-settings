#!/usr/bin/env python3
"""The one home of the GitHub App code (decision gh-api-budget): the installation-token mint, the App folder read, the repo check, the token floor and
the HTTP method a `gh` call sends. merge/merge.py and the gh shim bin/gh both read it.

The gh shim (bin/gh) hands a Claude session's REST read to `main`: a `gh api` GET of a repo route, `gh run list|view` or `gh pr diff` of a repo that an
App lists runs with that App's installation token, on the App's own budget. Every other call, and any App read that GitHub refuses (HTTP 401, 403,
404 or 429, or "Resource not accessible by integration"), runs with the owner's login.

The Apps are the folders under CLAUDE_GH_APPS_DIR (else ~/.config/claude-gh-apps): key.pem, app.json (app_id, installation_id, repos) and the cache
token.json that this file writes. An App whose repos list the repo reads it, else the first App that lists "*", else none. The merge tool's own App
(CLAUDE_MERGE_APP_DIR) is never read here. Standard library only.
"""
import calendar
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)  # the shim starts this file with -I, which leaves the script's folder off the path
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import limits  # noqa: E402  the one reader of the fixed limits (hooks/limits.json)

APP_TOKEN_FLOOR = 25 * 60  # a token with less time than this left is minted again
APP_API_ENV = "CLAUDE_GH_APP_API"  # the API base the mint POSTs to; a test points it at a stub
APPS_ENV = "CLAUDE_GH_APPS_DIR"  # the folder of App folders


def _refusal(codes):
    return re.compile(r"\bHTTP[ /](?:\d(?:\.\d)? )?(%s)\b|Resource not accessible by integration" % codes)  # gh's "(HTTP 403)", a `-i` status line, an App's own refusal


APP_REFUSED = _refusal("401|403|429")  # the merge tool's own App reads: a 404 is its answer and is not sent again
SHIM_REFUSED = _refusal("401|403|404|429")  # the shim: a private repo outside an App's installation answers 404, so the owner reads it
MINT_FAILED_WINDOW = 5 * 60  # after a failed mint, the next mint waits this long (the mint_failed file beside token.json)
OWNER_ENV = "CLAUDE_GH_OWNER"  # set: every call goes with the owner's login (the merge tool sets it for its run)
# copy-of: lint/report_guard.py: report_guard loads the guard's whole read side (about 290 ms to import), and a gh call must start fast; the check keeps this list inside its home
ROUTE_OPTIONS = frozenset({"-X", "--method", "-f", "-F", "--field", "--raw-field", "-H", "--header", "-q", "--jq", "-t", "--template",
                           "--input", "--hostname", "--cache", "-p", "--preview", "-R", "--repo"})  # `gh api` flags that take a value
REPO_ROUTE = re.compile(r"^/?repos/([^/{}?]+)/([^/{}?]+)(?:[/?]|$)")


SHORT_VALUE_FLAGS = "XfFHqtpR"  # `gh api` short flags that take a value: the rest of a cluster such as -iXPOST, else the next word


def net_method(args):
    """-> the HTTP method a `gh` command sends: its LAST -X (or --method), else POST when it passes fields or --input, else GET. Short flags may be
    joined (-iXPOST, -XPUT, -X=PUT, -fkey=v)."""
    method, fields, skip = None, False, False
    for i, a in enumerate(args):
        if skip:  # the value of a flag that takes one: it is no flag itself
            skip = False
            continue
        if a.startswith("--"):
            if a == "--method" and i + 1 < len(args):
                method = args[i + 1]
            elif a.startswith("--method="):
                method = a[len("--method="):]
            fields = fields or a.split("=")[0] in ("--field", "--raw-field", "--input")
            skip = a in ROUTE_OPTIONS and "=" not in a
        elif a.startswith("-") and len(a) > 1:
            for j, ch in enumerate(a[1:], 1):
                if ch not in SHORT_VALUE_FLAGS:
                    continue  # a flag with no value, such as -i: the next letter of the cluster is a flag too
                rest = a[j + 1:]
                if ch == "X":
                    method = rest.lstrip("=") if rest else (args[i + 1] if i + 1 < len(args) else method)
                elif ch in "fF":
                    fields = True
                skip = not rest
                break
    return (method or ("POST" if fields else "GET")).upper()


def _sign(args, input=None, raw=True, timeout=None):
    """-> (code, stdout bytes) of one signing call. The merge tool passes its own `sh` in its place, so its timeouts and its spy hold."""
    args = [_nowindow.resolve_program(args[0]), *args[1:]]  # by full path: on Windows a bare `openssl` is found only when PATH lists Git's usr/bin
    r = _nowindow.run(args, input=input, capture_output=True, timeout=timeout)
    return r.returncode, r.stdout


def mint_app_token(app_id, installation_id, key_path, sign=_sign, agent="claude-gh"):
    """-> (token, expires epoch) of a new installation token. openssl signs the JWT from the key's path and urllib sends it, so no key and no token
    reaches argv, output or a log. `sign(args, input=, raw=True, timeout=)` -> (code, bytes) runs openssl. The POST goes to CLAUDE_GH_APP_API, else
    api.github.com. Raises on failure."""
    import base64, urllib.request  # here: a hook that loads this file never mints, so it does not pay for these imports

    def part(data):
        return base64.urlsafe_b64encode(data).rstrip(b"=")
    cut = limits.limit("github-rest-timeout")  # read at the mint, never at import: a tree with no limits file still loads this file
    now = int(time.time())
    claims = {"iat": now - 60, "exp": now + 540, "iss": str(app_id)}  # GitHub refuses a JWT that lives over 10 minutes; iat is back 60 s for clock drift
    signed = part(json.dumps({"alg": "RS256", "typ": "JWT"}).encode()) + b"." + part(json.dumps(claims).encode())
    c, signature = sign(["openssl", "dgst", "-sha256", "-sign", key_path], input=signed, raw=True, timeout=cut)
    if c:
        raise RuntimeError("openssl could not sign with the App key")
    headers = {"Authorization": "Bearer " + (signed + b"." + part(signature)).decode(), "Accept": "application/vnd.github+json", "User-Agent": agent}
    base = (os.environ.get(APP_API_ENV) or "https://api.github.com").rstrip("/")
    request = urllib.request.Request(f"{base}/app/installations/{int(installation_id)}/access_tokens", method="POST", headers=headers)
    with urllib.request.urlopen(request, timeout=cut) as reply:
        made = json.load(reply)
    return made["token"], calendar.timegm(time.strptime(made["expires_at"], "%Y-%m-%dT%H:%M:%SZ"))


def app_files(folder):
    """-> (key.pem path, app.json path) of the App folder, or None when it lacks either file."""
    key, config = os.path.join(folder, "key.pem"), os.path.join(folder, "app.json")
    return (key, config) if os.path.isfile(key) and os.path.isfile(config) else None


def read_app_json(config):
    """-> the dict of an app.json. Raises on a missing or garbled file."""
    with open(config, encoding="utf-8") as f:
        return json.load(f)


def lists_repo(app, repo):
    """True when app.json's `repos` names `repo` (OWNER/NAME, any case). Raises KeyError for an app.json with no `repos`."""
    return repo.lower() in [r.lower() for r in app["repos"]]


def lists_all(app):
    """True when app.json's `repos` holds "*": the shared App, installed on every repo."""
    return "*" in app["repos"]


# --- the gh shim ---

def apps_dir():
    # HOME first, as bin/gh reads it: on Windows expanduser reads USERPROFILE, which can name another folder than the shell's HOME
    return os.environ.get(APPS_ENV) or os.path.join(os.environ.get("HOME") or os.path.expanduser("~"), ".config", "claude-gh-apps")


def pick_app(apps, repo):
    """-> (folder, key path, app.json dict) of the App that reads `repo`: the first App (by folder name) that lists it, else the first that lists "*",
    else None. An App folder with no key.pem or app.json, or with an app.json that cannot be read, is passed over."""
    shared = None
    try:
        names = sorted(os.listdir(apps))
    except OSError:
        return None
    for name in names:
        folder = os.path.join(apps, name)
        files = app_files(folder)
        if not files:
            continue
        try:
            app = read_app_json(files[1])
            app["app_id"], app["installation_id"]
            listed, every = lists_repo(app, repo), lists_all(app)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        if listed:
            return folder, files[0], app
        if every and shared is None:
            shared = (folder, files[0], app)
    return shared


def read_token(folder):
    """-> (token, expires epoch) cached in the folder's token.json, or None when it is missing or garbled."""
    try:
        with open(os.path.join(folder, "token.json"), encoding="utf-8") as f:
            held = json.load(f)
        return str(held["token"]), float(held["expires"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def write_folder_json(folder, name, data):
    """Write `data` as folder/name: to a temp file in the folder (mkstemp gives mode 0600), then os.replace, so a reader never sees half a file and
    two processes that write at once each leave one whole file. The temp file is removed when the write fails."""
    fd, tmp = tempfile.mkstemp(prefix=".token-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, os.path.join(folder, name))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_token(folder, token, expires):
    """Cache the token in the folder's token.json (write_folder_json)."""
    write_folder_json(folder, "token.json", {"token": token, "expires": int(expires)})


def mint_failed_lately(folder):
    """True when a mint in this folder failed under MINT_FAILED_WINDOW ago. A missing or garbled mint_failed file reads as no."""
    try:
        with open(os.path.join(folder, "mint_failed"), encoding="utf-8") as f:
            return 0 <= time.time() - float(json.load(f)["at"]) < MINT_FAILED_WINDOW
    except (OSError, ValueError, KeyError, TypeError):
        return False


def drop_token(folder, token):
    """Delete the folder's token.json when it holds `token`. A newer token that another process cached stays."""
    held = read_token(folder)
    if held and held[0] == token:
        try:
            os.unlink(os.path.join(folder, "token.json"))
        except OSError:
            pass


def app_token(folder, key, app):
    """-> the App's token: the cached one while it has time left, else a new one (cached). Raises when the mint fails."""
    held = read_token(folder)
    if held and held[1] - time.time() >= APP_TOKEN_FLOOR:
        return held[0]
    if mint_failed_lately(folder):
        raise RuntimeError("a mint failed under %d minutes ago" % (MINT_FAILED_WINDOW // 60))
    try:
        token, expires = mint_app_token(app["app_id"], app["installation_id"], key)
    except Exception:
        try:
            write_folder_json(folder, "mint_failed", {"at": time.time()})
        except OSError:
            pass  # the marker only saves a mint attempt
        raise
    try:
        write_token(folder, token, expires)
        os.unlink(os.path.join(folder, "mint_failed"))
    except OSError:
        pass  # the cache only saves a mint: an unwritable folder never stops a read
    return token


def read_args(args):
    """-> (positionals after the command words, options) of a `gh` call, where options holds the last -R/--repo, the last -X/--method and whether
    an argument names @me. Only `gh api`'s value-taking flags (ROUTE_OPTIONS) hide the next word from the positionals."""
    positional, repo, hostname, me = [], None, None, False
    i = 0
    while i < len(args):
        a = args[i]
        me = me or "@me" in a
        value = None
        if a in ROUTE_OPTIONS and i + 1 < len(args):
            value = args[i + 1]
            i += 1
            me = me or "@me" in value
        elif a.startswith("--") and "=" in a:
            a, value = a.split("=", 1)
            me = me or "@me" in value
        elif a[:2] == "-R" and len(a) > 2:
            a, value = "-R", a[2:]
        if a in ("-R", "--repo"):
            repo = value
        elif a == "--hostname":
            hostname = value
        elif value is None and not a.startswith("-"):
            positional.append(a)
        i += 1
    return positional, {"repo": repo, "hostname": hostname, "me": me}


def origin_repo(cwd):
    """-> OWNER/NAME of the origin of cwd (one git start, git_reads' own bounded read), or None."""
    import git_reads  # hooks/git_reads.py: the one reader of an origin URL
    done = git_reads._git(cwd, "remote", "get-url", "origin")
    return None if done is None or done.returncode else git_reads.origin_slug(done.stdout)


def app_read_repo(args, cwd):
    """-> the OWNER/NAME that an App may read for this `gh` call, or None when the call goes with the owner's login. An App route is a `gh api` GET of
    a repos/ route, `gh run list|view` or `gh pr diff`. The repo is -R/--repo, else GH_REPO, else the route's, else the origin of cwd. The sources that
    name a repo must agree: a call that names two repos is the owner's."""
    command, rest = args[:1], args[1:]
    if command == ["api"]:
        positional, opts = read_args(rest)
        route = REPO_ROUTE.match(positional[0]) if positional else None
        if not route or net_method(rest) != "GET":
            return None
        routed = "%s/%s" % route.groups()
    elif (command == ["run"] and rest[:1] in (["list"], ["view"])) or (command == ["pr"] and rest[:1] == ["diff"]):
        positional, opts = read_args(rest[1:])
        routed = None
    else:
        return None
    if opts["me"] or opts["hostname"] or os.environ.get("GH_HOST", "github.com") != "github.com":
        return None
    named = {r.lower() for r in (opts["repo"], os.environ.get("GH_REPO"), routed) if r}
    if len(named) > 1:
        return None
    if named:
        repo = (opts["repo"] or os.environ.get("GH_REPO") or routed)
        return repo if repo.count("/") == 1 else None
    return origin_repo(cwd)


def run_as_owner(real, args):
    """Runs the real gh as the caller's own call and never returns. On POSIX it replaces this process (os.execv), so a caller that kills the shim at a
    timeout kills the gh itself, and no gh is left to send a write. Windows has no exec that waits: os.execv there returns before the child ends. So on
    Windows the real gh runs as a child that shares this console and pipes, and this process exits with its code. A kill of the shim there can leave
    that gh running (decision gh-api-budget)."""
    if os.name == "nt":
        # nowindow: the child is the caller's own gh and needs the caller's console and stdin as they are; the wrapper's no-window flag and empty stdin would break it
        sys.exit(subprocess.call([real, *args]))
    os.execv(real, [real, *args])


def main(real, args):
    """Run `real` (the real gh) with `args`: with an App's token when args are an App read (app_read_repo) and an App reads the repo, else as the owner.
    A failure that is a refusal (SHIM_REFUSED) runs the call again as the owner, and a 401 also drops the cached token. Never returns."""
    if os.environ.get(OWNER_ENV):
        run_as_owner(real, args)
    token = None
    try:
        repo = app_read_repo(args, os.getcwd())
        picked = pick_app(apps_dir(), repo) if repo else None
        if picked:
            folder, key, app = picked
            token = app_token(folder, key, app)
    except Exception as e:  # the App only saves budget, so no fault of it stops a call
        sys.stderr.write("gh: the App token could not be made (%s: %s), so this call runs with the owner's login.\n"
                         % (type(e).__name__, " ".join(str(e).split())[:200]))
        token = None
    if not token:
        run_as_owner(real, args)
    r = _nowindow.run([real, *args], env={**os.environ, "GH_TOKEN": token}, capture_output=True)
    out, err = (b.replace(token.encode(), b"***") for b in (r.stdout, r.stderr))  # the bytes that are written carry no token, as merge.py's call does
    refused = SHIM_REFUSED.search((out + err).decode("utf-8", "replace")) if r.returncode else None
    if refused:
        if refused.group(1) == "401":
            drop_token(folder, token)
        run_as_owner(real, args)
    sys.stdout.buffer.write(out)
    sys.stdout.buffer.flush()
    sys.stderr.buffer.write(err)
    sys.stderr.buffer.flush()
    sys.exit(r.returncode)
