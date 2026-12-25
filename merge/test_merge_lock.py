#!/usr/bin/env python3
"""Lock cases of the merge tool (decision merge-split-by-family): the merge lock's backends, its expiry and extensions, its release,
its prose, its take through a cloud proxy, a take race and the unlock act, moved
out of merge/test_merge.py. Their bodies are unchanged, but for one qualifier: a body that named its base class Env now names it as
tm.Env.

Run: python3 merge/test_merge_lock.py
One class: python3 merge/test_merge_lock.py LockTtlFixed

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p`. LockHolder, PidAlive and SignalReleasesLock stay in test_merge.py.
"""
import ast
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_merge.py patches
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    Clock, FakeHost, NET_HOST, PLAIN_403_API, RATE_403, RATE_API_403, RATE_API_SECONDARY_403, RATE_LADDER, STDERR_HINT,
    assert_cites, assert_one_rate_wait_line, confirmed_takes, cpu_wait, disk_floor, gh_i, http_code_of, install_model_guard, merge_stamp_text,  # glossary-ok: the helper names .github/stamp.json
    printed, push_base, put, put_shim, run_folder, sh, tool_sources, without_include,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class LockRetake(tm.Env):
    """GitLock.acquire when its lease push fails (decision merge-lock). The ref is read again: a moved ref is another run's take and stays Held;
    an unchanged ref is a refused push, which stops and prints the push output. Held is a Stop too, so each refusal case asserts it is not a Held."""
    EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"

    def released_lock(self):
        """A released lock on origin, pushed by the product's own release, so its expiry reads 0. -> its sha."""
        c, out = merge.GitLock(self.other, now=lambda: self.now).released("main", "--force-with-lease=refs/heads/merge-lock/main:")
        self.assertEqual(c, 0, out)
        self.assertEqual(merge.expiry_of(self.lock_text()), 0)
        return self.head("merge-lock/main")

    def rival_lock(self, lease):
        """Another run's live lock, pushed by the other clone under `lease`. -> its sha."""
        sha = sh(self.other, "git", "commit-tree", self.EMPTY_TREE, "-m", merge.lock_message(600, self.now))
        sh(self.other, "git", "push", "-q", lease, "origin", f"{sha}:refs/heads/merge-lock/main")
        return sha

    def move_after_first_read(self, lock):
        """`lock`'s first read of the main ref answers as the ref stands, then another run moves the ref before the push. Later reads are real.
        -> the list that receives the rival's sha once it has moved."""
        real, moved = lock.read, []
        def read(b, ref=None):
            if ref is not None or moved:
                return real(b, ref)
            got = real(b, ref)
            moved.append(self.rival_lock(f"--force-with-lease={merge.lock_ref(b)}:{got[0] if got else ''}"))
            return got
        lock.read = read
        return moved

    def assert_refused_push_stops(self):
        """acquire on a ref the origin refuses: a Stop that is not a Held, holding the push output and the lock cite."""
        with self.assertRaises(merge.Stop) as cm:
            self.lock.acquire("main", 600)
        self.assertNotIsInstance(cm.exception, merge.Held, "a refused push on an unchanged lock reads as another run's take")
        self.assertIn(self.PUSH_REFUSAL, str(cm.exception), "the Stop drops the push output")
        self.assertIn(merge.LOCK_CITE, str(cm.exception), "the Stop drops the lock cite")

    NET_DROP = "fatal: unable to access 'https://example.invalid/origin.git/': Failed to connect to example.invalid port 443 after 21 ms"

    def drop_lock_pushes(self, times=None, match=lambda args: True, reply=None):
        """A push of the lock ref that `match` picks fails as a dropped network call: the origin never sees it, so the ref stays as it was.
        `times` caps the drops; None drops every one. `reply` is the text the faked push prints in place of NET_DROP. Other git calls run for real. -> (the patch, the list that receives each faked push)."""
        self.assertTrue(merge.is_net(128, self.NET_DROP), "scope: the faked push output is no network error line")
        real, pushes = merge.git, []
        def git(cwd, *args, input=None):
            if args[:1] == ("push",) and match(args) and (times is None or len(pushes) < times):
                pushes.append(args)
                return 128, reply or self.NET_DROP
            return real(cwd, *args, input=input)
        return unittest.mock.patch.object(merge, "git", side_effect=git), pushes

    def assert_dropped_push_is_net_stop(self, pushes):
        """acquire on a push the network drops: a NetStop, which says the network failed, never that the remote refused."""
        with self.assertRaises(merge.Stop) as cm:
            self.lock.acquire("main", 600)
        self.assertTrue(pushes, "the lock push never ran, so the case proves nothing")
        self.assertIsInstance(cm.exception, merge.NetStop, "a dropped lock push reads as a refusal, not as a network stop")
        self.assertNotIn("the remote refused", str(cm.exception), "a dropped lock push says the remote refused")

    def test_a_lock_push_the_network_drops_is_a_net_stop_when_no_lock_exists(self):
        self.assertFalse(self.lock_ref())  # scope: no lock ref on origin before the take
        patch, pushes = self.drop_lock_pushes()
        with patch:
            self.assert_dropped_push_is_net_stop(pushes)
        self.assertFalse(self.lock_ref(), "the dropped push created a lock ref")

    def test_a_lock_push_the_network_drops_is_a_net_stop_over_a_released_lock(self):
        released = self.released_lock()  # scope: the released lock is on origin before the take
        patch, pushes = self.drop_lock_pushes()
        with patch:
            self.assert_dropped_push_is_net_stop(pushes)
        self.assertEqual(self.head("merge-lock/main"), released, "the dropped push moved the released lock")

    def test_a_released_lock_the_remote_refuses_stops_and_names_the_push(self):
        released = self.released_lock()
        self.refuse_pushes()
        self.assert_refused_push_stops()
        self.assertEqual(self.head("merge-lock/main"), released, "the refused push moved the released lock")

    def test_no_lock_ref_the_remote_refuses_stops_and_names_the_push(self):
        self.assertFalse(self.lock_ref())  # scope: no lock ref on origin before the take
        self.refuse_pushes()
        self.assert_refused_push_stops()
        self.assertFalse(self.lock_ref(), "the refused push created a lock ref")

    def test_a_ref_absent_at_the_read_and_present_at_the_push_is_held(self):
        self.assertFalse(self.lock_ref())  # scope: no lock ref on origin before the take
        lock2 = merge.GitLock(self.other, now=lambda: self.now)
        moved = self.move_after_first_read(lock2)
        with self.assertRaises(merge.Held):
            lock2.acquire("main", 600)
        self.assertEqual(len(moved), 1, "the rival never moved the ref, so the case proves nothing")
        self.assertEqual(self.head("merge-lock/main"), moved[0], "the Held take left the rival's lock in place")

    def test_a_released_lock_that_moves_before_the_push_is_held(self):
        self.released_lock()  # scope: the released lock is on origin before the take
        lock2 = merge.GitLock(self.other, now=lambda: self.now)
        moved = self.move_after_first_read(lock2)
        with self.assertRaises(merge.Held):
            lock2.acquire("main", 600)
        self.assertEqual(len(moved), 1, "the rival never moved the ref, so the case proves nothing")
        self.assertEqual(self.head("merge-lock/main"), moved[0], "the Held take left the rival's lock in place")

    def test_a_released_lock_is_retaken_by_one_push_and_no_delete(self):
        released = self.released_lock()
        self.assertEqual(self.head("merge-lock/main"), released)  # scope: the released lock is on origin before the take
        with unittest.mock.patch.object(merge, "git", side_effect=merge.git) as calls:
            sha = self.lock.acquire("main", 600)
        pushes = [c.args for c in calls.call_args_list if "push" in c.args]
        self.assertEqual(len(pushes), 1, pushes)
        self.assertFalse([a for args in pushes for a in args if a.startswith(":refs/heads/merge-lock/")], pushes)
        self.assertEqual(self.head("merge-lock/main"), sha)
        self.assertGreater(merge.expiry_of(self.lock_text()), self.now)

    def test_unlock_leaves_a_lock_another_run_took_after_the_read(self):
        merge.GitLock(self.other, now=lambda: self.now).acquire("main", 600)
        lock2 = merge.GitLock(self.other, now=lambda: self.now)
        moved = self.move_after_first_read(lock2)
        try:
            lock2.unlock("main")
        except merge.Stop:
            pass  # a refused unlock is one right answer; the ref below is the claim
        self.assertEqual(len(moved), 1, "the rival never moved the ref, so the case proves nothing")
        left = sh(self.co, "git", "ls-remote", "origin", "refs/heads/merge-lock/main").split()[:1]
        self.assertEqual(left, moved, "--unlock removed a lock that was not the one it read")

    def test_a_live_lock_is_still_held(self):
        held = merge.GitLock(self.other, now=lambda: self.now).acquire("main", 600)
        self.assertEqual(self.head("merge-lock/main"), held)  # scope: the live lock is on origin before the take
        with self.assertRaises(merge.Held):
            self.lock.acquire("main", 600)
        self.assertEqual(self.head("merge-lock/main"), held)


FAKE_GH = r'''#!/usr/bin/env python3
import hashlib, json, os, sys
d = os.environ["FAKE_GH_DIR"]; a = sys.argv[1:]; assert a[0] == "api"; a = a[1:]
method = "GET"; fields = {}; jq = None; path = None; i = 0; include = False
while i < len(a):
    if a[i] == "-X": method = a[i + 1]; i += 2
    elif a[i] == "-f": k, v = a[i + 1].split("=", 1); fields[k] = v; i += 2
    elif a[i] == "--jq": jq = a[i + 1]; i += 2
    elif a[i] in ("-i", "--include"): include = True; i += 1  # gh prints the status line and the headers first, on a success and on a failure
    else: path = a[i]; i += 1
p = path.split("/git/", 1)[1]; ref = os.path.join(d, "ref")
def head(code, text):
    if include: sys.stdout.buffer.write(("HTTP/2.0 %d %s\r\nContent-Type: application/json\r\nX-Ratelimit-Remaining: 4999\r\n\r\n" % (code, text)).encode())  # bytes: no newline translation
def out(v):
    head(200, "OK"); print(v)
    hint = os.path.join(d, "stderr_hint")  # a case's stderr text, printed with exit 0: gh 2.105 prints a hint on stderr for an agent session
    if os.path.exists(hint): sys.stderr.write(open(hint).read())
    sys.exit(0)
def fail(m): head(int(m.split()[1].rstrip(":")) if m.startswith("HTTP ") else 400, "Error"); print(m); sys.exit(1)
if p == "ref/heads/main": out("head1")
if p == "commits/head1": out("tree1")
if p == "commits" and method == "POST":
    sha = hashlib.sha1(fields["message"].encode()).hexdigest(); open(os.path.join(d, sha), "w").write(fields["message"]); out(sha)
if p.startswith("commits/"):
    out(open(os.path.join(d, p[8:])).read() if jq == ".message" else "tree1")
if p == "refs" and method == "POST":
    if os.path.exists(ref): fail("HTTP 422: Reference already exists")
    open(ref, "w").write(fields["sha"]); out("{}")
if p == "ref/heads/merge-lock/main" and method == "GET":
    if not os.path.exists(ref): fail("HTTP 404: Not Found")
    out(open(ref).read())
if p == "refs/heads/merge-lock/main" and method == "DELETE":
    if not os.path.exists(ref): fail("HTTP 404: Not Found")
    os.remove(ref); out("")
fail("unhandled " + p)
'''


def lock_fake_setup(test):
    """The fake `gh` of FAKE_GH on PATH for one test, and the GhLock that calls it (test.lock). Its state lives in test.state. GhLockTest and
    GhStderrHintLock share it."""
    t = tempfile.mkdtemp(prefix="test-ghlock-", dir=run_folder())
    test.addCleanup(shutil.rmtree, t, True)
    bindir = os.path.join(t, "bin"); os.makedirs(bindir)
    gh = os.path.join(bindir, "gh"); put_shim(gh, FAKE_GH)
    test.state = os.path.join(t, "state"); os.makedirs(test.state)
    old = {k: os.environ.get(k) for k in ("PATH", "FAKE_GH_DIR")}
    os.environ["PATH"] = bindir + os.pathsep + old["PATH"]; os.environ["FAKE_GH_DIR"] = test.state
    test.addCleanup(lambda: [os.environ.__setitem__(k, v) if v is not None else os.environ.pop(k, None) for k, v in old.items()])
    test.now = 1000.0
    test.lock = merge.GhLock(now=lambda: test.now)


