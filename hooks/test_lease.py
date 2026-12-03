#!/usr/bin/env python3
"""Cases for hooks/lease.py, the one lease home: take, give back and lift a named lease held in git. Stdlib and unittest.

    python3 hooks/test_lease.py

A lease is the ref refs/heads/lease/NAME on the repo's remote. Its record is a commit with an empty tree, whose message
lines are `lease NAME`, `holder:`, `repo:`, `taken:` and `roster:`. Give back and lift push a released record, one with an
`expires: 0` line, and never delete the ref. Each case builds a bare remote and a clone under this run's folder, with no
network. Roster removal is not built.
"""
import contextlib
import getpass
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

try:
    import lease  # noqa: E402  the one lease home (hooks/lease.py)
except Exception:  # a missing or broken module: each case then fails on need()'s assert, never on this import
    lease = None

try:
    import override  # noqa: E402  the cloud id's reader (hooks/override.py, remote_session_id)
except Exception:  # a missing or broken module: the cases that read it fail on need_override()'s assert
    override = None

LEASE_CMD = os.path.join(HERE, "lease.py")
MISSING = "hooks/lease.py is missing: the lease module does not exist yet"
REAL_GIT = shutil.which("git")
NAME = "triage"
ALPHA = "session_alpha"
BETA = "session_beta"
CALLER_VARS = ("CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_SESSION_ID")  # the caller variables lease reads: stripped per case
GIT_OPTS = ["-c", "gc.auto=0", "-c", "user.name=lease-test", "-c", "user.email=lease-test@localhost"]
RUN_FOLDER = _test_temp.run_folder()

# Shims: a `git` on PATH that runs the real git after one extra step. Each is a POSIX shell script, so its cases skip on Windows.
# RACE_SHIM runs one take by another holder on the first push of the take under test. That take read the ref absent, and it
# loses its push. SLOW_SHIM is `exec sleep`, so the process a budget kills is the sleep itself, with no orphan holding a pipe.
RACE_SHIM = r'''#!/bin/sh
case " $* " in
  *" push "*)
    if [ ! -e "$RACE_MARK" ]; then
      : > "$RACE_MARK"
      "$RACE_PY" "$RACE_SCRIPT" > "$RACE_OUT" 2>&1
    fi
    ;;
esac
exec "$REAL_GIT" "$@"
'''
COUNT_SHIM = '#!/bin/sh\necho start >> "$COUNT_LOG"\nexec "$REAL_GIT" "$@"\n'
SLOW_SHIM = "#!/bin/sh\nexec sleep 20\n"
# FLAKY_FETCH_SHIM logs each git start as `start SUBCOMMAND`. It fails the fetches up to the FAIL_FETCHES-th with git's own
# ref-lock message, so FAIL_FETCHES=1 is one lost race and FAIL_FETCHES=99 is a dead remote. Each failed fetch logs `failed fetch`.
FLAKY_FETCH_SHIM = r'''#!/bin/sh
echo "start $1" >> "$COUNT_LOG"
case " $* " in
  *" fetch "*)
    fetches=$(grep -c "^start fetch$" "$COUNT_LOG")
    if [ "$fetches" -le "$FAIL_FETCHES" ]; then
      echo "failed fetch" >> "$COUNT_LOG"
      echo "error: cannot lock ref 'refs/lease-read/triage': fixture lost the ref-lock race" >&2
      exit 1
    fi
    ;;
esac
exec "$REAL_GIT" "$@"
'''
# MOVE_ON_FETCH_SHIM moves the ref on the remote just before the first fetch, so the ls-remote has already read the old sha.
MOVE_ON_FETCH_SHIM = r'''#!/bin/sh
case " $* " in
  *" fetch "*)
    if [ ! -e "$MOVE_MARK" ]; then
      : > "$MOVE_MARK"
      "$REAL_GIT" --git-dir="$MOVE_REMOTE" update-ref "$MOVE_REF" "$MOVE_SHA"
    fi
    ;;
esac
exec "$REAL_GIT" "$@"
'''
# REFUSED_PUSH_SHIM moves the ref to MOVE_SHA, then refuses the first push with a message the push's output must keep.
REFUSED_PUSH_SHIM = r'''#!/bin/sh
case " $* " in
  *" push "*)
    if [ ! -e "$MOVE_MARK" ]; then
      : > "$MOVE_MARK"
      "$REAL_GIT" --git-dir="$MOVE_REMOTE" update-ref "$MOVE_REF" "$MOVE_SHA"
      echo "fixture: push refused after the lease moved" >&2
      exit 1
    fi
    ;;
esac
exec "$REAL_GIT" "$@"
'''
# LOST_REPLY_SHIM lands the first push, then reports that it failed: the release is on the remote, and the reply is lost.
LOST_REPLY_SHIM = r'''#!/bin/sh
case " $* " in
  *" push "*)
    if [ ! -e "$MOVE_MARK" ]; then
      : > "$MOVE_MARK"
      "$REAL_GIT" "$@"
      echo "fixture: reply lost after the push landed" >&2
      exit 1
    fi
    ;;
esac
exec "$REAL_GIT" "$@"
'''


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


def git(cwd, *args, stdin=None, check=True):
    """A git call for a fixture. It runs the real git by its absolute path, so a shim on PATH never sees fixture work."""
    return subprocess.run([REAL_GIT, *GIT_OPTS, *args], cwd=cwd, input=stdin, capture_output=True, text=True, check=check)


def write_shim(folder, text, name="git"):
    """Write `name` (git by default) into `folder` as an executable shell script, and return the folder for PATH."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.chmod(path, 0o755)
    return folder


def read_log(log):
    """The text a shim logged so far, or '' when it logged nothing."""
    if not os.path.isfile(log):
        return ""
    with open(log, encoding="utf-8") as handle:
        return handle.read()


def count_starts(log):
    """How many git starts the COUNT_SHIM logged so far."""
    return read_log(log).count("start")


def count_fetches(log):
    """How many fetch starts the FLAKY_FETCH_SHIM logged so far."""
    return read_log(log).count("start fetch")


class LeaseBase(unittest.TestCase):
    def need(self):
        """The first line of every case. The module and its command must exist, or the case fails here, by name."""
        self.assertIsNotNone(lease, MISSING)
        self.assertTrue(os.path.isfile(LEASE_CMD), "hooks/lease.py is missing: the command file does not exist yet")

    def need_override(self):
        """The first line of a case that reads the cloud id through hooks/override.py."""
        self.assertIsNotNone(override, "hooks/override.py did not import, so the cloud id cannot be compared with it")


class LeaseCase(LeaseBase):
    """A bare remote and a clone of it under this run's folder. The caller's lease variables are stripped for the case."""

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="lease-case-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.base, True)
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        for key in CALLER_VARS:
            os.environ.pop(key, None)
        self.remote = os.path.join(self.base, "remote.git")
        git(self.base, "init", "-q", "--bare", self.remote)
        self.repo = self.clone("repo")

    def clone(self, name):
        path = os.path.join(self.base, name)
        git(self.base, "clone", "-q", self.remote, path)
        return path

    def ref_sha(self):
        """The lease ref's sha on the fixture remote, or '' when the ref is absent."""
        return git(self.remote, "rev-parse", "-q", "--verify", "refs/heads/lease/" + NAME, check=False).stdout.strip()

    def ref_message(self):
        return git(self.remote, "log", "-1", "--format=%B", "refs/heads/lease/" + NAME).stdout

    def tracking_refs(self, path):
        """The remote-tracking refs under refs/remotes/ in the clone at `path` that name this case's lease branch."""
        names = git(path, "for-each-ref", "--format=%(refname)", "refs/remotes/").stdout.split()
        return [name for name in names if name.endswith("/lease/" + NAME)]

    def make_record(self, message):
        """Make a record commit with this message, push it to the remote under a fixture branch, and return its sha. A fixture."""
        tree = git(self.repo, "mktree", stdin="").stdout.strip()
        sha = git(self.repo, "commit-tree", tree, "-m", message).stdout.strip()
        git(self.repo, "push", "-q", "origin", sha + ":refs/heads/fixture-" + sha[:12])
        return sha

    def put_record(self, message):
        """Write a record commit with this message as the lease ref, and return its sha. A fixture: no lease module writes it."""
        sha = self.make_record(message)
        git(self.remote, "update-ref", "refs/heads/lease/" + NAME, sha)
        return sha

    def shim_env(self, text, **extra):
        """The env to patch in for a `git` shim: PATH with the shim's folder first, the real git, and its marker file. `extra` adds more."""
        folder = write_shim(tempfile.mkdtemp(dir=self.base), text)
        env = {"PATH": folder + os.pathsep + os.environ.get("PATH", ""), "REAL_GIT": REAL_GIT,
               "MOVE_MARK": os.path.join(folder, "fired")}
        env.update(extra)
        return env

    def command(self, *args, remote="origin"):
        """Run hooks/lease.py against this case's clone. -> the finished process."""
        return subprocess.run([sys.executable, LEASE_CMD, *args, "--repo-dir", self.repo, "--remote", remote],
                              capture_output=True, text=True, timeout=60)


