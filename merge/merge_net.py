"""The transport family of the merge tool (decision merge-split-by-family): network error lines, rate waits and retries, the route cost line and the GitHub App token.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _nt.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._nt.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

# `gh api` on a 5xx prints the body to stdout with no newline, then its own line to stderr. Measured with gh 2.98.0:
# `{"message": "Server Error"}gh: Server Error (HTTP 502)` and `<html>...</html>gh: HTTP 502`. That line ends the output.
GH_API_TAIL = _m.re.compile(r"gh: (?:[^\n]*\()?HTTP (?:5\d\d|429)\)?\s*\Z|" + _m._RATE_API_TAIL, _m.re.I)

NOT_FOUND = _m.re.compile(r"\(HTTP 404\)|^HTTP/\d(?:\.\d)? 404\b", _m.re.M)  # gh's error line, or a `-i` status line, for a repo the token cannot see
AUTH_REJECTED = _m.re.compile(r"\(HTTP 401\)|^HTTP/\d(?:\.\d)? 401\b", _m.re.M)  # gh's error line, or the status line of a `-i` reply, for a rejected token

def is_net(c, out):
    """A failed call whose output is a network error line. git's `RPC failed; HTTP 403` is none: the server refused, and a resend gets
    the same answer, though git's later lines read as a dropped connection. JSON is gh's answer (a check named EOF), not its error line,
    unless gh's own 5xx line ends it."""
    return bool(c and not _m.re.search(r"^error: RPC failed; HTTP 403\b", out, _m.re.M) and (GH_API_TAIL.search(out) or (_m.NET_ERROR.search(out) and not out.lstrip().startswith(("[", "{")))))

_HEAD_BLOCK = _m.re.compile(r"HTTP/\d(?:\.\d)? \d{3}\b[^\n]*(?:\n(.*?\r?\n)?\r?\n|\n?.*\Z)", _m.re.S)  # what `gh api -i` prints first: the status line, the headers, a blank line. An empty body leaves no blank line: the block then runs to the end

def split_headers(out):
    """-> (headers, body). A reply that starts with a status line has a header block: its names are lower case in `headers`, and `body` has no block.
    A header-like line anywhere else is text, and the body is the whole reply."""
    m = _HEAD_BLOCK.match(out)
    if not m:
        return {}, out
    pairs = (line.partition(":") for line in m.group(0).splitlines()[1:])
    return {k.strip().lower(): v.strip() for k, sep, v in pairs if sep}, out[m.end():]

_ROUTE_REPO = _m.re.compile(r"^repos/(?:\{owner\}/\{repo\}|[^/]+/[^/]+)/?")
_ROUTE_SHA = _m.re.compile(r"\b[0-9a-f]{40}\b")
_ROUTE_NUM = _m.re.compile(r"(?<![\w{])\d+(?![\w}])")

def route_template(path):
    """-> the route of a `gh api` path without its repo, a number as {n} and a full sha as {sha}: the key the per-route call counts use (`pulls/7/files` -> `pulls/{n}/files`)."""
    rel = _ROUTE_REPO.sub("", path)
    return _ROUTE_NUM.sub("{n}", _ROUTE_SHA.sub("{sha}", rel)) or "(repo)"

HOSTS_MADE = []  # every real Host this run made (Host.__init__), so route_cost_line reads their counts once at the end

def route_cost_line(hosts):
    """-> one line, `merge: gh calls N (owner A, App B; owner by phase: <name> k, ..., none j): <method> <route>: <count>, ...`, summed over `hosts`; None when no call was made.
    The routes and the phases are biggest first, and `none` (the owner's calls made outside any timed_phase) ends the phase list, with a 0 when it has none. A refused App read that
    went again as the owner is one App call and one owner call. Printed once at the run's end by main (decision gh-api-budget, attribution)."""
    totals, app, phases = {}, 0, {}
    for h in hosts:
        for key, count in getattr(h, "route_counts", {}).items():
            totals[key] = totals.get(key, 0) + count
        app += getattr(h, "app_calls", 0)
        for name, count in getattr(h, "phase_counts", {}).items():
            phases[name] = phases.get(name, 0) + count
    if not totals:
        return None
    total = sum(totals.values())
    ranked = sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))
    named = sorted(phases.items(), key=lambda kv: (-kv[1], kv[0]))
    owner = total - app
    by_phase = ", ".join([f"{name} {count}" for name, count in named] + [f"none {owner - sum(phases.values())}"])
    return f"merge: gh calls {total} (owner {owner}, App {app}; owner by phase: {by_phase}): " + ", ".join(f"{method} {route}: {count}" for (method, route), count in ranked)