class GhLockTest(unittest.TestCase):
    def setUp(self):
        lock_fake_setup(self)

    @unittest.skipIf(os.name == "nt",
        "cmd.exe cannot carry an embedded newline through a .cmd dispatch: lock_message()'s "
        "commit message always has one, so any .cmd-shimmed fake `gh` loses it before this "
        "script ever sees it (confirmed directly: list2cmdline embeds the raw \\n, and cmd /c "
        "reads it as a line break, truncating the argument first). Real gh.exe is a native PE "
        "with no cmd.exe hop and keeps argv newlines intact, so production is unaffected. "
        "Linux CI still proves this round trip.")
    def test_acquire_hold_expire_release_unlock(self):
        tok = self.lock.acquire("main", 600)
        with self.assertRaises(merge.Held):
            self.lock.acquire("main", 600)
        self.now += 601
        tok2 = self.lock.acquire("main", 600)  # broke the expired lock
        self.assertNotEqual(tok, tok2)
        self.lock.release("main", tok)  # not the holder: leaves it
        self.assertEqual(self.lock.read("main")[0], tok2)
        self.lock.release("main", tok2)
        self.assertIsNone(self.lock.read("main"))
        self.lock.acquire("main", 600)
        self.lock.unlock("main")
        self.assertIsNone(self.lock.read("main"))
        self.lock.unlock("main")  # none left: fine

    @unittest.skipIf(os.name == "nt", "the fake gh loses the lock message's newline under cmd.exe (see the test above)")
    def test_a_live_lock_whose_holder_is_dead_is_taken_over_and_a_live_holder_is_not(self):  # c189 part 3
        self.lock.holder = {"pr": 7, "branch": "b"}
        first = self.lock.acquire("main", 600)
        with unittest.mock.patch.object(merge, "pid_alive", return_value=True), self.assertRaises(merge.Held):
            self.lock.acquire("main", 600)
        out = io.StringIO()
        with unittest.mock.patch.object(merge, "pid_alive", return_value=False), contextlib.redirect_stdout(out):
            second = self.lock.acquire("main", 600)
        self.assertNotEqual(first, second)
        self.assertEqual(len([l for l in out.getvalue().splitlines() if "took over" in l]), 1, out.getvalue())


class GhStderrHintLock(unittest.TestCase):
    """GhLock's lock read (`gh api -i`) against the FAKE_GH shim, which prints STDERR_HINT on stderr on every success (exit 0)."""
    def setUp(self):
        lock_fake_setup(self)

    def hint(self):
        open(os.path.join(self.state, "stderr_hint"), "w").write(STDERR_HINT)

    @unittest.skipIf(os.name == "nt", "the fake gh loses the lock message's newline under cmd.exe (see GhLockTest)")
    def test_the_lock_ref_read_gives_its_sha_and_no_stderr_text(self):
        tok = self.lock.acquire("main", 600)
        self.hint()  # set after the take: the take's own replies stay clean
        c, out = self.lock.api("repos/{owner}/{repo}/git/ref/heads/merge-lock/main", "--jq", ".object.sha")
        self.assertEqual(c, 0, out)
        self.assertEqual(out, tok, "the lock ref read gave the sha with gh's stderr hint after it: " + repr(out))

    @unittest.skipIf(os.name == "nt", "the fake gh loses the lock message's newline under cmd.exe (see GhLockTest)")
    def test_a_held_lock_reads_back_its_token_with_a_stderr_hint_on_gh(self):
        tok = self.lock.acquire("main", 600)
        self.hint()
        self.assertEqual(self.lock.read("main")[0], tok, "GhLock.read took the sha from a reply that carried gh's stderr hint")


def release_out(test, lock, token):
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            lock.release("main", token)
    except Exception as e:
        test.fail(f"release raised {type(e).__name__}: {e}")
    return out.getvalue() + err.getvalue()


def check_held(lock):
    """lock.check_held(), or nothing while the lock has none: a case then fails on what the run did not stop, not on a missing name."""
    getattr(lock, "check_held", lambda: None)()


class ReleaseReports(tm.Env):
    NET_DROP, drop_lock_pushes = LockRetake.NET_DROP, LockRetake.drop_lock_pushes

    def test_a_release_whose_delete_push_drops_once_still_removes_the_ref(self):
        tok = self.lock.acquire("main", 600)
        self.lock.pause = lambda seconds: None
        patch, pushes = self.drop_lock_pushes(times=1)
        with patch:
            out = release_out(self, self.lock, tok)
        self.assertEqual(len(pushes), 1, "scope: the release push was not dropped")
        self.assertFalse(self.lock_ref(), "the dropped delete push was not sent again, so the lock ref stays: " + out)

    def test_a_normal_acquire_then_release_prints_no_line(self):
        tok = self.lock.acquire("main", 600)
        self.assertEqual(release_out(self, self.lock, tok), "")
        self.assertFalse(self.lock_ref())

    def test_gh_normal_acquire_then_release_prints_no_line(self):
        S = {}
        def api(self_, *a, **kw):
            p = a[2] if a[0] == "-X" else a[0]
            if a[:2] == ("-X", "DELETE"):
                S.pop("ref", None); return 0, ""
            if a[:2] == ("-X", "POST"):
                if p.endswith("git/commits"): return 0, "c1"
                if "ref" in S: return 1, "HTTP 422"
                S["ref"] = "c1"; return 0, "{}"
            if "/git/ref/heads/merge-lock/" in p:
                return (0, S["ref"]) if "ref" in S else (1, "HTTP 404: Not Found")
            if "/git/ref/heads/" in p: return 0, "head1"
            if "/git/commits/head1" in p: return 0, "tree1"
            if "/git/commits/c1" in p: return 0, "merge lock\nexpires: 2000\nowner: x"
            return 1, "unhandled " + p
        with unittest.mock.patch.object(merge.GhLock, "api", api):
            lock = merge.GhLock(now=lambda: 1000.0)
            tok = lock.acquire("main", 600)
            self.assertEqual(release_out(self, lock, tok), "")
            self.assertNotIn("ref", S)

    def test_git_release_says_so_when_the_delete_fails(self):
        tok = self.lock.acquire("main", 600)
        sh(self.co, "git", "remote", "set-url", "origin", os.path.join(self.t, "gone.git"))
        out = release_out(self, self.lock, tok)
        self.assertIn("the lock release failed", out)
        self.assertIn("merge --unlock", out)

    def test_git_release_says_so_when_the_token_was_replaced(self):
        tok = self.lock.acquire("main", 600)
        self.lock.unlock("main")
        merge.GitLock(self.other, now=lambda: self.now).acquire("main", 600)
        out = release_out(self, self.lock, tok)
        self.assertIn("not this run's", out)
        self.assertTrue(self.lock_ref())  # the other run's lock is left


class GhReleaseReports(unittest.TestCase):
    """GhLock.api is patched, so these run on Windows too."""
    def lock_with(self, sha_on_read, delete=(0, ""), read_fail=None):
        calls = []
        def api(self_, *a, **kw):
            calls.append(a)
            if a[:2] == ("-X", "DELETE"):
                return delete
            if "/git/ref/heads/merge-lock/" in a[0]:
                return read_fail or (0, sha_on_read)
            if "/git/commits/" in a[0]:
                return 0, "merge lock\nexpires: 2000\nowner: x"
            return 1, "unhandled"
        patcher = unittest.mock.patch.object(merge.GhLock, "api", api)
        patcher.start(); self.addCleanup(patcher.stop)
        return merge.GhLock(now=lambda: 1000.0, pause=lambda s: None), calls  # a retry pause is a no-op: a test never sleeps

    def test_delete_failure_is_reported(self):
        lock, _ = self.lock_with("tok", delete=(1, "HTTP 500 boom"))
        out = release_out(self, lock, "tok")
        self.assertIn("the lock release failed", out)
        self.assertIn("boom", out)

    def test_read_failure_is_reported_and_never_raises(self):
        lock, _ = self.lock_with("tok", read_fail=(1, "HTTP 500 down"))
        out = release_out(self, lock, "tok")
        self.assertIn("the lock release failed", out)

    def test_a_replaced_token_is_reported_and_nothing_is_deleted(self):
        lock, calls = self.lock_with("someone-else")
        out = release_out(self, lock, "tok")
        self.assertIn("not this run's", out)
        self.assertFalse([c for c in calls if c[:2] == ("-X", "DELETE")])


class GhLockReadRetry(unittest.TestCase):
    """GhLock.read on a network error: retried as GitLock is. merge.sh is the only seam,
    so the test holds wherever the retry sits, in read or in api."""
    def run_read(self, replies):
        """The ref reads answer `replies` in order, the last repeats. -> the read's result. self.reads and self.pauses count the calls."""
        seq, self.reads, self.pauses = list(replies), 0, []
        def fake_sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            args = without_include(args)
            if args[:2] == ["gh", "api"] and "/git/ref/heads/merge-lock/" in args[2]:
                self.reads += 1
                return seq.pop(0) if len(seq) > 1 else seq[0]
            if args[:2] == ["gh", "api"] and "/git/commits/" in args[2]:
                return 0, "merge lock\nexpires: 2000\nowner: x"  # a live lock, held until 2000
            return 1, "unhandled " + " ".join(args)
        with unittest.mock.patch.object(merge, "sh", fake_sh):
            lock = merge.GhLock(now=lambda: 1000.0)
            lock.pause = self.pauses.append
            return lock.read("main")

    def read_that_must_not_stop(self, replies):
        try:
            return self.run_read(replies)
        except merge.Stop as e:
            self.fail(f"GhLock.read stopped on a network error after {self.reads} read(s): {e}")

    def test_a_transient_gh_server_error_on_the_lock_read_is_retried_and_the_read_succeeds(self):
        got = self.read_that_must_not_stop([(1, "gh: Server Error (HTTP 502)"), (0, "sha1")])
        self.assertEqual(got[0], "sha1")
        self.assertEqual(self.reads, 2)
        self.assertEqual(len(self.pauses), 1)

    def test_a_gh_server_error_that_keeps_failing_on_the_lock_read_is_a_net_stop_after_three_retries(self):
        try:
            self.run_read([(1, "gh: Server Error (HTTP 502)")])
        except merge.NetStop:
            pass
        except merge.Stop as e:
            self.fail(f"a network error stopped the lock read as a plain Stop, not a NetStop: {e}")
        else:
            self.fail("GhLock.read returned without a stop")
        self.assertEqual(self.reads, 4)  # one try and three retries
        self.assertEqual(len(self.pauses), 3)

    def test_a_404_on_the_lock_read_means_no_lock_and_is_not_retried(self):
        self.assertIsNone(self.read_that_must_not_stop([(1, "gh: Not Found (HTTP 404)")]))
        self.assertEqual(self.reads, 1)
        self.assertEqual(self.pauses, [])


class GitLockReadExhaustion(unittest.TestCase):
    """GitLock.read on a failing ls-remote. A network text stops with NetStop after three retries. Any other text stops at once."""
    def read_fails(self, reply):
        """-> (the Stop the read raised, its ls-remote calls, its retry pauses)."""
        calls, pauses = [], []
        def fake_git(cwd, *a, input=None):
            calls.append(a)
            return reply
        with unittest.mock.patch.object(merge, "git", fake_git):
            lock = merge.GitLock("unused", now=lambda: 1000.0, pause=pauses.append)
            with self.assertRaises(merge.Stop) as cm:
                lock.read("main")
        return cm.exception, calls, pauses

    def test_a_network_text_on_the_lock_read_is_a_net_stop_after_three_retries(self):
        exc, calls, pauses = self.read_fails((1, NET_HOST))
        self.assertIsInstance(exc, merge.NetStop, str(exc))
        self.assertEqual(len(calls), 4, calls)  # one try and three retries
        self.assertEqual(len(pauses), 3)

    def test_fatal_not_a_repository_on_the_lock_read_is_a_plain_stop_after_one_call(self):
        exc, calls, pauses = self.read_fails((128, "fatal: not a repository (or any of the parent directories): .git"))
        self.assertNotIsInstance(exc, merge.NetStop)
        self.assertEqual(len(calls), 1, calls)
        self.assertEqual(pauses, [])


