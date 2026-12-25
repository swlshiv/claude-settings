#!/usr/bin/env python3
"""Fixture suite for the gh shim bin/gh (macOS and Linux). Run: python3 lint/test_gh_shim.py -v

bin/gh sits ahead of the real gh on PATH. With CLAUDECODE set, a REST read of a repo that an App lists
(`gh api` GET, `gh run list|view`, `gh pr diff`) runs with a GitHub App installation token that the shim mints
from that App's folder under CLAUDE_GH_APPS_DIR (key.pem, app.json, token.json). The App is the one whose repos list
the repo, else the App listing "*", else none. Every other call runs with the owner's login. The merge tool's
CLAUDE_MERGE_APP_DIR is never read. A refused App read (HTTP 401, 403, 404 or 429, or "Resource not accessible by integration") runs again as the
owner, and a 401 also drops the cached token.

Each case runs `gh` by name through sh, on a PATH the case builds: the shim (only when bin/gh exists), a fake gh
that logs the GH_TOKEN it was given, and the tools the shim needs. The real gh is never on that PATH. The mint
POSTs to a stub on 127.0.0.1 (CLAUDE_GH_APP_API, a provisional seam: see Input Needed in the report), so no case
reaches the network. The App key is a throwaway RSA key from openssl, made once per run.

The stub-folder helpers come from lint/test_rm_shim.py (ShimHarness), the one home of a shim suite's helpers.
The cache cases and the two-process case sit in their own classes, so the cache can be dropped without the routes.
"""
import base64, http.server, json, os, re, shutil, stat, subprocess, sys, tempfile, threading, unittest
from unittest import mock

import _test_temp  # test-temp-standard: one run folder per run (lint/_test_temp.py)
from test_rm_shim import ShimHarness  # the shared stub-folder helpers (one home)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import gh_app  # noqa: E402  the shim's judge; GhRunAsOwner calls its run_as_owner
sys.path.append(os.path.join(ROOT, "testing"))
import slow_git  # noqa: E402  the short read window and the slow git (testing/slow_git.py)
SHIM = os.environ.get("GH_SHIM_UNDER_TEST") or os.path.join(ROOT, "bin", "gh")
REPO = "swlshiv/claude-settings"  # the repo app.json lists
OTHER = "someone/elsewhere"  # a repo app.json does not list
APP_ID, INSTALLATION_ID = 4242, 77  # the repo's own App: its app.json lists REPO; the mint POSTs to its installation
SHARED_APP_ID, SHARED_INSTALLATION_ID = 5151, 88  # the shared App, whose app.json lists "*"
DEGEN, QMAX = "someone/degen", "someone/q_max"  # repos that only other Apps list
APPS_ENV = "CLAUDE_GH_APPS_DIR"  # the folder of App folders the shim reads
APP_TOKEN = "ghs_test_"  # every App token the mint stub returns starts so
APP_API_ENV = "CLAUDE_GH_APP_API"  # PROVISIONAL seam: the API base the mint POSTs to. The product needs it; see Input Needed
FAR_FUTURE = "2099-01-01T00:00:00Z"  # expires_at of a token with time left
EXPIRED = "1970-01-01T00:00:00Z"  # expires_at of a token under the floor
TOOLS = ("uname", "dirname", "cat", "git", "openssl")  # symlinked onto the case's PATH; sh and python3 are added too
REFUSALS = ("403", "resource", "429", "401", "404")  # each FAKE_GH_APP_FAIL value a refused App read can get
READ = ["api", "-X", "GET", "repos/%s/pulls" % REPO]  # the App's read in most cases

