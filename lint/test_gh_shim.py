#!/usr/bin/env python3
"""Fixture suite for the gh shim bin/gh (macOS and Linux). Run: python3 lint/test_gh_shim.py -v

bin/gh sits ahead of the real gh on PATH. With CLAUDECODE set, a REST read of a repo that app.json lists
(`gh api` GET, `gh run list|view`, `gh pr diff`) runs with a GitHub App installation token that the shim mints
from the App folder (CLAUDE_MERGE_APP_DIR: key.pem, app.json, token.json). Every other call runs with the owner's
login. A refused App read (HTTP 401, 403 or 429, or "Resource not accessible by integration") runs again as the
owner, and a 401 also drops the cached token.

Each case runs `gh` by name through sh, on a PATH the case builds: the shim (only when bin/gh exists), a fake gh
that logs the GH_TOKEN it was given, and the tools the shim needs. The real gh is never on that PATH. The mint
POSTs to a stub on 127.0.0.1 (CLAUDE_GH_APP_API, a provisional seam: see Input Needed in the report), so no case
reaches the network. The App key is a throwaway RSA key from openssl, made once per run.

The stub-folder helpers come from lint/test_rm_shim.py (ShimHarness), the one home of a shim suite's helpers.
The cache cases and the two-process case sit in their own classes, so the cache can be dropped without the routes.
"""
import base64, http.server, json, os, re, shutil, stat, subprocess, sys, tempfile, threading, unittest

import _test_temp  # test-temp-standard: one run folder per run (lint/_test_temp.py)
from test_rm_shim import ShimHarness  # the shared stub-folder helpers (one home)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHIM = os.environ.get("GH_SHIM_UNDER_TEST") or os.path.join(ROOT, "bin", "gh")
REPO = "swlshiv/claude-settings"  # the repo app.json lists
OTHER = "someone/elsewhere"  # a repo app.json does not list
APP_ID, INSTALLATION_ID = 4242, 77  # app.json's ids; the mint POSTs to this installation
APP_TOKEN = "ghs_test_"  # every App token the mint stub returns starts so
APP_API_ENV = "CLAUDE_GH_APP_API"  # PROVISIONAL seam: the API base the mint POSTs to. The product needs it; see Input Needed
FAR_FUTURE = "2099-01-01T00:00:00Z"  # expires_at of a token with time left
EXPIRED = "1970-01-01T00:00:00Z"  # expires_at of a token under the floor
TOOLS = ("uname", "dirname", "cat", "git", "openssl")  # symlinked onto the case's PATH; sh and python3 are added too
REFUSALS = ("403", "resource", "429", "401")  # each FAKE_GH_APP_FAIL value a refused App read can get
READ = ["api", "-X", "GET", "repos/%s/pulls" % REPO]  # the App's read in most cases

# The real gh's stand-in. It logs the token gh would use (GH_TOKEN, else GITHUB_TOKEN, else "UNSET") and its argv, one line
# per run. An App token gets the refusal FAKE_GH_APP_FAIL names and exits 1; any other run exits 0.
FAKE_GH = r'''tok=${GH_TOKEN-}
[ -n "$tok" ] || tok=${GITHUB_TOKEN-}
[ -n "$tok" ] || tok=UNSET
printf 'token %s argv %s\n' "$tok" "$*" >> "$FAKE_GH_LOG"
case $tok in ghs_test_*)
  case ${FAKE_GH_APP_FAIL-} in
    401) echo 'gh: Bad credentials (HTTP 401)' >&2; exit 1 ;;
    403) echo 'gh: Must have admin rights to Repository. (HTTP 403)' >&2; exit 1 ;;
    429) echo 'gh: API rate limit exceeded for installation ID 77. (HTTP 429)' >&2; exit 1 ;;
    resource) echo 'gh: Resource not accessible by integration (HTTP 403)' >&2; exit 1 ;;
  esac ;;
esac
echo '[]'
'''
CALL_LINE = re.compile(r"^token (\S+) argv (.*)$")

_RUN = []  # this run's folder, made at the first case
_KEY = []  # the throwaway App key's path, made at the first case that signs


def run_root():
    if not _RUN:
        _RUN.append(_test_temp.run_folder())
    return _RUN[0]


def throwaway_key():
    if not _KEY:
        path = os.path.join(run_root(), "throwaway-app-key.pem")
        subprocess.run(["openssl", "genrsa", "-out", path, "2048"], check=True, capture_output=True)
        _KEY.append(path)
    return _KEY[0]