class GhLockRateRetry(unittest.TestCase):
    """GhLock on a rate-limit 403. Each step of acquire, release, unlock and the lock
    read answers [rate limit, then success]: the step is retried with the first rate wait, 60 s. A permission 403 stops at once. merge.sh is the
    seam, so the test holds wherever the retry sits. self.pauses records every pause; nothing sleeps.
    GitHub's reset time is readable on this path only, because `gh api -i` prints the headers and no other gh command here does.
    So every lock call must ask for them (-i), read the wait from them (Retry-After in seconds, or the X-Ratelimit-Reset epoch when X-Ratelimit-Remaining is 0, against the lock's
    clock), and drop the block before it reads the reply. The fake prints that block whenever it sees -i (see fake_sh)."""
    NOW = 1000.0
    OLD, NEW, BASE, TREE = "oldlock", "newlock", "base1", "tree1"
    EXPIRED = (0, merge.lock_message(10, 0.0))  # expires at 10: expired at NOW
    LIVE = (0, "merge lock\nexpires: 2000\nowner: x")
    DEFAULT = {"lock-read": [(1, "gh: Not Found (HTTP 404)")], "lock-commit-read": [EXPIRED], "base-ref": [(0, BASE)],
               "base-tree": [(0, TREE)], "lock-commit-post": [(0, NEW)], "refs-post": [(0, "")], "delete": [(0, "")]}
    OK = {"base-ref": (0, BASE), "base-tree": (0, TREE), "lock-commit-post": (0, NEW), "refs-post": (0, "")}

    def setUp(self):
        self.pauses, self.calls, self.replies, self.arglog = [], {}, {}, []
        p = unittest.mock.patch.object(merge, "sh", self.fake_sh)
        p.start(); self.addCleanup(p.stop)

    @staticmethod
    def step_of(args):
        """Names the gh call by its step: the method and path, and for a GET of a commit, its --jq. A -i or --include flag may sit anywhere."""
        if list(args[:2]) != ["gh", "api"]:
            return "not-gh-api"
        rest = without_include(args[2:])
        method = "GET"
        if rest[:1] == ["-X"]:
            method, rest = rest[1], rest[2:]
        path = rest[0]
        jq = rest[rest.index("--jq") + 1] if "--jq" in rest else ""
        if method == "DELETE" and path.endswith("/git/refs/heads/merge-lock/main"):
            return "delete"
        if method == "POST" and path.endswith("/git/commits"):
            return "lock-commit-post"
        if method == "POST" and path.endswith("/git/refs"):
            return "refs-post"
        if method == "PATCH" and path.endswith("/git/refs/heads/merge-lock/main"):
            return "ref-patch"
        if "/git/ref/heads/merge-lock/" in path:
            return "lock-read"
        if "/git/ref/heads/" in path:
            return "base-ref"
        if "/git/commits/" in path:
            return "base-tree" if jq == ".tree.sha" else "lock-commit-read"
        return "unhandled"

    def fake_sh(self, args, cwd=None, input=None, env=None, stdout_only=False):
        """A reply is (code, text) or (code, text, headers). With -i or --include in the args the fake prints what `gh api -i` prints (gh_i): the
        status line and the headers first, then the text. Without them it prints the text alone, as gh does."""
        step = self.step_of(args)
        self.calls[step] = self.calls.get(step, 0) + 1
        self.arglog.append(list(args))
        seq = self.replies.get(step) or self.DEFAULT.get(step)
        if not seq:
            return 1, f"unhandled {step}: {' '.join(args)}"
        ent = seq.pop(0) if len(seq) > 1 else seq[0]
        c, out = ent[0], ent[1]
        if "-i" in args or "--include" in args:
            out = gh_i(200 if not c else http_code_of(out), out, **(ent[2] if len(ent) > 2 else {}))
        return c, out

    def reply(self, step, *seq):
        self.replies[step] = list(seq)

    def lock(self):
        return merge.GhLock(now=lambda: self.NOW, pause=self.pauses.append)

    def acquire(self):
        try:
            return self.lock().acquire("main", 600)
        except merge.Stop as e:
            self.fail(f"acquire stopped: {type(e).__name__}: {e}")

    def test_the_fixture_is_a_rate_limit_and_never_a_404(self):  # control: the text the other cases send
        self.assertTrue(merge.is_net(1, RATE_API_403))
        self.assertIsNotNone(merge.RATE_LIMIT.search(RATE_API_403))
        self.assertNotRegex(RATE_API_403, r"404|Not Found|does not exist")

    def test_a_clean_acquire_takes_the_lock_without_a_pause(self):  # control
        self.assertEqual(self.acquire(), self.NEW)
        self.assertEqual((self.calls.get("delete", 0), self.pauses), (0, []))

    def test_a_clean_acquire_over_an_expired_lock_deletes_it_once(self):  # control
        self.reply("lock-read", (0, self.OLD))
        self.assertEqual(self.acquire(), self.NEW)
        self.assertEqual((self.calls["delete"], self.pauses), (1, []))

    def test_a_rate_limit_on_each_acquire_step_is_retried_with_the_rate_wait(self):
        for step in ("base-ref", "base-tree", "lock-commit-post", "refs-post"):
            with self.subTest(step=step):
                self.calls, self.pauses, self.replies = {}, [], {}
                self.reply(step, (1, RATE_API_403), self.OK[step])
                self.assertEqual(self.acquire(), self.NEW)
                self.assertEqual(self.calls[step], 2)
                self.assertEqual(self.pauses, RATE_LADDER[:1])

    # The break path never waits: a retry could land after another run's take and delete its fresh lock.
    def break_over_expired(self, delete):
        """acquire over an expired lock whose DELETE answers `delete`. -> the exception acquire raised, or None."""
        self.reply("lock-read", (0, self.OLD))
        self.reply("delete", delete)
        try:
            self.lock().acquire("main", 600)
        except merge.Stop as e:
            return e

    def test_a_rate_limited_delete_of_an_expired_lock_is_a_net_stop_with_no_wait_and_no_retry(self):
        e = self.break_over_expired((1, RATE_API_403))
        self.assertIsInstance(e, merge.NetStop)
        self.assertEqual((self.calls["delete"], self.pauses), (1, []))
        self.assertEqual((self.calls.get("lock-commit-post", 0), self.calls.get("refs-post", 0)), (0, 0))  # no lock made over a lock that may still stand
        self.assertIn("API rate limit exceeded", str(e))  # the stop shows gh's own words

    def test_a_rate_limited_delete_with_a_retry_after_still_waits_nothing(self):
        e = self.break_over_expired((1, RATE_API_403, {"Retry_After": 17}))
        self.assertIsInstance(e, merge.NetStop)
        self.assertEqual((self.calls["delete"], self.pauses), (1, []))

    def test_a_network_error_on_the_delete_of_an_expired_lock_is_a_net_stop_with_no_retry(self):
        e = self.break_over_expired((1, self.LOCK_5XX))
        self.assertIsInstance(e, merge.NetStop)
        self.assertEqual((self.calls["delete"], self.pauses), (1, []))

    def test_a_404_on_the_delete_of_an_expired_lock_goes_on_to_make_the_new_lock(self):  # control: the ref is gone, which is what the delete wanted
        self.assertIsNone(self.break_over_expired((1, "gh: Not Found (HTTP 404)")))
        self.assertEqual((self.calls["delete"], self.pauses, self.calls["refs-post"]), (1, [], 1))

    def test_any_other_failure_on_the_delete_of_an_expired_lock_is_a_stop_and_not_a_net_stop(self):
        for failure in (PLAIN_403_API, "gh: Validation Failed (HTTP 422)"):
            with self.subTest(failure=failure[:50]):
                self.calls, self.pauses, self.replies = {}, [], {}
                e = self.break_over_expired((1, failure))
                self.assertIsInstance(e, merge.Stop)
                self.assertNotIsInstance(e, merge.NetStop)
                self.assertNotIsInstance(e, merge.Held)
                self.assertEqual((self.calls["delete"], self.pauses), (1, []))
                self.assertEqual((self.calls.get("lock-commit-post", 0), self.calls.get("refs-post", 0)), (0, 0))

    def test_a_rate_limited_read_of_the_lock_commit_is_retried_and_keeps_its_expiry(self):
        self.reply("lock-read", (0, self.OLD))
        self.reply("lock-commit-read", (1, RATE_API_403), self.LIVE)
        got = self.lock().read("main")
        self.assertEqual(got[1], 2000)  # base: inf, a live lock for ever
        self.assertEqual(self.pauses, RATE_LADDER[:1])

    def test_a_permission_403_on_the_lock_commit_stops_at_once(self):  # guard: red if a 403 with no rate text is retried
        self.reply("lock-commit-post", (1, PLAIN_403_API))
        with self.assertRaises(merge.Stop) as cm:
            self.lock().acquire("main", 600)
        self.assertIn("Resource not accessible by integration", str(cm.exception))
        self.assertEqual((self.calls["lock-commit-post"], self.pauses), (1, []))

    def test_a_refs_post_error_that_is_not_a_rate_limit_keeps_its_text(self):
        self.reply("refs-post", (1, "gh: Object does not exist (HTTP 422)"))
        with self.assertRaises(merge.Stop) as cm:
            self.lock().acquire("main", 600)
        self.assertIn("Object does not exist", str(cm.exception))
        self.assertNotIn("another run took", str(cm.exception))
        self.assertEqual(self.pauses, [])

    def test_a_rate_limited_unlock_is_retried_and_a_404_after_it_counts_as_done(self):
        self.reply("lock-read", (0, self.OLD))  # the lock to remove is there, and stays this one
        self.reply("delete", (1, RATE_API_403), (1, "gh: Not Found (HTTP 404)"))
        try:
            self.lock().unlock("main")
        except merge.Stop as e:
            self.fail(f"unlock stopped on a rate limit: {e}")
        self.assertEqual(self.calls["delete"], 2)
        self.assertEqual(self.pauses, RATE_LADDER[:1])

    def test_a_rate_limited_release_delete_is_retried_and_a_404_after_it_counts_as_done(self):
        self.reply("lock-read", (0, "tok"))
        self.reply("lock-commit-read", self.LIVE)
        self.reply("delete", (1, RATE_API_403), (1, "gh: Not Found (HTTP 404)"))
        out = release_out(self, self.lock(), "tok")
        self.assertNotIn("the lock release failed", out)
        self.assertEqual(self.calls["delete"], 2)
        self.assertEqual(self.pauses, RATE_LADDER[:1])

    def test_an_unlock_leaves_a_lock_that_another_run_took_between_its_two_reads(self):
        self.reply("lock-read", (0, self.OLD), (0, self.NEW))
        said = None
        try:
            said = self.lock().unlock("main")
        except merge.Stop:
            pass  # a refused unlock is one right answer
        self.assertEqual(self.calls.get("delete", 0), 0, "unlock removed the lock another run took")
        self.assertIsNot(said, True, "unlock said it removed a lock it left in place")

    def release_after_a_5xx_delete(self, *reread):
        """A release whose DELETE answers a 5xx once; `reread` is what the lock ref reads from then on. -> the printed text."""
        self.reply("lock-read", (0, "tok"), reread)
        self.reply("lock-commit-read", self.LIVE)
        self.reply("delete", (1, self.LOCK_5XX), (0, ""))
        return release_out(self, self.lock(), "tok")

    def test_a_5xx_on_the_release_delete_is_resent_while_the_ref_holds_this_runs_token(self):
        out = self.release_after_a_5xx_delete(0, "tok")
        self.assertEqual(self.calls["delete"], 2, "the delete was not resent although the ref still held this run's token: " + out)
        self.assertNotIn("the lock release failed", out, "the resent delete landed, yet the release reported a failure")

    def test_a_5xx_on_the_release_delete_of_a_ref_now_gone_is_done_with_no_resend(self):
        out = self.release_after_a_5xx_delete(1, "gh: Not Found (HTTP 404)")
        self.assertEqual(self.calls["delete"], 1, "the delete was resent although the ref was gone: " + out)
        self.assertNotIn("the lock release failed", out, "the delete landed, yet the release reported a failure")

    def test_a_5xx_on_the_release_delete_of_a_ref_another_run_now_holds_is_never_resent(self):
        out = self.release_after_a_5xx_delete(0, self.NEW)
        self.assertEqual(self.calls["delete"], 1, "the delete was resent although another run held the ref: " + out)
        self.assertNotIn("the lock release failed", out, "this run's lock is off the ref, yet the release reported a failure")

    def lock_taken_during_the_wait(self):
        """A GhLock whose ref another run takes while the lock call waits out a rate limit: from the first pause on, the ref reads NEW."""
        def pause(wait):
            self.pauses.append(wait)
            self.reply("lock-read", (0, self.NEW))
        return merge.GhLock(now=lambda: self.NOW, pause=pause)

    def test_a_rate_limited_release_delete_is_never_resent_once_another_run_holds_the_ref(self):
        self.reply("lock-read", (0, "tok"))
        self.reply("lock-commit-read", self.LIVE)
        self.reply("delete", (1, RATE_API_403), (0, ""))
        out = release_out(self, self.lock_taken_during_the_wait(), "tok")
        self.assertEqual(self.pauses, RATE_LADDER[:1], "scope: the delete did not wait out the rate limit: " + out)
        self.assertEqual(self.calls["delete"], 1, "the release delete was resent after the wait although another run held the ref: " + out)

    def test_a_rate_limited_unlock_delete_is_never_resent_once_another_run_holds_the_ref(self):
        self.reply("lock-read", (0, self.OLD))
        self.reply("delete", (1, RATE_API_403), (0, ""))
        said = "unlock returned"
        try:
            self.lock_taken_during_the_wait().unlock("main")
        except merge.Stop as e:
            said = f"unlock stopped: {e}"
        self.assertEqual(self.pauses, RATE_LADDER[:1], "scope: the delete did not wait out the rate limit: " + said)
        self.assertEqual(self.calls["delete"], 1, "the unlock delete was resent after the wait although another run held the ref: " + said)

    # a 404 inside a rate-limit text is no "ref gone"; a lock read that cannot finish is a NetStop; a wait prints a line.
    RATE_404_ID = RATE_API_403.replace("309471439", "4040404")  # the user id holds "404": a rate limit a bare "404" check reads as gone
    LOCK_5XX = '{"message":"Server Error"}gh: Server Error (HTTP 502)'  # gh's own 5xx line after the body, as GH_API_TAIL reads it

    def test_the_404_fixture_is_a_rate_limit_whose_text_holds_404(self):  # control: the trigger of item 1
        self.assertTrue(merge.is_net(1, self.RATE_404_ID))
        self.assertIsNotNone(merge.RATE_LIMIT.search(self.RATE_404_ID))
        self.assertIn("404", self.RATE_404_ID)

    def test_a_rate_limit_whose_text_holds_404_is_never_a_removed_lock(self):
        self.reply("lock-read", (0, self.OLD))  # the lock to remove is there, and stays this one
        self.reply("delete", (1, self.RATE_404_ID))
        try:
            self.lock().unlock("main")
        except merge.NetStop:
            pass
        except merge.Stop as e:
            self.fail(f"unlock stopped as a plain Stop, not a NetStop: {e}")
        else:
            self.fail("unlock returned as if the lock were removed, on a rate limit")
        self.assertEqual(self.calls["delete"], 4)
        self.assertEqual(self.pauses, RATE_LADDER)

    def run_unlock(self, lock):
        """`merge --unlock main` over the fake gh. The one git call (the checkout's root) answers at once. -> (rc, stdout and stderr)."""
        self.reply("not-gh-api", (0, "/repo"))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = merge.main(["--unlock", "main"], lock=lock)
        return rc, buf.getvalue()

    def test_unlock_main_on_a_rate_limit_whose_text_holds_404_stops_and_never_says_removed(self):  # the CLI line
        self.reply("lock-read", (0, self.OLD))  # the lock to remove is there, and stays this one
        self.reply("delete", (1, self.RATE_404_ID))
        rc, out = self.run_unlock(self.lock())
        self.assertEqual(rc, 1, out)
        self.assertNotRegex(out, r"lock on main removed")
        self.assertIn("API rate limit exceeded", out)  # the stop shows gh's own words
        self.assertEqual(self.calls["delete"], 4)

    def test_unlock_main_on_a_missing_ref_says_so_and_never_says_removed(self):
        self.reply("delete", (1, "gh: Not Found (HTTP 404)"))
        rc, out = self.run_unlock(self.lock())
        self.assertEqual(rc, 0, out)
        self.assertNotRegex(out, r"lock on main removed")
        self.assertRegex(out, r"(?i)no (merge )?lock|not found|does not exist|nothing to remove")
        # the holder releases between the two reads of the ref: there is nothing to remove, and no other run took it
        self.reply("lock-read", (0, self.OLD), (1, "gh: Not Found (HTTP 404)"))
        rc, out = self.run_unlock(self.lock())
        self.assertNotIn("another run took", out, "a lock its holder released reads as another run's take")
        self.assertEqual(rc, 0, out)
        self.assertIn("nothing to remove", out)

    def test_a_rate_limit_outlasting_the_retries_on_the_lock_commit_read_is_a_net_stop(self):
        self.reply("lock-read", (0, self.OLD))
        self.reply("lock-commit-read", (1, RATE_API_403))
        try:
            self.lock().read("main")
        except merge.NetStop:
            pass
        except merge.Stop as e:
            self.fail(f"a rate limit on the lock commit read stopped as a plain Stop: {e}")
        else:
            self.fail("read returned an expiry for a lock it could not read")
        self.assertEqual(self.calls["lock-commit-read"], 4)
        self.assertEqual(self.pauses, RATE_LADDER)

    def test_a_network_error_outlasting_the_retries_on_the_lock_commit_read_is_a_net_stop(self):
        self.reply("lock-read", (0, self.OLD))
        self.reply("lock-commit-read", (1, self.LOCK_5XX))
        try:
            self.lock().read("main")
        except merge.NetStop:
            pass
        except merge.Stop as e:
            self.fail(f"a network error on the lock commit read stopped as a plain Stop: {e}")
        else:
            self.fail("read returned an expiry for a lock it could not read")
        self.assertEqual(self.calls["lock-commit-read"], 4)
        self.assertEqual(self.pauses, [merge.NET_PAUSE] * 3)

    def test_a_rate_limit_on_the_lock_commit_read_never_reads_as_a_held_lock(self):  # the acquire path
        self.reply("lock-read", (0, self.OLD))
        self.reply("lock-commit-read", (1, RATE_API_403))
        try:
            self.lock().acquire("main", 600)
        except merge.NetStop:
            pass
        except merge.Held as e:
            self.fail(f"acquire read an unreadable lock as a live one: {e}")
        except merge.Stop as e:
            self.fail(f"acquire stopped as a plain Stop, not a NetStop: {e}")
        else:
            self.fail("acquire took the lock over an unreadable lock")
        self.assertEqual((self.calls.get("lock-commit-post", 0), self.calls.get("refs-post", 0)), (0, 0))

    def test_a_rate_wait_on_the_lock_path_prints_one_line_before_the_wait(self):
        self.reply("lock-commit-post", (1, RATE_API_403), self.OK["lock-commit-post"])
        buf, snapshots = io.StringIO(), []
        lock = merge.GhLock(now=lambda: self.NOW, pause=lambda s: snapshots.append(buf.getvalue()))
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            self.assertEqual(lock.acquire("main", 600), self.NEW)
        self.assertEqual(self.calls["lock-commit-post"], 2)
        assert_one_rate_wait_line(self, buf.getvalue(), snapshots)

    def test_a_clean_acquire_prints_no_wait_line(self):  # control
        buf, snapshots = io.StringIO(), []
        lock = merge.GhLock(now=lambda: self.NOW, pause=lambda s: snapshots.append(buf.getvalue()))
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            self.assertEqual(lock.acquire("main", 600), self.NEW)
        self.assertEqual(snapshots, [])
        self.assertNotRegex(buf.getvalue(), r"(?i)\bwait")

    # the ladder, GitHub's reset time, and the lock's expiry
    HDR_404 = {"X_Github_Request_Id": "4040:1A2B3C:4D5E6F:6700AB:67890CDE", "Content_Length": 404}  # header values that hold "404": a request id, a length

    def test_every_lock_call_asks_gh_for_the_response_headers(self):  # the seam: without -i no reset time reaches the tool, so the reset code is unreachable
        self.reply("lock-read", (0, self.OLD))  # an expired lock: the acquire walks every step (read, commit read, delete, base ref, base tree, commit, ref)
        self.assertEqual(self.acquire(), self.NEW)
        lock_calls = [a for a in self.arglog if list(a[:2]) == ["gh", "api"]]
        self.assertGreaterEqual(len(lock_calls), 7, lock_calls)
        for a in lock_calls:
            self.assertTrue("-i" in a or "--include" in a, f"no -i or --include on {a}")

    def test_a_clean_lock_read_returns_the_bare_sha_and_message_whatever_headers_gh_prints(self):  # a guard: the -i block is dropped before the reply is read
        self.reply("lock-read", (0, self.OLD))
        self.reply("lock-commit-read", self.LIVE)
        self.assertEqual(self.lock().read("main"), (self.OLD, 2000, self.LIVE[1]))

    def test_a_retry_after_on_the_lock_commit_is_the_rate_wait(self):
        for secs, want in ((120, 120), (3600, 900)):  # a reset past 15 minutes is capped at 900 s
            with self.subTest(retry_after=secs):
                self.calls, self.pauses, self.replies = {}, [], {}
                self.reply("lock-commit-post", (1, RATE_API_SECONDARY_403, {"Retry_After": secs}), self.OK["lock-commit-post"])
                self.assertEqual(self.acquire(), self.NEW)
                self.assertEqual((self.calls["lock-commit-post"], self.pauses), (2, [want]))

    def test_an_x_ratelimit_reset_epoch_on_the_lock_commit_is_waited_for_against_the_lock_clock(self):
        for delta, want in ((120, 120), (3600, 900)):  # the lock's clock reads NOW. A reset an hour on is capped at 900 s
            with self.subTest(reset_in=delta):
                self.calls, self.pauses, self.replies = {}, [], {}
                self.reply("lock-commit-post", (1, RATE_API_403, {"X_Ratelimit_Remaining": 0, "X_Ratelimit_Reset": int(self.NOW) + delta}), self.OK["lock-commit-post"])
                self.assertEqual(self.acquire(), self.NEW)
                self.assertEqual((self.calls["lock-commit-post"], self.pauses), (2, [want]))

    def test_a_reset_time_already_past_is_never_a_negative_wait(self):  # a guard: the exact wait is free, bounded by 0 and 900
        for headers in ({"Retry_After": -5}, {"X_Ratelimit_Remaining": 0, "X_Ratelimit_Reset": int(self.NOW) - 100}):
            with self.subTest(headers=headers):
                self.calls, self.pauses, self.replies = {}, [], {}
                self.reply("lock-commit-post", (1, RATE_API_403, headers), self.OK["lock-commit-post"])
                self.assertEqual(self.acquire(), self.NEW)
                self.assertEqual(len(self.pauses), 1)
                self.assertTrue(0 <= self.pauses[0] <= 900, self.pauses)

    def test_a_lock_commit_rate_limit_that_lasts_20_minutes_is_waited_out_and_the_lock_is_taken(self):  # no person has to run it again
        clock = Clock(self.NOW)
        over = self.NOW + 20 * 60
        def limited(args, cwd=None, input=None, env=None, stdout_only=False, **_):
            if self.step_of(args) == "lock-commit-post" and clock.now() < over:
                return 1, RATE_API_SECONDARY_403  # a secondary limit that gives no reset time
            return self.fake_sh(args, cwd, input, env, stdout_only)
        with unittest.mock.patch.object(merge, "sh", limited):
            lock = merge.GhLock(now=clock.now, pause=clock.pause)
            self.assertEqual(lock.acquire("main", 600), self.NEW)  # no lock is held yet, so no expiry bounds these waits
        self.assertEqual(clock.pauses, [60, 300, 900])

    def test_a_lock_commit_rate_limit_that_outlasts_the_ladder_is_a_net_stop_after_three_retries(self):
        self.reply("lock-commit-post", (1, RATE_API_SECONDARY_403))
        with self.assertRaises(merge.NetStop):
            self.lock().acquire("main", 600)
        self.assertEqual((self.calls["lock-commit-post"], self.pauses), (4, [60, 300, 900]))

    # A wait past the lock's expiry is no stop: the run extends the lock and waits (LockExtendsForRateWaits).

    def test_a_header_that_holds_404_never_makes_a_permission_refusal_read_as_a_removed_lock(self):  # a guard: the headers are no part of the reply text
        self.reply("lock-read", (0, self.OLD))  # the lock to remove is there, and stays this one
        self.reply("delete", (1, PLAIN_403_API, self.HDR_404))
        with self.assertRaises(merge.Stop) as cm:
            self.lock().unlock("main")
        self.assertIn("Resource not accessible", str(cm.exception))
        self.assertEqual(self.pauses, [])

    def test_a_header_that_holds_404_never_makes_a_permission_refusal_read_as_no_lock(self):  # a guard
        self.reply("lock-read", (1, PLAIN_403_API, self.HDR_404))
        with self.assertRaises(merge.Stop):
            self.lock().read("main")