def has_next_link(link):
    """True when a `Link` header value has an entry whose rel is next. Only the relation counts: the entry's URL is never read."""
    return any(_m.re.search(r'\brel="?(?:[^";,]*\s)?next\b', entry) for entry in _m.re.findall(r"<[^<>]*>([^<]*)", link or ""))

def _seconds(value):
    """A header value as whole seconds, or None when it is not a number."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None

def rate_wait(headers, n, now):
    """Whole seconds to wait before retry n of a rate limit. `Retry-After` always counts. `X-Ratelimit-Reset` (an epoch) counts only while
    `X-Ratelimit-Remaining` is 0, as GitHub documents. A header that is missing, unreadable or not in the future gives the ladder rung. Capped at the last rung."""
    after = _seconds(headers.get("retry-after"))
    reset = _seconds(headers.get("x-ratelimit-reset"))
    if after is None or after <= 0:
        after = reset - now if reset is not None and headers.get("x-ratelimit-remaining") == "0" else 0
    return min(_m.math.ceil(after) if after > 0 else _m.RATE_LADDER[min(n, len(_m.RATE_LADDER)) - 1], _m.RATE_LADDER[-1])  # whole seconds, rounded up

def retry_net(call, pause, retries=_m.NET_RETRIES, what="the call", now=_m.time.time, before_wait=None, method="GET", idempotent=False, landed=None, final=None, resend=None):
    """-> (code, output, retries used). `final()` true after a call: that reply stands, with no wait and no retry. The output has no `gh api -i` header block. Runs `call` again after `pause(wait)` while it fails with a network
    error, up to `retries` times. The wait is NET_PAUSE, or on a rate limit rate_wait(). Before a rate wait it prints one line that names `what`.
    A 5xx or network error may come after the call ran, so it is resent only when `method` is GET or HEAD, or the caller says `idempotent`
    (a resend is harmless by design, said in a comment at the call). A rate limit refused the call before it ran, so any method retries it.
    Any other write may have landed, so `landed()` is asked first (decision standing-merge-grant: check, then retry): True returns (0, "", retries) with no resend,
    False resends, and None (the check could not tell) stops with the failed reply. A write with no `landed` is sent once.
    `resend()` runs after each wait, before the resend: False stops with the failed reply in place of the resend, since what the call relies on may have changed during the wait.
    `before_wait(wait)` runs before each rate wait. It extends the merge lock past the wait, or raises NetStop: then the call stops in place of the wait."""
    n = 0
    while True:
        c, out = call()
        headers, out = split_headers(out)
        if n >= retries or (final and final()) or not is_net(c, out):
            return c, out, n
        rate = bool(_m.RATE_LIMIT.search(out))
        if not rate and not idempotent and method.upper() not in ("GET", "HEAD"):
            did = landed() if landed else None
            if did is None:
                return c, out, n
            if did:
                return 0, "", n
        n += 1
        if rate:
            wait = rate_wait(headers, n, now())
            if before_wait:
                try:
                    before_wait(wait)
                except _m.NetStop as e:
                    raise _m.NetStop(f"{what} hit a GitHub rate limit, and the wait of {wait} s needs the merge lock extended first {_m.LOCK_CITE}. {e}\n{out}") from None
            _m.say(f"merge: {what} hit a GitHub rate limit; waiting {wait} s, then retry {n} of {retries}.")
            pause(wait)
        else:
            pause(_m.NET_PAUSE)
        if resend and not resend():
            return c, out, n - 1

# The GitHub Apps that read for the tool (decision gh-api-budget): an installation token has a budget of its own, so the allowlisted reads draw nothing
# from the owner's.
APP_CITE = "(decision gh-api-budget, an allowlisted read uses the App's token and budget)"
# Each GET route the tool sends through Host.api, matched whole against the route under the repo, its query cut off. `pulls/{n}`, the read a merge acts on, is not here.
APP_ROUTES = _m.re.compile("|".join((
    "",  # the repo itself
    r"pulls", r"pulls/\d+/files",
    r"issues/comments", r"issues/events", r"issues/\d+/(?:comments|events)",
    r"commits/[^/]+(?:/(?:check-runs|status|statuses|pulls))?", r"compare/.+", r"contents/.+", r"git/matching-refs/.+",
    r"actions/runs(?:/\d+(?:/jobs)?)?", r"actions/jobs/\d+/logs",
    r"rules/branches/.+", r"branches/.+/protection/required_status_checks")))
APP_REFUSED = _m.re.compile(r"HTTP/\d(?:\.\d)? (401|403|404|429)\b")  # .match: the status line of a `-i` reply. A private repo outside an App's installation answers 404
_APP_TOKENS = {}  # App folder -> (token, expires epoch), or None after a failed mint, which is not tried again
_APP_LOCK = _m.threading.Lock()  # reads in threads share one mint

def reset_app_state():
    """Forget the minted tokens and the failed mints. Nothing else from the App folder is kept: app.json is read at each use."""
    _APP_TOKENS.clear()

def mint_app_token(app_id, installation_id, key_path):
    """-> (token, expires epoch) of a new installation token (gh_app.mint_app_token), with openssl run through sh so its timeout holds."""
    return _m.gh_app.mint_app_token(app_id, installation_id, key_path, sign=_m.sh, agent="claude-merge")

def app_token(host, rel, rate_limited=False):
    """-> an App's token for a GET of route `rel` by `host`, or None when the read goes with the owner's login. The merge tool's own App
    (CLAUDE_MERGE_APP_DIR, else ~/.config/claude-merge-app) reads a repo that it lists; any other repo goes to the App the gh shim would pick
    (gh_app.pick_app). With no App folder, None and no line. A failed mint prints one line.
    `rate_limited`: the owner's login is out of calls, so a route outside APP_ROUTES goes with the App too."""
    if not _m.APP_READS or _m.no_retry() or not (rate_limited or APP_ROUTES.fullmatch(rel.partition("?")[0])):
        return None
    folder = _m.os.environ.get("CLAUDE_MERGE_APP_DIR") or _m.os.path.join(_m.os.path.expanduser("~"), ".config", "claude-merge-app")
    files = _m.gh_app.app_files(folder)
    if not files and not _m.os.path.isdir(_m.gh_app.apps_dir()):
        return None  # no App at all, so the repo is not read: no git start
    with _APP_LOCK:
        if _APP_TOKENS.get(folder, ()) is None:
            return None  # the merge App failed earlier in this run: no second read of its app.json, so one line a run
        try:
            repo = host.named_repo()
            if not repo:
                return None
            app = files and _m.gh_app.read_app_json(files[1])
            if app and _m.gh_app.lists_repo(app, repo):
                key = files[0]
            else:
                picked = _m.gh_app.pick_app(_m.gh_app.apps_dir(), repo)
                if not picked:
                    return None
                folder, key, app = picked
            held = _APP_TOKENS.get(folder, ())
            if held is None:
                return None
            if not held or held[1] - _m.time.time() < _m.APP_TOKEN_FLOOR:
                held = _APP_TOKENS[folder] = _m.mint_app_token(app["app_id"], app["installation_id"], key)
        except Exception as e:  # the App only saves budget, so no fault of it stops a read
            _APP_TOKENS[folder] = None  # the folder of the App that failed
            print(f"merge: the App token could not be made ({type(e).__name__}: {' '.join(str(e).split())[:200]}), so this run reads with the owner's login {APP_CITE}.", file=_m.sys.stderr)
            return None
    return held[0]

def drop_app_token(token):
    """Forget a token GitHub answered 401, so the next App read mints again."""
    with _APP_LOCK:
        for folder, held in list(_APP_TOKENS.items()):
            if held and held[0] == token:
                del _APP_TOKENS[folder]