def b64url_decode(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class MintStub:
    """The App's token endpoint on 127.0.0.1. Each POST gets the next token and the expiry in `expires`. With parties above
    one, a POST waits at a barrier until that many have arrived, so the processes mint at once. A lock that serialises
    them breaks the barrier after its cap, and that POST is answered anyway."""

    def __init__(self, parties=1):
        self.posts = []  # (request path, Authorization header) of each POST, oldest first
        self.expires = FAR_FUTURE
        self.lock = threading.Lock()
        self.barrier = threading.Barrier(parties, timeout=10) if parties > 1 else None
        stub = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                with stub.lock:
                    stub.posts.append((self.path, self.headers.get("Authorization", "")))
                    n = len(stub.posts)
                if stub.barrier is not None:
                    try:
                        stub.barrier.wait()
                    except threading.BrokenBarrierError:
                        pass
                body = json.dumps({"token": "%s%d" % (APP_TOKEN, n), "expires_at": stub.expires}).encode()
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.server.server_address[1]

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@unittest.skipIf(os.name == "nt", "posix shim; the install.ps1 half is a separate brief")
class GhCase(ShimHarness, unittest.TestCase):
    """One case's fixture: a fake HOME, a git checkout whose origin is REPO, an App folder whose app.json lists REPO, a mint
    stub, and the PATH the module docstring describes. The env is built from nothing, so no owner token, GH_REPO or
    CLAUDE_GH_OWNER leaks in; a case sets one with a keyword argument."""

    parties = 1  # the mint stub's barrier: 2 only in the case that mints from two processes at once

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="gh-shim-", dir=run_root())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = self.path("home")
        os.makedirs(self.home)
        self.app = self.path("app")
        os.makedirs(self.app)
        self.log = self.path("calls.log")  # FAKE_GH_LOG
        self.work = self.path("work")
        self.checkout(self.work, "https://github.com/%s.git" % REPO)
        self.mint = MintStub(self.parties)
        self.addCleanup(self.mint.close)
        self.write_app()
        self.shimbin = self.bindir("shimbin")  # empty unless bin/gh exists, so `gh` resolves to the fake until the shim lands
        if os.path.exists(SHIM):
            os.symlink(SHIM, os.path.join(self.shimbin, "gh"))
        self.fakebin = self.bindir("fakebin")
        self.exe(self.fakebin, "gh", FAKE_GH)
        tools = {t: shutil.which(t) for t in TOOLS}
        self.toolsbin = self.bindir("tools", sh="/bin/sh", python3=sys.executable, **{t: p for t, p in tools.items() if p})

    def checkout(self, d, origin):
        """A git checkout at d whose origin is origin. No fetch: `git remote add` writes config only."""
        os.makedirs(d)
        env = {"PATH": os.environ.get("PATH", ""), "HOME": self.home, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        subprocess.run(["git", "init", "-q", d], check=True, env=env, capture_output=True)
        subprocess.run(["git", "-C", d, "remote", "add", "origin", origin], check=True, env=env, capture_output=True)

    def write_app(self, repos=(REPO,), app_json=True):
        """The App folder: the throwaway key as key.pem, and app.json that lists repos (no app.json when app_json is False)."""
        shutil.copyfile(throwaway_key(), os.path.join(self.app, "key.pem"))
        if app_json:
            with open(os.path.join(self.app, "app.json"), "w", encoding="utf-8") as f:
                json.dump({"app_id": APP_ID, "installation_id": INSTALLATION_ID, "repos": list(repos)}, f)

    def env(self, claude=True, **extra):
        """The child's whole environment. claude=False leaves CLAUDECODE unset. A keyword whose value is None is removed."""
        env = {"PATH": os.pathsep.join([self.shimbin, self.fakebin, self.toolsbin]), "HOME": self.home,
               "CLAUDE_MERGE_APP_DIR": self.app, "FAKE_GH_LOG": self.log, APP_API_ENV: self.mint.url,
               "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        if claude:
            env["CLAUDECODE"] = "1"
        for k, v in extra.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
        return env

    def gh_argv(self, args):
        """`gh ARGS` run the way a child of a Claude session runs it: through sh, so the lookup is the child's PATH."""
        return ["/bin/sh", "-c", 'gh "$@"', "sh", *args]

    def gh(self, *args, cwd=None, claude=True, **extra):
        return self.run_in(self.gh_argv(args), timeout=60, cwd=cwd or self.work, env=self.env(claude, **extra))

    def clear_log(self):
        if os.path.exists(self.log):
            os.remove(self.log)

    def sent(self):
        """(GH_TOKEN the child saw, argv) of each gh run this case made, oldest first. The token is UNSET when the child had none."""
        try:
            with open(self.log, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except FileNotFoundError:
            return []
        return [m.groups() for m in map(CALL_LINE.match, lines) if m]

    def assertSent(self, args, want, **kw):
        """Run `gh ARGS`, and check its last run. want is True for an App token, False for the owner's login (UNSET), or an
        exact token. The argv must be the call's own. Returns the subprocess result."""
        self.clear_log()
        r = self.gh(*args, **kw)
        what = "gh " + " ".join(args)
        got = self.sent()
        self.assertTrue(got, "`%s` ran no gh at all: %s" % (what, (r.stdout + r.stderr).strip()))
        token, argv = got[-1]
        if want is True:
            self.assertTrue(token.startswith(APP_TOKEN), "`%s` was sent with %r, want the App token" % (what, token))
        elif want is False:
            self.assertEqual(token, "UNSET", "`%s` was sent with a token, want the owner's login" % what)
        else:
            self.assertEqual(token, want, "`%s` was sent with %r, want %r" % (what, token, want))
        self.assertEqual(argv, " ".join(args), "`%s` reached gh with other arguments: %r" % (what, argv))
        return r


class GhAppRoutes(GhCase):
    """The calls the App may read go with its token. The mint is judged by app.json."""

    def test_a_read_of_a_listed_repo_is_sent_with_the_app_token(self):
        cases = (
            ("api -X GET", READ),
            ("api -X GET with a query", READ + ["-f", "state=open"]),
            ("api with no -X and no fields", ["api", "repos/%s/pulls" % REPO]),
            ("run list -R", ["run", "list", "-R", REPO]),
            ("run view -R", ["run", "view", "123", "-R", REPO]),
            ("pr diff -R", ["pr", "diff", "12", "-R", REPO]),
        )
        for label, args in cases:
            with self.subTest(label):
                self.assertSent(args, want=True)

    def test_the_mint_posts_a_jwt_signed_with_the_app_key_for_the_installation_in_app_json(self):
        self.clear_log()
        self.gh(*READ)
        self.assertTrue(self.mint.posts, "the App read made no mint call (the token POST), so no App token was minted")
        path, auth = self.mint.posts[0]
        self.assertEqual(path, "/app/installations/%d/access_tokens" % INSTALLATION_ID, "the mint POSTed to %r" % path)
        self.assertTrue(auth.startswith("Bearer "), "the mint sent no Bearer JWT: %r" % auth[:20])
        parts = auth[len("Bearer "):].split(".")
        self.assertEqual(len(parts), 3, "the Bearer value is not a three-part JWT")
        claims = json.loads(b64url_decode(parts[1]))
        self.assertEqual(str(claims.get("iss")), str(APP_ID), "the JWT's iss is not the App id in app.json: %r" % claims.get("iss"))

    def test_a_read_that_succeeds_with_the_app_token_is_not_sent_again(self):
        self.clear_log()
        r = self.gh(*READ)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = self.sent()
        self.assertEqual(len(got), 1, "a read that succeeded ran gh %d times, want once: %r" % (len(got), got))
        self.assertTrue(got[0][0].startswith(APP_TOKEN), "the read was sent with %r, want the App token" % got[0][0])

    def test_a_refused_app_read_runs_again_as_the_owner_and_the_owners_answer_stands(self):
        # A 401 also drops the cached token; GhAppTokenCache checks that. Here only the rerun and its exit code count.
        for refusal in REFUSALS:
            with self.subTest(refusal=refusal):
                self.clear_log()
                r = self.gh(*READ, FAKE_GH_APP_FAIL=refusal)
                got = self.sent()
                self.assertEqual(len(got), 2, "a refused App read (%s) ran gh %d times, want the App call then the owner's rerun: %r"
                                 % (refusal, len(got), got))
                self.assertTrue(got[0][0].startswith(APP_TOKEN), "the refused read (%s) was first sent with %r, want the App token"
                                % (refusal, got[0][0]))
                self.assertEqual(got[1][0], "UNSET", "the rerun after a refused App read (%s) was sent with %r, want the owner's login"
                                 % (refusal, got[1][0]))
                self.assertEqual(r.returncode, 0, "the owner's rerun after %s exited %d: %s" % (refusal, r.returncode, r.stderr))

    def test_the_repo_comes_from_R_then_GH_REPO_then_the_route_then_the_origin(self):
        elsewhere = self.path("elsewhere")
        self.checkout(elsewhere, "https://github.com/%s.git" % OTHER)
        ssh = self.path("ssh-origin")
        self.checkout(ssh, "git@github.com:%s.git" % REPO)
        # (label, argv, cwd, keyword env, want): the App token when the repo is listed, the owner's login when it is not.
        cases = (
            ("pr diff: origin is the listed repo", ["pr", "diff", "12"], self.work, {}, True),
            ("-R names an unlisted repo: origin is listed", ["pr", "diff", "12", "-R", OTHER], self.work, {}, False),
            ("--repo names the listed repo: origin is not", ["pr", "diff", "12", "--repo", REPO], elsewhere, {}, True),
            ("GH_REPO names the listed repo: origin is not", ["pr", "diff", "12"], elsewhere, {"GH_REPO": REPO}, True),
            ("GH_REPO names an unlisted repo: origin is listed", ["pr", "diff", "12"], self.work, {"GH_REPO": OTHER}, False),
            ("GH_REPO unlisted beats the route's listed repo", READ, self.work, {"GH_REPO": OTHER}, False),
            ("ssh origin of the listed repo", ["run", "list"], ssh, {}, True),
        )
        for label, args, cwd, extra, want in cases:
            with self.subTest(label):
                self.assertSent(args, want=want, cwd=cwd, **extra)


class GhOwnerCalls(GhCase):
    """Every call that is not an App read goes with the owner's login. These pass on the old tree too: they are the controls."""

    def test_a_write_or_graphql_call_goes_with_the_owner_login(self):
        cases = (
            ("api POST by fields, on a listed repo", ["api", "repos/%s/issues" % REPO, "-f", "title=x"]),
            ("api PATCH", ["api", "-X", "PATCH", "repos/%s/pulls/12" % REPO, "-f", "state=closed"]),
            ("api graphql by fields", ["api", "graphql", "-f", "query=query{viewer{login}}"]),
            ("api -X GET graphql", ["api", "-X", "GET", "graphql", "-f", "query=query{viewer{login}}"]),
        )
        for label, args in cases:
            with self.subTest(label):
                self.assertSent(args, want=False)

    def test_a_call_outside_the_app_reads_goes_with_the_owner_login(self):
        cases = (
            ("api user", ["api", "user"]),
            ("api GET of an unlisted repo", ["api", "-X", "GET", "repos/%s/pulls" % OTHER]),
            ("api GET with @me in it", ["api", "-X", "GET", "repos/%s/pulls" % REPO, "-f", "assignee=@me"]),
            ("pr view", ["pr", "view", "12"]),
            ("auth status", ["auth", "status"]),
            ("run watch", ["run", "watch", "123", "-R", REPO]),
        )
        for label, args in cases:
            with self.subTest(label):
                self.assertSent(args, want=False)


class GhPassThrough(GhCase):
    """The calls the shim hands on at once, with no App judgement: CLAUDECODE unset, a token already set, no app.json."""

    def test_with_CLAUDECODE_unset_no_python_starts_and_the_owner_runs_the_call(self):
        recdir = self.path("py")
        self.recorder(os.path.join(recdir, "bin"), "python3")  # a stub that logs each start; first on PATH
        path = os.pathsep.join([self.shimbin, self.fakebin, os.path.join(recdir, "bin"), self.toolsbin])
        self.clear_log()
        r = self.gh(*READ, claude=False, PATH=path)
        self.assertEqual(self.calls(recdir), [], "python started with CLAUDECODE unset: %r" % self.calls(recdir))
        got = self.sent()
        self.assertEqual(got, [("UNSET", " ".join(READ))], "the owner's run was %r (exit %d: %s)" % (got, r.returncode, r.stderr))

    def test_a_token_already_set_passes_the_call_untouched(self):
        cases = (("GH_TOKEN", {"GH_TOKEN": "owner_token_abc"}, "owner_token_abc"),
                 ("GITHUB_TOKEN", {"GITHUB_TOKEN": "owner_token_def"}, "owner_token_def"),
                 ("CLAUDE_GH_OWNER", {"CLAUDE_GH_OWNER": "1"}, False))
        for label, extra, want in cases:
            with self.subTest(label):
                self.mint.posts.clear()
                self.assertSent(READ, want=want, **extra)
                self.assertEqual(self.mint.posts, [], "%s set, yet the App minted a token" % label)

    def test_an_app_folder_with_no_app_json_passes_every_read_to_the_owner(self):
        self.write_app(app_json=False)
        self.mint.posts.clear()
        self.assertSent(READ, want=False)
        self.assertEqual(self.mint.posts, [], "no app.json, yet the App minted a token")


class GhAppTokenCache(GhCase):
    """token.json in the App folder: written 0600 through a temp file, reused while it has time left, minted again under the
    floor, and dropped on a 401. Droppable with the cache: the owner has not yet granted it (see the report)."""

    def token_file(self):
        return os.path.join(self.app, "token.json")

    def test_the_token_is_cached_in_token_json_with_mode_0600_and_no_temp_file_left(self):
        self.clear_log()
        self.gh(*READ)
        self.assertTrue(os.path.isfile(self.token_file()), "the App token was not cached in token.json")
        mode = stat.S_IMODE(os.stat(self.token_file()).st_mode)
        self.assertEqual(mode, 0o600, "token.json is mode %o, want 600" % mode)
        names = sorted(os.listdir(self.app))
        self.assertEqual(names, ["app.json", "key.pem", "token.json"], "the App folder holds %r after a mint: a temp file was left" % names)
        got = self.sent()
        self.assertTrue(got and got[-1][0].startswith(APP_TOKEN), "the read was sent with %r, want the App token" % (got[-1][0] if got else None))

    def test_a_cached_token_with_time_left_is_reused_without_a_mint(self):
        self.mint.expires = FAR_FUTURE
        self.assertSent(READ, want=True)
        self.assertEqual(len(self.mint.posts), 1, "the first App read minted %d times, want 1" % len(self.mint.posts))
        first = self.sent()[-1][0]
        self.assertSent(READ, want=first)
        self.assertEqual(len(self.mint.posts), 1, "the second App read minted again: %d mints, want 1" % len(self.mint.posts))

    def test_a_token_under_the_floor_is_minted_again(self):
        self.mint.expires = EXPIRED  # no time left: under the floor from the first read on
        self.assertSent(READ, want=True)
        self.assertSent(READ, want=True)
        self.assertEqual(len(self.mint.posts), 2, "two App reads under the floor made %d mints, want 2" % len(self.mint.posts))

    def test_a_401_drops_the_cached_token_so_the_next_read_mints(self):
        self.mint.expires = FAR_FUTURE
        self.assertSent(READ, want=False, FAKE_GH_APP_FAIL="401")  # the App read is refused and the owner's rerun answers
        self.assertSent(READ, want=False, FAKE_GH_APP_FAIL="401")
        self.assertEqual(len(self.mint.posts), 2, "after a 401 the next App read did not mint: %d mints, want 2 (the 401 must drop the cached token)"
                         % len(self.mint.posts))


class GhAppTokenRace(GhCase):
    """Two processes mint at once into one App folder. Droppable with the cache, as GhAppTokenCache is."""

    parties = 2  # the stub holds each POST until both have arrived, so the two mints overlap

    def test_two_processes_minting_at_once_leave_one_valid_token_file(self):
        self.clear_log()
        procs = [subprocess.Popen(self.gh_argv(READ), cwd=self.work, env=self.env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                 for _ in range(2)]
        outs = []
        for p in procs:
            try:
                _out, err = p.communicate(timeout=60)
            except subprocess.TimeoutExpired:
                p.kill()
                self.fail("a process that minted at once did not exit within 60s")
            outs.append((p.returncode, err))
        self.assertEqual([rc for rc, _ in outs], [0, 0], "a process that minted at once exited non-zero: %r" % outs)
        self.assertEqual(len(self.mint.posts), 2, "two processes made %d mints, want 2 (the two runs must overlap)" % len(self.mint.posts))
        sent = [tok for tok, _ in self.sent()]
        self.assertEqual(len(sent), 2, "two processes made %d gh runs, want 2" % len(sent))
        self.assertTrue(all(t.startswith(APP_TOKEN) for t in sent), "a process that minted at once was sent %r, want App tokens" % sent)
        self.assertTrue(os.path.isfile(os.path.join(self.app, "token.json")), "two processes minted at once and token.json is missing")
        mode = stat.S_IMODE(os.stat(os.path.join(self.app, "token.json")).st_mode)
        self.assertEqual(mode, 0o600, "token.json is mode %o after two mints, want 600" % mode)
        with open(os.path.join(self.app, "token.json"), encoding="utf-8") as f:
            text = f.read()
        self.assertTrue(json.loads(text), "token.json is not one valid JSON document: %r" % text[:80])
        self.assertTrue(any(t in text for t in sent), "token.json holds neither token the two processes got: %r" % text[:80])
        names = sorted(os.listdir(self.app))
        self.assertEqual(names, ["app.json", "key.pem", "token.json"], "the App folder holds %r after two mints: a temp file was left" % names)


if __name__ == "__main__":
    unittest.main()