class BeforeWaitHost(FakeHost):
    """Keeps the hook the run has handed it (Host.before_wait) at the first read the run makes under the lock: the head's read, the
    per-lane confirm's only read before the claim (it waits on nothing)."""
    seen = "never read"

    def head_state(self, n, sha=None):
        if self.seen == "never read":
            self.seen = getattr(self, "before_wait", None)
        return super().head_state(n, sha)


class LockExtensionReachesHost(tm.Env):
    """A rate wait is the exception to the lock's take expiry. So once the lock is
    taken, confirm hands the host the lock's own extend_for (host.before_wait): the host runs it before each rate wait. It hands over no bound
    (host.until) that stops a wait at the end of the lock's spare."""
    def test_the_run_hands_the_host_the_lock_extension_before_its_first_read_under_the_lock(self):
        host = BeforeWaitHost(self.co, self.other)
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 0, out)
        self.assertIsNotNone(host.seen, "the host was never given a way to extend the lock before a rate wait")
        self.assertEqual(host.seen, self.lock.extend_for)  # this run's own lock, not a copy of it


# ---- before each rate wait the run extends the lock's expiry past the wait (Lock.extend_for). The cases drive a rate-limited call under a held
# lock, so they fail where the code waits without extending (or stops), and not on a missing name. 300 s and 6 h are written here as literals.