# The real gh's stand-in. It logs the token gh would use (GH_TOKEN, else GITHUB_TOKEN, else "UNSET") and its argv, one line
# per run. An App token gets the refusal FAKE_GH_APP_FAIL names and exits 1; any other run exits 0.
FAKE_GH = r'''tok=${GH_TOKEN-}
[ -n "$tok" ] || tok=${GITHUB_TOKEN-}
[ -n "$tok" ] || tok=UNSET
printf 'token %s argv %s\n' "$tok" "$*" >> "$FAKE_GH_LOG"
printf 'msys %s\n' "${MSYS2_ARG_CONV_EXCL-UNSET}" >> "$FAKE_GH_LOG"
case $tok in ghs_test_*)
  case ${FAKE_GH_APP_FAIL-} in
    401) echo 'gh: Bad credentials (HTTP 401)' >&2; exit 1 ;;
    403) echo 'gh: Must have admin rights to Repository. (HTTP 403)' >&2; exit 1 ;;
    404) echo 'gh: Not Found (HTTP 404)' >&2; exit 1 ;;
    429) echo 'gh: API rate limit exceeded for installation ID 77. (HTTP 429)' >&2; exit 1 ;;
    resource) echo 'gh: Resource not accessible by integration (HTTP 403)' >&2; exit 1 ;;
  esac ;;
esac
case ${FAKE_GH_ECHO-} in
  out) echo "echoed $tok" ;;
  err) echo "echoed $tok" >&2 ;;
esac
echo '[]'
'''
CALL_LINE = re.compile(r"^token (\S+) argv (.*)$")
MSYS_LINE = re.compile(r"^msys (.*)$")  # the MSYS2_ARG_CONV_EXCL each fake gh run saw, one line per run, after its token line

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
        self.status = 201  # the reply code of each POST: a case sets 500 to make every mint fail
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
                self.send_response(stub.status)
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
    """One case's fixture: a fake HOME, a git checkout whose origin is REPO, an apps folder whose own App lists REPO, a mint
    stub, and the PATH the module docstring describes. The env is built from nothing, so no owner token, GH_REPO or
    CLAUDE_GH_OWNER leaks in; a case sets one with a keyword argument."""

    parties = 1  # the mint stub's barrier: 2 only in the case that mints from two processes at once

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="gh-shim-", dir=run_root())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = self.path("home")
        os.makedirs(self.home)
        self.apps = self.path("apps")  # CLAUDE_GH_APPS_DIR: one folder per App
        os.makedirs(self.apps)
        self.log = self.path("calls.log")  # FAKE_GH_LOG
        self.work = self.path("work")
        self.checkout(self.work, "https://github.com/%s.git" % REPO)
        self.mint = MintStub(self.parties)
        self.addCleanup(self.mint.close)
        self.app = self.write_app()  # the repo's own App: most cases read with it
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

    def make_app(self, folder, repos=(REPO,), app_id=APP_ID, installation_id=INSTALLATION_ID, app_json=True):
        """An App folder at folder: the throwaway key as key.pem, and app.json that lists repos. With app_json False there is
        no app.json, even one written before. Returns folder."""
        os.makedirs(folder, exist_ok=True)
        shutil.copyfile(throwaway_key(), os.path.join(folder, "key.pem"))
        path = os.path.join(folder, "app.json")
        if app_json:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"app_id": app_id, "installation_id": installation_id, "repos": list(repos)}, f)
        elif os.path.exists(path):
            os.remove(path)
        return folder

    def write_app(self, name="claude-settings", **kw):
        """An App folder named name under CLAUDE_GH_APPS_DIR. Returns its path."""
        return self.make_app(os.path.join(self.apps, name), **kw)

    def add_shared(self):
        """The shared App, whose app.json lists every repo. Named to sort before the repo's own App, so a pick by folder
        order fails. Returns its folder."""
        return self.write_app(name="aaa-shared", repos=("*",), app_id=SHARED_APP_ID, installation_id=SHARED_INSTALLATION_ID)

    def gitbash_uname(self):
        """A folder holding a uname that prints Git Bash's MINGW64 kernel, made at the first call."""
        d = self.path("gitbash")
        if not os.path.isdir(d):
            self.exe(d, "uname", "echo MINGW64_NT-10.0")
        return d

    def env(self, claude=True, mingw=False, **extra):
        """The child's whole environment. claude=False leaves CLAUDECODE unset. mingw=True puts the MINGW64 uname first on PATH,
        so `uname -s` reads as it does in Git Bash. A keyword whose value is None is removed."""
        dirs = [self.shimbin, self.fakebin, self.toolsbin]
        if mingw:
            dirs.insert(0, self.gitbash_uname())
        env = {"PATH": os.pathsep.join(dirs), "HOME": self.home,
               APPS_ENV: self.apps, "FAKE_GH_LOG": self.log, APP_API_ENV: self.mint.url,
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

    def log_lines(self):
        """Every line the fake gh wrote this case, oldest first."""
        try:
            with open(self.log, encoding="utf-8") as f:
                return f.read().splitlines()
        except FileNotFoundError:
            return []

    def sent(self):
        """(GH_TOKEN the child saw, argv) of each gh run this case made, oldest first. The token is UNSET when the child had none."""
        return [m.groups() for m in map(CALL_LINE.match, self.log_lines()) if m]

    def msys_seen(self):
        """The MSYS2_ARG_CONV_EXCL each gh run this case made saw, oldest first. UNSET when the child had none."""
        return [m.group(1) for m in map(MSYS_LINE.match, self.log_lines()) if m]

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
    """The calls the App may read go with its token, and nothing the shim prints of them holds that token. The mint is judged by app.json."""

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
        with self.subTest("api -X GET under Git Bash: uname says MINGW64"):
            self.assertSent(READ, want=True, mingw=True)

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
        for mingw in (False, True):  # True: the same read under Git Bash's uname; False is its control
            for refusal in REFUSALS:
                with self.subTest(refusal=refusal, mingw=mingw):
                    self.clear_log()
                    r = self.gh(*READ, mingw=mingw, FAKE_GH_APP_FAIL=refusal)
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

    def test_the_origin_read_outlasts_a_hooks_silence_window(self):
        # the shim is no hook: a slow origin read takes the long hang stop, so the App still reads the repo
        slow = slow_git.slow(self.path("slow"))
        ps = self.bindir("psbin", ps=shutil.which("ps"))  # the hang stop reads CPU time from ps
        path = os.pathsep.join([slow.bin, self.env()["PATH"], ps])
        self.clear_log()
        r = self.gh("run", "list", PATH=path, SLOW_GIT_LOG=slow.log)
        started, stopped = slow_git.reads(slow.log)
        self.assertEqual(len(started), 1, "scope: the shim reads the origin once: %r" % started)
        self.assertIn("remote get-url origin", started[0], "scope: the shim's one git read is not the origin read")
        self.assertEqual(stopped, [], "the origin read was stopped on the hook's silence window: %s" % r.stderr)
        self.assertTrue(self.sent()[-1][0].startswith(APP_TOKEN), "the read went with the owner's login, not the App token")

    def test_a_token_the_call_echoes_is_redacted_in_what_the_shim_prints(self):
        for stream in ("out", "err"):
            with self.subTest(stream=stream):
                self.clear_log()
                r = self.gh(*READ, FAKE_GH_ECHO=stream)
                got = self.sent()
                self.assertTrue(got and got[0][0].startswith(APP_TOKEN),
                                "the read that echoes its token was sent with %r, want the App token" % (got[0][0] if got else None))
                token = got[0][0]
                printed = r.stdout if stream == "out" else r.stderr
                self.assertIn("echoed", printed, "the fake gh's echo did not reach the shim's %s: %r" % (stream, printed))
                self.assertNotIn(token, r.stdout + r.stderr, "the shim printed the App token on %s: %r" % (stream, r.stdout + r.stderr))

    def test_bin_gh_sets_MSYS2_ARG_CONV_EXCL_to_repos_before_python_starts(self):
        """Git Bash rewrites an argument such as /repos/o/r before it starts a native program, and the route would miss it. The shim
        appends /repos/ to the value the person set, before it starts python. The fake gh is a child of python, so the value it
        logs is the one python started with."""
        cases = (
            ("unset", None, "/repos/"),
            ("set to another list", "/opt/keep", "/opt/keep;/repos/"),
        )
        for label, before, want in cases:
            with self.subTest(label):
                self.clear_log()
                r = self.gh(*READ, MSYS2_ARG_CONV_EXCL=before)
                self.assertEqual(r.returncode, 0, r.stderr)
                seen = self.msys_seen()
                self.assertEqual(seen, [want], "the judged read saw MSYS2_ARG_CONV_EXCL %r, want %r" % (seen, want))

    def test_a_token_with_the_session_login_set_is_judged_as_if_no_token_were_set(self):
        """A set GH_TOKEN or GITHUB_TOKEN does not stop an App read, with or without CLAUDE_GH_SESSION_LOGIN (owner, 2026-12-24 18:33 CST:
        "gotcha get that fixed mechanically please"). Every other call keeps the caller's token, and a refused App read runs again with it."""
        for login in (None, "1"):
            for name, value in (("GH_TOKEN", "owner_token_abc"), ("GITHUB_TOKEN", "owner_token_def")):
                env = {name: value, "CLAUDE_GH_SESSION_LOGIN": login}
                with self.subTest("%s, login %s, an App read" % (name, login)):
                    self.assertSent(READ, want=True, **env)
                for arm, args, call_extra in (
                    ("a write on a listed repo", ["pr", "comment", "12", "--body", "x"], {}),
                    ("an api write on a listed repo", ["api", "repos/%s/issues" % REPO, "-f", "title=x"], {}),
                    ("an unlisted repo", ["api", "-X", "GET", "repos/%s/pulls" % OTHER], {}),
                    ("a refused App read", READ, {"FAKE_GH_APP_FAIL": "403"}),
                ):
                    with self.subTest("%s, login %s, %s" % (name, login, arm)):
                        self.assertSent(args, want=value, **env, **call_extra)


class GhAppPicks(GhCase):
    """Which App reads a repo when several App folders exist: the App whose repos list it, else the App listing "*", else
    the owner. An App is judged by the mint: the installation in its path and the App id in its JWT. The two owner cases
    pass on the old tree too: they are the controls."""

    def minted(self):
        """(installation path, App id) of each mint this case made, oldest first."""
        out = []
        for path, auth in self.mint.posts:
            claims = json.loads(b64url_decode(auth[len("Bearer "):].split(".")[1]))
            out.append((path, str(claims.get("iss"))))
        return out

    def mint_path(self, installation):
        return "/app/installations/%d/access_tokens" % installation

    def test_the_apps_folder_defaults_to_home_config_claude_gh_apps(self):
        self.make_app(os.path.join(self.home, ".config", "claude-gh-apps", "claude-settings"), app_id=6060, installation_id=99)
        self.assertSent(READ, want=True, CLAUDE_GH_APPS_DIR=None)  # unset: the App is found under HOME
        self.assertEqual(self.minted(), [(self.mint_path(99), "6060")],
                         "with CLAUDE_GH_APPS_DIR unset the read minted %r, want the App in ~/.config/claude-gh-apps" % self.minted())

    def test_the_repos_own_app_wins_over_the_shared_app(self):
        self.add_shared()
        self.assertSent(READ, want=True)
        self.assertEqual(self.minted(), [(self.mint_path(INSTALLATION_ID), str(APP_ID))],
                         "a read of the repo minted %r, want its own App only" % self.minted())

    def test_an_unlisted_repo_goes_with_the_shared_app(self):
        self.add_shared()
        self.assertSent(["api", "-X", "GET", "repos/%s/pulls" % OTHER], want=True)
        self.assertEqual(self.minted(), [(self.mint_path(SHARED_INSTALLATION_ID), str(SHARED_APP_ID))],
                         "a read of an unlisted repo minted %r, want the shared App" % self.minted())

    def test_with_no_shared_app_an_unlisted_repo_goes_with_the_owner(self):
        self.write_app(name="degen", repos=(DEGEN,), app_id=7001, installation_id=71)
        self.write_app(name="q_max", repos=(QMAX,), app_id=7002, installation_id=72)
        self.assertSent(["api", "-X", "GET", "repos/%s/pulls" % OTHER], want=False)
        self.assertEqual(self.minted(), [], "a read of an unlisted repo with no shared App minted %r, want the owner's login"
                         % self.minted())

    def test_the_merge_tool_app_dir_set_with_no_apps_folder_goes_with_the_owner(self):
        merge_app = self.make_app(self.path("merge-app"))  # lists REPO: the merge tool's App, which the shim never reads
        self.assertSent(READ, want=False, CLAUDE_GH_APPS_DIR=self.path("no-apps"), CLAUDE_MERGE_APP_DIR=merge_app)
        self.assertEqual(self.minted(), [], "the merge tool's App minted %r: the shim reads CLAUDE_GH_APPS_DIR only" % self.minted())


class GhOwnerCalls(GhCase):
    """Every call that is not an App read goes with the owner's login."""

    def test_a_write_or_graphql_call_goes_with_the_owner_login(self):
        cases = (
            ("api POST by fields, on a listed repo", ["api", "repos/%s/issues" % REPO, "-f", "title=x"]),
            ("api PATCH", ["api", "-X", "PATCH", "repos/%s/pulls/12" % REPO, "-f", "state=closed"]),
            ("api POST by combined short flags -iXPOST, on a listed repo", ["api", "repos/%s/issues" % REPO, "-iXPOST"]),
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
    """The calls the shim hands on at once, with no App judgement: CLAUDECODE unset, CLAUDE_GH_OWNER set, no app.json."""

    def test_a_pass_through_starts_no_python_and_the_owner_runs_the_call(self):
        # CLAUDE_GH_OWNER exits at once even with the session login set: the owner's call, with no judge.
        cases = (
            ("CLAUDECODE unset", {"claude": False}),
            ("CLAUDE_GH_OWNER set, session login set", {"CLAUDE_GH_OWNER": "1", "CLAUDE_GH_SESSION_LOGIN": "1"}),
        )
        for n, (label, extra) in enumerate(cases):
            with self.subTest(label):
                recdir = self.path("py%d" % n)
                self.recorder(os.path.join(recdir, "bin"), "python3")  # a stub that logs each start; first on PATH
                path = os.pathsep.join([self.shimbin, self.fakebin, os.path.join(recdir, "bin"), self.toolsbin])
                self.clear_log()
                r = self.gh(*READ, PATH=path, **extra)
                self.assertEqual(self.calls(recdir), [], "python started (%s): %r" % (label, self.calls(recdir)))
                got = self.sent()
                self.assertEqual(got, [("UNSET", " ".join(READ))], "the owner's run (%s) was %r (exit %d: %s)" % (label, got, r.returncode, r.stderr))

    def test_a_token_already_set_passes_the_call_untouched(self):
        # CLAUDE_GH_OWNER is the one way to force the caller's login: a set token alone no longer does (owner, 2026-12-24 18:33 CST).
        cases = (("no token", {}, False), ("GH_TOKEN", {"GH_TOKEN": "owner_token_abc"}, "owner_token_abc"),
                 ("GITHUB_TOKEN", {"GITHUB_TOKEN": "owner_token_def"}, "owner_token_def"))
        for label, extra, want in cases:
            with self.subTest(label):
                self.mint.posts.clear()
                self.assertSent(READ, want=want, CLAUDE_GH_OWNER="1", **extra)
                self.assertEqual(self.mint.posts, [], "CLAUDE_GH_OWNER set (%s), yet the App minted a token" % label)

    def test_an_app_folder_with_no_app_json_passes_every_read_to_the_owner(self):
        self.write_app(app_json=False)
        self.mint.posts.clear()
        self.assertSent(READ, want=False)
        self.assertEqual(self.mint.posts, [], "no app.json, yet the App minted a token")


class GhAppTokenCache(GhCase):
    """token.json in the App folder: written 0600 through a temp file, reused while it has time left, minted again under the
    floor, and dropped on a 401. A failed mint is not tried again within a short window. Droppable with the cache: the owner
    has not yet granted it (see the report)."""

    def token_file(self):
        return os.path.join(self.app, "token.json")

    def test_the_token_is_cached_in_token_json_with_mode_0600_and_no_temp_file_left(self):
        self.clear_log()
        self.gh(*READ)
        self.assertTrue(os.path.isfile(self.token_file()), "the App token was not cached in token.json")
        if os.name != "nt":  # POSIX mode bits: Windows stat reports no 0600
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

    def test_a_failed_mint_is_not_tried_again_within_a_short_window(self):
        self.mint.status = 500  # every POST is refused, so each mint fails
        self.assertSent(READ, want=False)  # the failed mint sends the read with the owner's login
        self.assertEqual(len(self.mint.posts), 1, "the first App read made %d mint attempts, want 1" % len(self.mint.posts))
        self.assertSent(READ, want=False)
        self.assertEqual(len(self.mint.posts), 1, "a second App read within a short window made another mint attempt: %d attempts, want 1"
                         % len(self.mint.posts))

    def read_token_json(self, folder):
        """The text of folder's token.json, or "" when it is missing, so the assert names the miss and not a read error."""
        path = os.path.join(folder, "token.json")
        if not os.path.isfile(path):
            return ""
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_each_app_caches_its_own_token_json(self):
        shared = self.add_shared()
        self.mint.expires = FAR_FUTURE
        self.assertSent(READ, want=True)
        own_token = self.sent()[-1][0]
        self.assertSent(["api", "-X", "GET", "repos/%s/pulls" % OTHER], want=True)
        shared_token = self.sent()[-1][0]
        self.assertNotEqual(own_token, shared_token, "the two Apps were sent one token: %r" % own_token)
        own_text, shared_text = self.read_token_json(self.app), self.read_token_json(shared)
        self.assertIn(own_token, own_text, "the repo's App did not cache its token in its own token.json: %r" % own_text[:80])
        self.assertIn(shared_token, shared_text, "the shared App did not cache its token in its own token.json: %r" % shared_text[:80])
        self.assertNotIn(shared_token, own_text, "the repo's App's token.json holds the shared App's token")
        self.assertNotIn(own_token, shared_text, "the shared App's token.json holds the repo's App's token")
        self.assertEqual(len(self.mint.posts), 2, "two Apps made %d mints, want 2" % len(self.mint.posts))
        self.assertSent(READ, want=own_token)
        self.assertEqual(len(self.mint.posts), 2, "the repo's App minted again though its own token.json had time left")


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
        if os.name != "nt":  # POSIX mode bits: Windows stat reports no 0600
            mode = stat.S_IMODE(os.stat(os.path.join(self.app, "token.json")).st_mode)
            self.assertEqual(mode, 0o600, "token.json is mode %o after two mints, want 600" % mode)
        with open(os.path.join(self.app, "token.json"), encoding="utf-8") as f:
            text = f.read()
        self.assertTrue(json.loads(text), "token.json is not one valid JSON document: %r" % text[:80])
        self.assertTrue(any(t in text for t in sent), "token.json holds neither token the two processes got: %r" % text[:80])
        names = sorted(os.listdir(self.app))
        self.assertEqual(names, ["app.json", "key.pem", "token.json"], "the App folder holds %r after two mints: a temp file was left" % names)


class GhRunAsOwner(unittest.TestCase):
    """run_as_owner runs the real gh as the caller's own call. On POSIX it replaces the process with os.execv, so a killed shim
    kills gh. On Windows os.execv returns before the child ends, so gh runs as a child and the process exits with its code.
    Both arms run on every host: os.name is patched, the POSIX arm mocks os.execv, and the stub gh (a script on POSIX, a .cmd
    on Windows, which subprocess starts directly) exits 7."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="gh-owner-", dir=run_root())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def stub_gh(self):
        """A stub gh that exits 7: an sh script, or a .cmd on Windows, which CreateProcess starts directly."""
        if os.name == "nt":
            p, body = os.path.join(self.tmp, "gh.cmd"), "@exit /b 7\r\n"
        else:
            p, body = os.path.join(self.tmp, "gh"), "#!/bin/sh\nexit 7\n"
        with open(p, "w", newline="") as f:
            f.write(body)
        os.chmod(p, 0o755)
        return p

    def test_run_as_owner_execs_on_posix_and_exits_with_the_child_code_on_windows(self):
        stub = self.stub_gh()
        args = ["api", "-X", "GET", "repos/%s/pulls" % REPO]
        with self.subTest("posix"):
            with mock.patch.dict(os.environ), mock.patch("os.name", "posix"), mock.patch("os.execv") as execv:
                for name in ("GH_TOKEN", "GITHUB_TOKEN", "GH_REPO", "CLAUDE_GH_OWNER"):
                    os.environ.pop(name, None)
                gh_app.run_as_owner(stub, args)
            self.assertEqual(execv.call_args_list, [mock.call(stub, [stub, *args])],
                             "on POSIX run_as_owner called os.execv %r, want once with the real gh and its arguments" % (execv.call_args_list,))
        with self.subTest("nt"):
            exit_code = None
            with mock.patch.dict(os.environ), mock.patch("os.name", "nt"), mock.patch("os.execv") as execv:
                for name in ("GH_TOKEN", "GITHUB_TOKEN", "GH_REPO", "CLAUDE_GH_OWNER"):
                    os.environ.pop(name, None)
                try:
                    gh_app.run_as_owner(stub, args)
                except SystemExit as e:
                    exit_code = e.code
            self.assertEqual(execv.call_count, 0,
                             "on Windows run_as_owner called os.execv, which returns before the child ends; it must run gh as a child")
            self.assertEqual(exit_code, 7, "on Windows run_as_owner exited with %r, want the child's exit code 7" % (exit_code,))


class GhAppsDir(unittest.TestCase):
    """apps_dir reads HOME before expanduser, as bin/gh does. On Windows expanduser reads USERPROFILE, so a shell whose HOME
    names another folder would look for the Apps in the wrong place. Runs on every host: it only computes a path. Its red
    needs Windows, where expanduser reads USERPROFILE; on Linux the old code is green too."""

    def test_apps_dir_reads_home_before_userprofile(self):
        home = os.path.join(run_root(), "home")
        profile = os.path.join(run_root(), "profile")
        with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": profile}):
            os.environ.pop(APPS_ENV, None)
            got = gh_app.apps_dir()
        self.assertEqual(got, os.path.join(home, ".config", "claude-gh-apps"),
                         "apps_dir returned %r, want the folder under HOME; USERPROFILE must not decide it" % (got,))


if __name__ == "__main__":
    unittest.main()