class LeaseTakeTest(LeaseCase):
    def test_a_take_on_an_absent_ref_takes_it(self):
        self.need()
        result = lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertEqual(result.status, "taken", "a take of an absent lease did not take it")
        self.assertEqual(result.holder, ALPHA, "the take did not name the taker as holder")
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "a taken lease left no record on the remote")
        self.assertEqual(record.fields.get("holder"), ALPHA, "the record does not name the taker as holder")
        self.assertFalse(record.released, "a fresh take reads as released")

    def test_the_holder_taking_again_is_own_and_pushes_nothing(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        before = self.ref_sha()
        self.assertTrue(before, "control: the first take left no ref")
        result = lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertEqual(result.status, "own", "the holder's own take did not read own")
        self.assertEqual(self.ref_sha(), before, "the holder's own take pushed a new record")

    def test_another_holder_is_refused_and_named(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        before = self.ref_sha()
        other = self.clone("other")
        result = lease.take(other, "origin", NAME, BETA)
        self.assertEqual(result.status, "held", "a take of a live lease by another holder was not refused")
        self.assertEqual(result.holder, ALPHA, "the refusal did not name the holder")
        self.assertEqual(self.ref_sha(), before, "a refused take changed the record")

    def test_a_released_lease_can_be_taken_by_another(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertEqual(lease.give(self.repo, "origin", NAME, ALPHA), "given", "the holder's give back was not given")
        other = self.clone("other")
        result = lease.take(other, "origin", NAME, BETA)
        self.assertEqual(result.status, "taken", "a released lease was not taken")
        self.assertEqual(result.holder, BETA, "the take of a released lease did not name the new holder")

    def test_a_take_with_a_roster_stores_the_roster_line(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA, roster="triage")
        self.assertEqual(lease.read(self.repo, "origin", NAME).fields.get("roster"), "triage", "the roster line was not stored")


class LeaseConcurrentTakeTest(LeaseCase):
    @unittest.skipIf(os.name == "nt", "the race is a POSIX shell shim on PATH")
    def test_two_takes_that_both_saw_the_ref_absent_leave_one_winner(self):
        """The loser's take reads the ref absent, then ALPHA's take runs in the gap before the loser's push. The loser's push
        must lose, and the loser must read held and name ALPHA."""
        self.need()
        other = self.clone("other")
        folder = os.path.join(self.base, "race")
        race_script = os.path.join(folder, "race_take.py")
        race_out = os.path.join(folder, "race_out.txt")
        marker = os.path.join(folder, "fired")
        write_shim(folder, RACE_SHIM)
        os.makedirs(folder, exist_ok=True)
        with open(race_script, "w", encoding="utf-8") as handle:
            handle.write("import sys\nsys.path.insert(0, %r)\nimport lease\n"
                         "print(lease.take(%r, 'origin', %r, %r).status)\n" % (HERE, self.repo, NAME, ALPHA))
        env = {"PATH": folder + os.pathsep + os.environ.get("PATH", ""), "REAL_GIT": REAL_GIT, "RACE_MARK": marker,
               "RACE_PY": sys.executable, "RACE_SCRIPT": race_script, "RACE_OUT": race_out}
        with mock.patch.dict(os.environ, env):
            loser = lease.take(other, "origin", NAME, BETA)
        self.assertTrue(os.path.isfile(marker), "the winning take never ran in the gap before the loser's push")
        with open(race_out, encoding="utf-8") as handle:
            winner = handle.read().strip()
        self.assertEqual(winner, "taken", "the take that ran first did not win: " + winner)
        self.assertEqual(loser.status, "held", "the take that lost the race did not read held")
        self.assertEqual(loser.holder, ALPHA, "the take that lost the race did not name the winner")
        self.assertEqual(lease.read(self.repo, "origin", NAME).fields.get("holder"), ALPHA,
                         "the remote does not hold the winner's record")


class LeaseGiveTest(LeaseCase):
    def test_the_holder_gives_back_and_the_record_reads_released(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertEqual(lease.give(self.repo, "origin", NAME, ALPHA), "given", "the holder's give back was not given")
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "a give back deleted the record instead of releasing it")
        self.assertTrue(record.released, "the give back did not release the record")

    def test_a_give_back_never_deletes_the_ref(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(self.ref_sha(), "control: the take left no ref")
        lease.give(self.repo, "origin", NAME, ALPHA)
        self.assertNotEqual(self.ref_sha(), "", "the give back removed the ref from the remote")

    def test_a_non_holder_cannot_give_back(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "control: the holder does not hold before the give back")
        other = self.clone("other")
        self.assertEqual(lease.give(other, "origin", NAME, BETA), "not-holder", "a caller who is not the holder gave the lease back")
        self.assertFalse(lease.read(self.repo, "origin", NAME).released, "a refused give back released the record")
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "the holder lost the lease after a refused give back")

    def test_a_give_with_no_lease_reads_free_and_creates_no_ref(self):
        self.need()
        self.assertEqual(lease.give(self.repo, "origin", NAME, ALPHA), "free", "a give with no lease did not read free")
        self.assertEqual(self.ref_sha(), "", "a give with no lease created a ref")

    @unittest.skipIf(os.name == "nt", "the refused push is a POSIX shell shim on PATH")
    def test_a_refused_give_keeps_the_push_output_when_the_lease_moved_to_another_holder(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        beta = self.make_record("lease %s\nholder: %s\nrepo: fixture\ntaken: 2026-11-24T00:00:00Z" % (NAME, BETA))
        env = self.shim_env(REFUSED_PUSH_SHIM, MOVE_REMOTE=self.remote, MOVE_REF="refs/heads/lease/" + NAME, MOVE_SHA=beta)
        with mock.patch.dict(os.environ, env):
            run = self.command("give", NAME, "--holder", ALPHA)
        text = run.stdout + run.stderr
        self.assertEqual(run.returncode, 1, "control: a give whose lease moved to another holder did not exit 1: " + text)
        self.assertIn("not-holder", text, "control: a give whose lease moved to another holder did not name not-holder")
        self.assertIn("push refused after the lease moved", text, "a give whose push was refused dropped the push output")

    @unittest.skipIf(os.name == "nt", "the lost reply is a POSIX shell shim on PATH")
    def test_a_give_whose_release_landed_before_its_reply_was_lost_reads_given(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        env = self.shim_env(LOST_REPLY_SHIM)
        with mock.patch.dict(os.environ, env):
            run = self.command("give", NAME, "--holder", ALPHA)
        text = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, "a give whose release had landed exited 1, not given: " + text)
        self.assertIn("lease %s: given" % NAME, run.stdout, "a give whose release had landed did not print given")
        self.assertIn("reply lost after the push landed", text, "a give whose release had landed dropped the push output")
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "control: the give removed the record")
        self.assertTrue(record.released, "the release that landed is not on the remote")


class LeaseLiftCorruptTest(LeaseCase):
    def test_lift_works_on_a_record_whose_message_is_junk(self):
        self.need()
        self.put_record("this is not a lease record\nno holder line here")
        self.assertEqual(lease.lift(self.repo, "origin", NAME), "lifted", "a lift refused a record with a junk message")
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "the lift removed the ref")
        self.assertTrue(record.released, "the lift did not release the junk record")

    def test_lift_frees_a_live_lease_held_by_another(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "control: the holder does not hold before the lift")
        self.assertEqual(lease.lift(self.repo, "origin", NAME), "lifted", "a lift did not free a live lease")
        self.assertFalse(lease.holds(self.repo, "origin", NAME, ALPHA), "the lifted holder still holds the lease")
        self.assertEqual(lease.take(self.repo, "origin", NAME, BETA).status, "taken", "a lifted lease could not be taken")

    def test_a_hand_deleted_ref_reads_free(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        git(self.remote, "update-ref", "-d", "refs/heads/lease/" + NAME)
        self.assertIsNone(lease.read(self.repo, "origin", NAME), "a hand-deleted ref did not read as absent")
        self.assertFalse(lease.holds(self.repo, "origin", NAME, ALPHA), "a hand-deleted ref still holds for its old holder")
        self.assertEqual(lease.lift(self.repo, "origin", NAME), "free", "a lift of a hand-deleted ref did not read free")


class LeaseReadUnknownTest(LeaseCase):
    def test_read_raises_unknown_for_a_remote_that_does_not_exist(self):
        self.need()
        self.assertIsNone(lease.read(self.repo, "origin", NAME), "a free lease on a readable remote did not read as absent")
        missing = os.path.join(self.base, "no-such-remote.git")
        with self.assertRaises(lease.Unknown, msg="a read of a remote that does not exist did not raise Unknown"):
            lease.read(self.repo, missing, NAME)

    def test_holds_raises_unknown_for_a_remote_that_does_not_exist(self):
        self.need()
        self.assertFalse(lease.holds(self.repo, "origin", NAME, ALPHA), "a free lease held for a caller on a readable remote")
        missing = os.path.join(self.base, "no-such-remote.git")
        with self.assertRaises(lease.Unknown, msg="a holds read of a remote that does not exist did not raise Unknown"):
            lease.holds(self.repo, missing, NAME, ALPHA)

    def test_the_command_exits_2_when_the_read_is_unknown(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        readable = self.command("show", NAME)
        self.assertEqual(readable.returncode, 0, "show on a readable remote did not exit 0: " + readable.stdout + readable.stderr)
        missing = os.path.join(self.base, "no-such-remote.git")
        for verb, extra in (("show", []), ("take", ["--holder", BETA])):
            with self.subTest(verb=verb):
                run = self.command(verb, NAME, *extra, remote=missing)
                self.assertEqual(run.returncode, 2, verb + " on an unreadable remote did not exit 2: " + run.stdout + run.stderr)

    def moved_ref_env(self, released):
        """The env for a shim that moves the lease ref to `released` on the remote, just before the first fetch."""
        return self.shim_env(MOVE_ON_FETCH_SHIM, MOVE_REMOTE=self.remote, MOVE_REF="refs/heads/lease/" + NAME, MOVE_SHA=released)

    @unittest.skipIf(os.name == "nt", "the moving ref is a POSIX shell shim on PATH")
    def test_read_never_returns_the_old_record_when_the_ref_moves_before_the_fetch(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        released = self.make_record("lease %s\nexpires: 0\nreleased: 1\nby: lift" % NAME)
        env = self.moved_ref_env(released)
        refused = False
        with mock.patch.dict(os.environ, env):
            try:
                record = lease.read(self.repo, "origin", NAME)
            except lease.Unknown:
                refused = True
        self.assertTrue(os.path.isfile(env["MOVE_MARK"]), "control: the ref never moved between the ls-remote and the fetch")
        if refused:
            return  # Unknown refuses: an allowed answer
        self.assertIsNotNone(record, "a read whose ref moved before its fetch reported the lease free")
        self.assertEqual(record.sha, released, "a read whose ref moved before its fetch returned the record of the old sha")
        self.assertTrue(record.released, "a read whose ref moved before its fetch did not return the released record")

    @unittest.skipIf(os.name == "nt", "the moving ref is a POSIX shell shim on PATH")
    def test_holds_never_passes_the_old_holder_when_the_ref_moves_before_the_fetch(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        released = self.make_record("lease %s\nexpires: 0\nreleased: 1\nby: lift" % NAME)
        env = self.moved_ref_env(released)
        refused = False
        with mock.patch.dict(os.environ, env):
            try:
                held = lease.holds(self.repo, "origin", NAME, ALPHA)
            except lease.Unknown:
                refused = True
        self.assertTrue(os.path.isfile(env["MOVE_MARK"]), "control: the ref never moved between the ls-remote and the fetch")
        if refused:
            return  # Unknown refuses: an allowed answer
        self.assertFalse(held, "a holds read whose ref moved before its fetch passed the old holder")

    @unittest.skipIf(os.name == "nt", "the flaky git is a POSIX shell shim on PATH")
    def test_a_read_whose_first_fetch_fails_once_returns_the_record(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        log = os.path.join(self.base, "starts.log")
        env = self.shim_env(FLAKY_FETCH_SHIM, COUNT_LOG=log, FAIL_FETCHES="1")
        record = None
        unknown = None
        with mock.patch.dict(os.environ, env):
            try:
                record = lease.read(self.repo, "origin", NAME)
            except lease.Unknown as err:
                unknown = err
        self.assertIn("failed fetch", read_log(log), "control: the first fetch never failed, so no retry was tested")
        self.assertIsNone(unknown, "a read whose first fetch failed once raised Unknown instead of retrying: %s" % unknown)
        self.assertEqual(record.fields.get("holder"), ALPHA, "a read whose first fetch failed once did not return the record")
        fetches = count_fetches(log)
        self.assertLessEqual(fetches, 2, "a read whose first fetch failed once started fetch %d times: more than one extra fetch" % fetches)

    @unittest.skipIf(os.name == "nt", "the flaky git is a POSIX shell shim on PATH")
    def test_a_read_whose_every_fetch_fails_raises_unknown_after_at_most_one_retry(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        log = os.path.join(self.base, "starts.log")
        env = self.shim_env(FLAKY_FETCH_SHIM, COUNT_LOG=log, FAIL_FETCHES="99")
        unknown = None
        with mock.patch.dict(os.environ, env):
            try:
                lease.read(self.repo, "origin", NAME)
            except lease.Unknown as err:
                unknown = err
        self.assertIn("failed fetch", read_log(log), "control: no fetch failed, so the read never reached the fetch")
        self.assertIsNotNone(unknown, "a read whose every fetch failed did not raise Unknown")
        fetches = count_fetches(log)
        self.assertLessEqual(fetches, 2, "a read whose every fetch failed started fetch %d times: more than one extra fetch" % fetches)


class LeaseReadBudgetTest(LeaseCase):
    def test_the_default_budget_is_a_number_at_most_fifteen_seconds(self):
        self.need()
        budget = lease.READ_BUDGET_S
        self.assertIsInstance(budget, (int, float), "READ_BUDGET_S is not a number")
        self.assertTrue(0 < budget <= 15, "READ_BUDGET_S is %r, outside (0, 15]" % (budget,))

    @unittest.skipIf(os.name == "nt", "the slow git is a POSIX shell shim on PATH")
    def test_holds_raises_unknown_when_a_git_call_outlasts_the_budget(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA, budget_s=30),
                        "control: a holds read inside a generous budget did not hold")
        folder = write_shim(os.path.join(self.base, "slow"), SLOW_SHIM)
        with mock.patch.dict(os.environ, {"PATH": folder + os.pathsep + os.environ.get("PATH", "")}):
            with self.assertRaises(lease.Unknown, msg="a read that outlasted its budget did not raise Unknown"):
                lease.holds(self.repo, "origin", NAME, ALPHA, budget_s=0.5)


class LeaseHolderIdTest(LeaseBase):
    def test_a_cloud_id_becomes_session_x(self):
        self.need()
        self.assertEqual(lease.holder_id({"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_abc123"}), "session_abc123",
                         "a cloud id of the form cse_X was not read as session_X")

    def test_the_cloud_id_wins_over_the_local_id(self):
        self.need()
        env = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_abc123", "CLAUDE_CODE_SESSION_ID": "local-9"}
        self.assertEqual(lease.holder_id(env), "session_abc123", "the local id was used when a cloud id was set")

    def test_a_malformed_cloud_value_gives_no_id_and_never_falls_through(self):
        self.need()
        self.need_override()
        env = {"CLAUDE_CODE_REMOTE_SESSION_ID": "abc123", "CLAUDE_CODE_SESSION_ID": "local-9"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertIsNone(override.remote_session_id(), "control: the override does not reject the cloud value abc123")
            self.assertIsNone(lease.holder_id(env), "a cloud value with no cse_ form fell through to the local id")
            self.assertIsNone(lease.holder_id(env, payload_session_id="payload-7"),
                              "a cloud value with no cse_ form fell through to the payload id")

    def test_an_empty_cloud_suffix_gives_no_id_and_never_falls_through(self):
        self.need()
        self.need_override()
        env = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_", "CLAUDE_CODE_SESSION_ID": "local-9"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertIsNone(override.remote_session_id(), "control: the override does not reject a cloud value with no id after cse_")
            self.assertIsNone(lease.holder_id(env), "a cloud value with no id after cse_ fell through to the local id")
            self.assertIsNone(lease.holder_id(env, payload_session_id="payload-7"),
                              "a cloud value with no id after cse_ fell through to the payload id")

    def test_a_well_formed_cloud_id_reads_the_same_in_both_functions(self):
        self.need()
        self.need_override()
        env = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_abc123", "CLAUDE_CODE_SESSION_ID": "local-9"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(override.remote_session_id(), "session_abc123", "control: the override did not read cse_abc123 as session_abc123")
            self.assertEqual(lease.holder_id(env), override.remote_session_id(),
                             "lease and override read the same cloud id as different holder ids")

    def test_the_local_id_is_used_as_it_stands(self):
        self.need()
        self.assertEqual(lease.holder_id({"CLAUDE_CODE_SESSION_ID": "local-9"}), "local-9",
                         "the local session id was not used as it stands")

    def test_the_payload_id_is_used_only_when_no_env_id_is_set(self):
        self.need()
        self.assertEqual(lease.holder_id({}, payload_session_id="payload-7"), "payload-7",
                         "the payload id was not the fallback when no env id is set")
        self.assertEqual(lease.holder_id({"CLAUDE_CODE_SESSION_ID": "local-9"}, payload_session_id="payload-7"), "local-9",
                         "the payload id was used although the env id is set")

    def test_no_id_gives_none(self):
        self.need()
        self.assertIsNone(lease.holder_id({}), "a caller with no id was given a holder id")


class LeaseHoldsTest(LeaseCase):
    def test_the_holder_passes(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "the holder of a live lease did not pass holds")

    def test_another_id_does_not_pass(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "control: the holder did not pass holds")
        self.assertFalse(lease.holds(self.repo, "origin", NAME, BETA), "a caller who is not the holder passed holds")

    def test_a_released_record_holds_for_nobody(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "control: the live holder did not pass before the give back")
        lease.give(self.repo, "origin", NAME, ALPHA)
        self.assertFalse(lease.holds(self.repo, "origin", NAME, ALPHA), "the former holder still holds a released lease")
        self.assertFalse(lease.holds(self.repo, "origin", NAME, BETA), "a released lease holds for another caller")

    def test_a_name_with_no_lease_holds_for_nobody(self):
        self.need()
        self.assertFalse(lease.holds(self.repo, "origin", NAME, ALPHA), "a name with no lease holds for a caller")

    def test_a_record_with_no_holder_line_holds_for_nobody(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "control: the live holder did not pass before the junk record")
        self.put_record("this is not a lease record")
        self.assertFalse(lease.holds(self.repo, "origin", NAME, ALPHA), "a record that names no holder held for a caller")
        self.assertFalse(lease.holds(self.repo, "origin", NAME, BETA), "a record that names no holder held for another caller")


class LeaseNoExpiryTest(LeaseCase):
    def test_the_taken_record_has_no_expires_line_and_no_pid_line(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        lines = self.ref_message().splitlines()
        self.assertIn("holder: " + ALPHA, lines, "control: the taken record does not name its holder")
        self.assertFalse(any(line.startswith("expires:") for line in lines), "a taken record carries an expires line")
        self.assertFalse(any(line.startswith("pid:") for line in lines), "a taken record carries a pid line")

    def test_a_taken_record_reads_as_never_expiring(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "control: the taken lease left no record")
        self.assertFalse(record.released, "a taken record reads as released")
        self.assertNotIn("expires", record.fields, "a taken record has an expires field")
        self.assertNotIn("pid", record.fields, "a taken record has a pid field")

    def test_a_give_back_writes_expires_zero_as_the_released_line(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        lease.give(self.repo, "origin", NAME, ALPHA)
        self.assertIn("expires: 0", self.ref_message().splitlines(),
                      "a give back did not write the expires 0 line that releases the record")


class LeaseRecordFieldsTest(LeaseCase):
    def test_the_repo_line_of_a_taken_record_holds_no_credential(self):
        self.need()
        url = "https://fixture-user:fixture-token@example.invalid/owner/name.git"
        git(self.repo, "config", "remote.origin.url", url)
        git(self.repo, "config", "url.%s.insteadOf" % self.remote, url)  # the fetches and pushes still reach the local remote
        lease.take(self.repo, "origin", NAME, ALPHA)
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "control: the taken lease left no record")
        self.assertIn("repo", record.fields, "control: the taken record has no repo line")
        repo = record.fields["repo"]
        self.assertNotIn("token", repo, "the repo line of the taken record carries the token from the remote URL")
        self.assertNotIn("user:", repo, "the repo line of the taken record carries the user name from the remote URL")
        self.assertNotIn("fixture-token", self.ref_message(), "a credential from the remote URL reached the record's commit message")


class LeaseReadCost(LeaseCase):
    @unittest.skipIf(os.name == "nt", "the counting git is a POSIX shell shim on PATH")
    def test_holds_starts_git_at_most_three_times_then_at_most_twice_for_the_same_sha(self):
        self.need()
        other = self.clone("other")
        lease.take(other, "origin", NAME, BETA)  # the object is not in self.repo, so the first read may fetch it
        folder = write_shim(os.path.join(self.base, "count"), COUNT_SHIM)
        log = os.path.join(folder, "starts.log")
        env = {"PATH": folder + os.pathsep + os.environ.get("PATH", ""), "REAL_GIT": REAL_GIT, "COUNT_LOG": log}
        with mock.patch.dict(os.environ, env):
            before = count_starts(log)
            self.assertTrue(lease.holds(self.repo, "origin", NAME, BETA), "the holder did not pass holds on a first call")
            first = count_starts(log) - before
            before = count_starts(log)
            self.assertTrue(lease.holds(self.repo, "origin", NAME, BETA), "the holder did not pass holds on a second call")
            second = count_starts(log) - before
        self.assertGreaterEqual(first, 1, "the counting shim saw no git start on the first call, so the count proves nothing")
        self.assertLessEqual(first, 3, "a first holds call started git %d times" % first)
        self.assertLessEqual(second, 2, "a second holds call for the same sha started git %d times" % second)


class LeaseRefsWrittenTest(LeaseCase):
    """Which refs the lease calls write in a clone: a read writes its local ref and no remote-tracking ref, and a take's push
    writes no remote-tracking ref in the taker's clone."""

    def test_a_read_leaves_no_read_ref_no_remote_tracking_ref_and_no_fetch_head(self):
        """The read is a dry-run fetch (debt lease-read-shared-ref): it leaves no refs/lease-read/ ref, no remote-tracking ref for the
        lease and no FETCH_HEAD in the clone it read from. Red on the fetch that stored the tip in refs/lease-read/."""
        self.need()
        other = self.clone("other")
        lease.take(other, "origin", NAME, ALPHA)  # in another clone, so the refs this clone ends with are the read's own
        self.assertEqual(self.tracking_refs(self.repo), [], "control: the clone had a remote-tracking ref for the lease before the read")
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "control: the read found no record")
        read_refs = git(self.repo, "for-each-ref", "--format=%(refname)", "refs/lease-read/").stdout.split()
        self.assertEqual(read_refs, [], "a read left a refs/lease-read/ ref behind in the clone it read from: %s" % read_refs)
        self.assertEqual(self.tracking_refs(self.repo), [], "a read wrote a remote-tracking ref for the lease in the clone it read from")
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".git", "FETCH_HEAD")), "a read wrote FETCH_HEAD in the clone it read from")

    def test_a_take_writes_no_remote_tracking_ref_in_the_takers_clone(self):
        self.need()
        taken = lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertEqual(taken.status, "taken", "control: the take did not take the lease")
        tracking = self.tracking_refs(self.repo)
        self.assertEqual(tracking, [], "a take's push wrote a remote-tracking ref for the lease in the taker's clone")

    def without_get_url(self):
        """Patch lease's git helper so `remote get-url` fails, and a push goes by remote name: the path that writes a tracking ref.
        -> the patch. self.get_url_hits lists each get-url call it turned away, so a case can show the fault path ran."""
        real = lease._git
        self.get_url_hits = []
        hits = self.get_url_hits

        def fail_get_url(repo, args, timeout, input=None):
            if list(args[:2]) == ["remote", "get-url"]:
                hits.append(repo)
                return 2, "", "forced failure: get-url is off for this case"
            return real(repo, args, timeout, input)

        return mock.patch.object(lease, "_git", new=fail_get_url)

    def test_a_take_with_no_get_url_writes_no_remote_tracking_ref_in_the_takers_clone(self):
        self.need()
        with self.without_get_url():
            taken = lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(self.get_url_hits, "control: the take asked for no push URL, so its push did not go by remote name")
        self.assertEqual(taken.status, "taken", "control: the take did not take the lease with get-url failing")
        self.assertEqual(self.tracking_refs(self.repo), [],
                         "a take whose push went by remote name wrote a remote-tracking ref for the lease in the taker's clone")

    def test_a_remote_tracking_ref_made_before_a_take_keeps_its_old_value(self):
        self.need()
        old = self.make_record("lease %s\nholder: %s\nrepo: fixture\ntaken: 2026-11-24T00:00:00Z" % (NAME, BETA))
        git(self.repo, "update-ref", "refs/remotes/origin/lease/" + NAME, old)
        self.assertEqual(self.tracking_refs(self.repo), ["refs/remotes/origin/lease/" + NAME],
                         "control: the remote-tracking ref was not there before the take")
        taken = lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertEqual(taken.status, "taken", "control: the take did not take the lease")
        now = git(self.repo, "rev-parse", "-q", "--verify", "refs/remotes/origin/lease/" + NAME, check=False).stdout.strip()
        self.assertNotEqual(now, "", "a take deleted the remote-tracking ref that was there before it")
        self.assertEqual(now, old, "a take moved the remote-tracking ref that was there before it")

    def test_a_give_back_with_no_get_url_writes_no_remote_tracking_ref_in_the_givers_clone(self):
        self.need()
        lease.take(self.clone("other"), "origin", NAME, ALPHA)  # the holder takes in another clone, so this clone has no ref before the give
        self.assertEqual(self.tracking_refs(self.repo), [], "control: the giver's clone had a remote-tracking ref for the lease before the give")
        with self.without_get_url():
            status = lease.give(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(self.get_url_hits, "control: the give asked for no push URL, so its push did not go by remote name")
        self.assertEqual(status, "given", "control: the holder's give back was not given with get-url failing")
        self.assertEqual(self.tracking_refs(self.repo), [],
                         "a give back whose push went by remote name wrote a remote-tracking ref for the lease in the giver's clone")

    def test_a_lift_with_no_get_url_writes_no_remote_tracking_ref_in_the_lifters_clone(self):
        self.need()
        lease.take(self.clone("other"), "origin", NAME, ALPHA)  # the holder takes in another clone, so this clone has no ref before the lift
        self.assertEqual(self.tracking_refs(self.repo), [], "control: the lifter's clone had a remote-tracking ref for the lease before the lift")
        with self.without_get_url():
            status = lease.lift(self.repo, "origin", NAME)
        self.assertTrue(self.get_url_hits, "control: the lift asked for no push URL, so its push did not go by remote name")
        self.assertEqual(status, "lifted", "control: the lift did not lift the lease with get-url failing")
        self.assertEqual(self.tracking_refs(self.repo), [],
                         "a lift whose push went by remote name wrote a remote-tracking ref for the lease in the lifter's clone")


class LeaseCommandTest(LeaseCase):
    def test_take_exits_0_when_taken_and_again_when_it_is_the_holders_own(self):
        self.need()
        first = self.command("take", NAME, "--holder", ALPHA)
        self.assertEqual(first.returncode, 0, "a take of a free lease did not exit 0: " + first.stdout + first.stderr)
        again = self.command("take", NAME, "--holder", ALPHA)
        self.assertEqual(again.returncode, 0, "the holder's own take did not exit 0: " + again.stdout + again.stderr)

    def test_a_take_by_another_holder_exits_1_and_names_the_holder_and_the_fix(self):
        self.need()
        self.assertEqual(self.command("take", NAME, "--holder", ALPHA).returncode, 0, "control: the first take did not exit 0")
        run = self.command("take", NAME, "--holder", BETA)
        self.assertEqual(run.returncode, 1, "a take of a held lease by another did not exit 1: " + run.stdout + run.stderr)
        text = run.stdout + run.stderr
        self.assertIn(ALPHA, text, "the held refusal did not name the holder")
        self.assertIn("ask the owner to lift", text, "the held refusal did not say to ask the owner to lift")

    def test_give_back_exits_0_for_the_holder_and_1_for_another(self):
        self.need()
        self.assertEqual(self.command("take", NAME, "--holder", ALPHA).returncode, 0, "control: the take did not exit 0")
        refused = self.command("give", NAME, "--holder", BETA)
        self.assertEqual(refused.returncode, 1, "a give back by a caller who is not the holder did not exit 1")
        self.assertIn("not-holder", refused.stdout + refused.stderr,
                      "the refused give back did not name the not-holder outcome")
        given = self.command("give", NAME, "--holder", ALPHA)
        self.assertEqual(given.returncode, 0, "the holder's give back did not exit 0: " + given.stdout + given.stderr)

    def test_give_back_as_two_words_releases_the_lease_as_give_does(self):
        self.need()
        self.assertEqual(self.command("take", NAME, "--holder", ALPHA).returncode, 0, "control: the take did not exit 0")
        run = self.command("give", "back", NAME, "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "give back NAME did not exit 0: " + run.stdout + run.stderr)
        self.assertEqual(run.stdout.strip(), "lease %s: given" % NAME, "give back NAME did not print the outcome that give NAME prints")
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "give back NAME removed the record instead of releasing it")
        self.assertTrue(record.released, "give back NAME did not release the record")

    def test_lift_exits_0_and_the_lifted_lease_is_then_takeable(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        lifted = self.command("lift", NAME)
        self.assertEqual(lifted.returncode, 0, "lift did not exit 0: " + lifted.stdout + lifted.stderr)
        self.assertEqual(lease.take(self.repo, "origin", NAME, BETA).status, "taken", "a lifted lease could not be taken")

    def test_show_exits_0_and_names_the_holder(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        run = self.command("show", NAME)
        self.assertEqual(run.returncode, 0, "show did not exit 0: " + run.stdout + run.stderr)
        self.assertIn(ALPHA, run.stdout + run.stderr, "show did not name the holder")

    def test_give_back_with_no_name_is_a_usage_error(self):
        self.need()
        run = self.command("give", "back", "--holder", ALPHA)
        text = run.stdout + run.stderr
        self.assertEqual(run.returncode, 2, "give back with no NAME did not exit 2 as a usage error: " + text)
        self.assertIn("usage", run.stderr, "give back with no NAME printed no usage line")
        self.assertNotIn("lease back", run.stdout, "give back with no NAME read back as a lease name")

    def test_give_back_with_no_name_never_gives_back_a_lease_named_back(self):
        self.need()
        lease.take(self.repo, "origin", "back", ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", "back", ALPHA), "control: the holder does not hold the lease named back")
        self.command("give", "back", "--holder", ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", "back", ALPHA), "give back with no NAME released the lease named back")


# ---- compile queue: hooks/compile_queue.py, launched by bin/compile-queue ----
# Interface the cases hold the builder to: `run [--repo-dir D] [--remote R] [--wait S] -- CMD...` and `waits`, both as the queue's
# command. Exit: CMD's code (a signal N ends as 128+N), 1 when a wait passes --wait (stderr names each holder's pid and its slot,
# compile-<hosthash>-<n>), 2 when the run is refused (a refused push, a ref that keeps changing, a full disk, bad usage).
# Store: no folder store (COMPILE_QUEUE_HOME goes away). --repo-dir or --remote names a git remote. With neither named, a Mac run that is
# not a no-op takes a compile cell in sim-lease's state, ${CLAUDE_CONFIG_DIR:-~/.claude}/state/sim-lease/leases.json (bin/sim-lease). Log: $CLAUDE_CONFIG_DIR/state/
# compile-queue.log, one line per run: `t=<UTC> slot=<name> waited=<whole seconds> kind=<taken|takeover|unread|nested|skip|timeout|refused|stopped> exit=<code>`
# then `work=<label> cpu_s=<CPU seconds of CMD and its tree, or -> wall_s=<seconds CMD ran>`, and on Windows `cpu_src=<job|child|floor>`.
# Env: COMPILE_SLOTS (a positive integer; the count is floored at 3 and never above the CPU count), COMPILE_SLOT_HELD (set by a run
# for its CMD), COMPILE_QUEUE_HOST (the host id the queue hashes; the test seam for a second host), COMPILE_QUEUE_CPUS (the CPU count
# the queue reads in place of os.cpu_count(); the test seam for a small count), CLAUDE_CODE_SESSION_ID, CLAUDE_CODE_REMOTE (cloud),
# CI and GITHUB_ACTIONS (true: a no-op). A no-op is uname -s not Darwin, or any of those three: CMD runs at once, nothing is taken,
# the store stays empty, and the log gets one line with kind=skip. A run that must wait prints one stderr line starting `waiting:`
# when its wait starts. The queue is strict FIFO, except that a ticket holds back a free slot only while its run is live and waits:
# a ticket whose run holds a slot, or whose pid has ended, holds back nothing. Liveness of a holder: its pid is alive and `ps -o
# lstart=` gives the start time its record holds (bin/sim-lease start_time and is_live are the home to reuse). Module hooks/compile_queue.py: slot_count(env, cpus) ->
# int, and main(argv) -> int, which reads the brake's disk floor as guard.read_load()["disk_free_gb"].
# A simulator boot (`xcrun simctl boot`) or a test on an iOS Simulator destination exits 2 with one stderr line that names sim-test,
# unless COMPILE_QUEUE_FROM_SIM_TEST=1: bin/sim-test sets that marker on the queue run it starts, and no other caller does.
# The cases that pass --repo-dir and --remote are remote-only (drop them when the home is not the remote).
ROOT =os.path.dirname(HERE)
QUEUE_CMD = os.path.join(ROOT, "bin", "compile-queue")
QUEUE_MODULE = os.path.join(ROOT, "hooks", "compile_queue.py")
STAND_IN = None  # the __main__ block sets it from --stand-in PATH (a path from the repo root); the caller's environment is never read
QUEUE_MISSING = "hooks/compile_queue.py is missing: the compile queue does not exist yet"
COMPILE_VARS = ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE", "COMPILE_SLOTS", "COMPILE_SLOT_HELD", "COMPILE_QUEUE_HOME",
                "COMPILE_QUEUE_HOST", "COMPILE_QUEUE_CPUS", "COMPILE_QUEUE_FROM_SIM_TEST", "CI", "GITHUB_ACTIONS")
HANG_S = 20  # a hang guard well above one case's run; each poll ends the moment its state holds, so no case waits on a clock
UNAME_DARWIN = "#!/bin/sh\necho Darwin\n"  # every queue case runs as on a Mac (uname -s); the skip case swaps in another name
UNAME_LINUX = "#!/bin/sh\necho Linux\n"  # the off-Mac cases: uname -s names Linux, so the queue is a no-op
NO_OP_ENVS = (("ci", {"CI": "true"}), ("actions", {"GITHUB_ACTIONS": "true"}), ("cloud", {"CLAUDE_CODE_REMOTE": "true"}))  # each one a no-op on a Mac
PS_OTHER_START = "#!/bin/sh\necho 'Thu Jan  1 00:00:00 1970'\n"  # a `ps -o lstart=` that names no holder's start time: a reused pid
POLL_S = 0.05
LATCH_SH = ('echo "$1-start" >> "$2"; i=0; while [ ! -e "$3" ] && [ $i -lt 1200 ]; do sleep 0.05; i=$((i+1)); done; '
           'echo "$1-end" >> "$2"; case "$4" in TERM) kill -TERM $$ ;; *) exit "$4" ;; esac')
PUSH_REFUSED = r'''#!/bin/sh
case " $* " in
  *" push "*) echo "fixture: push refused" >&2; exit 1 ;;
esac
exec "$REAL_GIT" "$@"
'''
# MOVING_SHIM moves every compile slot ref to a fresh commit before each fetch or push, so the queue's push never lands on the sha it read.
MOVING_SHIM = r'''#!/bin/sh
case " $* " in
  *" push "*|*" fetch "*)
    tree=$("$REAL_GIT" --git-dir="$MOVE_REMOTE" mktree < /dev/null)
    commit=$("$REAL_GIT" --git-dir="$MOVE_REMOTE" -c user.name=shim -c user.email=shim@localhost commit-tree "$tree" -m "moved $$")
    for ref in $("$REAL_GIT" --git-dir="$MOVE_REMOTE" for-each-ref --format='%(refname)' 'refs/heads/lease/compile-*'); do
      "$REAL_GIT" --git-dir="$MOVE_REMOTE" update-ref "$ref" "$commit"
    done
    ;;
esac
exec "$REAL_GIT" "$@"
'''


# PS_LOG_SHIM logs the parent pid of each ps start, so a case reads how many polls a waiting run has made, with no clock. A poll
# of a run that waits on a live ticket starts ps for that ticket (hooks/compile_queue.py alive, bin/sim-lease is_live).
PS_LOG_SHIM = '#!/bin/sh\necho "$PPID" >> "$PS_LOG"\nexec "$REAL_PS" "$@"\n'
# RAN_SHIM is a stand-in tool (xcrun, xcodebuild, swift): it leaves the file named by $RAN_MARK behind, so a case reads whether the command ran.
RAN_SHIM = '#!/bin/sh\ntouch "$RAN_MARK"\n'
QUEUE_HOST = "host-fixture"  # COMPILE_QUEUE_HOST for a case that seeds a slot ref by name
# POISON_RUN runs the queue module as __main__ in a child, with guard_simulator unimportable: None in sys.modules makes an import of it
# raise ImportError. argv: the hooks folder, the module's path, then the queue's own arguments.
POISON_RUN = ('import runpy, sys\n'
              'sys.path.insert(0, sys.argv[1])\n'
              'sys.modules["guard_simulator"] = None\n'
              'sys.argv = sys.argv[2:]\n'
              'runpy.run_path(sys.argv[0], run_name="__main__")\n')
# LAUNCH runs one case's call in a child Python process: the queue module as q, argparse, the lease module (a case may patch it).
LAUNCH = ("import argparse, sys\n"
          "sys.path.insert(0, %(hooks)r)\n"
          "import compile_queue as q\n"
          "import lease\n"
          "%(body)s\n"
          "%(call)s\n")
PY_LATCH = ("import os, sys, time\n"
            "open(sys.argv[1], 'w').close()\n"  # the start file: the command has started
            "end = time.monotonic() + 60\n"  # a hang guard for the latch, well above any case's wait
            "while not os.path.exists(sys.argv[2]) and time.monotonic() < end:\n"
            "    time.sleep(0.05)\n")
PY_TOUCH = "import sys\nopen(sys.argv[1], 'w').close()\n"
OLD_STAMP = 946684800  # 2000-01-01 UTC as an mtime: far past any window the queue judges age by, and no clock is read to set it
SLOT_WAIT_CAP_S = 60  # a hang guard for a run that waits one store poll (5 s) behind a holder: well above that


def slot_name(host, n):
    """The slot ref name the queue reads for `host`: compile-<first 8 hex of sha256(host id)>-<n>. The queue's stub has no host_hash,
    so the name is written here, as hooks/compile_queue.py host_hash and cell_name give it."""
    return "compile-%s-%d" % (hashlib.sha256(host.encode("utf-8")).hexdigest()[:8], n)


def queue_path():
    """The queue command the subprocess cases run: the stand-in named by --stand-in, else bin/compile-queue."""
    return os.path.join(ROOT, STAND_IN) if STAND_IN else QUEUE_CMD


def module_path():
    """The queue module the in-process cases load and the poisoned child runs: the stand-in named by --stand-in, else hooks/compile_queue.py."""
    return os.path.join(ROOT, STAND_IN) if STAND_IN else QUEUE_MODULE


def read_text(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as handle:
        return handle.read()


WINDOWS_SKIP = ("the case's uname and sh shims are POSIX scripts, and Windows runs the queue as a no-op, so the case cannot "
                "pass there; the Windows-safe queue cases are in hooks/test_compile_queue_cpu.py")


class CompileCase(LeaseCase):
    """LeaseCase's bare remote and clone, plus: a config folder for the queue's log and for bin/sim-lease's state
    (CLAUDE_CONFIG_DIR; the compile cells live in self.sim_state), latch files that hold a run's command, and an events file the
    commands write `<label>-start` and `<label>-end` to. The queue's own variables are stripped for each case."""

    def setUp(self):
        super().setUp()
        for key in COMPILE_VARS:
            os.environ.pop(key, None)
        self.prepend_path("uname", UNAME_DARWIN)
        self.latch_dir = os.path.join(self.base, "latchs")
        self.events = os.path.join(self.base, "events.txt")
        os.makedirs(self.latch_dir)
        os.environ["CLAUDE_CONFIG_DIR"] = os.path.join(self.base, "config")
        self.sim_state = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "state", "sim-lease", "leases.json")
        self.procs, self.latch_names = [], []
        self.addCleanup(self.drain)

    def sim_entries(self):
        """Every entry in sim-lease's leases.json (leases and queue), or [] when the file is absent."""
        try:
            with open(self.sim_state, encoding="utf-8") as handle:
                data = json.load(handle)
        except FileNotFoundError:
            return []
        return [e for key in ("leases", "queue") for e in data.get(key, []) if isinstance(e, dict)]

    def need_queue(self):
        self.assertTrue(os.path.isfile(queue_path()), "bin/compile-queue is missing: the compile queue does not exist yet")

    def prepend_path(self, name, text):
        """Put a shim named `name` first on PATH for the queue's children. The patched environment restores PATH after the case."""
        folder = write_shim(tempfile.mkdtemp(dir=self.base), text, name)
        os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")

    def slots(self, n):
        """n slots: the queue reads COMPILE_QUEUE_CPUS for its CPU count, and with fewer than 3 CPUs the floor of 3 cannot lift
        the count above them, so n CPUs give n slots on any host."""
        os.environ["COMPILE_QUEUE_CPUS"] = str(n)

    def queue_module(self):
        """The module the in-process cases call: the stand-in named by --stand-in, else hooks/compile_queue.py."""
        path = module_path()
        self.assertTrue(os.path.isfile(path), QUEUE_MISSING)
        spec = importlib.util.spec_from_file_location("compile_queue_under_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def mark(self, name):
        return os.path.join(self.base, name + ".ran")

    def touch_cmd(self, name):
        """A command that leaves a file behind when it runs: the check that a command ran, or did not."""
        return ["sh", "-c", 'touch "$1"', "sh", self.mark(name)]

    def latch_path(self, label):
        return os.path.join(self.latch_dir, label)

    def latch_cmd(self, label, code="0"):
        """A command that logs its start, holds until its latch opens, logs its end, then exits `code` (or kills itself with TERM)."""
        self.latch_names.append(label)
        return ["sh", "-c", LATCH_SH, "sh", label, self.events, self.latch_path(label), code]

    def open_latch(self, label):
        open(self.latch_path(label), "w").close()

    def spawn(self, label, args, cmd, env=None):
        """Start the queue under test as `run ARGS -- CMD`, with its stdout and stderr in label.out and label.err."""
        out = open(os.path.join(self.base, label + ".out"), "w", encoding="utf-8")
        err = open(os.path.join(self.base, label + ".err"), "w", encoding="utf-8")
        try:
            proc = subprocess.Popen([sys.executable, queue_path(), "run", *args, "--", *cmd], stdout=out, stderr=err,
                                    env=dict(os.environ, **(env or {})))
        finally:
            out.close()
            err.close()
        self.procs.append(proc)
        return proc

    def text(self, label, kind="err"):
        return read_text(os.path.join(self.base, label + "." + kind))

    def events_list(self):
        return read_text(self.events).split()

    def ps_starts(self, proc):
        """How many ps starts the queue run `proc` has made, from PS_LOG_SHIM's log (set by a case that prepends it)."""
        return read_text(self.ps_log).split().count(str(proc.pid))

    def wait_for(self, event):
        self.wait_until(lambda: event in self.events_list(), "%s never happened: %s" % (event, self.events_list()))

    def wait_until(self, check, what, cap_s=HANG_S):
        end = time.monotonic() + cap_s
        while not check():
            if time.monotonic() > end:
                self.fail("hang guard: " + what)
            time.sleep(POLL_S)

    def finish(self, proc, cap_s=HANG_S):
        """The run's return code, once it ends. A run past the hang guard fails the case."""
        try:
            return proc.wait(timeout=cap_s)
        except subprocess.TimeoutExpired:
            self.fail("a run ran past the hang guard")

    def log_path(self):
        return os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "state", "compile-queue.log")

    def log_lines(self):
        return read_text(self.log_path()).splitlines()

    def drain(self):
        """Open every latch and end every run still going, so no command outlives its case."""
        for label in self.latch_names:
            self.open_latch(label)
        for proc in self.procs:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=HANG_S)

    def started_path(self, label):
        """The file that py_latch_cmd(label) leaves behind when its command starts."""
        return os.path.join(self.base, label + ".started")

    def py_latch_cmd(self, label):
        """A Python command, not a shell one, that leaves its start file behind, then holds until open_latch(label) opens its latch."""
        self.latch_names.append(label)
        return [sys.executable, "-c", PY_LATCH, self.started_path(label), self.latch_path(label)]

    def py_touch_cmd(self, path):
        """A Python command that leaves the file `path` behind when it runs: the check that a command ran."""
        return [sys.executable, "-c", PY_TOUCH, path]

    def child(self, body, call, **env):
        """Run `call` in a child Python process, after `body`, with the queue's variables set from `env`. A case patches the queue in
        `body`, so no patch or cache outlives its child. -> the finished process."""
        code = LAUNCH % {"hooks": HERE, "body": body, "call": call}
        return subprocess.run([sys.executable, "-c", code], env=dict(os.environ, **env), stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)

    def queued_call(self, repo_dir, remote, cmd):
        """The call that runs queued() with CMD on the store that --repo-dir and --remote name (both None: the default store)."""
        return "sys.exit(q.queued(argparse.Namespace(repo_dir=%r, remote=%r, work='lint'), %r, 5))" % (repo_dir, remote, cmd)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileSlotsTest(CompileCase):
    def test_a_run_past_the_slots_waits_and_starts_only_after_a_slot_is_given_back(self):
        """COMPILE_SLOTS=2 and three runs. A and B start at once; C waits, and starts only after A's command has ended."""
        self.need_queue()
        self.slots(2)
        a = self.spawn("A", [], self.latch_cmd("A"))
        b = self.spawn("B", [], self.latch_cmd("B"))
        self.wait_for("A-start")
        self.wait_for("B-start")
        c = self.spawn("C", ["--wait", "30"], self.latch_cmd("C"))
        self.open_latch("A")
        self.wait_for("A-end")
        self.wait_for("C-start")
        events = self.events_list()
        self.assertLess(events.index("A-end"), events.index("C-start"), "C started before a slot was given back: %s" % events)
        self.open_latch("B")
        self.open_latch("C")
        for label, proc in (("A", a), ("B", b), ("C", c)):
            self.assertEqual(self.finish(proc), 0, "run %s did not exit 0: %s" % (label, self.text(label)))


    def test_the_queue_is_strict_fifo_an_earlier_waiter_gets_the_next_slot(self):
        """One slot held by H. W1 files its ticket, then W2 files a later one. W1 is stopped, so it cannot poll. Once H has ended,
        W2 polls (its ps starts count the polls) and must not take the slot: W1's earlier live ticket holds it. Then W1 starts,
        and W2 starts only after W1's command has ended. Without the order, W2 takes the free slot on its first poll."""
        self.need_queue()
        self.slots(1)
        self.ps_log = os.path.join(self.base, "ps.log")
        os.environ["PS_LOG"] = self.ps_log
        os.environ["REAL_PS"] = shutil.which("ps")
        self.prepend_path("ps", PS_LOG_SHIM)
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        first = self.spawn("W1", ["--wait", "60"], self.latch_cmd("W1"))
        self.wait_until(lambda: "waiting:" in self.text("W1"), "W1 never printed its waiting: line")
        os.kill(first.pid, signal.SIGSTOP)  # W1 keeps its ticket, and cannot poll
        second = self.spawn("W2", ["--wait", "60"], self.latch_cmd("W2"))
        self.wait_until(lambda: "waiting:" in self.text("W2"), "W2 never printed its waiting: line")
        self.open_latch("H")
        self.finish(holder)
        polls = self.ps_starts(second)
        self.wait_until(lambda: "W2-start" in self.events_list() or self.ps_starts(second) >= polls + 2,
                        "W2 never polled the free slot twice: %s" % self.events_list())
        self.assertNotIn("W2-start", self.events_list(), "W2 took the slot ahead of W1, the earlier waiter: %s" % self.events_list())
        os.kill(first.pid, signal.SIGCONT)
        self.wait_for("W1-start")
        self.open_latch("W1")
        self.wait_for("W2-start")
        self.open_latch("W2")
        for label, proc in (("H", holder), ("W1", first), ("W2", second)):
            self.assertEqual(self.finish(proc), 0, "run %s did not exit 0: %s" % (label, self.text(label)))


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileWaitTest(CompileCase):
    def test_a_wait_past_wait_exits_1_names_each_holder_and_slot_and_never_runs_the_command(self):
        """Both slots held by live runs; C waits 1 s and gives up. C exits 1, its stderr names each holder's pid and each slot, and
        its command never runs."""
        self.need_queue()
        self.slots(2)
        a = self.spawn("A", [], self.latch_cmd("A"))
        b = self.spawn("B", [], self.latch_cmd("B"))
        self.wait_for("A-start")
        self.wait_for("B-start")
        c = self.spawn("C", ["--wait", "1"], self.touch_cmd("C"))
        rc = self.finish(c)
        err = self.text("C")
        self.assertEqual(rc, 1, "a wait past --wait did not exit 1: rc=%s %s" % (rc, err))
        self.assertFalse(os.path.exists(self.mark("C")), "the command ran while every slot was held")
        for holder in (a, b):
            self.assertIn(str(holder.pid), err, "stderr does not name the holder pid %d: %s" % (holder.pid, err))
        self.assertRegex(err, r"compile-\S+-1\b", "stderr does not name slot 1: " + err)
        self.assertRegex(err, r"compile-\S+-2\b", "stderr does not name slot 2: " + err)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileTakeoverTest(CompileCase):
    def test_a_dead_holder_on_this_host_is_taken_over_and_logged_as_takeover(self):
        """A holder is SIGKILLed while its command runs: its pid is gone, its slot record stays. The next run with one slot takes
        the slot over, and the log says so."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        holder.kill()
        holder.wait(timeout=HANG_S)
        d = self.spawn("D", ["--wait", "5"], self.touch_cmd("D"))
        rc = self.finish(d)
        self.assertEqual(rc, 0, "a dead holder's slot was not taken over: rc=%s %s" % (rc, self.text("D")))
        self.assertTrue(os.path.exists(self.mark("D")), "the run that took the slot over did not run its command")
        self.assertIn("kind=takeover", "\n".join(self.log_lines()), "the takeover is not logged: %s" % self.log_lines())

    def test_another_hosts_holder_is_never_taken_over(self):
        """Host X's holder dies with its slot. Host Y, with one slot, is granted a slot of its own and logged as taken, never as a
        takeover. Slot names carry the host hash, so Y's slot is not X's."""
        self.need_queue()
        self.slots(1)
        x = self.spawn("X", [], self.latch_cmd("X"), env={"COMPILE_QUEUE_HOST": "host-x"})
        self.wait_for("X-start")
        x.kill()
        x.wait(timeout=HANG_S)
        y = self.spawn("Y", ["--wait", "1"], self.touch_cmd("Y"), env={"COMPILE_QUEUE_HOST": "host-y"})
        rc = self.finish(y)
        self.assertEqual(rc, 0, "host Y could not get its own slot: rc=%s %s" % (rc, self.text("Y")))
        log = "\n".join(self.log_lines())
        self.assertIn("kind=taken", log, "host Y's run is not logged as a take: %s" % log)
        self.assertNotIn("kind=takeover", log, "host Y took over another host's holder: %s" % log)


    def test_a_live_holder_whose_start_time_differs_is_taken_over(self):
        """A reused pid: the holder's pid is alive, but `ps -o lstart=` gives a start time its record does not hold. Control first:
        while the start time matches, the live holder keeps the slot."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn("S", [], self.latch_cmd("S"))
        self.wait_for("S-start")
        control = self.spawn("K", ["--wait", "1"], self.touch_cmd("K"))
        self.assertEqual(self.finish(control), 1, "control: a live holder with its own start time kept no slot: " + self.text("K"))
        self.prepend_path("ps", PS_OTHER_START)
        taker = self.spawn("D", ["--wait", "5"], self.touch_cmd("D"))
        rc = self.finish(taker)
        self.assertEqual(rc, 0, "a live holder with another start time was not taken over: rc=%s %s" % (rc, self.text("D")))
        self.assertTrue(os.path.exists(self.mark("D")), "the run that took the slot over did not run its command")
        self.assertIn("kind=takeover", "\n".join(self.log_lines()), "the takeover is not logged: %s" % self.log_lines())
        self.open_latch("S")
        self.finish(holder)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileSessionTest(CompileCase):
    def test_a_run_with_no_session_id_still_takes_a_slot(self):
        """No CLAUDE_CODE_SESSION_ID: the run takes a slot. With one slot held, another run without an id waits and exits 1."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        waiter = self.spawn("W", ["--wait", "1"], self.touch_cmd("W"))
        rc = self.finish(waiter)
        self.assertEqual(rc, 1, "a run with no session id took a slot that was held: rc=%s %s" % (rc, self.text("W")))
        self.assertFalse(os.path.exists(self.mark("W")), "the command ran while the only slot was held")
        self.open_latch("H")
        self.finish(holder)

    def test_two_runs_with_one_session_id_get_two_slots(self):
        """COMPILE_SLOTS=2, A and B with the same session id: both start. A third run with that id waits and exits 1."""
        self.need_queue()
        self.slots(2)
        same = {"CLAUDE_CODE_SESSION_ID": "session-same"}
        a = self.spawn("A", [], self.latch_cmd("A"), env=same)
        b = self.spawn("B", [], self.latch_cmd("B"), env=same)
        self.wait_for("A-start")
        self.wait_for("B-start")
        c = self.spawn("C", ["--wait", "1"], self.touch_cmd("C"), env=same)
        rc = self.finish(c)
        self.assertEqual(rc, 1, "a third run with one session id got a slot with two held: rc=%s %s" % (rc, self.text("C")))
        self.open_latch("A")
        self.open_latch("B")
        self.finish(a)
        self.finish(b)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileNestedTest(CompileCase):
    def test_a_nested_run_takes_nothing_and_gives_nothing_back(self):
        """COMPILE_SLOT_HELD set: the run starts its command at once and takes no slot. The held slot is still held afterwards."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        nested = self.spawn("N", ["--wait", "0"], self.touch_cmd("N"), env={"COMPILE_SLOT_HELD": "1"})
        rc = self.finish(nested)
        self.assertEqual(rc, 0, "a nested run did not run its command at once: rc=%s %s" % (rc, self.text("N")))
        self.assertTrue(os.path.exists(self.mark("N")), "the nested run did not run its command")
        after = self.spawn("C", ["--wait", "1"], self.touch_cmd("C"))
        rc = self.finish(after)
        self.assertEqual(rc, 1, "the held slot was free after a nested run: rc=%s %s" % (rc, self.text("C")))
        self.open_latch("H")
        self.finish(holder)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileGiveBackTest(CompileCase):
    def give_back(self, label, code, signal_to_run=None):
        """Hold the one slot with a run whose command ends as `code` (or is TERMed); check it is held, end it, and check the slot is free."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn(label, [], self.latch_cmd(label, code))
        self.wait_for(label + "-start")
        blocked = self.spawn(label + "-blocked", ["--wait", "0"], self.touch_cmd(label + "-blocked"))
        rc = self.finish(blocked)
        self.assertEqual(rc, 1, "control: the slot is not held while %s runs: rc=%s" % (label, rc))
        if signal_to_run:
            holder.send_signal(signal_to_run)
        else:
            self.open_latch(label)
        holder_rc = self.finish(holder)
        after = self.spawn(label + "-after", ["--wait", "1"], self.touch_cmd(label + "-after"))
        rc = self.finish(after)
        self.assertEqual(rc, 0, "the slot was not given back after %s: rc=%s %s" % (label, rc, self.text(label + "-after")))
        return holder_rc

    def test_a_command_that_exits_nonzero_gives_the_slot_back_and_the_run_exits_with_its_code(self):
        self.assertEqual(self.give_back("E", "3"), 3, "the run did not exit with the command's code 3")

    def test_a_command_killed_by_term_gives_the_slot_back_and_the_run_exits_128_plus_15(self):
        self.assertEqual(self.give_back("T", "TERM"), 143, "the run did not exit 143 for a command killed by TERM")

    def test_an_interrupt_to_the_run_gives_the_slot_back_and_the_run_exits_nonzero(self):
        code = self.give_back("I", "0", signal_to_run=signal.SIGINT)
        self.assertNotEqual(code, 0, "the run exited 0 after an interrupt")


class CompileSlotCountTest(CompileCase):
    def test_compile_slots_wins_when_it_is_a_positive_integer_above_the_floor(self):
        queue = self.queue_module()
        self.assertEqual(queue.slot_count({"COMPILE_SLOTS": "5"}, 15), 5, "COMPILE_SLOTS=5 on 15 CPUs did not give 5 slots")

    def test_compile_slots_of_1_or_2_reads_as_the_floor_of_3(self):
        queue = self.queue_module()
        for value in ("1", "2"):
            got = queue.slot_count({"COMPILE_SLOTS": value}, 15)
            self.assertEqual(got, 3, "COMPILE_SLOTS=%s on 15 CPUs gave %s slots, the floor is 3" % (value, got))

    def test_compile_slots_never_goes_above_the_cpu_count(self):
        queue = self.queue_module()
        self.assertEqual(queue.slot_count({"COMPILE_SLOTS": "5"}, 2), 2, "COMPILE_SLOTS=5 on 2 CPUs gave more than 2 slots")
        self.assertEqual(queue.slot_count({"COMPILE_SLOTS": "1"}, 1), 1, "COMPILE_SLOTS=1 on 1 CPU gave more than 1 slot")

    def test_the_default_is_max_3_or_a_quarter_of_the_cpus_and_never_above_the_cpus(self):
        queue = self.queue_module()
        for cpus, want in ((15, 3), (2, 2), (64, 16), (1, 1), (8, 3), (16, 4)):
            got = queue.slot_count({}, cpus)
            self.assertEqual(got, want, "%d CPUs gave %s slots, want %d" % (cpus, got, want))

    def test_a_junk_compile_slots_falls_back_to_the_default(self):
        queue = self.queue_module()
        for junk in ("abc", "0", "-2", "", "1.5"):
            got = queue.slot_count({"COMPILE_SLOTS": junk}, 15)
            self.assertEqual(got, 3, "COMPILE_SLOTS=%r gave %s slots on 15 CPUs, want the default 3" % (junk, got))


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileDiskTest(CompileCase):
    """The brake's disk floor is read through guard.read_load()["disk_free_gb"]; the case patches that one read."""

    def run_in_process(self, reading, args):
        import guard  # hooks/guard.py, on sys.path because this file sits in hooks/
        queue = self.queue_module()
        with mock.patch.object(guard, "read_load", return_value=reading), contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                rc = queue.main(args)
            except SystemExit as stop:
                rc = stop.code
        return rc, err.getvalue()

    def test_a_full_disk_refuses_and_the_command_does_not_run(self):
        full = {"memory_pct": 10.0, "disk_free_gb": 0.5, "disk_total_gb": 500.0}
        rc, err = self.run_in_process(full, ["run", "--wait", "0", "--", *self.touch_cmd("F")])
        self.assertNotEqual(rc, 0, "a run on a full disk was granted: " + err)
        self.assertFalse(os.path.exists(self.mark("F")), "the command ran on a full disk")
        self.assertIn("disk", err, "the refusal does not name the disk: " + err)

    def test_a_healthy_disk_grants_and_the_command_runs(self):
        healthy = {"memory_pct": 10.0, "disk_free_gb": 400.0, "disk_total_gb": 500.0}
        rc, err = self.run_in_process(healthy, ["run", "--wait", "0", "--", *self.touch_cmd("G")])
        self.assertEqual(rc, 0, "control: a healthy disk was refused: " + err)
        self.assertTrue(os.path.exists(self.mark("G")), "control: the command did not run on a healthy disk")

    def test_a_full_disk_refuses_on_the_unread_grant_path_too(self):
        """Remote-only: a bad remote is the unread grant, and a full disk still refuses before that grant."""
        full = {"memory_pct": 10.0, "disk_free_gb": 0.5, "disk_total_gb": 500.0}
        missing = os.path.join(self.base, "no-such.git")
        rc, err = self.run_in_process(full, ["run", "--repo-dir", self.repo, "--remote", missing, "--wait", "0", "--",
                                             *self.touch_cmd("U")])
        self.assertNotEqual(rc, 0, "a full disk was granted on the unread path: " + err)
        self.assertFalse(os.path.exists(self.mark("U")), "the command ran on a full disk on the unread path")


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileUnreadTest(CompileCase):
    """Remote-only: passes --repo-dir and --remote, and needs git on the remote. Drop it if the home is not a git remote."""

    def test_an_unreadable_remote_grants_at_the_first_failed_read_with_one_stderr_line_and_kind_unread(self):
        self.need_queue()
        self.slots(3)
        missing = os.path.join(self.base, "no-such.git")
        run = self.spawn("U", ["--repo-dir", self.repo, "--remote", missing, "--wait", "5"], self.touch_cmd("U"))
        rc = self.finish(run)
        self.assertEqual(rc, 0, "an unreadable remote did not grant: rc=%s %s" % (rc, self.text("U")))
        self.assertTrue(os.path.exists(self.mark("U")), "the granted command did not run")
        lines = [line for line in self.text("U").splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, "want one stderr line, got %s" % lines)
        log = self.log_lines()
        self.assertEqual(len(log), 1, "want one log line for one run: %s" % log)
        self.assertIn("kind=unread", log[0], "the grant is not logged as unread: " + log[0])
        self.assertRegex(log[0], r"slot=\S+-1\b", "the read tried a slot after the first failed read: " + log[0])

    def test_a_refused_push_exits_2_and_the_command_does_not_run(self):
        self.need_queue()
        self.slots(1)
        shim = self.shim_env(PUSH_REFUSED)
        run = self.spawn("P", ["--repo-dir", self.repo, "--remote", self.remote, "--wait", "5"], self.touch_cmd("P"), env=shim)
        rc = self.finish(run)
        self.assertEqual(rc, 2, "a refused push did not exit 2: rc=%s %s" % (rc, self.text("P")))
        self.assertFalse(os.path.exists(self.mark("P")), "the command ran after a refused push")

    def test_a_ref_that_keeps_changing_exits_2_and_the_command_does_not_run(self):
        """The slot's ref is a released record (expires: 0, as hooks/lease.py writes it); every fetch and push moves it. The run
        names QUEUE_HOST, so the slot the queue reads is the one seeded here."""
        self.need_queue()
        self.slots(1)
        sha = self.make_record("holder: fixture\nexpires: 0")  # pushed to the remote, so the ref can name it
        git(self.remote, "update-ref", "refs/heads/lease/" + slot_name(QUEUE_HOST, 1), sha)
        shim = self.shim_env(MOVING_SHIM, MOVE_REMOTE=self.remote)
        run = self.spawn("K", ["--repo-dir", self.repo, "--remote", self.remote, "--wait", "5"], self.touch_cmd("K"),
                         env=dict(shim, COMPILE_QUEUE_HOST=QUEUE_HOST))
        rc = self.finish(run)
        self.assertEqual(rc, 2, "a ref that kept changing did not exit 2: rc=%s %s" % (rc, self.text("K")))
        self.assertFalse(os.path.exists(self.mark("K")), "the command ran while the ref kept changing")

@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileSimBootTest(CompileCase):
    """A simulator boot (`xcrun simctl boot`) or a test on an iOS Simulator destination is refused unless bin/sim-test started the
    run: exit 2, one stderr line that names sim-test, and the command never runs. The marker is COMPILE_QUEUE_FROM_SIM_TEST=1, set
    on the queue run that bin/sim-test starts; with it, the same commands run. build-for-testing, swift test, a generic iOS
    destination and a device destination are not refused. Each stand-in tool leaves its RAN_MARK file behind when it runs."""
    SIM_MARKER = "COMPILE_QUEUE_FROM_SIM_TEST"
    SIM_DEST = "platform=iOS Simulator,name=iPhone 16"

    def setUp(self):
        super().setUp()
        self.slots(3)
        for name in ("xcrun", "xcodebuild", "swift"):
            self.prepend_path(name, RAN_SHIM)

    def run_marked(self, label, cmd, marked=False):
        """Run `cmd` through the queue, with RAN_MARK naming this label's file; `marked` sets the sim-test marker. -> the exit code."""
        self.need_queue()
        env = {"RAN_MARK": self.mark(label)}
        if marked:
            env[self.SIM_MARKER] = "1"
        return self.finish(self.spawn(label, [], cmd, env=env))

    def assert_refused(self, label, cmd):
        rc = self.run_marked(label, cmd)
        err = self.text(label)
        self.assertEqual(rc, 2, "a simulator command that bin/sim-test did not start was not refused with exit 2: rc=%s %s" % (rc, err))
        lines = [line for line in err.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, "the refusal is not one stderr line: %s" % lines)
        self.assertIn("sim-test", lines[0], "the refusal does not name sim-test: " + lines[0])
        self.assertFalse(os.path.exists(self.mark(label)), "the command ran although the queue refused it")

    def assert_refused_without_slot(self, label, cmd):
        """assert_refused, then the refusal took no slot: the queue's one log line for the run says slot=- and kind=refused."""
        self.assertNotIn(self.SIM_MARKER, os.environ, "the caller's sim-test marker is set, so the refusal is not what this case probes")
        self.assert_refused(label, cmd)
        lines = self.log_lines()
        self.assertEqual(len(lines), 1, "the refused run did not log exactly one line: %s" % lines)
        self.assertIn("slot=- ", lines[0], "the refused run named a slot: " + lines[0])
        self.assertIn("kind=refused", lines[0], "the refused run is not logged as kind=refused: " + lines[0])

    def test_simctl_boot_outside_sim_test_is_refused(self):
        self.assert_refused("boot", ["xcrun", "simctl", "boot", "X"])

    def test_xcodebuild_test_on_an_ios_simulator_destination_is_refused(self):
        self.assert_refused("test", ["xcodebuild", "test", "-scheme", "App", "-destination", self.SIM_DEST])

    def test_the_test_action_last_on_an_ios_simulator_destination_is_refused(self):
        self.assert_refused("last", ["xcodebuild", "-scheme", "App", "-destination", self.SIM_DEST, "test"])

    def test_the_marker_from_sim_test_lets_its_own_boot_and_test_run(self):
        """Control: with COMPILE_QUEUE_FROM_SIM_TEST=1, as bin/sim-test sets it, each command runs and exits 0, a wrapped boot included."""
        cases = (("mboot", ["xcrun", "simctl", "boot", "X"]),
                 ("mtest", ["xcodebuild", "test", "-scheme", "App", "-destination", self.SIM_DEST]),
                 ("mwrap", ["env", "X=1", "xcrun", "simctl", "boot", "X"]))
        for label, cmd in cases:
            with self.subTest(command=label):
                rc = self.run_marked(label, cmd, marked=True)
                self.assertEqual(rc, 0, "the marked %s was refused or failed: rc=%s %s" % (label, rc, self.text(label)))
                self.assertTrue(os.path.exists(self.mark(label)), "the marked %s did not run" % label)

    def test_build_for_testing_swift_test_and_a_generic_or_device_destination_still_run(self):
        """Control: none of these boots a simulator or tests on an iOS Simulator destination, so each runs and exits 0 with no marker."""
        cases = (("bft", ["xcodebuild", "build-for-testing", "-scheme", "App", "-destination", self.SIM_DEST]),
                 ("swift", ["swift", "test"]),
                 ("generic", ["xcodebuild", "test", "-scheme", "App", "-destination", "generic/platform=iOS"]),
                 ("device", ["xcodebuild", "test", "-scheme", "App", "-destination", "platform=iOS,id=00008110-000A1B2C3D4E5F60"]))
        for label, cmd in cases:
            with self.subTest(command=label):
                rc = self.run_marked(label, cmd)
                self.assertEqual(rc, 0, "%s was refused or failed: rc=%s %s" % (label, rc, self.text(label)))
                self.assertTrue(os.path.exists(self.mark(label)), "%s did not run" % label)

    def test_env_prefix_on_simctl_boot_outside_sim_test_is_refused(self):
        self.assert_refused_without_slot("envboot", ["env", "X=1", "xcrun", "simctl", "boot", "X"])

    def test_env_prefix_on_a_simulator_test_is_refused(self):
        self.assert_refused_without_slot("envtest", ["env", "DEVELOPER_DIR=/x", "xcodebuild", "test", "-destination",
                                                     "platform=iOS Simulator,id=U"])

    def test_sh_c_on_a_simulator_test_is_refused(self):
        self.assert_refused_without_slot("shtest", ["sh", "-c", "xcodebuild test -destination 'platform=iOS Simulator,name=X'"])

    def test_bash_c_on_simctl_boot_is_refused(self):
        self.assert_refused_without_slot("bashboot", ["bash", "-c", "xcrun simctl boot X"])

    def test_usr_bin_env_on_simctl_boot_is_refused(self):
        self.assert_refused_without_slot("usrenv", ["/usr/bin/env", "xcrun", "simctl", "boot", "X"])

    def test_nice_on_simctl_boot_is_refused(self):
        self.assert_refused_without_slot("nice", ["nice", "xcrun", "simctl", "boot", "X"])

    def test_time_on_simctl_boot_is_refused(self):
        self.assert_refused_without_slot("time", ["time", "xcrun", "simctl", "boot", "X"])

    def test_sh_c_subshell_around_simctl_boot_is_refused(self):
        self.assert_refused_without_slot("subboot", ["sh", "-c", "(xcrun simctl boot X)"])

    def test_sh_c_command_substitution_around_simctl_boot_is_refused(self):
        self.assert_refused_without_slot("dollar", ["sh", "-c", "echo $(xcrun simctl boot X)"])

    def test_sh_c_subshell_around_a_simulator_test_is_refused(self):
        self.assert_refused_without_slot("subtest", ["sh", "-c", '(xcodebuild test -destination "platform=iOS Simulator,name=X")'])

    def test_xcrun_xcodebuild_test_on_an_ios_simulator_id_destination_is_refused(self):
        self.assert_refused_without_slot("xcxb", ["xcrun", "xcodebuild", "test", "-destination", "platform=iOS Simulator,id=U"])

    def test_xcrun_xcodebuild_test_on_an_ios_simulator_id_destination_runs_with_the_sim_test_marker(self):
        """Control: the same command, with the marker bin/sim-test sets, runs and exits 0."""
        rc = self.run_marked("xcxbm", ["xcrun", "xcodebuild", "test", "-destination", "platform=iOS Simulator,id=U"], marked=True)
        self.assertEqual(rc, 0, "the marked xcrun xcodebuild test was refused or failed: rc=%s %s" % (rc, self.text("xcxbm")))
        self.assertTrue(os.path.exists(self.mark("xcxbm")), "the marked xcrun xcodebuild test did not run")

    def test_sh_c_with_a_boot_after_a_semicolon_is_refused(self):
        self.assert_refused_without_slot("semi", ["sh", "-c", "swift build; xcrun simctl boot X"])

    def test_sh_c_with_a_boot_on_a_later_line_is_refused(self):
        self.assert_refused_without_slot("newline", ["sh", "-c", "swift build\nxcrun simctl boot X"])

    def test_sh_c_with_a_lone_quote_before_a_boot_is_refused(self):
        self.assert_refused_without_slot("quote", ["sh", "-c", "echo \"Don't\"; xcrun simctl boot X"])

    def test_control_wrapped_generic_build_and_sh_c_swift_test_still_run(self):
        """Control: a prefix word or a shell script that boots no simulator runs and exits 0 with no marker. A boot named only in a
        shell comment is not a boot."""
        cases = (("wgen", ["env", "X=1", "xcodebuild", "build", "-destination", "generic/platform=iOS Simulator"]),
                 ("wswift", ["sh", "-c", "swift test"]),
                 ("wcomment", ["sh", "-c", "swift test # xcrun simctl boot X"]))
        for label, cmd in cases:
            with self.subTest(command=label):
                rc = self.run_marked(label, cmd)
                self.assertEqual(rc, 0, "%s was refused or failed: rc=%s %s" % (label, rc, self.text(label)))
                self.assertTrue(os.path.exists(self.mark(label)), "%s did not run" % label)


_SIM_LEASE = []


def sim_lease_module():
    """bin/sim-lease, loaded by path as hooks/compile_queue.py loads it (no bytecode written): the one home of start_time and is_live."""
    if not _SIM_LEASE:
        keep = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            loader = importlib.machinery.SourceFileLoader("sim_lease_fixture", os.path.join(ROOT, "bin", "sim-lease"))
            module = importlib.util.module_from_spec(importlib.util.spec_from_loader("sim_lease_fixture", loader))
            loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = keep
        _SIM_LEASE.append(module)
    return _SIM_LEASE[0]


def waiter_name(host, k):
    """The waiter cell a ticket is filed in: compile-<first 8 hex of sha256(host id)>-w<k>, as hooks/compile_queue.py cell_name gives it."""
    return "compile-%s-w%d" % (hashlib.sha256(host.encode("utf-8")).hexdigest()[:8], k)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileStaleTicketTest(CompileCase):
    """A ticket holds back a free slot only while its run is live and waits. A ticket whose run holds a slot, or whose pid has ended,
    holds back nothing. The cells are seeded in bin/sim-lease's state (leases.json under CLAUDE_CONFIG_DIR). The live holders are this
    process and its parent, alive for the whole case; each seeded live entry reads as live through bin/sim-lease is_live before a run starts."""

    def setUp(self):
        super().setUp()
        os.environ["COMPILE_QUEUE_HOST"] = QUEUE_HOST
        self.slots(3)
        self.own, self.parent = os.getpid(), os.getppid()

    def live(self, pid, holder, seq):
        """An entry for a live pid, with the start time bin/sim-lease reads for it, so the queue reads the same start back."""
        entry = {"holder": holder, "pid": pid, "start": sim_lease_module().start_time(pid), "at": "fixture", "seq": seq}
        self.assertTrue(sim_lease_module().is_live(entry), "fixture: pid %d does not read as live" % pid)
        return entry

    def ended(self, holder, seq):
        """An entry whose pid has ended: a process that exited, and a start time that no process has."""
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait(timeout=HANG_S)
        entry = {"holder": holder, "pid": proc.pid, "start": "Thu Jan  1 00:00:00 1970", "at": "fixture", "seq": seq}
        self.assertFalse(sim_lease_module().is_live(entry), "fixture: an ended pid reads as live")
        return entry

    def seed(self, cells):
        os.makedirs(os.path.dirname(self.sim_state), exist_ok=True)
        with open(self.sim_state, "w", encoding="utf-8") as handle:
            json.dump({"leases": [dict(entry, slot=name, device="compile") for name, entry in cells.items()], "queue": []}, handle)

    def test_a_newcomer_takes_a_free_slot_at_once_when_the_only_ticket_ahead_belongs_to_a_run_that_holds_a_slot(self):
        """Slot 1 is held by the parent, slot 2 by run X (this process), and X's ticket is still live in w1, ahead of the newcomer.
        Slot 3 is free. The newcomer, with --wait 1, takes slot 3 at once: exit 0, its command runs, and no `waiting:` line is
        printed. Old code holds the newcomer behind X's ticket, so it waits out --wait and exits 1."""
        self.need_queue()
        self.seed({
            slot_name(QUEUE_HOST, 1): self.live(self.parent, "run-parent", 0),
            slot_name(QUEUE_HOST, 2): self.live(self.own, "run-x", 1),
            waiter_name(QUEUE_HOST, 1): self.live(self.own, "run-x", 1),
        })
        newcomer = self.spawn("N", ["--wait", "1"], self.touch_cmd("N"))
        rc = self.finish(newcomer)
        err = self.text("N")
        self.assertEqual(rc, 0, "a free slot was not taken while only a slot-holding run's ticket was ahead: rc=%s %s" % (rc, err))
        self.assertTrue(os.path.exists(self.mark("N")), "the newcomer took a slot but its command did not run")
        self.assertNotIn("waiting:", err, "the newcomer waited though slot 3 was free: " + err)

    def test_the_wait_line_never_says_every_slot_is_held_while_one_is_free(self):
        """Slot 1 is held by the parent; slots 2 and 3 are free, and a live waiter (this process) holds ticket w1 ahead, with no slot.
        The newcomer waits, as strict order requires, and exits 1 after --wait 1. Its `waiting:` line must not say every slot is
        held, since two are free."""
        self.need_queue()
        self.seed({
            slot_name(QUEUE_HOST, 1): self.live(self.parent, "run-parent", 0),
            waiter_name(QUEUE_HOST, 1): self.live(self.own, "run-waiter", 1),
        })
        newcomer = self.spawn("N", ["--wait", "1"], self.touch_cmd("N"))
        rc = self.finish(newcomer)
        err = self.text("N")
        self.assertEqual(rc, 1, "the newcomer did not wait behind the earlier ticket: rc=%s %s" % (rc, err))
        self.assertRegex(err, r"(?m)^waiting:", "no waiting: line was printed: " + err)
        self.assertNotRegex(err, r"(?i)\b(every|all)\b[^\n]*\bheld\b",
                            "the wait line says every slot is held while slots 2 and 3 are free: " + err)

    def test_a_ticket_of_an_ended_run_never_holds_back_a_free_slot(self):
        """Control: the only ticket ahead belongs to a run whose pid has ended, and all three slots are free. The newcomer takes one at once."""
        self.need_queue()
        self.seed({waiter_name(QUEUE_HOST, 1): self.ended("run-ended", 1)})
        newcomer = self.spawn("N", ["--wait", "1"], self.touch_cmd("N"))
        rc = self.finish(newcomer)
        self.assertEqual(rc, 0, "control: an ended run's ticket held back a free slot: rc=%s %s" % (rc, self.text("N")))
        self.assertTrue(os.path.exists(self.mark("N")), "control: the newcomer's command did not run")

    def test_control_a_wait_with_every_slot_held_says_so(self):
        """Control: two slots, both held by live runs. The newcomer waits out --wait and its `waiting:` line says every slot is held."""
        self.need_queue()
        self.slots(2)
        self.seed({
            slot_name(QUEUE_HOST, 1): self.live(self.parent, "run-parent", 0),
            slot_name(QUEUE_HOST, 2): self.live(self.own, "run-x", 1),
        })
        newcomer = self.spawn("N", ["--wait", "1"], self.touch_cmd("N"))
        rc = self.finish(newcomer)
        err = self.text("N")
        self.assertEqual(rc, 1, "control: a newcomer with every slot held did not wait out --wait: rc=%s %s" % (rc, err))
        self.assertRegex(err, r"(?i)every slot is held", "control: the wait line does not say every slot is held: " + err)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileSkipTest(CompileCase):
    """A no-op off a Mac, in CI, in GITHUB_ACTIONS, and in a cloud session: CMD runs at once, nothing is taken, sim-lease's state
    holds no compile cell, and each run logs one line with kind=skip."""

    def test_each_no_op_runs_at_once_takes_nothing_and_logs_one_skip_line_per_run(self):
        self.need_queue()
        self.slots(1)
        base_path = os.environ["PATH"]
        modes = (("linux", {}, "Linux"),) + tuple((label, env, None) for label, env in NO_OP_ENVS)
        for label, env, uname in modes:
            with self.subTest(mode=label):
                os.environ["PATH"] = base_path  # each mode's uname is its own, not the one an earlier mode prepended
                if uname:
                    self.prepend_path("uname", "#!/bin/sh\necho %s\n" % uname)
                holder = self.spawn(label + "-H", [], self.latch_cmd(label + "-H"), env=env)
                self.wait_for(label + "-H-start")
                run = self.spawn(label + "-W", ["--wait", "0"], self.touch_cmd(label + "-W"), env=env)
                rc = self.finish(run)
                self.assertEqual(rc, 0, "no-op (%s): the run did not run at once: rc=%s %s" % (label, rc, self.text(label + "-W")))
                self.assertTrue(os.path.exists(self.mark(label + "-W")), "no-op (%s): the command did not run" % label)
                self.assertTrue(any("kind=skip" in line for line in self.log_lines()),
                                "no-op (%s) logged no kind=skip line: %s" % (label, self.log_lines()))
                self.open_latch(label + "-H")
                self.finish(holder)
        cells = [e for e in self.sim_entries() if sim_lease_module().is_compile(e)]
        self.assertEqual(cells, [], "a no-op left a compile cell in sim-lease's state: %s" % cells)
        log = self.log_lines()
        self.assertEqual(len(log), 8, "want one log line per run, 8 runs: %s" % log)
        self.assertTrue(all("kind=skip" in line for line in log), "a no-op run is not logged as kind=skip: %s" % log)

    def test_a_skip_run_runs_at_once_without_importing_guard_simulator(self):
        """Each no-op runs CMD at once in a child where guard_simulator cannot be imported: a skip run that reaches for the boot check
        raises, and exits non-zero before CMD runs."""
        self.need_queue()
        self.slots(1)
        base_path = os.environ["PATH"]
        modes = (("linux", {}, "Linux"),) + tuple((label, env, None) for label, env in NO_OP_ENVS)
        for label, env, uname in modes:
            with self.subTest(mode=label):
                os.environ["PATH"] = base_path
                if uname:
                    self.prepend_path("uname", "#!/bin/sh\necho %s\n" % uname)
                child = [sys.executable, "-c", POISON_RUN, os.path.join(ROOT, "hooks"), module_path(), "run", "--wait", "0", "--",
                         *self.touch_cmd(label + "-P")]
                done = subprocess.run(child, env=dict(os.environ, **env), capture_output=True, text=True, timeout=HANG_S)
                self.assertEqual(done.returncode, 0, "a skip run (%s) did not run at once with guard_simulator unimportable: rc=%s %s"
                                 % (label, done.returncode, done.stderr))
                self.assertTrue(os.path.exists(self.mark(label + "-P")), "the skip run (%s) did not run its command" % label)
                self.assertTrue(any("kind=skip" in line for line in self.log_lines()), "the skip run (%s) logged no kind=skip line" % label)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileFaultTest(CompileCase):
    """A fault of the queue itself is logged as kind=error with exit 1: inside the queued run, which also gives the slot back, and
    before the run's try, which still writes the line. An old sim-lease with no `reap` option reads as kind=unread: one stderr line,
    and CMD runs. The cases run the queue in this process (main), so each fault is a patch; the log and sim-lease state are CLAUDE_CONFIG_DIR's."""

    def run_in_process(self, module, cmd):
        """main(["run", "--", *cmd]) of the module under test, in this process. -> (exit code or None, stderr text, the exception that escaped)."""
        err, rc, raised = io.StringIO(), None, None
        with contextlib.redirect_stderr(err):
            try:
                rc = module.main(["run", "--", *cmd])
            except Exception as exc:  # a case reads whether the fault escaped; the log line is the verdict
                raised = exc
        return rc, err.getvalue(), raised

    def test_a_fault_inside_the_queued_run_logs_kind_error_exit_1_and_gives_the_slot_back(self):
        queue = self.queue_module()
        self.slots(1)
        with mock.patch.object(queue, "run_cmd", side_effect=RuntimeError("fixture: a fault in the run")):
            rc, err, raised = self.run_in_process(queue, self.touch_cmd("F"))
        log = self.log_lines()
        self.assertEqual(len(log), 1, "the faulted run did not log exactly one line: %s" % log)
        self.assertRegex(log[0], r"slot=compile-\S+-1 ", "the faulted run took no slot, so the give-back is not probed: " + log[0])
        self.assertIn("kind=error", log[0], "the faulted run is not logged as kind=error: " + log[0])
        self.assertIn("exit=1", log[0], "the faulted run does not log exit 1: " + log[0])
        cells = [e for e in self.sim_entries() if sim_lease_module().is_compile(e)]
        self.assertEqual(cells, [], "the faulted run left a compile cell in sim-lease's state: %s" % cells)

    def test_a_fault_before_the_queued_try_still_logs_kind_error_exit_1(self):
        queue = self.queue_module()
        self.slots(1)
        with mock.patch.object(queue, "SimLeaseStore", side_effect=RuntimeError("fixture: the store cannot be built")):
            rc, err, raised = self.run_in_process(queue, self.touch_cmd("S"))
        log = self.log_lines()
        self.assertEqual(len(log), 1, "a fault before the queued try wrote no log line: %s" % log)
        self.assertIn("kind=error", log[0], "a fault before the queued try is not logged as kind=error: " + log[0])
        self.assertIn("exit=1", log[0], "a fault before the queued try does not log exit 1: " + log[0])

    def test_an_old_sim_lease_without_reap_reads_as_unread_with_one_stderr_line_and_the_command_runs(self):
        queue = self.queue_module()
        self.slots(1)
        real = sim_lease_module()

        class OldState(real.State):
            """bin/sim-lease before the reap option: State takes no `reap` keyword."""

            def __init__(self, create):
                super().__init__(create)

        queue._sim_lease_module.append(types.SimpleNamespace(out=real.out, is_noop=real.is_noop, start_time=real.start_time,
                                                             is_live=real.is_live, is_compile=real.is_compile, State=OldState))
        rc, err, raised = self.run_in_process(queue, self.touch_cmd("O"))
        self.assertIsNone(raised, "an old sim-lease made the run raise: %r" % raised)
        lines = [line for line in err.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, "want one stderr line for the old sim-lease, got %s" % lines)
        log = self.log_lines()
        self.assertEqual(len(log), 1, "want one log line for one run: %s" % log)
        self.assertIn("kind=unread", log[0], "the old sim-lease run is not logged as kind=unread: " + log[0])
        self.assertEqual(rc, 0, "the old sim-lease run did not exit 0: rc=%s %s" % (rc, lines))
        self.assertTrue(os.path.exists(self.mark("O")), "the command did not run after the old sim-lease was read as unread")


def kill_quiet(pid):
    """SIGKILL `pid` if it is still there: the cleanup of a child a case leaves running."""
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileDefaultStoreTest(CompileCase):
    """No --repo-dir or --remote named. On a Mac, not a cloud session and not CI, a run takes a compile cell in sim-lease's state
    (${CLAUDE_CONFIG_DIR:-~/.claude}/state/sim-lease/leases.json) and logs kind=taken; a dead holder's cell is taken over and logged
    kind=takeover. Off a Mac, or in CI or a cloud session, it is a no-op: kind=skip, and no state is written. --repo-dir or --remote
    selects the git store. HOME and CLAUDE_CONFIG_DIR are this case's temp folders, never the real ones."""

    def setUp(self):
        super().setUp()
        home = os.path.join(self.base, "home")
        os.makedirs(home)
        os.environ["HOME"] = home  # a build that ignores CLAUDE_CONFIG_DIR writes here, never to the real ~/.claude
        for key in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
            os.environ[key] = "queue-test"
        for key in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
            os.environ[key] = "queue-test@localhost"

    def assert_scope(self, uname):
        """The scope a case probes, asserted before the state: uname -s names `uname`, the config folder is this run's, no cloud or CI
        variable is `true`, and sim-lease's state does not exist yet."""
        named = subprocess.run(["uname", "-s"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(named, uname, "the case's uname -s is %r, not %r" % (named, uname))
        self.assertTrue(os.environ["CLAUDE_CONFIG_DIR"].startswith(RUN_FOLDER), "CLAUDE_CONFIG_DIR is not this run's folder")
        for key in ("CLAUDE_CODE_REMOTE", "CI", "GITHUB_ACTIONS"):
            self.assertNotEqual(os.environ.get(key), "true", "%s is true in the case, so it is not a plain run" % key)
        self.assertFalse(os.path.exists(self.sim_state), "sim-lease's state exists before any run")

    def test_a_mac_run_with_no_store_named_is_logged_as_taken_not_skip(self):
        self.need_queue()
        self.assert_scope("Darwin")
        self.slots(1)
        run = self.spawn("R", ["--wait", "0"], self.touch_cmd("R"))
        self.assertEqual(self.finish(run), 0, "control: the run did not exit 0: " + self.text("R"))
        self.assertTrue(os.path.exists(self.mark("R")), "control: the command did not run")
        log = self.log_lines()
        self.assertTrue(any("kind=taken" in line for line in log),
                        "a Mac run with no store named was not logged kind=taken: %s" % log)

    def test_a_mac_run_with_no_store_named_holds_a_compile_cell_in_the_sim_lease_state(self):
        self.need_queue()
        self.assert_scope("Darwin")
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        cells = [e for e in self.sim_entries() if e.get("pid") == holder.pid]
        self.assertEqual(len(cells), 1, "the holding run has no cell in %s: %s" % (self.sim_state, self.sim_entries()))
        self.assertIn("compile", json.dumps(cells[0]), "the holding run's entry is not a compile cell: %s" % cells[0])
        self.open_latch("H")
        self.assertEqual(self.finish(holder), 0, "the holding run did not exit 0: " + self.text("H"))

    def test_a_second_mac_run_with_no_store_named_waits_until_the_first_gives_its_cell_back(self):
        self.need_queue()
        self.assert_scope("Darwin")
        self.slots(1)
        os.environ["COMPILE_SLOTS"] = "1"  # the count the case names; slots(1) pins the CPU count to 1, since the floor is 3
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        second = self.spawn("W", ["--wait", "10"], self.touch_cmd("W"))
        self.wait_until(lambda: "waiting:" in self.text("W") or second.poll() is not None,
                        "W neither waited nor ended while H held the only cell")
        self.assertIn("waiting:", self.text("W"), "the second run did not wait: it ended while the first held the only cell")
        self.assertFalse(os.path.exists(self.mark("W")), "the second run's command ran while the first held the only cell")
        self.open_latch("H")
        rc = self.finish(second)
        self.assertEqual(rc, 0, "the second run did not exit 0 once the cell was given back: rc=%s %s" % (rc, self.text("W")))
        self.assertEqual(self.finish(holder), 0, "the first run did not exit 0: " + self.text("H"))
        self.assertIn("kind=taken", "\n".join(self.log_lines()), "the queued run is not logged kind=taken: %s" % self.log_lines())

    def test_a_named_repo_dir_and_remote_select_the_git_store_and_write_no_sim_lease_state(self):
        self.need_queue()
        self.assert_scope("Darwin")
        self.slots(1)
        holder = self.spawn("R", ["--repo-dir", self.repo, "--remote", self.remote], self.latch_cmd("R"))
        self.wait_for("R-start")
        refs = git(self.remote, "for-each-ref", "--format=%(refname)", "refs/heads/lease/compile-*").stdout.split()
        self.assertEqual(len(refs), 1, "the named remote holds no slot record while R holds it: %s" % refs)
        self.assertEqual(self.sim_entries(), [], "a run with a named remote also wrote a cell to the sim-lease state")
        self.open_latch("R")
        self.assertEqual(self.finish(holder), 0, "the run did not exit 0: " + self.text("R"))

    def test_off_darwin_with_no_store_named_skips_at_once_and_writes_no_state(self):
        self.need_queue()
        self.prepend_path("uname", UNAME_LINUX)
        self.assert_scope("Linux")
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        run = self.spawn("W", ["--wait", "0"], self.touch_cmd("W"))
        self.assertEqual(self.finish(run), 0, "a run off Darwin with no store named waited for a cell: " + self.text("W"))
        self.assertTrue(os.path.exists(self.mark("W")), "the command did not run off Darwin")
        self.assertEqual(self.sim_entries(), [], "a run off Darwin wrote a cell to the sim-lease state")
        self.open_latch("H")
        self.assertEqual(self.finish(holder), 0, "the holder did not exit 0: " + self.text("H"))
        log = self.log_lines()
        self.assertEqual(len(log), 2, "want one kind=skip line per run, 2 runs: %s" % log)
        self.assertTrue(all("kind=skip" in line for line in log), "a run off Darwin is not logged as kind=skip: %s" % log)

    def test_cloud_and_ci_with_no_store_named_skip_at_once_and_write_no_state(self):
        self.need_queue()
        self.assert_scope("Darwin")
        self.slots(1)
        for label, env in NO_OP_ENVS:
            with self.subTest(mode=label):
                holder = self.spawn(label + "-H", [], self.latch_cmd(label + "-H"), env=env)
                self.wait_for(label + "-H-start")
                run = self.spawn(label + "-W", ["--wait", "0"], self.touch_cmd(label + "-W"), env=env)
                rc = self.finish(run)
                self.assertEqual(rc, 0, "no-op (%s) with no store named waited for a cell: rc=%s %s" % (label, rc, self.text(label + "-W")))
                self.assertTrue(os.path.exists(self.mark(label + "-W")), "no-op (%s): the command did not run" % label)
                self.open_latch(label + "-H")
                self.assertEqual(self.finish(holder), 0, "no-op (%s): the holder did not exit 0: %s" % (label, self.text(label + "-H")))
        self.assertEqual(self.sim_entries(), [], "a no-op run with no store named wrote a cell to the sim-lease state")
        log = self.log_lines()
        self.assertEqual(len(log), 2 * len(NO_OP_ENVS), "want one kind=skip line per run, %d runs: %s" % (2 * len(NO_OP_ENVS), log))
        self.assertTrue(all("kind=skip" in line for line in log), "a no-op run is not logged as kind=skip: %s" % log)

    def test_a_dead_compile_cell_holder_is_taken_over_and_logged_as_takeover(self):
        """The holder's run is SIGKILLed while its command runs: its pid is gone, and its cell stays with that pid in sim-lease's state.
        The next run with one cell takes the cell over, and the log says so."""
        self.need_queue()
        self.assert_scope("Darwin")
        self.slots(1)
        pidfile = os.path.join(self.base, "holder.pid")
        holder = self.spawn("H", [], ["sh", "-c", 'echo $$ > "$1"; exec sleep 600', "sh", pidfile])
        self.wait_until(lambda: read_text(pidfile).strip() != "", "the holder's command never started")
        self.addCleanup(kill_quiet, int(read_text(pidfile).strip()))  # the sleep the command became outlives its run
        holder.kill()
        holder.wait(timeout=HANG_S)
        d = self.spawn("D", ["--wait", "5"], self.touch_cmd("D"))
        rc = self.finish(d)
        self.assertEqual(rc, 0, "a dead compile holder's cell was not taken over: rc=%s %s" % (rc, self.text("D")))
        self.assertTrue(os.path.exists(self.mark("D")), "the run that took the cell over did not run its command")
        self.assertIn("kind=takeover", "\n".join(self.log_lines()), "the takeover is not logged: %s" % self.log_lines())


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileRecordTest(CompileCase):
    def test_the_taken_record_on_the_remote_holds_no_hostname_user_path_or_calling_repo(self):
        """Remote-only: a held slot's record on the bare remote. Its message names no host, user, path or calling repo."""
        self.need_queue()
        self.slots(1)
        caller = self.clone("zz-caller")
        held = self.spawn("R", ["--repo-dir", caller, "--remote", self.remote], self.latch_cmd("R"))
        self.wait_for("R-start")
        refs = git(self.remote, "for-each-ref", "--format=%(refname)", "refs/heads/lease/compile-*").stdout.split()
        self.assertEqual(len(refs), 1, "no compile slot record on the remote while the slot is held: %s" % refs)
        message = git(self.remote, "log", "-1", "--format=%B", refs[0]).stdout
        for word, what in ((socket.gethostname(), "hostname"), (getpass.getuser(), "user name"), (caller, "repo path"),
                           (self.base, "case path"), ("zz-caller", "calling repo name")):
            self.assertNotIn(word, message, "the record holds the %s: %s" % (what, message))
        self.open_latch("R")
        self.finish(held)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileLogTest(CompileCase):
    def seed_log(self, lines):
        os.makedirs(os.path.dirname(self.log_path()), exist_ok=True)
        with open(self.log_path(), "w", encoding="utf-8") as handle:
            handle.write("".join(line + "\n" for line in lines))

    def test_one_log_line_per_run_with_slot_waited_kind_and_exit(self):
        self.need_queue()
        self.slots(1)
        run = self.spawn("L", ["--wait", "0"], self.touch_cmd("L"))
        self.assertEqual(self.finish(run), 0, "control: the run did not exit 0: " + self.text("L"))
        log = self.log_lines()
        self.assertEqual(len(log), 1, "want one log line for one run: %s" % log)
        self.assertRegex(log[0], r"slot=compile-\S+-1 waited=0 kind=taken exit=0\b", "the log line is not the run's: " + log[0])

    def test_the_log_is_bounded_to_the_last_2000_lines(self):
        self.need_queue()
        self.slots(1)
        self.seed_log(["t=2026-11-28T00:00:00Z slot=compile-old-1 waited=0 kind=taken exit=9"] * 2005)
        run = self.spawn("B", ["--wait", "0"], self.touch_cmd("B"))
        self.assertEqual(self.finish(run), 0, "control: the run did not exit 0: " + self.text("B"))
        log = self.log_lines()
        self.assertEqual(len(log), 2000, "the log is not bounded to 2000 lines: %d" % len(log))
        self.assertIn("exit=0", log[-1], "the newest line is not this run's: " + log[-1])

    def test_waits_prints_runs_runs_that_waited_median_and_longest(self):
        self.need_queue()
        self.seed_log(["t=2026-11-28T00:00:00Z slot=compile-a-1 waited=%d kind=taken exit=0" % w for w in (0, 1, 2, 9)])
        done = subprocess.run([sys.executable, queue_path(), "waits"], capture_output=True, text=True, timeout=HANG_S)
        self.assertEqual(done.returncode, 0, "waits did not exit 0: " + done.stderr)
        self.assertRegex(done.stdout, r"(?i)longest\D*9\b", "waits does not print the longest wait 9: " + done.stdout)
        self.assertRegex(done.stdout, r"(?i)median\D*1\.5\b", "waits does not print the median 1.5: " + done.stdout)
        self.assertRegex(done.stdout, r"(?i)runs\D*4\b", "waits does not print 4 runs: " + done.stdout)
        self.assertRegex(done.stdout, r"(?i)waited\D*3\b", "waits does not print 3 runs that waited: " + done.stdout)


@unittest.skipIf(os.name == "nt", WINDOWS_SKIP)
class CompileCostTest(CompileCase):
    """Git starts per take and per wait, pinned as LeaseReadCost pins a read. A home with no git counts zero starts, so the
    ceilings still hold for it; the take must also log its line, so the case is never green on a run that took nothing."""

    def test_a_take_starts_git_at_most_three_times(self):
        self.need_queue()
        self.slots(1)
        count = os.path.join(self.base, "git-starts.log")
        run = self.spawn("T", ["--wait", "0"], self.touch_cmd("T"), env=self.shim_env(COUNT_SHIM, COUNT_LOG=count))
        self.assertEqual(self.finish(run), 0, "control: the take did not exit 0: " + self.text("T"))
        self.assertTrue(any("kind=taken" in line for line in self.log_lines()), "the take is not logged: %s" % self.log_lines())
        starts = count_starts(count)
        self.assertLessEqual(starts, 3, "a take started git %d times, the pin is 3" % starts)

    def test_a_waiting_run_starts_git_at_most_two_per_second_of_wait_plus_three(self):
        self.need_queue()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        count = os.path.join(self.base, "git-starts.log")
        waiter = self.spawn("W", ["--wait", "2"], self.touch_cmd("W"), env=self.shim_env(COUNT_SHIM, COUNT_LOG=count))
        rc = self.finish(waiter)
        self.assertEqual(rc, 1, "control: the waiting run did not exit 1 after its 2 s: rc=%s" % rc)
        starts = count_starts(count)
        self.assertLessEqual(starts, 3 + 2 * 2, "a 2 s wait started git %d times, the pin is 7" % starts)
        self.open_latch("H")
        self.finish(holder)


class CompileLocalStoreTest(CompileCase):
    """Step G of the CPU queue. The default store is a local bare repo at CLAUDE_CONFIG_DIR/state/compile-queue.git, used as its own
    --repo-dir with remote `.`. A run on the default store loads no sim-lease. Windows queues only with COMPILE_SLOTS. A stale .lock is
    removed and the run takes; a young .lock reads unread and stays. The daily prune drops old unreachable objects. Each run is a child
    Python process with no shell shim, so these cases run on Windows as well.
    """

    def ok_cmd(self):
        return [sys.executable, "-c", "pass"]

    def queue_env(self, **extra):
        """The queue's variables for a case: one slot, on a host whose id is fixed, so the cell's name is known."""
        env = {"COMPILE_QUEUE_HOST": QUEUE_HOST, "COMPILE_QUEUE_CPUS": "1", "COMPILE_SLOTS": "1"}
        env.update(extra)
        return env

    def bare_store(self):
        """The default store's path under this case's config folder."""
        return os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "state", "compile-queue.git")

    def last_fields(self):
        """The fields of the queue's last log line, as a dict."""
        lines = self.log_lines()
        self.assertTrue(lines, "the run wrote no compile-queue log line")
        return dict(part.split("=", 1) for part in lines[-1].split() if "=" in part)

    def run_store(self, cmd, body=""):
        """One queued run on the fixture bare repo, as its own --repo-dir with remote `.`: the shape of the default store."""
        return self.child(body, self.queued_call(self.remote, ".", cmd), **self.queue_env())

    def cell_dir(self):
        return os.path.join(self.remote, "refs", "heads", "lease")

    def cell_name(self):
        return slot_name(QUEUE_HOST, 1)

    def plant_lock(self, old):
        """The .lock a writer leaves on the cell's ref in the fixture bare repo. Old: its mtime is OLD_STAMP; young: its mtime is the write."""
        path = os.path.join(self.cell_dir(), self.cell_name() + ".lock")
        os.makedirs(self.cell_dir(), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("held by another writer\n")
        if old:
            os.utime(path, (OLD_STAMP, OLD_STAMP))
        return path

    def extra_files(self):
        """The files in the cell's ref folder other than the cell's ref: a .lock, or a renamed copy of one, left behind."""
        return [name for name in os.listdir(self.cell_dir()) if name != self.cell_name()]

    def test_default_run_keeps_cells_in_local_bare_repo(self):
        """The default store of a queued run is the local bare repo under CLAUDE_CONFIG_DIR, and its lease ref is there. The launcher sets
        queue_off False, so the run queues on any host; on Windows COMPILE_SLOTS is the switch."""
        call = "q.queue_off = lambda: False\nsys.exit(q.main(['run', '--', *%r]))" % (self.ok_cmd(),)
        proc = self.child("", call, **self.queue_env())
        self.assertEqual(proc.returncode, 0, "exit %s: %s" % (proc.returncode, proc.stderr.strip()))
        bare = self.bare_store()
        self.assertTrue(os.path.isdir(bare), "no local bare repo at %s: the default run kept its cell elsewhere" % bare)
        refs = git(bare, "for-each-ref", "--format=%(refname)", "refs/heads/lease/").stdout.split()
        self.assertTrue(any(ref.startswith("refs/heads/lease/compile-") for ref in refs),
                        "the local bare repo holds no compile cell: %s" % refs)

    def test_mac_run_loads_no_sim_lease(self):
        """A run on the default store loads no bin/sim-lease. The case calls queued() in a child, not main(): main() skips on Windows, so
        on a Windows host the store is the one a Mac run would use."""
        mark = os.path.join(self.base, "sim-lease-loaded")
        body = ("def loaded(*args, **kwargs):\n"
                "    open(%r, 'w').close()\n"
                "    raise RuntimeError('bin/sim-lease was loaded')\n"
                "q.sim_lease = loaded\n") % mark
        proc = self.child(body, self.queued_call(None, None, self.ok_cmd()), **self.queue_env())
        self.assertFalse(os.path.exists(mark), "a run on the default store loaded bin/sim-lease (child exit %s): its cells belong in the "
                         "local bare repo" % proc.returncode)

    @unittest.skipUnless(os.name == "nt", "the Windows queue: COMPILE_SLOTS on Windows is the switch this case names")
    def test_windows_compile_slots_1_second_run_waits(self):
        """On Windows with COMPILE_SLOTS=1, a run that finds the one slot held waits (it prints `waiting:`) and runs its command only after
        the holder gives the slot back. Latches hold each run's command, so the order is fixed by the files, not by a clock."""
        self.spawn("holder", ["--wait", "120"], self.py_latch_cmd("holder"), env=self.queue_env())
        self.wait_until(lambda: os.path.exists(self.started_path("holder")), "the holder's command never started", SLOT_WAIT_CAP_S)
        waiter = self.spawn("waiter", ["--wait", "120"], self.py_latch_cmd("waiter"), env=self.queue_env())
        self.wait_until(lambda: "waiting:" in self.text("waiter") or os.path.exists(self.started_path("waiter")),
                        "the second run neither waited nor started its command", SLOT_WAIT_CAP_S)
        self.assertIn("waiting:", self.text("waiter"), "the second run started its command at once: no slot was held for it")
        self.open_latch("holder")
        self.wait_until(lambda: os.path.exists(self.started_path("waiter")), "the second run never took the slot the holder gave back",
                        SLOT_WAIT_CAP_S)
        self.open_latch("waiter")
        self.assertEqual(self.finish(waiter, SLOT_WAIT_CAP_S), 0, "the second run did not exit 0: %s" % self.text("waiter").strip())
        self.assertEqual(self.last_fields().get("kind"), "taken", "the second run's grant is not kind=taken: %s" % self.log_lines()[-1:])

    @unittest.skipUnless(os.name == "nt", "the Windows skip is the one this control names")
    def test_windows_without_compile_slots_skips_no_store(self):
        """Control: on Windows a run with no COMPILE_SLOTS takes the skip path at once, logs kind=skip with no slot, and creates no store."""
        proc = self.spawn("noslots", [], self.ok_cmd(), env={"COMPILE_QUEUE_HOST": QUEUE_HOST})
        self.assertEqual(self.finish(proc), 0, "exit %s: %s" % (proc.returncode, self.text("noslots").strip()))
        fields = self.last_fields()
        self.assertEqual(fields.get("kind"), "skip", "kind=%s: a Windows run with no COMPILE_SLOTS, want skip" % fields.get("kind"))
        self.assertEqual(fields.get("slot"), "-", "slot=%s: a slot was taken with no COMPILE_SLOTS" % fields.get("slot"))
        self.assertFalse(os.path.exists(self.bare_store()), "a Windows run with no COMPILE_SLOTS created the local store")

    def test_stale_lock_is_removed_and_the_run_takes(self):
        """A .lock on the cell's ref with an mtime far older than PUSH_TIMEOUT_S is one a dead writer left: the run removes it, takes the
        slot, and leaves no copy of it behind."""
        lock = self.plant_lock(old=True)
        proc = self.run_store(self.ok_cmd())
        self.assertEqual(proc.returncode, 0, "exit %s: the stale .lock refused the take: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertFalse(os.path.exists(lock), "the stale .lock is still there after the run")
        self.assertEqual(self.extra_files(), [], "a copy of the stale .lock was left behind")
        self.assertEqual(self.last_fields().get("kind"), "taken", "kind=%s: a stale .lock, want taken" % self.last_fields().get("kind"))

    def test_daily_prune_drops_old_unreachable_keeps_live(self):
        """The daily prune of the store drops an unreachable object three days old and keeps a reachable one of the same age. The fixture
        repo turns off gc and autogc, so only the queue can prune it."""
        bare = self.remote
        git(bare, "config", "gc.auto", "0")
        git(bare, "config", "receive.autogc", "false")
        old = git(bare, "hash-object", "-w", "--stdin", stdin="unreachable fixture\n").stdout.strip()
        live = git(bare, "hash-object", "-w", "--stdin", stdin="reachable fixture\n").stdout.strip()
        tree = git(bare, "mktree", stdin="100644 blob %s\tkeep.txt\n" % live).stdout.strip()
        commit = git(bare, "commit-tree", tree, "-m", "keep").stdout.strip()
        git(bare, "update-ref", "refs/heads/keep-live", commit)
        for sha in (old, live, tree, commit):
            os.utime(os.path.join(bare, "objects", sha[:2], sha[2:]), (OLD_STAMP, OLD_STAMP))
        self.assertEqual(git(bare, "cat-file", "-e", old, check=False).returncode, 0, "precondition: the unreachable object is missing")
        proc = self.run_store(self.ok_cmd())
        self.assertEqual(proc.returncode, 0, "exit %s: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertNotEqual(git(bare, "cat-file", "-e", old, check=False).returncode, 0,
                            "an unreachable object three days old survived the run: the daily prune did not run")
        self.assertEqual(git(bare, "cat-file", "-e", live, check=False).returncode, 0,
                         "a reachable object three days old was pruned")

    def test_cannot_lock_ref_unmoved_is_unread_not_refused(self):
        """A push that reports `cannot lock ref` while the ref is unmoved means another writer holds the ref's lock. The run reads the store
        as unread and runs its command with no slot. The patch makes the first push fail that way, and leaves the lock such a writer
        leaves, so no real race is needed."""
        lock = os.path.join(self.cell_dir(), self.cell_name() + ".lock")
        os.makedirs(self.cell_dir(), exist_ok=True)
        mark = os.path.join(self.base, "ran")
        body = ("real = lease._git\n"
                "refused = []\n"
                "def refuse_first_push(repo, args, timeout, input=None):\n"
                "    if 'push' in args and not refused:\n"
                "        refused.append(1)\n"
                "        open(%r, 'w').close()\n"
                "        return 1, '', \"error: cannot lock ref 'refs/heads/lease/x': Unable to create the lock: File exists.\"\n"
                "    return real(repo, args, timeout, input)\n"
                "lease._git = refuse_first_push\n") % lock
        proc = self.child(body, self.queued_call(self.remote, ".", self.py_touch_cmd(mark)), **self.queue_env())
        self.assertEqual(proc.returncode, 0, "exit %s: a `cannot lock ref` push with the ref unmoved refused the run: %s"
                         % (proc.returncode, proc.stderr.strip()))
        self.assertTrue(os.path.exists(mark), "the run's command did not run")
        self.assertNotEqual(self.last_fields().get("kind"), "refused", "the run logged kind=refused")

    def test_young_lock_never_removed(self):
        """Control: a young .lock on the cell's ref stays where it is, with no copy beside it. The run may refuse or read unread; it never
        removes the lock."""
        lock = self.plant_lock(old=False)
        self.run_store(self.ok_cmd())
        self.assertTrue(os.path.exists(lock), "a young .lock was removed by the run")
        self.assertEqual(self.extra_files(), [os.path.basename(lock)], "the run left a copy beside the young .lock: %s" % self.extra_files())

    def test_young_lock_reads_unread(self):
        """A young .lock on the cell's ref, with the ref unmoved, reads the store as unread: the run takes no slot, runs its command, logs
        kind=unread, and leaves the lock where it is."""
        lock = self.plant_lock(old=False)
        mark = os.path.join(self.base, "ran")
        proc = self.run_store(self.py_touch_cmd(mark))
        self.assertEqual(proc.returncode, 0, "exit %s: a young .lock refused the run: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertTrue(os.path.exists(mark), "the run's command did not run")
        kind = self.last_fields().get("kind")
        self.assertEqual(kind, "unread", "kind=%s: a young .lock with the ref unmoved, want unread" % kind)
        self.assertTrue(os.path.exists(lock), "the young .lock was removed")


class LeaseReadRefsTest(LeaseCase):
    def test_two_reads_at_once_leave_no_read_ref_and_neither_fails(self):
        """Two `lease show` reads at once: both exit 0, and the reader's clone holds no refs/lease-read/ ref afterwards. Each read
        uses its own read ref and deletes it (debt lease-read-shared-ref: 18 of 160 reads failed with 8 readers)."""
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        argv = [sys.executable, LEASE_CMD, "show", NAME, "--repo-dir", self.repo, "--remote", "origin"]
        procs = [subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
        for proc in procs:
            out, err = proc.communicate(timeout=HANG_S)
            self.assertEqual(proc.returncode, 0, "a read at once failed: " + out + err)
        left = git(self.repo, "for-each-ref", "--format=%(refname)", "refs/lease-read/").stdout.split()
        self.assertEqual(left, [], "reads left a shared read ref behind: %s" % left)


class LeaseUnknownKindTest(LeaseCase):
    def test_an_unreadable_read_of_a_non_compile_name_still_raises_unknown(self):
        """Control: the compile carve-out belongs to the queue, not to lease.read. A bad remote on a non-compile name still raises."""
        self.need()
        with self.assertRaises(lease.Unknown, msg="a bad remote on a non-compile lease name did not raise Unknown"):
            lease.read(self.repo, os.path.join(self.base, "no-such.git"), NAME)


if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--stand-in" in argv:
        at = argv.index("--stand-in")
        STAND_IN = argv[at + 1]
        del argv[at:at + 2]
    unittest.main(argv=[sys.argv[0]] + argv)