def expires_in(text):
    """The `expires:` epoch in a lock commit's message, read with a pattern of the test's own (never merge.expiry_of)."""
    return int(re.search(r"^expires: (\d+)$", text, re.M).group(1))


class TickClock(Clock):
    """A clock that moves one second on at every read, as real time does between two reads of it."""
    def now(self):
        self.t += 1
        return self.t


class LockApi:
    """A stateful `gh api` for the merge lock, patched in as merge.sh: the lock ref, the commits it points at, and `log`, one ordered list of every call
    and (added by the test's pause) every pause. A call named by GhLockRateRetry.step_of answers the next reply queued for that step by `limit`
    ((code, text) or (code, text, headers)), else what a working API answers. The ref moves only when a PATCH or a POST says so."""
    def __init__(self):
        self.ref, self.commits, self.log, self.queued, self.n, self.lost = None, {}, [], {}, 0, {}

    def limit(self, step, *replies):
        self.queued.setdefault(step, []).extend(replies)

    def lose_reply(self, step, reply):
        """The next call of `step` takes effect (the ref moves), then answers `reply` (code, text): the reply is lost on the way back."""
        self.lost[step] = reply

    def steps(self, since=0):
        return [e[0] for e in self.log[since:]]

    def __call__(self, args, cwd=None, input=None, env=None, stdout_only=False):
        step = GhLockRateRetry.step_of(args)
        assert "-i" in args, f"a lock call that does not ask for the headers: {args}"
        rest = without_include(args[2:])
        rest = rest[2:] if rest[:1] == ["-X"] else rest
        fields = {}
        for flag, pair in zip(rest, rest[1:]):
            if flag in ("-f", "-F"):
                key, _, value = pair.partition("=")
                fields[key] = value
        self.log.append((step, fields))
        if step in self.lost:
            self.answer(step, rest[0], fields)
            ent = self.lost.pop(step)
        else:
            ent = self.queued[step].pop(0) if self.queued.get(step) else self.answer(step, rest[0], fields)
        c, out = ent[0], ent[1]
        return c, gh_i(200 if not c else http_code_of(out), out, **(ent[2] if len(ent) > 2 else {}))

    def answer(self, step, path, fields):
        if step == "lock-read":
            return (0, self.ref) if self.ref else (1, "gh: Not Found (HTTP 404)")
        if step == "lock-commit-read":
            sha = path.rsplit("/", 1)[1]
            return (0, self.commits[sha]) if sha in self.commits else (1, "gh: Not Found (HTTP 404)")
        if step in ("base-ref", "base-tree"):
            return 0, "base1" if step == "base-ref" else "tree1"
        if step == "lock-commit-post":
            self.n += 1
            self.commits[f"c{self.n}"] = fields["message"]
            return 0, f"c{self.n}"
        if step == "refs-post":
            if self.ref:
                return 1, '{"message":"Reference already exists"}gh: Reference already exists (HTTP 422)'
            self.ref = fields["sha"]
            return 0, ""
        if step == "ref-patch":
            self.ref = fields["sha"]
            return 0, "{}"
        if step == "delete":
            if not self.ref:
                return 1, "gh: Not Found (HTTP 404)"
            self.ref = None
            return 0, ""
        raise AssertionError(f"the fake API has no answer for {step}")


class LockExtendsForRateWaits(unittest.TestCase):
    """GhLock under a rate-limited call. The call is the read of a lock commit, rate limited with `Retry-After`. Before the wait the run
    extends the lock to now + wait + 300 s (LOCK_MARGIN), the lock's text and `lock.until` agree on it, and the pause comes after the PATCH that moved the ref.
    When the extension fails the run stops in place of the wait. `pause` events in api.log carry the lock's `until` and the expiry published on the ref at that moment."""
    NOW, MARGIN, MAX_HOLD = 1000.0, 300, 6 * 3600

    def setUp(self):
        self.api = LockApi()
        p = unittest.mock.patch.object(merge, "sh", self.api)
        p.start(); self.addCleanup(p.stop)

    def published(self):
        return expires_in(self.api.commits[self.api.ref]) if self.api.ref in self.api.commits else None

    def held(self, ttl, clock=None):
        """-> a GhLock this run holds, expiring ttl seconds after NOW (self.token is its take). The clock moves on with each pause."""
        self.clock = clock or Clock(self.NOW)
        def pause(seconds):
            self.api.log.append(("pause", {"wait": seconds, "until": self.lock.until, "published": self.published()}))
            self.clock.pause(seconds)
        self.lock = merge.GhLock(now=self.clock.now, pause=pause)
        self.token = self.lock.acquire("main", ttl)
        self.taken = len(self.api.log)
        return self.lock

    def rate_limited_read(self, retry_after=100):
        """The next read of a lock commit answers a rate limit with this Retry-After. -> the read's result."""
        self.api.limit("lock-commit-read", (1, RATE_API_403, {"Retry_After": retry_after}))
        return self.lock.read("main")

    def pauses(self):
        return [e[1] for e in self.api.log if e[0] == "pause"]

    def test_the_margin_and_the_hold_bound_are_the_ruling_values(self):  # control for the literals below
        self.assertEqual((getattr(merge, "LOCK_MARGIN", None), getattr(merge, "LOCK_MAX_HOLD", None)), (self.MARGIN, self.MAX_HOLD))

    def test_a_rate_wait_past_the_expiry_extends_the_lock_before_the_wait(self):
        self.held(200)  # expires at 1200
        self.assertEqual(self.lock.until, 1200)
        first = self.api.commits[self.token]
        self.rate_limited_read(100)  # a wait of 100 s needs 1000 + 100 + 300 = 1400
        steps = self.api.steps(self.taken)
        self.assertEqual(steps.count("ref-patch"), 1, steps)
        self.assertLess(steps.index("ref-patch"), steps.index("pause"), steps)  # the pause comes after the PATCH
        self.assertEqual(self.pauses(), [{"wait": 100, "until": 1400, "published": 1400}])  # the text on the ref and lock.until are one value, read before the wait
        self.assertEqual(self.lock.until, 1400)
        self.assertEqual(self.published(), int(self.NOW + 100 + self.MARGIN))
        self.assertEqual(re.search(r"^owner: .*$", self.api.commits[self.api.ref], re.M).group(0), re.search(r"^owner: .*$", first, re.M).group(0))  # the same lock, a later expiry

    def test_a_rate_wait_the_expiry_already_covers_extends_nothing(self):  # control: kills an extension that always writes
        self.held(700)  # expires at 1700. 1000 + 100 + 300 = 1400 is inside it
        self.rate_limited_read(100)
        steps = self.api.steps(self.taken)
        self.assertNotIn("ref-patch", steps)
        self.assertNotIn("lock-commit-post", steps)
        self.assertEqual(self.pauses(), [{"wait": 100, "until": 1700, "published": 1700}])

    def test_a_rate_wait_that_ends_exactly_at_the_expiry_extends_nothing(self):  # control, the boundary: the lock covers a wait that needs the very second it expires
        self.held(400)  # expires at 1400 = 1000 + 100 + 300
        self.rate_limited_read(100)
        self.assertNotIn("ref-patch", self.api.steps(self.taken))
        self.assertEqual(self.lock.until, 1400)

    def test_a_ladder_wait_with_no_reset_time_is_covered_the_same_way(self):  # no Retry-After: the 60 s rung
        self.held(30)
        self.api.limit("lock-commit-read", (1, RATE_API_403))
        self.lock.read("main")
        self.assertEqual(self.pauses(), [{"wait": 60, "until": 1360, "published": 1360}])

    def test_each_wait_of_a_run_extends_the_lock_again_when_it_needs_to(self):
        self.held(10)
        self.rate_limited_read(100)  # to 1400
        self.assertEqual(self.clock.t, 1100.0)
        self.rate_limited_read(100)  # 1100 + 100 + 300 = 1500
        self.assertEqual([p["published"] for p in self.pauses()], [1400, 1500])
        self.assertEqual(self.lock.until, 1500)

    # the extension fails: the run stops in place of the wait
    def test_a_rate_limited_extension_stops_the_run_with_no_wait_and_no_retry(self):
        self.held(200)
        self.api.limit("ref-patch", (1, RATE_API_403))
        with self.assertRaises(merge.NetStop) as cm:
            self.rate_limited_read(100)
        self.assertRegex(str(cm.exception), r"(?i)merge lock")
        steps = self.api.steps(self.taken)
        self.assertEqual((steps.count("pause"), steps.count("lock-commit-read"), steps.count("ref-patch")), (0, 1, 1), steps)  # no wait, no second try of the read, no second PATCH
        self.assertEqual(self.lock.until, 1200)  # the lock was not extended

    def test_an_extension_over_a_ref_that_is_not_this_runs_stops_the_run_and_writes_nothing(self):
        self.held(200)
        self.api.ref = "rival"
        self.api.commits["rival"] = "merge lock\nexpires: 99999\nowner: someone-else"
        with self.assertRaises(merge.NetStop) as cm:
            self.rate_limited_read(100)
        self.assertRegex(str(cm.exception), r"(?i)merge lock")
        steps = self.api.steps(self.taken)
        self.assertNotIn("ref-patch", steps)
        self.assertNotIn("lock-commit-post", steps)
        self.assertNotIn("pause", steps)
        self.assertEqual(self.api.ref, "rival")  # the other run's lock is untouched
        self.assertEqual(self.lock.until, 1200)

    def test_a_wait_that_needs_a_hold_past_six_hours_from_the_take_stops_the_run_before_any_write(self):
        self.held(self.MAX_HOLD)  # expires at the bound: began + 6 h
        self.clock.t = self.NOW + self.MAX_HOLD - 1000
        with self.assertRaises(merge.NetStop) as cm:
            self.rate_limited_read(900)  # needs t + 900 + 300 = the bound + 200
        self.assertRegex(str(cm.exception), r"(?i)merge lock")
        steps = self.api.steps(self.taken)
        self.assertNotIn("ref-patch", steps)
        self.assertNotIn("lock-commit-post", steps)
        self.assertNotIn("pause", steps)
        self.assertEqual(self.lock.until, self.NOW + self.MAX_HOLD)

    def test_a_wait_that_needs_exactly_six_hours_from_the_take_is_extended(self):  # the bound is "past": a hold of exactly 6 h is allowed
        self.held(self.MAX_HOLD - 600)  # the lock is live at the read, 600 s left
        self.clock.t = self.NOW + self.MAX_HOLD - 900 - self.MARGIN
        self.rate_limited_read(900)
        self.assertEqual(self.pauses()[0]["published"], self.NOW + self.MAX_HOLD)
        self.assertEqual(self.lock.until, self.NOW + self.MAX_HOLD)

    # a lock whose expiry has passed is not extended. A rival may already have broken it (acquire treats expiry <= now as free), so two runs would both hold it
    def expired_stops_the_run(self, at):
        """The lock expires at 1200. The clock reads `at`. The rate-limited read must stop the run: no write, no wait, no second try."""
        self.held(200)
        self.clock.t = at
        with self.assertRaises(merge.NetStop) as cm:
            self.rate_limited_read(100)
        self.assertRegex(str(cm.exception), r"(?i)merge lock")
        self.assertRegex(str(cm.exception), r"Run again")
        steps = self.api.steps(self.taken)
        self.assertNotIn("ref-patch", steps)
        self.assertNotIn("lock-commit-post", steps)
        self.assertNotIn("pause", steps)
        self.assertEqual(steps.count("lock-commit-read"), 1, steps)  # no second try of the read
        self.assertEqual(self.api.ref, self.token)  # the lock on the ref is not touched
        self.assertEqual(self.lock.until, 1200)

    def test_a_rate_wait_on_an_expired_lock_stops_the_run_before_any_write(self):
        self.expired_stops_the_run(1300)  # 100 s past the expiry

    def test_a_rate_wait_on_a_lock_that_expires_this_second_stops_the_run(self):  # the boundary: acquire frees a lock at expiry <= now, so extend_for must not extend it
        self.expired_stops_the_run(1200)

    def test_a_rate_wait_on_a_lock_with_one_second_left_is_still_extended(self):  # control: kills a guard that stops too early
        self.held(200)
        self.clock.t = 1199
        self.rate_limited_read(100)
        self.assertEqual(self.api.steps(self.taken).count("ref-patch"), 1)
        self.assertEqual(self.pauses(), [{"wait": 100, "until": 1599, "published": 1599}])

    def test_extend_for_on_an_expired_lock_names_the_merge_lock_and_says_run_again(self):  # direct: retry_net wraps every extend_for stop in a text that already says "merge lock"
        self.held(200)
        self.clock.t = 1300
        with self.assertRaises(merge.NetStop) as cm:
            self.lock.extend_for(100)
        self.assertRegex(str(cm.exception), r"(?i)merge lock")
        self.assertRegex(str(cm.exception), r"Run again")
        self.assertNotIn("ref-patch", self.api.steps(self.taken))
        self.assertNotIn("lock-commit-post", self.api.steps(self.taken))

    # the new commit is this run's before the PATCH is sent. A PATCH that lands with a lost reply must still leave a lock that release can delete
    def test_a_release_after_a_patch_whose_reply_was_lost_deletes_the_lock(self):
        self.held(200)
        self.api.lose_reply("ref-patch", (1, '{"message":"Server Error"}gh: Server Error (HTTP 502)'))
        with self.assertRaises(merge.NetStop):
            self.rate_limited_read(100)
        self.assertNotEqual(self.api.ref, self.token, "the PATCH did not land: this case tests nothing")
        self.assertEqual(release_out(self, self.lock, self.token), "")
        self.assertIsNone(self.api.ref)
        self.assertEqual(self.api.steps().count("delete"), 1)

    # the held check (Lock.check_held): the lock is this run's while the ref holds a commit of this run, an extension included
    def test_the_held_check_passes_after_an_extension(self):  # control
        self.held(200)
        self.rate_limited_read(100)
        self.assertNotEqual(self.api.ref, self.token, "scope: the lock was not extended")
        try:
            check_held(self.lock)
        except merge.Stop as e:
            self.fail(f"an extension read as a lost lock: {e}")

    def test_the_held_check_stops_once_the_ref_is_not_this_runs(self):
        for state, ref in (("another run's lock", "rival"), ("no lock", None)):
            with self.subTest(ref=state):
                self.api.ref, self.api.commits = None, {}
                self.held(200)
                self.api.ref = ref
                with self.assertRaises(merge.NetStop, msg=f"the run went on as the holder with {state} on the ref"):
                    check_held(self.lock)

    def test_a_rate_limited_release_delete_after_an_extension_is_resent(self):  # control: the extension before the wait moves the ref to this run's new commit
        self.held(200)
        self.api.limit("delete", (1, RATE_API_403, {"Retry_After": 100}))
        out = release_out(self, self.lock, self.token)
        self.assertEqual(len(self.pauses()), 1, "scope: the delete did not wait out the rate limit: " + out)
        self.assertIsNone(self.api.ref, "this run's own extended lock was left on the ref: " + out)

    # (c) one value: the expiry the lock holds is the expiry it published, after the take and after each extension, on a clock that moves between reads
    def test_the_published_expiry_is_the_one_the_lock_holds_after_the_take_and_after_each_extension(self):
        self.held(10, clock=TickClock(self.NOW))
        self.assertEqual(self.lock.until, self.published())
        self.rate_limited_read(100)
        self.rate_limited_read(100)
        pauses = self.pauses()
        self.assertEqual(len(pauses), 2)
        for p in pauses:
            self.assertEqual(p["until"], p["published"], pauses)
        self.assertLess(pauses[0]["published"], pauses[1]["published"])
        self.assertEqual(self.lock.until, self.published())

    # (e) the release of an extended lock
    def extended(self, ttl=200):
        self.held(ttl)
        self.rate_limited_read(100)
        self.assertNotEqual(self.api.ref, self.token, "the lock was not extended: the ref still holds the take")

    def test_a_release_after_an_extension_deletes_the_lock(self):
        self.extended()
        self.assertEqual(release_out(self, self.lock, self.token), "")  # the token is the take: the ref holds a later commit of this run
        self.assertIsNone(self.api.ref)
        self.assertEqual(self.api.steps().count("delete"), 1)

    def test_a_release_with_the_latest_token_after_an_extension_deletes_the_lock(self):
        self.extended()
        self.assertEqual(release_out(self, self.lock, self.api.ref), "")
        self.assertIsNone(self.api.ref)

    def test_a_release_leaves_a_ref_that_is_not_this_runs(self):  # guard: a release must not delete another run's lock, after an extension too (the setup extends)
        self.extended()
        self.api.ref = "rival"
        self.api.commits["rival"] = "merge lock\nexpires: 99999\nowner: someone-else"
        out = release_out(self, self.lock, self.token)
        self.assertIn("not this run's", out)
        self.assertEqual(self.api.ref, "rival")
        self.assertNotIn("delete", self.api.steps())

    def test_a_release_with_a_stale_token_leaves_this_runs_extended_lock(self):  # guard: the token must be this run's too, not only the ref
        self.extended()
        kept = self.api.ref
        out = release_out(self, self.lock, "stale-token")
        self.assertIn("not this run's", out)
        self.assertEqual(self.api.ref, kept)
        self.assertNotIn("delete", self.api.steps())

    def test_a_rate_wait_after_the_release_extends_nothing(self):  # guard: no lock is held after the release
        self.extended()
        release_out(self, self.lock, self.token)
        before = len(self.api.log)
        self.api.limit("lock-read", (1, RATE_API_403, {"Retry_After": 100}))
        self.assertIsNone(self.lock.read("main"))
        steps = self.api.steps(before)
        self.assertNotIn("ref-patch", steps)
        self.assertNotIn("lock-commit-post", steps)
        self.assertEqual(steps.count("pause"), 1)  # the wait itself still happens
        self.assertIsNone(self.lock.until)


class LockProseStatesTheCode(unittest.TestCase):
    """The lock numbers and lines that the prose states are the code's values. Each is a plain text read of its file."""
    GRANT = os.path.join(os.path.dirname(HERE), "docs", "decisions", "standing-merge-grant.md")
    LOCK = os.path.join(os.path.dirname(HERE), "docs", "decisions", "merge-lock.md")
    README = os.path.join(os.path.dirname(HERE), "README.md")

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def lock_bullet(self):
        """The top-level bullet of the standing merge grant that names LOCK_MAX_HOLD, with its continuation lines."""
        bullets, cur = [], None
        for line in self.read(self.GRANT).splitlines():
            if line.startswith("- "):
                cur = [line]
                bullets.append(cur)
            elif cur is not None and line.startswith("  "):
                cur.append(line)
            else:
                cur = None
        named = [" ".join(b) for b in bullets if "`LOCK_MAX_HOLD`" in " ".join(b)]
        self.assertEqual(len(named), 1, "the grant record must hold one bullet that names LOCK_MAX_HOLD")
        return named[0]

    def test_the_grant_bullet_states_the_margin_and_the_hold_as_the_code_values(self):
        bullet = self.lock_bullet()
        margin = re.search(r"`LOCK_MARGIN`\D{0,40}?(\d+) s\b", bullet)
        self.assertIsNotNone(margin, f"the bullet does not state LOCK_MARGIN as a number of seconds: {bullet}")
        self.assertEqual(int(margin.group(1)), merge.LOCK_MARGIN, bullet)
        hold = re.search(r"`LOCK_MAX_HOLD`\D{0,40}?(\d+) h\b", bullet)
        self.assertIsNotNone(hold, f"the bullet does not state LOCK_MAX_HOLD as a number of hours: {bullet}")
        self.assertEqual(int(hold.group(1)), merge.LOCK_MAX_HOLD // 3600, bullet)

    def test_the_grant_bullet_names_the_take_expiry_as_the_fixed_lock_ttl(self):
        bullet = self.lock_bullet()
        self.assertIn("`LOCK_TTL_SECONDS`", bullet, f"the bullet does not name LOCK_TTL_SECONDS as the take expiry: {bullet}")
        self.assertNotIn("`WAITS`", bullet, f"the bullet still sizes the take expiry from WAITS: {bullet}")
        self.assertNotIn("600 s lock cap", bullet)

    def test_the_grant_bullet_states_the_twenty_minute_take_expiry(self):
        bullet = self.lock_bullet()
        self.assertIn("20 minutes", bullet, f"the bullet does not state the twenty-minute take expiry: {bullet}")

    def test_the_take_call_passes_the_lock_ttl_constant(self):
        # merge.py's own take call: a copy of the line in a family file proves nothing, so the scan reads merge.py alone.
        take = dict(tool_sources())["merge/merge.py"]
        self.assertIsNotNone(re.search(r'(?m)^\s*token = lock\.acquire\(base, LOCK_TTL_SECONDS\)', take),
                             "merge.py's take call does not pass LOCK_TTL_SECONDS as its TTL")

    def test_the_grant_and_merge_lock_records_state_the_twenty_minute_take_expiry(self):
        for doc in (self.GRANT, self.LOCK):
            name = os.path.basename(doc)
            text = self.read(doc)
            with self.subTest(doc=name):
                self.assertIn("20 minutes", text, f"{name} does not state the twenty-minute take expiry")
                self.assertIn("LOCK_TTL_SECONDS", text, f"{name} does not name LOCK_TTL_SECONDS as the take expiry")
                self.assertNotRegex(text, r"\bWAITS\b", f"{name} still sizes the take expiry from WAITS")

    def assert_unlock_line_never_checks_the_holder(self, line):
        self.assertNotIn("Reads no lock state", line)
        self.assertIn("Never checks the holder", line, f"the --unlock line does not say it never checks the holder: {line}")

    def test_the_readme_unlock_line_says_it_never_checks_the_holder(self):
        section = self.read(self.README).split("\n## The `merge` command\n", 1)[1].split("\n## ", 1)[0]
        lines = [l for l in section.splitlines() if l.startswith("merge --unlock")]
        self.assertEqual(len(lines), 1, lines)
        self.assert_unlock_line_never_checks_the_holder(lines[0])

    def test_the_module_docstring_unlock_line_says_it_never_checks_the_holder(self):
        lines = [l.strip() for l in merge.__doc__.splitlines() if l.strip().startswith("merge --unlock")]
        self.assertEqual(len(lines), 1, lines)
        self.assert_unlock_line_never_checks_the_holder(lines[0])


class GitLockExtendsForRateWaits(tm.Env):
    """GitLock and Host under a rate-limited `gh` call: the run hands Host.before_wait the lock's extend_for, as confirm does
    (`getattr`, so a lock without one gives None and the host waits plain). The lock is a ref on the bare origin: its text is read there at each pause."""
    NOW, MARGIN = 1000.0, 300

    def published(self):
        if not self.lock_ref():
            return None
        return expires_in(sh(self.bare, "git", "log", "-1", "--format=%B", "refs/heads/merge-lock/main"))

    def held(self, ttl, clock=None):
        """-> the Host. self.glock is a GitLock this run holds, expiring ttl seconds after NOW. `gh` answers self.gh in order (the last repeats); git runs for real."""
        self.clock = clock or Clock(self.NOW)
        self.seen = []
        def pause(seconds):
            self.seen.append((seconds, self.glock.until, self.published()))
            self.clock.pause(seconds)
        self.glock = merge.GitLock(self.co, now=self.clock.now, pause=pause)
        self.token = self.glock.acquire("main", ttl)
        self.gh_calls, self.gh, self.cmds, self.lose_push = 0, [(0, "[]")], [], False  # cmds: every non-gh command after the take
        real = merge.sh
        def fake_sh(args, cwd=None, input=None, env=None, stdout_only=False, **kw):
            if args[0] != "gh":
                self.cmds.append(list(args))
                if self.lose_push and "push" in args and not args[-1].startswith(":"):  # the next ref update lands on origin, and its reply is lost
                    self.lose_push = False
                    real(args, cwd=cwd, input=input, env=env, stdout_only=stdout_only, **kw)
                    return 128, NET_HOST
                return real(args, cwd=cwd, input=input, env=env, stdout_only=stdout_only, **kw)
            self.gh_calls += 1
            return self.gh[min(self.gh_calls, len(self.gh)) - 1]
        p = unittest.mock.patch.object(merge, "sh", fake_sh)
        p.start(); self.addCleanup(p.stop)
        host = merge.Host(required=["checks"], base="main", minute=60, now=self.clock.now, pause=pause)
        host.before_wait = getattr(self.glock, "extend_for", None)
        return host

    def rival_takes_the_lock(self):
        other = merge.GitLock(self.other, now=self.clock.now)
        other.unlock("main")
        return other.acquire("main", 600)

    def test_a_rate_wait_past_the_expiry_extends_the_lock_on_origin_before_the_wait(self):
        host = self.held(30)  # expires at 1030
        self.gh = [(1, RATE_403), (0, "[]")]
        self.assertEqual(host.gh(["run", "list"]), (0, "[]"))
        self.assertEqual(self.seen, [(60, 1360, 1360)])  # the wait, lock.until and the text on the ref: now + 60 + 300, all read before the wait
        self.assertEqual(self.glock.until, int(self.NOW + 60 + self.MARGIN))

    def test_a_rate_wait_the_expiry_already_covers_extends_nothing(self):  # control
        host = self.held(900)  # expires at 1900
        self.gh = [(1, RATE_403), (0, "[]")]
        host.gh(["run", "list"])
        self.assertEqual(self.seen, [(60, 1900, 1900)])
        self.assertEqual(sh(self.co, "git", "ls-remote", "origin", "refs/heads/merge-lock/main").split()[0], self.token)  # the ref still holds the take

    def test_an_extension_over_a_ref_that_moved_stops_the_run_with_no_wait_and_no_second_try(self):
        host = self.held(30)
        rival = self.rival_takes_the_lock()
        self.gh = [(1, RATE_403)]
        with self.assertRaises(merge.NetStop) as cm:
            host.gh(["run", "list"])
        self.assertRegex(str(cm.exception), r"(?i)merge lock")
        self.assertEqual((self.seen, self.gh_calls), ([], 1))
        self.assertEqual(sh(self.co, "git", "ls-remote", "origin", "refs/heads/merge-lock/main").split()[0], rival)  # the other run's lock is untouched

    def test_the_published_expiry_is_the_one_the_lock_holds_after_the_take_and_after_each_extension(self):  # (c): on a clock that moves between reads
        host = self.held(10, clock=TickClock(self.NOW))
        self.assertEqual(self.glock.until, self.published())
        self.gh = [(1, RATE_403), (0, "[]"), (1, RATE_403), (0, "[]")]
        host.gh(["run", "list"])
        host.gh(["run", "list"])
        self.assertEqual(len(self.seen), 2)
        for wait, until, published in self.seen:
            self.assertEqual(until, published, self.seen)
        self.assertLess(self.seen[0][2], self.seen[1][2])
        self.assertEqual(self.glock.until, self.published())

    # a lock whose expiry has passed is not extended (a rival may already have broken it)
    def expired_stops_the_run(self, at):
        """The lock expires at 1030. The clock reads `at`. The rate-limited call must stop the run: no push, no commit, no wait, no second try."""
        host = self.held(30)
        self.clock.t = at
        self.gh = [(1, RATE_403), (0, "[]")]
        with self.assertRaises(merge.NetStop) as cm:
            host.gh(["run", "list"])
        self.assertRegex(str(cm.exception), r"(?i)merge lock")
        self.assertRegex(str(cm.exception), r"Run again")
        self.assertEqual((self.seen, self.gh_calls), ([], 1))
        self.assertEqual([c for c in self.cmds if "push" in c or "commit-tree" in c], [], "the run wrote a lock commit or pushed on an expired lock")
        self.assertEqual(sh(self.co, "git", "ls-remote", "origin", "refs/heads/merge-lock/main").split()[0], self.token)  # the lock on origin is not touched
        self.assertEqual(self.glock.until, 1030)

    def test_a_rate_wait_on_an_expired_lock_stops_the_run_before_any_write(self):
        self.expired_stops_the_run(1100)

    def test_a_rate_wait_on_a_lock_that_expires_this_second_stops_the_run(self):  # the boundary: acquire frees a lock at expiry <= now
        self.expired_stops_the_run(1030)

    def test_a_rate_wait_on_a_lock_with_one_second_left_is_still_extended(self):  # control: kills a guard that stops too early
        host = self.held(30)
        self.clock.t = 1029
        self.gh = [(1, RATE_403), (0, "[]")]
        self.assertEqual(host.gh(["run", "list"]), (0, "[]"))
        self.assertEqual(self.seen, [(60, 1389, 1389)])

    # a push that lands with a lost reply must still leave a lock that release can delete
    def test_a_release_after_a_push_whose_reply_was_lost_deletes_the_lock(self):
        host = self.held(30)
        self.lose_push = True
        self.gh = [(1, RATE_403), (0, "[]")]
        with self.assertRaises(merge.NetStop):
            host.gh(["run", "list"])
        self.assertNotEqual(sh(self.co, "git", "ls-remote", "origin", "refs/heads/merge-lock/main").split()[0], self.token, "the push did not land: this case tests nothing")
        self.assertEqual(release_out(self, self.glock, self.token), "")
        self.assertFalse(self.lock_ref())

    def extended(self):
        host = self.held(30)
        self.gh = [(1, RATE_403), (0, "[]")]
        host.gh(["run", "list"])
        self.assertNotEqual(sh(self.co, "git", "ls-remote", "origin", "refs/heads/merge-lock/main").split()[0], self.token, "the lock was not extended")

    def test_a_release_after_an_extension_deletes_the_lock(self):  # (e)
        self.extended()
        self.assertEqual(release_out(self, self.glock, self.token), "")
        self.assertFalse(self.lock_ref())

    def test_the_held_check_passes_after_an_extension(self):  # control
        self.extended()
        try:
            check_held(self.glock)
        except merge.Stop as e:
            self.fail(f"an extension read as a lost lock: {e}")

    def test_a_release_leaves_a_ref_that_is_not_this_runs(self):  # (e), guard
        self.extended()
        self.rival_takes_the_lock()
        self.assertIn("not this run's", release_out(self, self.glock, self.token))
        self.assertTrue(self.lock_ref())

    def test_a_release_with_a_stale_token_leaves_this_runs_extended_lock(self):  # (e), guard
        self.extended()
        kept = sh(self.co, "git", "ls-remote", "origin", "refs/heads/merge-lock/main").split()[0]
        self.assertIn("not this run's", release_out(self, self.glock, "0" * 40))
        self.assertEqual(sh(self.co, "git", "ls-remote", "origin", "refs/heads/merge-lock/main").split()[0], kept)


# ------------------------------------------------------------------ the take's lock TTL is one fixed bound (decision merge-lock; debt lock-ttl-sized-for-gone-waits)
FIXED_TAKE_TTL = 1200  # seconds, twenty minutes at every deadline: the value LOCK_TTL_SECONDS must hold and confirm must pass


class LockTtlFixed(tm.Env):
    """confirm takes the merge lock for LOCK_TTL_SECONDS at every deadline. The code the debt describes takes 780 s at a deadline of 1 and 65400 s
    at 360 (the sizing from WAITS), so these cases are red there, and red on any TTL that scales with merge.deadlineMinutes."""

    def test_lock_ttl_seconds_is_twenty_minutes(self):
        self.assertEqual(getattr(merge, "LOCK_TTL_SECONDS", None), FIXED_TAKE_TTL,
                         "merge.py names no LOCK_TTL_SECONDS of 1200 s: the take's TTL is still sized from the deadline")

    def test_the_take_at_deadline_one_is_the_fixed_ttl(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(1)})
        rc, out, _deadlines, ttls = confirmed_takes(self)
        self.assertEqual(rc, 0, out)
        self.assertTrue(ttls, "no lock take was recorded")
        self.assertEqual(set(ttls), {FIXED_TAKE_TTL}, f"the take at deadline 1 was given {sorted(set(ttls))} s, not the fixed {FIXED_TAKE_TTL} s")

    def test_the_take_at_deadline_360_is_the_fixed_ttl(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(360)})
        rc, out, _deadlines, ttls = confirmed_takes(self)
        self.assertEqual(rc, 0, out)
        self.assertTrue(ttls, "no lock take was recorded")
        self.assertEqual(set(ttls), {FIXED_TAKE_TTL}, f"the take at deadline 360 was given {sorted(set(ttls))} s, not the fixed {FIXED_TAKE_TTL} s")

    def test_the_take_ttl_is_at_most_thirty_minutes_at_the_largest_deadline(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(360)})
        rc, out, _deadlines, ttls = confirmed_takes(self)
        self.assertEqual(rc, 0, out)
        self.assertTrue(ttls, "no lock take was recorded")
        self.assertLessEqual(max(ttls), 1800, f"the take at deadline 360 holds the lock for {max(ttls)} s, over thirty minutes")

    def test_no_tool_source_names_WAITS(self):
        named = [(rel, node.lineno) for rel, text in tool_sources() for node in ast.walk(ast.parse(text, rel))  # the parser reads names, so a comment or string cannot pass
                 if isinstance(node, ast.Name) and node.id == "WAITS"]
        self.assertEqual(named, [], "a merge tool source still names WAITS, which sizes the take's TTL from waits that are gone, at (file, line) %s" % named)


class Race(tm.Env):
    def test_two_runs_one_lock(self):
        lock2 = merge.GitLock(self.other, now=lambda: self.now)
        for _ in range(6):
            res = []
            bar = threading.Barrier(2)
            def go(lk):
                bar.wait()
                try:
                    res.append(lk.acquire("main", 600))
                except merge.Held:
                    res.append(None)
            ts = [threading.Thread(target=go, args=(lk,)) for lk in (self.lock, lock2)]
            [t.start() for t in ts]; [t.join() for t in ts]
            self.assertEqual(len([r for r in res if r]), 1, res)
            merge.GitLock(self.co).unlock("main")

    def test_a_stale_read_still_loses_at_the_push(self):
        # Both runs read "no lock" before either wrote. Only the create-only push can tell them apart.
        self.lock.acquire("main", 600)
        lock2 = merge.GitLock(self.other, now=lambda: self.now)
        real_read, stale = lock2.read, [True]
        def stale_first_read(b, ref=None):  # the stale view answers the first read of the main ref only; the re-read after the push is real
            if stale and ref is None:
                stale.clear()
                return None
            return real_read(b, ref)
        lock2.read = stale_first_read
        with self.assertRaises(merge.Held):
            lock2.acquire("main", 600)

    def test_a_failed_reread_after_a_refused_lock_push_keeps_the_push_output(self):
        # The first read sees no lock, the push is refused, and the re-read after the refused push fails.
        self.refuse_pushes()
        real_read, reads = self.lock.read, []
        def read_then_fail(b, ref=None):  # the second read of the main ref is the re-read, and it fails
            if ref is None:
                reads.append(ref)
                if len(reads) > 1:
                    raise merge.Stop("cannot read the merge lock: the re-read failed")
            return real_read(b, ref)
        self.lock.read = read_then_fail
        with self.assertRaises(merge.Stop) as got:
            self.lock.acquire("main", 600)
        self.assertIn(self.PUSH_REFUSAL, str(got.exception))

    def test_a_netstop_from_the_reread_after_a_refused_lock_push_keeps_its_class_and_the_push_output(self):
        # The first read sees no lock, the push is refused, and the re-read after the refused push hits a network error.
        self.refuse_pushes()
        real_read, reads = self.lock.read, []
        def read_then_net_fail(b, ref=None):  # the second read of the main ref is the re-read, and it is a network NetStop
            if ref is None:
                reads.append(ref)
                if len(reads) > 1:
                    raise merge.NetStop("cannot read the merge lock: the network failed on the re-read")
            return real_read(b, ref)
        self.lock.read = read_then_net_fail
        with self.assertRaises(merge.NetStop) as got:
            self.lock.acquire("main", 600)
        self.assertIs(type(got.exception), merge.NetStop, "the re-read's NetStop was re-raised as another class")
        self.assertIn(self.PUSH_REFUSAL, str(got.exception), "the re-read's error replaced the push output")

    def test_a_held_lock_stops_a_full_run_and_touches_nothing(self):
        # A PUT merge (no queue rule) meets a live lock and refuses at once: the take pauses for no other try. A queue run's bounded wait,
        # ENQUEUE_LOCK_WAIT_SECONDS, comes before its enqueue span, and a PUT merge has none.
        merge.GitLock(self.other, now=lambda: self.now).acquire("main", 600)
        pauses = []
        self.lock.pause = pauses.append
        before = self.refs()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("held", out)
        assert_cites(self, "lock-held", printed(out, "is held by"))
        self.assertEqual(self.refs(), before)
        self.assertEqual(pauses, [], "a PUT merge waited on a live merge lock before it refused")

    def test_a_lock_that_is_not_ours_never_expires(self):
        sha = sh(self.co, "git", "commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", "not ours")
        sh(self.co, "git", "push", "-q", "origin", f"{sha}:refs/heads/merge-lock/main")
        self.now += 10 ** 9
        with self.assertRaises(merge.Held):
            self.lock.acquire("main", 600)


class CloudProxy(tm.Env):
    """The cloud proxy, measured on throwaway branches (c53): a push to refs/heads/* passes, any other ref and any ref delete get
    HTTP 403, and every REST write under git/ is refused. A pre-receive hook on the origin refuses the same pushes."""
    NET_DROP = LockRetake.NET_DROP
    # git's text for a ref delete the proxy refuses (measured, decision archive-then-delete-join). It reads as a network error too.
    DELETE_REFUSED = ("error: RPC failed; HTTP 403 curl 22 The requested URL returned error: 403\n"
                      "send-pack: unexpected disconnect while reading sideband packet\nfatal: the remote end hung up unexpectedly")

    def setUp(self):
        super().setUp()
        hook = os.path.join(self.bare, "hooks", "pre-receive")
        put(hook, "#!/bin/sh\nwhile read old new ref; do\n"
                  "  case $new in 0000000000000000000000000000000000000000) echo 'proxy: 403 delete' >&2; exit 1;; esac\n"
                  "  case $ref in refs/heads/*) ;; *) echo 'proxy: 403 ref' >&2; exit 1;; esac\n"
                  "done\n")
        os.chmod(hook, 0o755)

    def test_a_full_merge_through_the_proxy_lands_and_leaves_an_expired_lock(self):
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertNotRegex(self.refs(), r"\trefs/merge-lock/")  # the ref the proxy refuses
        self.assertLessEqual(merge.expiry_of(self.lock_text()), self.now, out)  # released by a swap to an expired commit, never deleted
        self.assertNotIn("lock release failed", out)

    def test_a_release_whose_expiring_push_drops_once_still_frees_the_lock(self):
        tok = self.lock.acquire("main", 600)
        self.lock.pause = lambda seconds: None
        patch, pushes = LockRetake.drop_lock_pushes(self, times=1, match=lambda args: not args[-1].startswith(":"))  # the push after the refused delete
        with patch:
            out = release_out(self, self.lock, tok)
        self.assertEqual(len(pushes), 1, "scope: the release's second push was not dropped")
        self.assertEqual(merge.expiry_of(self.lock_text()), 0, "the dropped push was not sent again, so the lock stays held: " + out)

    def test_a_second_run_is_held_while_the_first_holds_then_takes_the_released_lock(self):
        lock2 = merge.GitLock(self.other, now=lambda: self.now)
        token = self.lock.acquire("main", 600)
        with self.assertRaises(merge.Held):
            lock2.acquire("main", 600)
        pauses = []
        self.lock.pause = pauses.append
        patch, deletes = LockRetake.drop_lock_pushes(self, match=lambda args: args[-1].startswith(":"), reply=self.DELETE_REFUSED)
        with patch:
            out = release_out(self, self.lock, token)
        self.assertTrue(deletes, "scope: the release sent no delete push")
        self.assertEqual((len(deletes), pauses), (1, []), "the proxy's refusal of the delete was retried as a network error: " + out)
        self.assertEqual(out, "")
        self.assertTrue(lock2.acquire("main", 600))

    def test_unlock_through_the_proxy_leaves_a_lock_anyone_may_take(self):
        merge.GitLock(self.other, now=lambda: self.now).acquire("main", 600)
        self.assertTrue(self.lock.unlock("main"))
        self.assertEqual(merge.expiry_of(self.lock_text()), 0)
        self.assertFalse(self.lock.unlock("main"))  # a released lock is no lock: nothing is pushed again
        self.assertEqual(merge.expiry_of(self.lock_text()), 0)
        self.assertTrue(self.lock.acquire("main", 600))

    def test_unlock_with_no_lock_reports_none_and_writes_nothing(self):
        before = self.refs()
        self.assertFalse(self.lock.unlock("main"))
        self.assertEqual(self.refs(), before)

    def test_a_release_never_touches_a_lock_another_run_took(self):
        token = self.lock.acquire("main", 600)
        self.now += 601  # expired: another run takes it by a leased push
        rival = merge.GitLock(self.other, now=lambda: self.now).acquire("main", 600)
        self.lock.release("main", token)
        self.assertEqual(self.refs().split("\trefs/heads/merge-lock/main")[0].split("\n")[-1], rival)

    def test_a_live_lock_under_the_old_name_holds_a_new_run_off(self):
        old = sh(self.co, "git", "commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", merge.lock_message(600, self.now))
        hook = os.path.join(self.bare, "hooks", "pre-receive")
        os.rename(hook, hook + ".off")  # the old name was pushed by a Mac run, past no proxy
        sh(self.co, "git", "push", "-q", "origin", f"{old}:refs/merge-lock/main")
        os.rename(hook + ".off", hook)
        with self.assertRaisesRegex(merge.Held, "old name"):
            self.lock.acquire("main", 600)
        self.now += 601
        self.assertTrue(self.lock.acquire("main", 600))

    def test_a_cloud_session_picks_the_git_lock_and_a_mac_the_api_lock(self):
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}):
            self.assertIsInstance(merge.default_lock(self.co), merge.GitLock)
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": ""}):
            self.assertIsInstance(merge.default_lock(self.co), merge.GhLock)


class ARunThatLostItsLockStops(tm.Env):
    """Someone runs `merge --unlock` and another run takes the lock. The first run reads that before it claims, proves, enqueues and merges."""

    def steal(self):
        other = merge.GitLock(self.other, now=lambda: self.now)
        self.assertTrue(other.unlock("main"), "scope: the run held no lock at this point")
        other.holder = {"pr": 8, "branch": "other"}
        self.rival = merge.take_merge_lock(other, "main")

    def stolen_first(self, real, done):
        """-> `real`, with the lock stolen before its first call. `done` is filled once stolen."""
        def call(*a, **k):
            if not done:
                done.append(True)
                self.steal()
            return real(*a, **k)
        return call

    def assert_stopped(self, rc, out):
        self.assertFalse(getattr(self.host, "merged", False), "a run that lost its lock merged beside the run that holds it: " + out)
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.head("merge-lock/main"), self.rival, "the run touched the other run's lock")

    def test_a_lock_lost_before_the_claim_stops_the_run_with_nothing_pushed(self):
        done = []
        self.host.head_state = self.stolen_first(self.host.head_state, done)
        rc, out = self.run_merge("7", "--confirm")
        self.assertTrue(done, "scope: the run never read the head under the lock")
        self.assertEqual(self.claims("feat"), 0, "a run that lost its lock pushed a claim: " + out)
        self.assert_stopped(rc, out)

    def test_a_lock_lost_after_the_claim_push_stops_the_run_in_the_fresh_base_proof(self):
        done = []
        def on_claim():
            done.append(True)
            self.steal()
        self.host.on_claim = on_claim
        rc, out = self.run_merge_once("7", "--confirm")  # the first step ends after the proof, with no merge call, so only the proof's check is left
        self.assertTrue(done, "scope: the run never pushed a claim")
        self.assert_stopped(rc, out)
        self.assertEqual(self.claims("feat"), 1, "a lost lock is no refusal of the claim, so the claim stays: " + out)

    def test_a_lock_lost_after_the_proof_stops_the_run_before_the_merge_call(self):
        done = []
        with unittest.mock.patch.object(merge, "lift_message", self.stolen_first(merge.lift_message, done)):  # built after the proof, just before the merge call
            rc, out = self.run_merge("7", "--confirm")
        self.assertTrue(done, "scope: the run never came to the merge call")
        self.assert_stopped(rc, out)

    def test_a_lock_lost_during_the_clash_check_stops_the_run_before_the_enqueue(self):
        self.host.queue = tm.QUEUE_RULE
        done = []
        with unittest.mock.patch.object(merge, "queue_clash", self.stolen_first(merge.queue_clash, done)):
            rc, out = self.run_merge("7", "--confirm")
        self.assertTrue(done, "scope: the run never read for a clash in its enqueue span")
        self.assertEqual((self.host.enqueued, self.host.cloud_enqueued), ([], []), "a run that lost its lock enqueued beside the run that holds it: " + out)
        self.assert_stopped(rc, out)


OLD_PID = 4 if os.name == "nt" else 1  # a live process that started at boot, long before this test run


@unittest.skipIf(os.name == "nt", "the case stands in a Mac, whose start-time read is `ps`")
class MacHolderIsNamedByMachineAndStartTime(tm.Env):
    """On a Mac the lock names the machine and the holder's process start time, so a reboot or a reused pid reads dead, and another Mac of the
    same hostname does not. sys.platform stands in a Mac; COMPILE_QUEUE_HOST is the machine's identity (hooks/compile_queue.py host_hash)."""

    def setUp(self):
        super().setUp()
        self.addCleanup(merge._lk.boot_stamp.cache_clear)  # glossary-ok: the machine's boot stamp, not a Verified line
        for patch in (unittest.mock.patch.object(merge.sys, "platform", "darwin"),
                      unittest.mock.patch.dict(os.environ, {"COMPILE_QUEUE_HOST": "this-mac.invalid"})):
            patch.start()
            self.addCleanup(patch.stop)

    def booted(self, stamp):
        return unittest.mock.patch.object(merge._lk, "boot_stamp", return_value=stamp)  # glossary-ok: the machine's boot stamp, not a Verified line

    def take(self):
        self.lock.holder = {"pr": 7, "branch": "feat"}
        with self.booted("1000"):
            return merge.take_merge_lock(self.lock, "main")

    def republish_with_pid(self, pid):
        """The lock on origin, with only its pid changed. -> its new sha."""
        msg, count = re.subn(r"(?m)^pid: \d+$", "pid: %d" % pid, self.lock_text())
        self.assertEqual(count, 1, "scope: the lock names one pid")
        sha = sh(self.co, "git", "commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", msg)
        sh(self.co, "git", "push", "-q", "origin", f"{sha}:refs/heads/republished")  # brings the commit to the bare origin
        sh(self.bare, "git", "update-ref", "refs/heads/merge-lock/main", sha)
        return sha

    def ended_pid(self):
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        return child.pid

    def rival_take(self, stamp):
        """-> (the sha another run took, or None when it was held off, and the refusal's text)."""
        rival = merge.GitLock(self.other, now=lambda: self.now)
        rival.holder = {"pr": 8, "branch": "other"}
        with self.booted(stamp):
            try:
                return merge.take_merge_lock(rival, "main"), ""
            except merge.Held as e:
                return None, str(e)

    def test_a_holder_from_before_a_reboot_reads_dead(self):
        self.take()
        self.republish_with_pid(self.ended_pid())
        token, why = self.rival_take("999000")  # the machine booted again since
        self.assertIsNotNone(token, "the Mac rebooted and the pid is gone, but the lock stays held: " + why)

    def test_a_reused_pid_reads_dead(self):
        first = self.take()
        self.assertIsNone(self.rival_take("1000")[0], "scope: the live holder was taken over before its pid changed")
        self.assertEqual(self.head("merge-lock/main"), first)
        self.assertTrue(merge.pid_alive(OLD_PID), "scope: the other process is not alive")
        self.republish_with_pid(OLD_PID)
        token, why = self.rival_take("1000")
        self.assertIsNotNone(token, "the pid now names a process that started at another time, but the lock stays held: " + why)

    def test_another_mac_of_the_same_hostname_keeps_its_lock(self):
        with unittest.mock.patch.dict(os.environ, {"COMPILE_QUEUE_HOST": "other-mac.invalid"}):
            self.take()
        sha = self.republish_with_pid(self.ended_pid())
        token, _why = self.rival_take("1000")
        self.assertIsNone(token, "a run took over a lock whose holder is on another machine of the same hostname")
        self.assertEqual(self.head("merge-lock/main"), sha)

    def test_a_holder_whose_start_time_cannot_be_read_keeps_its_lock(self):  # control: an unreadable read is never a death
        import git_reads  # hooks/git_reads.py, on sys.path once merge is loaded
        first = self.take()
        with unittest.mock.patch.object(git_reads, "_process_start_ms", return_value=git_reads.PROCESS_START_UNREADABLE):
            token, _why = self.rival_take("1000")
        self.assertIsNone(token, "a run took over a lock whose holder's start time it could not read")
        self.assertEqual(self.head("merge-lock/main"), first)


class Unlock(tm.Env):
    def test_unlock_removes_a_live_lock_and_reads_nothing_first(self):
        sha = sh(self.co, "git", "commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", "unreadable, not ours")
        sh(self.co, "git", "push", "-q", "origin", f"{sha}:refs/heads/merge-lock/main")
        rc, out = self.run_merge("--unlock")
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.lock_ref())

    def test_unlock_with_no_lock_is_fine(self):
        self.assertEqual(self.run_merge("--unlock")[0], 0)

    def test_a_lock_ref_that_cannot_be_read_stops_the_read_and_names_it(self):
        sh(self.co, "git", "remote", "set-url", "origin", os.path.join(self.t, "gone.git"))
        with self.assertRaises(merge.Stop) as caught:
            self.lock.read("main")
        assert_cites(self, "lock-acquire-unreadable", str(caught.exception))

    def test_an_unlock_that_the_remote_refuses_stops_and_names_the_push(self):
        sha = sh(self.co, "git", "commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", "held, not ours")
        sh(self.co, "git", "push", "-q", "origin", f"{sha}:refs/heads/merge-lock/main")
        self.refuse_pushes()
        with self.assertRaises(merge.Stop) as caught:
            self.lock.unlock("main")
        assert_cites(self, "unlock-failed", str(caught.exception))

    def test_unlock_of_a_missing_ref_says_so_and_never_says_the_lock_was_removed(self):  # the ref is absent, nothing was removed
        rc, out = self.run_merge("--unlock", "main")
        self.assertEqual(rc, 0, out)
        self.assertNotRegex(out, r"lock on main removed")
        self.assertRegex(out, r"(?i)no (merge )?lock|not found|does not exist|nothing to remove")


if __name__ == "__main__":
    unittest.main()
