#!/usr/bin/env python3
"""Cases for hooks/lease.py, the one lease home: take, give back and lift a named lease held in git. Stdlib and unittest.

    python3 hooks/test_lease.py

A lease is the ref refs/heads/lease/NAME on the repo's remote. Its record is a commit with an empty tree, whose message
lines are `lease NAME`, `holder:`, `repo:`, `taken:`, `roster:` and `topic:`. Give back and lift push a released record, one with an
`expires: 0` line, and never delete the ref. Each case builds a bare remote and a clone under this run's folder, with no
network. Roster removal is not built.
"""
import argparse
import getpass
import glob
import hashlib
import importlib.util
import inspect
import itertools
import json
import math
import os
import shutil
import signal
import socket
import select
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
import limits  # noqa: E402  the one home of the fixed limits (hooks/limits.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "testing"))
import cpu_wait  # noqa: E402  the one list of the queue's caller variables (testing/cpu_wait.py)
import own_session  # noqa: E402  the one reader of a lease record's send id
import _nowindow  # noqa: E402  the one reader of a process's children (descendants)
import lease_fixture  # noqa: E402  the lease record texts, one home (testing/lease_fixture.py)

try:
    import lease  # noqa: E402  the one lease home (hooks/lease.py)
except Exception:  # a missing or broken module: each case then fails on need()'s assert, never on this import
    lease = None

try:
    import override  # noqa: E402  the cloud id's reader (hooks/override.py, remote_session_id)
except Exception:  # a missing or broken module: the cases that read it fail on need_override()'s assert
    override = None

try:
    import shared_names  # noqa: E402  the one home of the names the guard and the config watch share (hooks/shared_names.py)
except Exception:  # a missing or broken module: the case that reads step_lease_name fails on its own assert
    shared_names = None

LEASE_CMD = os.path.join(HERE, "lease.py")
MISSING = "hooks/lease.py is missing: the lease module does not exist yet"
REAL_GIT = shutil.which("git")
NAME = "triage"
ALPHA = "session_alpha"
BETA = "session_beta"
CALLER_VARS = ("CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_HOST_SESSION_ID")  # the caller variables lease reads: stripped per case
HOST_UUID = "6b1d0c2e-93a4-4f7e-8d25-0a4c7e9f1b36"  # a desktop session's bare uuid: the holder a local session takes a hat as
HOST_LOCAL_ID = "local_" + HOST_UUID  # the same session's local id, as the host gives it in CLAUDE_CODE_HOST_SESSION_ID
CLI_UUID = "c4e8a1f7-2b39-4d06-9f5a-7e1c3b8d6a20"  # a CLAUDE_CODE_SESSION_ID that differs from the host's uuid, as the two can
OTHER_UUID = "9a2f7d41-5c8e-4b13-a6d0-2e4f8b1c7d95"  # another session's bare uuid
GIT_OPTS = ["-c", "gc.auto=0", "-c", "user.name=lease-test", "-c", "user.email=lease-test@localhost"]
RUN_FOLDER = _test_temp.run_folder()

# Shims: a `git` on PATH that runs the real git after one extra step. Each is a POSIX shell script, so its cases skip on Windows.
# RACE_SHIM runs one take by another holder on the first push of the take under test. That take read the ref absent, and it
# loses its push. SILENT_SHIM says nothing on `ls-remote` for 6 s, then runs the real git: a read that waits gets a good answer.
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
SILENT_SHIM = '#!/bin/sh\nif [ "$1" = ls-remote ]; then sleep 6; fi\nexec "$REAL_GIT" "$@"\n'
SILENCE_ROW = "hook-read-silence-seconds"  # the row of hooks/limits.json that holds a hook read's silence window
SHORT_WINDOW_S = 2  # the case's window: under the shim's 6 s of silence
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
# FETCH_FAILS_SHIM fails the fetch that writes a hat's tracking ref, with two stderr lines. Every other git call runs.
FETCH_FAILS_SHIM = r'''#!/bin/sh
case " $* " in
  *" fetch "*refs/remotes/origin/lease/*)
    : > "$MOVE_MARK"
    echo "fixture: the tracking fetch failed" >&2
    echo "fixture: second line of the failure" >&2
    exit 128
    ;;
esac
exec "$REAL_GIT" "$@"
'''

# LIST_FAILS_SHIM fails each ls-remote that names a pattern (a listing), and runs every other git call, the take's own reads too.
LIST_FAILS_SHIM = r'''#!/bin/sh
case "$*" in
  *ls-remote*'*'*)
    : > "$MOVE_MARK"
    echo "fixture: the listing failed" >&2
    exit 128
    ;;
esac
exec "$REAL_GIT" "$@"
'''

# SYNTHETIC_RUN is one hook run: a process of its own, on a clock that only its git calls move, so no case waits on a real clock.
# argv: the hooks folder, the clone, the seconds each silent git call takes (`hang`: it never ends), the number of reads. A call
# that outlasts its stop (`hang=` or `timeout=` of _nowindow.run) ends at that time, as a real one does. It prints each read's
# outcome and the run's seconds.
SYNTHETIC_RUN = r'''
import json, subprocess, sys, time
start = time.monotonic()
clock = [start]
time.monotonic = lambda: clock[0]
sys.path.insert(0, sys.argv[1])
import _nowindow
import lease
real_run, per, calls = _nowindow.run, float("inf" if sys.argv[3] == "hang" else sys.argv[3]), []
def run(cmd, **kwargs):
    limit = kwargs.pop("hang", None) or kwargs.get("timeout")
    calls.append(cmd[1])
    if limit is not None and limit < per:
        clock[0] += limit
        raise subprocess.TimeoutExpired(cmd, limit)
    if per == float("inf"):
        sys.exit("git %s has no stop: a hung one would run until the app cuts the hook" % cmd[1])
    clock[0] += per
    return real_run(cmd, **dict(kwargs, timeout=60))
_nowindow.run = run
outcomes = []
for _ in range(int(sys.argv[4])):
    try:
        outcomes.append("held" if lease.holds(sys.argv[2], "origin", "triage", "session_alpha") else "not held")
    except lease.Unknown as err:
        outcomes.append("unknown: %s" % err)
print(json.dumps({"outcomes": outcomes, "seconds": clock[0] - start, "calls": calls}))
'''


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


def git(cwd, *args, stdin=None, check=True):
    """A git call for a fixture. It runs the real git by its absolute path, so a shim on PATH never sees fixture work. The hang guard
    bounds it: a stdin that cannot be written ends the call at the cap, rather than blocking the run."""
    return subprocess.run([REAL_GIT, *GIT_OPTS, *args], cwd=cwd, input=stdin, capture_output=True, text=True, check=check,
                          timeout=HANG_S)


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


def store_config(bare, key):
    """The value `key` has in the store's own config file, or None when that file does not set it. Only that file is read: no -c
    setting and no global config, so the case sees what the store was made with."""
    done = subprocess.run([REAL_GIT, "config", "--file", os.path.join(bare, "config"), "--get", key], capture_output=True, text=True,
                          timeout=HANG_S)
    return done.stdout.strip() if done.returncode == 0 else None


def low_gc_env():
    """The variables that add gc.auto=1 as git's last config entry, for a run's child. Env config outranks a repo's own config, and the CI
    jobs set gc.auto=0 in the env, so a child that inherits that value never runs gc. Git reads the later entry, so this one wins, and
    the earlier entries stay as they are."""
    n = int(os.environ.get("GIT_CONFIG_COUNT", "0"))
    return {"GIT_CONFIG_COUNT": str(n + 1), "GIT_CONFIG_KEY_%d" % n: "gc.auto", "GIT_CONFIG_VALUE_%d" % n: "1"}


def blobs_in_17(count):
    """`count` blob texts whose sha starts with 17, found by hashing them in Python. git gc --auto estimates the loose count from
    objects/17 alone, so the case's unreachable objects are chosen to land there, and gc.auto=1 then needs two of them."""
    found, number = [], 0
    while len(found) < count:
        text = "unreachable fixture %d" % number  # no newline: a text-mode stdin on Windows would turn one into CRLF and change the sha
        data = text.encode("utf-8")
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest().startswith("17"):
            found.append(text)
        number += 1
    return found


class LeaseBase(unittest.TestCase):
    def need(self):
        """The first line of every case. The module and its command must exist, or the case fails here, by name."""
        self.assertIsNotNone(lease, MISSING)
        self.assertTrue(os.path.isfile(LEASE_CMD), "hooks/lease.py is missing: the command file does not exist yet")

    def need_override(self):
        """The first line of a case that reads the cloud id through hooks/override.py."""
        self.assertIsNotNone(override, "hooks/override.py did not import, so the cloud id cannot be compared with it")

    def need_topic_arg(self):
        """The first line of a case that takes a topic in Python: lease.take must name a topic argument, or the case fails here, by name."""
        self.assertIn("topic", inspect.signature(lease.take).parameters, "lease.take takes no topic argument: a take cannot record a topic")

    def need_topic_flag(self):
        """The first line of a case that takes a topic on the command line: lease must offer --topic, or the case fails here, by name."""
        done = subprocess.run([sys.executable, LEASE_CMD, "--help"], capture_output=True, text=True, timeout=60)
        self.assertIn("--topic", done.stdout, "hooks/lease.py has no --topic option: the command cannot record a topic")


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

    def test_a_take_with_a_topic_stores_the_topic_line(self):
        self.need()
        self.need_topic_arg()
        lease.take(self.repo, "origin", NAME, ALPHA, topic="fix the guard")
        self.assertEqual(lease.read(self.repo, "origin", NAME).fields.get("topic"), "fix the guard", "the topic line was not stored")

    def test_a_retake_with_the_recorded_topic_is_own_and_pushes_nothing(self):
        self.need()
        self.need_topic_arg()
        lease.take(self.repo, "origin", NAME, ALPHA, topic="fix the guard")
        before = self.ref_sha()
        self.assertTrue(before, "control: the first take left no ref")
        result = lease.take(self.repo, "origin", NAME, ALPHA, topic="fix the guard")
        self.assertEqual(result.status, "own", "the holder's retake with the recorded topic did not read own")
        self.assertEqual(self.ref_sha(), before, "the holder's retake with the recorded topic pushed a new record")

    def test_a_retake_with_no_topic_on_a_recorded_topic_is_own_and_pushes_nothing(self):
        self.need()
        self.need_topic_arg()
        lease.take(self.repo, "origin", NAME, ALPHA, topic="fix the guard")
        before = self.ref_sha()
        self.assertTrue(before, "control: the first take left no ref")
        result = lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertEqual(result.status, "own", "the holder's retake with no topic, on a recorded topic, did not read own")
        self.assertEqual(self.ref_sha(), before, "the holder's retake with no topic, on a recorded topic, pushed a new record")

    def test_a_topic_is_capped_and_read_like_the_roster_line_and_adds_no_line(self):
        self.need()
        self.need_topic_arg()
        text = "fix the guard\nholder: %s %s" % (BETA, "x" * 500)
        lease.take(self.repo, "origin", NAME, ALPHA, roster=text, topic=text)
        fields = lease.read(self.repo, "origin", NAME).fields
        self.assertIn("topic", fields, "the take stored no topic line")
        self.assertEqual(fields["topic"], fields.get("roster"), "the topic line is not capped and cleaned the way the roster line is")
        self.assertEqual(fields.get("holder"), ALPHA, "a topic with a holder line inside it changed the holder")


class LeaseStepBranchTest(LeaseCase):
    """A take of a step lease from a checkout on no lane branch says what to do next, in one line; on a lane branch it says
    nothing more."""

    def setUp(self):
        super().setUp()
        git(self.repo, "-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit", "-q", "--allow-empty", "-m", "start")

    def switch(self, *args):
        done = subprocess.run(["git", "-C", self.repo, "switch", "-q", *args], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, "fixture switch failed: " + done.stderr)

    def extra_lines(self, name):
        """The lines `lease take name` prints besides its result, its mail line and the other live step leases."""
        done = self.command("take", name, "--holder", ALPHA)
        self.assertEqual(done.returncode, 0, "control: the take did not exit 0: " + done.stdout + done.stderr)
        printed = (done.stdout + done.stderr).splitlines()
        result = [line for line in printed if line.startswith("lease %s: " % name)]
        self.assertEqual(len(result), 1, "control: no single result line: %r" % printed)
        usual = ("mail to this role: ", "live step lease: ")  # what a take prints on any branch
        return [line for line in printed if line not in result and not line.startswith(usual)]

    def test_a_step_take_on_no_lane_branch_says_in_one_line_to_switch_to_the_lane_branch(self):
        for where, args, slug in (("main", ("-C", "main"), "alpha-step"),
                                  ("an assigned branch", ("-C", "claude/quiet-fox"), "beta-step"),
                                  ("a detached head", ("--detach",), "gamma-step")):
            with self.subTest(where):
                self.switch(*args)
                extra = self.extra_lines("step-" + slug)
                self.assertEqual(len(extra), 1, "a take on %s printed %d lines besides its result: %r" % (where, len(extra), extra))
                self.assertIn("lane/" + slug, extra[0], "the line does not name the lane branch to switch to")
                self.assertIn("git switch", extra[0], "the line does not say how to switch")

    def test_a_step_take_on_a_lane_branch_prints_nothing_more(self):
        for branch, slug in (("lane/alpha-step", "alpha-step"), ("lane/other-step", "beta-step"), ("gamma-step", "gamma-step")):
            with self.subTest(branch):
                self.switch("-C", branch)
                self.assertEqual(self.extra_lines("step-" + slug), [], "a take on branch %s printed more than its result" % branch)


class LeaseLocalLineTest(LeaseCase):
    """A take writes a `local:` line when the host names the session by a valid local id (CLAUDE_CODE_HOST_SESSION_ID), so the
    roster can print the id a desktop session answers to. The `holder:` line stays the bare uuid, as it was. A take in another
    session's name writes none: the line would let the caller still match a lease it handed over."""

    def command_take(self, name, *holder_args):
        """`lease take NAME` as a command, with its record read back. -> the record's fields."""
        done = self.command("take", name, *holder_args)
        self.assertEqual(done.returncode, 0, "control: the take did not exit 0: " + done.stdout + done.stderr)
        record = lease.read(self.repo, "origin", name)
        self.assertIsNotNone(record, "control: the take left no record")
        return record.fields

    def test_a_take_with_a_valid_host_id_writes_it_as_a_local_line_and_keeps_the_holder(self):
        self.need()
        os.environ["CLAUDE_CODE_HOST_SESSION_ID"] = HOST_LOCAL_ID
        lease.take(self.repo, "origin", NAME, HOST_UUID)
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "control: the take left no record")
        self.assertEqual(record.fields.get("holder"), HOST_UUID, "control: the holder line is not the bare uuid the take named")
        self.assertEqual(record.fields.get("local"), HOST_LOCAL_ID,
                         "the take wrote no local line with the host's valid local id")
        os.environ["CLAUDE_CODE_SESSION_ID"] = CLI_UUID
        for name, args, holder in (("own-no-flag", (), CLI_UUID), ("own-bare", ("--holder", CLI_UUID), CLI_UUID),
                                   ("own-local", ("--holder", HOST_LOCAL_ID), HOST_LOCAL_ID)):
            with self.subTest(take=name):
                fields = self.command_take(name, *args)
                self.assertEqual(fields.get("holder"), holder, "control: the holder line is not the id the take was made under")
                self.assertEqual(fields.get("local"), HOST_LOCAL_ID, "the caller's own take lost its local line")

    def test_a_take_in_another_sessions_name_writes_no_local_line(self):
        self.need()
        os.environ["CLAUDE_CODE_SESSION_ID"] = CLI_UUID
        os.environ["CLAUDE_CODE_HOST_SESSION_ID"] = HOST_LOCAL_ID
        for name, other in (("other-bare", OTHER_UUID), ("other-local", "local_" + OTHER_UUID)):
            with self.subTest(take=name):
                fields = self.command_take(name, "--holder", other)
                self.assertEqual(fields.get("holder"), other, "control: the holder line is not the session the take named")
                self.assertIsNone(fields.get("local"), "a take in another session's name stamped the caller's local line")

    def test_a_take_with_no_host_id_writes_no_local_line(self):
        self.need()
        lease.take(self.repo, "origin", NAME, HOST_UUID)
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "control: the take left no record")
        self.assertIsNone(record.fields.get("local"), "a take with no host id wrote a local line")

    def test_a_malformed_host_id_writes_no_local_line(self):
        self.need()
        os.environ["CLAUDE_CODE_HOST_SESSION_ID"] = "local_foo"
        lease.take(self.repo, "origin", NAME, HOST_UUID)
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "control: the take left no record")
        self.assertIsNone(record.fields.get("local"), "a take with a malformed host id wrote a local line: %r" % record.fields)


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


class LeaseReadStopTest(LeaseCase):
    """A lease read has no total time. Each of its git calls stops only on a hang: the silence window of the limits row
    hook-read-silence-seconds."""

    @unittest.skipIf(os.name == "nt", "the silent git is a POSIX shell shim on PATH")
    def test_holds_raises_unknown_when_a_git_call_is_silent_past_the_window(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "control: the holder does not hold on a quick git")
        folder = write_shim(os.path.join(self.base, "silent"), SILENT_SHIM)
        real = limits.limit
        short = lambda row, *a: SHORT_WINDOW_S if row == SILENCE_ROW else real(row, *a)
        real(SILENCE_ROW)  # scope: a renamed row raises here, so the case cannot pass on the real window
        env = {"PATH": folder + os.pathsep + os.environ.get("PATH", ""), "REAL_GIT": REAL_GIT}
        with mock.patch.dict(os.environ, env), mock.patch.object(limits, "limit", short):
            with self.assertRaises(lease.Unknown, msg="a git call silent for longer than the window was waited for, not stopped"):
                lease.holds(self.repo, "origin", NAME, ALPHA)

    def test_a_read_is_not_cut_by_the_time_its_git_calls_take_together(self):
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        clock = itertools.count(0, 100)  # each look at the clock is 100 s later than the last: no wait, and every total is past
        slow = types.SimpleNamespace(monotonic=lambda: next(clock), time=time.time, sleep=time.sleep)
        record = unknown = None
        with mock.patch.object(lease, "time", slow, create=True):
            try:
                record = lease.read(self.repo, "origin", NAME)
            except lease.Unknown as err:
                unknown = err
        self.assertIsNone(unknown, "a read whose git calls all answered was cut on total time: %s" % unknown)
        self.assertEqual(record.fields.get("holder"), ALPHA, "the read did not return the record")


class LeaseReadBudgetTest(LeaseCase):
    """A read has no ordinary-speed limit (ruling own-remove-lease-read-limit). The one bound left stops a hung read before the app
    cuts the guard hook (limits row command-hook-timeout), since a cut hook lets the call through."""

    def hook_run(self, per_call, reads):
        """`reads` holds reads of a taken lease in one SYNTHETIC_RUN, each git call taking `per_call` seconds. -> its report."""
        lease.take(self.repo, "origin", NAME, ALPHA)
        done = subprocess.run([sys.executable, "-c", SYNTHETIC_RUN, HERE, self.repo, str(per_call), str(reads)],
                              capture_output=True, text=True, timeout=HANG_S * 3)
        self.assertEqual(done.returncode, 0, "scope: the synthetic run crashed: " + done.stderr)
        report = json.loads(done.stdout)
        self.assertTrue(report["calls"], "scope: no git call went through _nowindow.run, so the synthetic clock judged nothing")
        return report

    def test_a_read_slowed_by_load_is_not_unknown(self):
        self.need()
        report = self.hook_run(per_call=40, reads=1)
        self.assertEqual(report["outcomes"], ["held"],
                         "a read whose git calls each took 40 s was cut: an ordinary-speed limit is still on the read")

    def test_hung_reads_of_one_run_end_unknown_before_the_hook_is_cut(self):
        self.need()
        import limits  # the one home of the hook's time limit
        cut = limits.limit(limits.COMMAND_HOOK_ROW)
        # A guard arm refuses on its first unknown read. 8 is room for several arms of one run to each meet the hung remote.
        report = self.hook_run(per_call="hang", reads=8)
        self.assertEqual([got.split(":")[0] for got in report["outcomes"]], ["unknown"] * 8, "a hung read did not end as UNKNOWN")
        self.assertLess(report["seconds"], cut,
                        "the hung reads of one run took %.0f s, past the %d s at which the app cuts the hook" % (report["seconds"], cut))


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


class LeaseStepNameTest(LeaseBase):
    def test_the_step_lease_name_is_step_dash_slug(self):
        self.need()
        self.assertIsNotNone(shared_names, "hooks/shared_names.py did not import, so step_lease_name cannot be read from it")
        helper = getattr(shared_names, "step_lease_name", lambda slug: None)
        self.assertEqual(helper("build-x"), "step-build-x", "hooks/shared_names.py has no step_lease_name(slug) that gives step-<slug>")


class LeaseTipsTest(LeaseCase):
    """tips is the one read of a prefix: the live leases under it, each with its record, in git starts that do not grow with the leases."""

    def test_tips_lists_only_the_live_leases_under_the_prefix(self):
        self.need()
        self.assertEqual(lease.tips(self.repo, "origin", "step-"), {}, "control: a prefix with no lease under it listed one")
        for name in ("step-a", "step-b", "step-c", "stepx", "triage"):
            lease.take(self.repo, "origin", name, ALPHA)
        lease.give(self.repo, "origin", "step-c", ALPHA)
        self.assertEqual(sorted(lease.tips(self.repo, "origin", "step-")), ["step-a", "step-b"],
                         "tips did not list exactly the live leases under step-")

    def test_tips_gives_each_live_lease_its_record(self):
        self.need()
        lease.take(self.repo, "origin", "step-a", ALPHA)
        found = lease.tips(self.repo, "origin", "step-")
        self.assertIsInstance(found.get("step-a"), lease.Record, "tips gives no record for step-a: %r" % (found.get("step-a"),))
        self.assertEqual(found["step-a"].fields.get("holder"), ALPHA, "the record tips gives for step-a does not name its holder")

    @unittest.skipIf(os.name == "nt", "the counting git is a POSIX shell shim on PATH")
    def test_tips_starts_git_as_often_for_five_live_leases_as_for_one(self):
        self.need()
        one_reader = self.clone("one-reader")  # cloned before any take: no record is in the clone, so each read must fetch
        many_reader = self.clone("many-reader")  # and each reader is its own path, so no record is cached from another read
        folder = write_shim(os.path.join(self.base, "count"), COUNT_SHIM)
        log = os.path.join(folder, "starts.log")
        env = {"PATH": folder + os.pathsep + os.environ.get("PATH", ""), "REAL_GIT": REAL_GIT, "COUNT_LOG": log}
        lease.take(self.repo, "origin", "step-a", ALPHA)
        with mock.patch.dict(os.environ, env):
            before = count_starts(log)
            found = lease.tips(one_reader, "origin", "step-")
            one = count_starts(log) - before
        self.assertIsInstance(found.get("step-a"), lease.Record, "tips gives no record for step-a, so the read of one lease proves nothing")
        created = ["step-a", "step-b", "step-c", "step-d", "step-e"]
        for name in created[1:]:
            lease.take(self.repo, "origin", name, ALPHA)
        with mock.patch.dict(os.environ, env):
            before = count_starts(log)
            found = lease.tips(many_reader, "origin", "step-")
            many = count_starts(log) - before
        self.assertGreaterEqual(one, 1, "the counting shim saw no git start on the read of one lease, so the count proves nothing")
        self.assertEqual(sorted(found), created, "the read of five live leases did not list all five")
        self.assertEqual(many, one, "a tips read started git %d times for five live leases and %d times for one" % (many, one))


class LeaseRefsWrittenTest(LeaseCase):
    """Which refs the lease library calls write in a clone: a read writes its local ref and no remote-tracking ref, and a take's
    push writes no remote-tracking ref in the taker's clone. The command's own fetch is LeaseHatTrackingRefTest's."""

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

        def fail_get_url(repo, args, *rest, **kwargs):
            if list(args[:2]) == ["remote", "get-url"]:
                hits.append(repo)
                return 2, "", "forced failure: get-url is off for this case"
            return real(repo, args, *rest, **kwargs)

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


def role_bullet(hat, path=None):
    """The hat's bullet as the operating model holds it: the line that starts "- **<Role>.**" and each indented line after it."""
    path = path or os.path.join(os.path.dirname(HERE), "skills", "project-ops", "templates", "operating-model.md")
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    label = "- **%s.**" % hat.replace("-", " ").capitalize()
    at = [n for n, line in enumerate(lines) if line.startswith(label)]
    if len(at) != 1:
        raise AssertionError("fixture: want one bullet %s in %s, found %d" % (label, path, len(at)))
    end = at[0] + 1
    while end < len(lines) and lines[end].startswith("  "):
        end += 1
    return [line.rstrip() for line in lines[at[0]:end]]


# Runs hooks/lease.py with an audit hook that logs one line for each process it starts, to the file LEASE_STARTS names.
COUNT_STARTS = "\n".join([
    "import os, runpy, sys",
    "def audit(event, args):",
    "    if event in ('subprocess.Popen', 'os.system', 'os.exec', 'os.spawn', 'os.posix_spawn', 'os.fork'):",
    "        with open(os.environ['LEASE_STARTS'], 'a', encoding='utf-8') as handle:",
    "            handle.write(event + '\\n')",
    "sys.addaudithook(audit)",
    "sys.path.insert(0, os.path.dirname(sys.argv[1]))",
    "sys.argv = sys.argv[1:]",
    "runpy.run_path(sys.argv[0], run_name='__main__')",
])


class LeaseHatTrackingRefTest(LeaseCase):
    """After take, give back or lift, the command fetches the hat's ref into refs/remotes/origin/lease/<hat>, which local readers
    of a hat read. The library calls do not (LeaseRefsWrittenTest)."""

    TRACKING = "refs/remotes/origin/lease/" + NAME

    def tracked(self):
        """The sha the clone's tracking ref of the hat holds, or '' when it has none."""
        return git(self.repo, "rev-parse", "-q", "--verify", self.TRACKING, check=False).stdout.strip()

    def seed(self):
        """Fetch the hat's ref by hand, as a session start does, so the clone holds what origin holds now."""
        git(self.repo, "fetch", "-q", "origin", "+refs/heads/lease/%s:%s" % (NAME, self.TRACKING))
        self.assertEqual(self.tracked(), self.ref_sha(), "scope: the seeded tracking ref is not the remote's record")

    def lease_refs(self):
        return [name for name in git(self.repo, "for-each-ref", "--format=%(refname)", "refs/remotes/").stdout.split()
                if "/lease/" in name]

    def ran(self, code, *args, **kwargs):
        run = self.command(*args, **kwargs)
        self.assertEqual(run.returncode, code, "control: lease %s did not exit %d: %s" % (args[0], code, run.stdout + run.stderr))
        return run

    def assert_current(self, cause):
        self.assertTrue(self.ref_sha(), "scope: the remote has no lease ref")
        self.assertEqual(self.tracked(), self.ref_sha(), cause)

    def drop(self):
        git(self.repo, "update-ref", "-d", self.TRACKING)

    def test_a_retake_of_ones_own_hat_restores_a_missing_tracking_ref(self):
        self.need()
        self.ran(0, "take", NAME, "--holder", ALPHA)
        self.drop()
        run = self.ran(0, "take", NAME, "--holder", ALPHA)
        self.assertIn("own by", run.stdout, "scope: the second take did not read own")
        self.assert_current("a retake that read own left the hat's tracking ref missing")
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".git", "FETCH_HEAD")), "the ref fetch wrote FETCH_HEAD")

    def test_an_other_topic_take_restores_a_missing_tracking_ref(self):
        self.need()
        self.need_topic_flag()
        self.ran(0, "take", NAME, "--holder", ALPHA, "--topic", "one")
        self.drop()
        run = self.ran(1, "take", NAME, "--holder", ALPHA, "--topic", "two")
        self.assertIn("already held by you", run.stderr, "scope: the second take did not read other-topic")
        self.assert_current("a take that read other-topic left the holder's own hat with no tracking ref")

    def test_a_take_that_reads_held_writes_the_holders_tracking_ref(self):
        self.need()
        lease.take(self.clone("other"), "origin", NAME, ALPHA)
        run = self.ran(1, "take", NAME, "--holder", BETA)
        self.assertIn("is held by", run.stderr, "scope: the take did not read held")
        self.assert_current("a take that read held did not fetch the holder's record")

    def test_a_give_back_that_reads_free_after_a_lift_elsewhere_clears_the_old_holder(self):
        self.need()
        self.ran(0, "take", NAME, "--holder", ALPHA)
        self.seed()
        self.assertEqual(lease.lift(self.clone("other"), "origin", NAME), "lifted", "scope: the lift from another clone did not land")
        self.assertNotEqual(self.tracked(), self.ref_sha(), "scope: the tracking ref is not stale before the give back")
        run = self.ran(0, "give", "back", NAME, "--holder", ALPHA)
        self.assertIn("free", run.stdout, "scope: the give back did not read free")
        self.assert_current("a give back that read free left the old holder in the tracking ref")

    def test_a_lift_clears_the_holder_from_the_tracking_ref(self):
        self.need()
        self.ran(0, "take", NAME, "--holder", ALPHA)
        self.seed()
        self.ran(0, "lift", NAME)
        self.assert_current("a lift left the lifted holder in the tracking ref")

    @unittest.skipIf(os.name == "nt", "the lost reply is a POSIX shell shim on PATH")
    def test_a_give_back_whose_reply_was_lost_still_updates_the_tracking_ref(self):
        self.need()
        self.ran(0, "take", NAME, "--holder", ALPHA)
        self.seed()
        with mock.patch.dict(os.environ, self.shim_env(LOST_REPLY_SHIM)):
            run = self.ran(0, "give", NAME, "--holder", ALPHA)
        self.assertIn("reply lost after the push landed", run.stderr, "scope: the reply was not lost")
        self.assert_current("a give back whose reply was lost left the old holder in the tracking ref")

    def test_a_take_or_give_back_that_reads_unknown_still_refreshes_the_tracking_ref(self):
        self.need()
        self.put_record("lease %s\nholder: %s\nrepo: fixture\ntaken: 2026-11-24T00:00:00Z\npid: 1\nhost: other-host.example" % (NAME, ALPHA))
        for verb in ("take", "give"):
            with self.subTest(verb=verb):
                self.drop()
                run = self.ran(2, verb, NAME, "--holder", ALPHA)
                self.assertIn("UNKNOWN", run.stderr, "scope: the %s did not read UNKNOWN" % verb)
                self.assert_current("a %s that read UNKNOWN left the hat's tracking ref missing" % verb)

    def test_a_take_of_each_hat_the_load_brake_spares_writes_its_tracking_ref(self):
        """The brake reads the tracking ref only, so a hat that no take refreshes would spare nobody. The mail reader
        reads it first too, so a take of a step writes one (decision session-messages, "Mail to a role")."""
        self.need()
        for hat in (*lease.BRAKE_HATS, "step-alpha"):
            with self.subTest(hat=hat):
                self.ran(0, "take", hat, "--holder", ALPHA)
                self.assertIs(own_session.lease_held_by(self.repo, hat, (ALPHA,)), True, "the take left the hat unread here")

    def test_the_ref_fetch_starts_no_auto_maintenance(self):
        """Git's auto maintenance detaches, so it would outlive the command. The env turns it on last, over a CI job that turns it off."""
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        trace = os.path.join(self.base, "fetch.trace")
        n = int(os.environ.get("GIT_CONFIG_COUNT", "0"))
        env = {"GIT_TRACE": trace, "GIT_CONFIG_COUNT": str(n + 1), "GIT_CONFIG_KEY_%d" % n: "maintenance.auto", "GIT_CONFIG_VALUE_%d" % n: "true"}
        with mock.patch.dict(os.environ, env):
            lease._refresh_hat_ref(self.repo, "origin", NAME)
        self.assert_current("scope: the refresh wrote no tracking ref")
        with open(trace, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        self.assertIn(self.TRACKING, text, "control: the trace does not hold the ref fetch")
        self.assertNotIn("maintenance run", text, "the ref fetch started git's auto maintenance")

    def test_a_name_that_is_no_hat_writes_no_tracking_ref(self):
        self.need()
        self.ran(0, "take", "merge", "--holder", ALPHA)
        self.ran(0, "give", "merge", "--holder", ALPHA)
        self.ran(0, "lift", "merge")
        self.assertEqual(self.lease_refs(), [], "a lease that is no hat wrote a tracking ref")

    def test_a_remote_other_than_origin_writes_no_tracking_ref(self):
        self.need()
        git(self.repo, "remote", "add", "mirror", self.remote)
        self.ran(0, "take", NAME, "--holder", ALPHA, remote="mirror")
        self.ran(0, "give", NAME, "--holder", ALPHA, remote="mirror")
        self.ran(0, "lift", NAME, remote="mirror")
        self.assertEqual(self.lease_refs(), [], "a lease call on a remote other than origin wrote a tracking ref")

    @unittest.skipIf(os.name == "nt", "the failing fetch is a POSIX shell shim on PATH")
    def test_a_failed_ref_fetch_keeps_the_exit_code_and_prints_one_line(self):
        self.need()
        for verb, said in (("take", "taken by"), ("give", "given"), ("lift", "lifted")):
            with self.subTest(verb=verb):
                if verb == "lift":
                    self.ran(0, "take", NAME, "--holder", ALPHA)
                env = self.shim_env(FETCH_FAILS_SHIM)
                with mock.patch.dict(os.environ, env):
                    run = self.ran(0, verb, NAME, "--holder", ALPHA)
                self.assertIn(said, run.stdout, "a failed ref fetch changed the %s result" % verb)
                self.assertTrue(os.path.exists(env["MOVE_MARK"]), "%s ran no fetch into the hat's tracking ref" % verb)
                self.assertEqual(len(run.stderr.strip().splitlines()), 1,
                                 "a failed ref fetch after %s did not print exactly one stderr line: %r" % (verb, run.stderr))


class LeaseCommandTest(LeaseCase):
    def test_a_take_of_a_hat_says_to_read_the_role_mail_and_another_take_does_not(self):
        self.need()
        line = "mail to this role: `~/.claude/bin/mail read`"
        self.assertIn(line, self.command("take", "triage", "--holder", ALPHA).stdout.splitlines())
        self.assertNotIn(line, self.command("take", "pr-1", "--holder", ALPHA).stdout)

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

    def role_lines(self, run):
        """The role-text and brief lines a take printed to stdout."""
        return [line for line in run.stdout.splitlines() if line.startswith(("role text: ", "brief: "))]

    def assert_role_lines(self, run, hat, cause):
        """A take of `hat` printed two lines: the operating model (the role text) and the hat's brief template."""
        templates = os.path.join(os.path.dirname(HERE), "skills", "project-ops", "templates")
        lines = self.role_lines(run)
        self.assertEqual(len(lines), 2, "%s: want two role lines on stdout, got %r" % (cause, lines))
        text = os.path.join(templates, "operating-model.md")
        self.assertTrue(lines[0].startswith("role text: " + text), "%s: the role text line does not name %s: %r" % (cause, text, lines[0]))
        brief = os.path.join(templates, "brief-%s.md" % hat)
        self.assertEqual(lines[1], "brief: " + brief, "%s: the brief line does not name %s: %r" % (cause, brief, lines[1]))

    def printed_bullet(self, run, hat, path=None):
        """Whether the take printed the hat's whole bullet, its lines together and in order."""
        want = role_bullet(hat, path)
        got = [line.rstrip() for line in run.stdout.splitlines()]
        return any(got[n:n + len(want)] == want for n in range(len(got) - len(want) + 1))

    def assert_bullet(self, run, hat, cause):
        """A take of `hat` printed that role's bullet and the label of no other role."""
        self.assertTrue(self.printed_bullet(run, hat), "%s: the take did not print the %s bullet: %r" % (cause, hat, run.stdout[:600]))
        others = [other for other in lease.HATS if other != hat and any(line.startswith(role_bullet(other)[0][:20]) for line in run.stdout.splitlines())]
        self.assertEqual(others, [], "%s: the take of %s printed another role's bullet" % (cause, hat))

    def assert_no_bullet(self, run, cause):
        labels = [line for line in run.stdout.splitlines() if line.startswith("- **")]
        self.assertEqual(labels, [], "%s: a role bullet printed: %r" % (cause, labels))

    def delegate_lines(self, run):
        """The lines a take printed that say delegate and are neither role lines nor a role bullet's lines."""
        bullets = {line for hat in lease.HATS for line in role_bullet(hat)}
        return [line for line in run.stdout.splitlines()
                if "delegat" in line.lower() and line.rstrip() not in bullets and line not in self.role_lines(run)]

    def delegate_first_text(self):
        """The delegate-first text hooks/lease.py holds. A missing or empty one fails here, by name."""
        text = getattr(lease, "DELEGATE_FIRST", None)
        self.assertTrue(isinstance(text, str) and text, "hooks/lease.py has no DELEGATE_FIRST text: %r" % (text,))
        return text

    def test_a_take_of_a_hat_that_is_taken_prints_the_role_text_and_brief_paths(self):
        self.need()
        run = self.command("take", NAME, "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "a take of a free hat did not exit 0: " + run.stdout + run.stderr)
        self.assertIn("lease %s: taken by %s" % (NAME, ALPHA), run.stdout, "control: the take did not read taken")
        self.assert_role_lines(run, NAME, "a taken take of the hat %s" % NAME)
        for hat in lease.HATS:
            with self.subTest(hat=hat):
                got = run if hat == NAME else self.command("take", hat, "--holder", ALPHA)
                self.assertIn("lease %s: taken by %s" % (hat, ALPHA), got.stdout, "control: the take did not read taken")
                self.assert_bullet(got, hat, "a taken take")

    def test_the_holders_own_take_of_a_hat_prints_the_role_text_and_brief_paths(self):
        self.need()
        self.assertEqual(self.command("take", NAME, "--holder", ALPHA).returncode, 0, "control: the first take did not exit 0")
        run = self.command("take", NAME, "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "the holder's own take did not exit 0: " + run.stdout + run.stderr)
        self.assertIn("lease %s: own by %s" % (NAME, ALPHA), run.stdout, "control: the holder's take did not read own")
        self.assert_role_lines(run, NAME, "the holder's own take of the hat %s" % NAME)
        self.assert_bullet(run, NAME, "the holder's own take")

    def test_a_take_of_a_hat_held_by_another_prints_no_role_lines(self):
        self.need()
        first = self.command("take", NAME, "--holder", ALPHA)
        self.assertEqual(first.returncode, 0, "control: the first take did not exit 0")
        self.assert_role_lines(first, NAME, "control: the holder's take of the hat %s prints the role lines" % NAME)
        run = self.command("take", NAME, "--holder", BETA)
        self.assertEqual(run.returncode, 1, "a take of a held hat by another did not exit 1: " + run.stdout + run.stderr)
        self.assertEqual(self.role_lines(run), [], "a refused take of a held hat printed role lines: %r" % run.stdout)
        self.assert_bullet(first, NAME, "control: the holder's take")
        self.assert_no_bullet(run, "a refused take of a held hat")

    def test_a_take_of_a_name_that_is_no_hat_prints_no_role_lines(self):
        self.need()
        run = self.command("take", "merge", "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "a take of a free name did not exit 0: " + run.stdout + run.stderr)
        self.assertIn("lease merge: taken by %s" % ALPHA, run.stdout, "control: the take did not read taken")
        self.assertEqual(self.role_lines(run), [], "a take of a name that is no hat printed role lines: %r" % run.stdout)
        self.assert_no_bullet(run, "a take of a name that is no hat")

    def test_a_take_of_the_coordinator_hat_prints_one_delegate_first_line(self):
        self.need()
        run = self.command("take", "coordinator", "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "a take of the free coordinator hat did not exit 0: " + run.stdout + run.stderr)
        self.assertIn("lease coordinator: taken by %s" % ALPHA, run.stdout, "control: the take did not read taken")
        self.assert_role_lines(run, "coordinator", "control: a take of the coordinator hat prints the role lines")
        lines = self.delegate_lines(run)
        self.assertEqual(len(lines), 1, "a take of the coordinator hat did not print one delegate-first line: %r" % run.stdout)
        line = lines[0].lower()
        self.assertIn("agent", line, "the delegate-first line does not name agents: %r" % lines[0])
        self.assertRegex(line, r"\breads\b", "the delegate-first line does not name reads: %r" % lines[0])
        self.assertIn("check", line, "the delegate-first line does not name checks: %r" % lines[0])
        self.assertIn(self.delegate_first_text(), lines[0], "the delegate-first line is not lease.DELEGATE_FIRST: %r" % lines[0])

    def test_a_take_of_the_triage_hat_prints_one_delegate_first_line(self):
        self.need()
        run = self.command("take", "triage", "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "a take of the free triage hat did not exit 0: " + run.stdout + run.stderr)
        self.assertIn("lease triage: taken by %s" % ALPHA, run.stdout, "control: the take of triage did not read taken")
        self.assertEqual(self.delegate_lines(run), [self.delegate_first_text()], "a take of the triage hat did not print one delegate-first line: %r" % run.stdout)

    def test_a_take_of_another_hat_prints_no_delegate_first_line(self):
        self.need()
        for hat in ("consultant",):
            with self.subTest(hat=hat):
                run = self.command("take", hat, "--holder", ALPHA)
                self.assertEqual(run.returncode, 0, "a take of the free hat %s did not exit 0: %s%s" % (hat, run.stdout, run.stderr))
                self.assertIn("lease %s: taken by %s" % (hat, ALPHA), run.stdout, "control: the take of %s did not read taken" % hat)
                self.assertEqual(len(self.role_lines(run)), 2, "control: a take of the hat %s did not print its role lines: %r" % (hat, run.stdout))
                self.assert_bullet(run, hat, "control: a bullet that may say delegate")
                self.assertNotIn(self.delegate_first_text(), run.stdout, "a take of the hat %s printed DELEGATE_FIRST" % hat)
                self.assertEqual(self.delegate_lines(run), [], "a take of the hat %s printed a delegate-first line: %r" % (hat, run.stdout))

    def test_an_own_retake_of_the_coordinator_hat_prints_one_delegate_first_line(self):
        self.need()
        self.assertEqual(self.command("take", "coordinator", "--holder", ALPHA).returncode, 0, "control: the first take of the coordinator hat did not exit 0")
        run = self.command("take", "coordinator", "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "the holder's own re-take of the coordinator hat did not exit 0: " + run.stdout + run.stderr)
        self.assertIn("lease coordinator: own by %s" % ALPHA, run.stdout, "control: the re-take did not read own")
        self.assertEqual(self.delegate_lines(run), [self.delegate_first_text()], "the holder's own re-take of the coordinator hat did not print one delegate-first line: %r" % run.stdout)

    def test_the_bullet_is_read_from_the_template_beside_lease_and_a_failed_read_prints_none(self):
        self.need()
        home = tempfile.mkdtemp(prefix="home-", dir=self.base)
        os.makedirs(os.path.join(home, "hooks"))
        shutil.copy(LEASE_CMD, os.path.join(home, "hooks", "lease.py"))  # the copy reads the template beside itself
        env = dict(os.environ, PYTHONPATH=HERE)  # its imports come from the real hooks folder
        templates = os.path.join(home, "skills", "project-ops", "templates")
        os.makedirs(templates)
        model = os.path.join(templates, "operating-model.md")
        head = b"# Operating model\n\n"
        fake = head + b"- **Triage.** Sentinel duty one.\n  Sentinel duty two.\n- **Lane.** Not this one.\n"

        def take(content):
            if content is None:
                os.remove(model)
            else:
                with open(model, "wb") as handle:
                    handle.write(content)
            return subprocess.run([sys.executable, os.path.join(home, "hooks", "lease.py"), "take", NAME, "--holder", ALPHA,
                                   "--repo-dir", self.repo], capture_output=True, text=True, timeout=60, env=env)

        run = take(fake)
        self.assertEqual(run.returncode, 0, "control: the take did not exit 0: " + run.stdout + run.stderr)
        self.assertTrue(self.printed_bullet(run, NAME, model),
                        "the take did not print the bullet of the template beside lease.py: %r" % run.stdout[:600])
        self.assertNotIn("Not this one", run.stdout, "the take printed past the end of its bullet")
        for cause, content in (("no bullet for the hat", head + b"- **Lane.** Not this one.\n"),
                               ("bytes that are not UTF-8", head + b"- **Triage.** \xff\xfe\n"),
                               ("no template file", None)):
            with self.subTest(cause=cause):
                run = take(content)
                self.assertEqual(run.returncode, 0, "a failed read of the role text failed the take: " + run.stdout + run.stderr)
                self.assertNotIn("Traceback", run.stderr, "a failed read of the role text crashed")
                self.assertIn("lease %s: own by %s" % (NAME, ALPHA), run.stdout, "the take did not report its result")
                self.assertEqual(len(self.role_lines(run)), 2, "the take dropped its two path lines: %r" % run.stdout)
                for text in ("Sentinel", "Not this one", "Standing session"):
                    self.assertNotIn(text, run.stdout, "a failed read printed text that is not this hat's bullet")
                self.assert_no_bullet(run, cause)

    def test_the_printed_bullet_adds_no_process_start_to_a_take(self):
        """The bullet starts no process. The one extra start of a take of a hat is the fetch of its tracking ref."""
        self.need()
        log = os.path.join(self.base, "starts.log")

        def starts(name):
            open(log, "w").close()
            run = subprocess.run([sys.executable, "-c", COUNT_STARTS, LEASE_CMD, "take", name, "--holder", ALPHA,
                                  "--repo-dir", self.repo], capture_output=True, text=True, timeout=60,
                                 env=dict(os.environ, LEASE_STARTS=log))
            self.assertIn("lease %s: taken by %s" % (name, ALPHA), run.stdout, "control: the take did not read taken: " + run.stderr)
            with open(log, encoding="utf-8") as handle:
                return run, len(handle.read().splitlines())

        _, plain = starts("merge")
        self.assertGreater(plain, 0, "control: the audit hook counted no process start")
        run, hat = starts(NAME)
        self.assert_bullet(run, NAME, "scope: the counted take prints the bullet")
        self.assertEqual(hat, plain + 1, "a take of a hat does not start exactly one process more (the ref fetch) than a take of no hat")

    def test_give_back_exits_0_for_the_holder_and_1_for_another(self):
        self.need()
        self.assertEqual(self.command("take", NAME, "--holder", ALPHA).returncode, 0, "control: the take did not exit 0")
        refused = self.command("give", NAME, "--holder", BETA)
        self.assertEqual(refused.returncode, 1, "a give back by a caller who is not the holder did not exit 1")
        self.assertIn("not-holder", refused.stdout + refused.stderr,
                      "the refused give back did not name the not-holder outcome")
        given = self.command("give", NAME, "--holder", ALPHA)
        self.assertEqual(given.returncode, 0, "the holder's give back did not exit 0: " + given.stdout + given.stderr)
        # A desktop session that another session's take recorded by its local_ id gives back with no --holder.
        other_local = "local_" + OTHER_UUID
        for name, holder in (("by-local", HOST_LOCAL_ID), ("by-other", other_local)):
            self.assertEqual(self.command("take", name, "--holder", holder).returncode, 0, "control: the take did not exit 0")
        self.put_record("lease %s\ntaken: 2026-11-24T00:00:00Z" % NAME)
        os.environ["CLAUDE_CODE_SESSION_ID"] = CLI_UUID
        with self.subTest("a caller with no local_ id and a record with no holder line"):
            run = self.command("give", "back", NAME)
            self.assertEqual(run.returncode, 1, "an empty id matched an empty holder: " + run.stdout + run.stderr)
        os.environ["CLAUDE_CODE_HOST_SESSION_ID"] = HOST_LOCAL_ID
        with self.subTest("another session's local_ id"):
            run = self.command("give", "back", "by-other")
            self.assertEqual(run.returncode, 1, "another local_ id gave the lease back: " + run.stdout + run.stderr)
        with self.subTest("an explicit --holder"):
            run = self.command("give", "back", "by-local", "--holder", CLI_UUID)
            self.assertEqual(run.returncode, 1, "an explicit --holder also matched the local_ id: " + run.stdout + run.stderr)
        with self.subTest("a take on the same lease"):
            run = self.command("take", "by-local")
            self.assertEqual(run.returncode, 1, "a take under the other id no longer reads held: " + run.stdout + run.stderr)
        run = self.command("give", "back", "by-local")
        self.assertEqual(run.returncode, 0, "the session recorded by its local_ id could not give its lease back: " + run.stdout + run.stderr)
        self.assertTrue(lease.read(self.repo, "origin", "by-local").released, "the give back did not release the record")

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

    def test_show_names_the_topic_of_a_taken_lease(self):
        self.need()
        self.put_record("lease %s\nholder: %s\ntopic: fix the guard" % (NAME, ALPHA))
        run = self.command("show", NAME)
        self.assertEqual(run.returncode, 0, "show did not exit 0: " + run.stdout + run.stderr)
        self.assertIn(ALPHA, run.stdout + run.stderr, "control: show did not name the holder of the planted record")
        self.assertIn("fix the guard", run.stdout + run.stderr, "show did not print the topic of the lease")
        self.assertNotIn(", local ", run.stdout, "show named a local id for a record with no local line")
        self.put_record("lease %s\nholder: %s\nlocal: %s" % (NAME, ALPHA, HOST_LOCAL_ID))
        sent = own_session.record_send_id(lease.read(self.repo, "origin", NAME).fields)
        self.assertEqual(sent, HOST_LOCAL_ID, "control: the planted record's send id is not its local line")
        self.assertIn(", local " + sent, self.command("show", NAME).stdout, "show did not print the local id of the lease")

    def test_a_take_by_the_holder_with_a_different_topic_exits_1_and_names_both_topics(self):
        self.need()
        self.need_topic_flag()
        first = self.command("take", NAME, "--holder", ALPHA, "--topic", "fix the guard")
        self.assertEqual(first.returncode, 0, "control: the first take with a topic did not exit 0: " + first.stdout + first.stderr)
        before = self.ref_sha()
        run = self.command("take", NAME, "--holder", ALPHA, "--topic", "write the docs")
        text = run.stdout + run.stderr
        self.assertEqual(run.returncode, 1, "a take by the holder with a different topic did not exit 1: " + text)
        self.assertIn("fix the guard", text, "the refusal did not name the recorded topic")
        self.assertIn("write the docs", text, "the refusal did not name the topic it was given")
        self.assertEqual(self.ref_sha(), before, "the refused take changed the record")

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
# Store: --repo-dir or --remote names a git remote. With neither named, a run that is not a no-op takes a cell in the default store, the
# GitStore over a local bare repo at ${CLAUDE_CONFIG_DIR:-~/.claude}/state/compile-queue.git. Log: $CLAUDE_CONFIG_DIR/state/
# compile-queue.log, one line per run: `t=<UTC> slot=<name> waited=<whole seconds> kind=<taken|takeover|unread|nested|skip|timeout|refused|stopped> exit=<code>`
# then `work=<label> cpu_s=<CPU seconds of CMD and its tree, or -> wall_s=<seconds CMD ran>`, and on Windows `cpu_src=<job|child|floor>`,
# and last `prog=<program>`: CMD's program name, or `-` when none can be named (at most 120 bytes).
# Env: COMPILE_SLOTS (a positive integer; the count is floored at 3 and never above the CPU count), COMPILE_SLOT_HELD (set by a run
# for its CMD), COMPILE_QUEUE_HOST (the host id the queue hashes; the test seam for a second host), COMPILE_QUEUE_CPUS (the CPU count
# the queue reads in place of os.cpu_count(); the test seam for a small count), CLAUDE_CODE_SESSION_ID, CLAUDE_CODE_REMOTE (cloud),
# CI and GITHUB_ACTIONS (true: a no-op). A no-op is uname -s not Darwin (off Windows), any of those three, or Windows with COMPILE_SLOTS
# unset: CMD runs at once, nothing is taken,
# the store stays empty, and the log gets one line with kind=skip. A run that must wait prints one stderr line starting `waiting:`
# when its wait starts. The queue is strict FIFO, except that a ticket holds back a free slot only while its run is live and waits:
# a ticket whose run holds a slot, or whose pid has ended, holds back nothing. Liveness of a holder: its pid is alive and its start time
# (git_reads._process_start_ms) is the one its record holds. Module hooks/compile_queue.py: slot_count(env, cpus) ->
# int, and main(argv) -> int, which reads the brake's disk floor through guard_load_brake.disk_floor().
# A simulator boot (`xcrun simctl boot`) or a test on an iOS Simulator destination exits 2 with one stderr line that names sim-test,
# unless COMPILE_QUEUE_FROM_SIM_TEST=1: bin/sim-test sets that marker on the queue run it starts, and no other caller does.
# The cases that pass --repo-dir and --remote are remote-only (drop them when the home is not the remote).
ROOT =os.path.dirname(HERE)
QUEUE_CMD = os.path.join(ROOT, "bin", "compile-queue")
QUEUE_MODULE = os.path.join(ROOT, "hooks", "compile_queue.py")
STAND_IN = None  # the __main__ block sets it from --stand-in PATH (a path from the repo root); the caller's environment is never read
QUEUE_MISSING = "hooks/compile_queue.py is missing: the compile queue does not exist yet"
COMPILE_VARS = cpu_wait.QUEUE_VARS + ("CLAUDE_CODE_SESSION_ID", "COMPILE_QUEUE_HOME")
HANG_S = 20  # a hang guard well above one case's run; each poll ends the moment its state holds, so no case waits on a clock
SLOT_WAIT_CAP_S = 60  # a hang guard for a run that waits behind a holder or one store poll (5 s): well above that
POLL_S = 0.05
NO_OP_ENVS = (("ci", {"CI": "true"}), ("actions", {"GITHUB_ACTIONS": "true"}), ("cloud", {"CLAUDE_CODE_REMOTE": "true"}))  # each one a no-op on a Mac
QUEUE_HOST = "host-fixture"  # COMPILE_QUEUE_HOST for a case that seeds a slot ref by name
OLD_MTIME = 946684800  # a fixed mtime far past any window the queue judges age by: no clock is read to set it
GC_EXPIRY = "2001-01-01"  # gc.pruneExpire for the gc case: a fixed date, so git's expiry is read with no clock of ours
MID_MTIME = 1009843200  # a fixed mtime after GC_EXPIRY, so git's gc keeps it; a day older than any run, so the one-day prune drops it
DEAD_START = "Thu Jan  1 00:00:00 1970"  # a start time no live process has: a dead pid's record, or a reused pid's
RUN_STARTS_BASE = 13  # git starts of one take and its give back, with no record read (hooks/compile_queue.py module docstring)
RUN_WAIT_S = 540  # the explicit wait the harness passes a queued run given no --wait (the queue has no default wait)
ITEM7_POLL_S = 5.0  # item 7 of the CPU queue's plan: a waiting run polls the store once per 5 s (pinned here, not read from the queue)
SIM_BOOT_SKIP = "the case's xcrun, xcodebuild and swift stand-ins are POSIX shell scripts (RAN_SHIM), so the case runs on POSIX only"
TERM_SKIP = "POSIX only: the command kills itself with TERM, which Windows reports as exit 15, not 143"
INT_SKIP = "POSIX only: a SIGINT sent with send_signal is not delivered on Windows, which has no console group here"
TREE_SKIP = "POSIX only: the case reads a grandchild's state with ps and ends a tree with signals, which Windows has no use for here"
# RAN_SHIM is a stand-in tool (xcrun, xcodebuild, swift): it leaves the file named by $RAN_MARK behind, so a case reads whether the command ran.
RAN_SHIM = '#!/bin/sh\ntouch "$RAN_MARK"\n'
# PY_LATCH is one run's command: it leaves `started` behind, writes `<label>-start` to the events file, holds until the latch file exists,
# writes `<label>-end`, then exits `code`, or kills itself with TERM. A Python command, so the case runs on Windows too.
PY_LATCH = ("import os, signal, sys, time\n"
            "label, started, latch, events, code = sys.argv[1:6]\n"
            "def note(text):\n"
            "    with open(events, 'a', encoding='utf-8') as handle:\n"
            "        handle.write(text + '\\n')\n"
            "open(started, 'w').close()\n"
            "note(label + '-start')\n"
            "end = time.monotonic() + 60\n"  # a hang guard for the latch, well above any case's wait
            "while not os.path.exists(latch) and time.monotonic() < end:\n"
            "    time.sleep(0.05)\n"
            "note(label + '-end')\n"
            "if code == 'TERM':\n"
            "    os.kill(os.getpid(), signal.SIGTERM)\n"
            "sys.exit(int(code))\n")
PY_TOUCH = "import sys\nopen(sys.argv[1], 'w').close()\n"
# PY_WRAP is a tree case's command: it starts the grandchild argv[2:] (a latch command), writes the grandchild's pid to argv[1] in one
# step (a reader never sees a part pid), then waits for it. A stop that ends only this wrapper leaves the grandchild running.
PY_WRAP = ("import os, subprocess, sys\n"
           "pid_file = sys.argv[1]\n"
           "grand = subprocess.Popen(sys.argv[2:])\n"
           "tmp = pid_file + '.tmp'\n"
           "with open(tmp, 'w', encoding='utf-8') as handle:\n"
           "    handle.write('%d\\n' % grand.pid)\n"
           "os.replace(tmp, pid_file)\n"
           "sys.exit(grand.wait())\n")
# TERM_IGNORED and TERM_DEFAULT put a command's TERM disposition in front of its code. A child inherits the disposition of its parent at
# its start, so each level sets its own, before it starts its child.
TERM_IGNORED = "import signal\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
TERM_DEFAULT = "import signal\nsignal.signal(signal.SIGTERM, signal.SIG_DFL)\n"
# PY_HOLD starts its child (argv[3:]), writes the child's pid to argv[1] in one step, then holds until the latch argv[2] exists (a hang
# guard for the hold, well above any case's wait). Unlike PY_WRAP it stays up after its child ends, so a tree's root outlives the child.
PY_HOLD = ("import os, subprocess, sys, time\n"
           "pid_file, latch = sys.argv[1:3]\n"
           "child = subprocess.Popen(sys.argv[3:])\n"
           "tmp = pid_file + '.tmp'\n"
           "with open(tmp, 'w', encoding='utf-8') as handle:\n"
           "    handle.write('%d\\n' % child.pid)\n"
           "os.replace(tmp, pid_file)\n"
           "end = time.monotonic() + 60\n"
           "while not os.path.exists(latch) and time.monotonic() < end:\n"
           "    time.sleep(0.05)\n")
# STOP_LANDED_BODY sends a real TERM to the run just after its Popen has started the child, before run_cmd keeps the child. The child
# starts ignoring TERM (an ignored signal survives exec), so only the KILL after KILL_GRACE_S ends it and its grandchild. The queue's
# subprocess is swapped for a stand-in whose Popen does this, once; the stand-in is put back before the stop is sent.
STOP_LANDED_BODY = ("import os, signal, subprocess\n"
                    "class _StopOnStart:\n"
                    "    def __getattr__(self, name):\n"
                    "        return getattr(subprocess, name)\n"
                    "    def Popen(self, *args, **kwargs):\n"
                    "        handler = signal.getsignal(signal.SIGTERM)\n"
                    "        signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                    "        try:\n"
                    "            proc = subprocess.Popen(*args, **kwargs)\n"
                    "        finally:\n"
                    "            signal.signal(signal.SIGTERM, handler)\n"
                    "        q.subprocess = subprocess\n"
                    "        tmp = os.environ['STOP_CHILD_FILE'] + '.tmp'\n"
                    "        with open(tmp, 'w', encoding='utf-8') as handle:\n"
                    "            handle.write('%d\\n' % proc.pid)\n"
                    "        os.replace(tmp, os.environ['STOP_CHILD_FILE'])\n"
                    "        os.kill(os.getpid(), signal.SIGTERM)\n"
                    "        return proc\n"
                    "q.subprocess = _StopOnStart()\n")
# LAUNCH runs one case's call in a child Python process: the queue module as q, argparse, the lease module (a case may patch it).
LAUNCH = ("import argparse, sys\n"
          "sys.path.insert(0, %(hooks)r)\n"
          "import compile_queue as q\n"
          "import lease\n"
          "%(body)s\n"
          "%(call)s\n")
# QUEUED_LAUNCH runs q.queued, the acquire path, in a child: the store the run names, its command and its wait. Every OS runs it.
QUEUED_LAUNCH = ("import argparse, sys\n"
                 "sys.path.insert(0, %(hooks)r)\n"
                 "import compile_queue as q\n"
                 "import lease\n"
                 "%(body)s\n"
                 "sys.exit(q.queued(argparse.Namespace(repo_dir=%(repo)r, remote=%(remote)r, work='compile'), %(cmd)r, %(wait)r))\n")
# MAIN_LAUNCH runs q.main, the command path (refusals, the no-op check, signals), in a child. spawn puts host_body(host) before its body.
MAIN_LAUNCH = ("import sys\n"
               "sys.path.insert(0, %(hooks)r)\n"
               "import compile_queue as q\n"
               "import lease\n"
               "%(body)s\n"
               "sys.exit(q.main(%(argv)r))\n")
# SUBCOMMAND is the git subcommand of a lease._git call: the first argument after any `-c key=value` pairs the store puts first.
SUBCOMMAND = ("def _subcommand(args):\n"
              "    skip = False\n"
              "    for arg in args:\n"
              "        if skip:\n"
              "            skip = False\n"
              "        elif arg == '-c':\n"
              "            skip = True\n"
              "        else:\n"
              "            return arg\n"
              "    return ''\n")
# REFUSED_PUSH_BODY refuses every push with a plain rejection, not a `cannot lock ref` (that one reads as unread, not refused).
REFUSED_PUSH_BODY = (SUBCOMMAND + "_real_git = lease._git\n"
                     "def _refuse(repo, args, *rest, **kwargs):\n"
                     "    if _subcommand(args) == 'push':\n"
                     "        return 1, '', 'fixture: push refused'\n"
                     "    return _real_git(repo, args, *rest, **kwargs)\n"
                     "lease._git = _refuse\n")
# CLOCK_BODY gives the queue a synthetic monotonic clock that moves only when the queue sleeps. A verdict that depends on the wait's
# elapsed time (the `waiting:` line before the deadline, `waited=`) then reads no real clock.
CLOCK_BODY = ("import time as _time\n"
              "_clock = [0.0]\n"
              "_time.monotonic = lambda: _clock[0]\n"
              "_time.sleep = lambda seconds: _clock.__setitem__(0, _clock[0] + seconds)\n")
# CLOCK_NOTE_BODY goes after CLOCK_BODY, with the events file's path (%r). Each fake sleep appends one `clock-<s>` event, so a case reads the
# fake second from the run's events (CompileCase.clock_at) and no case reads a real clock.
CLOCK_NOTE_BODY = ("_note_inner_sleep = _time.sleep\n"
                   "def _note_sleep(seconds):\n"
                   "    _note_inner_sleep(seconds)\n"
                   "    with open(%r, 'a', encoding='utf-8') as handle:\n"
                   "        handle.write('clock-%%d\\n' %% int(_clock[0]))\n"
                   "_time.sleep = _note_sleep\n")
# SCRIPTED_STORE_BODY runs one acquire() on a store whose takes are scripted: a take of a slot named by LOSE_N loses, and a live rival
# (this child's own pid) holds that cell after it, as a take another run won does. Each read, take, sleep and give back is logged in
# order. The call prints the events, then the grant or the timeout, as one JSON line. The prelude sets SLOTS, LOSE_N and WAIT_S first.
SCRIPTED_CELLS_BODY = r'''import json
import os
_events = []
_inner_sleep = _time.sleep
def _logged_sleep(seconds):
    _events.append(["sleep", seconds])
    _inner_sleep(seconds)
_time.sleep = _logged_sleep
HOST = "host-fixture"
LOSE = set(q.cell_name(HOST, str(n)) for n in LOSE_N)
_start = q.process_start(os.getpid())
_start = _start if isinstance(_start, str) else "fixture"
_rival = {"holder": "run-rival", "pid": os.getpid(), "start": _start, "at": "fixture", "seq": 1}
_me = {"holder": "run-me", "pid": os.getpid(), "start": _start, "at": "fixture"}


class _Store:
    poll_s = q.GitStore.poll_s

    def __init__(self, names):
        self.cells = dict.fromkeys(names)

    def read(self, host):
        _events.append(["read"])
        return {name: q.Cell(entry, name) for name, entry in self.cells.items()}

    def take(self, name, entry, token):
        won = name not in LOSE
        _events.append(["take", name, won])
        self.cells[name] = dict(entry) if won else dict(_rival)
        return won

    def give(self, name, holder):
        _events.append(["give", name])
        self.cells[name] = None

'''
# The acquire() run on that scripted store, after SCRIPTED_CELLS_BODY's _Store, HOST, _me and _rival.
SCRIPTED_STORE_BODY = SCRIPTED_CELLS_BODY + r'''
names = [q.cell_name(HOST, str(n)) for n in range(1, SLOTS + 1)]
names += [q.cell_name(HOST, "w%d" % k) for k in range(1, q.WAITER_CELLS + 1)]
out = {}
try:
    grant = q.acquire(_Store(names), HOST, SLOTS, _me, WAIT_S)
    out["grant"] = [grant.slot, grant.kind]
except q.Timeout as err:
    out["timeout"] = err.text
out["events"] = _events
print(json.dumps(out))
'''


def slot_name(host, n):
    """The slot ref name the queue reads for `host`: compile-<first 8 hex of sha256(host id)>-<n>. The queue's stub has no host_hash,
    so the name is written here, as hooks/compile_queue.py host_hash and cell_name give it."""
    return "compile-%s-%d" % (hashlib.sha256(host.encode("utf-8")).hexdigest()[:8], n)


def waiter_name(host, k):
    """The waiter cell a ticket is filed in: compile-<first 8 hex of sha256(host id)>-w<k>, as hooks/compile_queue.py cell_name gives it."""
    return "compile-%s-w%d" % (hashlib.sha256(host.encode("utf-8")).hexdigest()[:8], k)


def queue_path():
    """The queue command the subprocess cases run: the stand-in named by --stand-in, else bin/compile-queue."""
    return os.path.join(ROOT, STAND_IN) if STAND_IN else QUEUE_CMD


def module_path():
    """The queue module the in-process cases load: the stand-in named by --stand-in, else hooks/compile_queue.py."""
    return os.path.join(ROOT, STAND_IN) if STAND_IN else QUEUE_MODULE


def read_text(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def run_options(args):
    """The options of a run's command line, parsed as hooks/compile_queue.py parses them."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--repo-dir")
    parser.add_argument("--remote")
    parser.add_argument("--wait", type=float)
    parser.add_argument("--work", default="compile")
    return parser.parse_args(args)


def count_body(path):
    """A patch of lease._git that appends each git start's subcommand to `path`: the run's git starts, counted with no shim."""
    return SUBCOMMAND + ("_real_git = lease._git\n"
                         "def _counted(repo, args, *rest, **kwargs):\n"
                         "    with open(%r, 'a', encoding='utf-8') as handle:\n"
                         "        handle.write(_subcommand(args) + '\\n')\n"
                         "    return _real_git(repo, args, *rest, **kwargs)\n"
                         "lease._git = _counted\n") % (path,)


def git_starts(path):
    """The git subcommand of each start a count_body patch logged, in order."""
    return read_text(path).split()


def moving_body(bare):
    """A patch that moves every compile cell of `bare` to a fresh commit before each fetch or push, so no take lands on the sha it read."""
    return SUBCOMMAND + ("_real_git = lease._git\n"
            "_moves = [0]\n"
            "def _move(repo, args, *rest, **kwargs):\n"
            "    if _subcommand(args) in ('push', 'fetch'):\n"
            "        _moves[0] += 1\n"
            "        tree = _real_git(%(bare)r, ['mktree'], 30, input='')[1]\n"
            "        commit = _real_git(%(bare)r, ['-c', 'user.name=shim', '-c', 'user.email=shim@localhost', 'commit-tree', tree, '-m', 'moved ' + str(_moves[0])], 30)[1]\n"
            "        for ref in _real_git(%(bare)r, ['for-each-ref', '--format=%%(refname)', 'refs/heads/lease/compile-*'], 30)[1].split():\n"
            "            _real_git(%(bare)r, ['update-ref', ref, commit], 30)\n"
            "    return _real_git(repo, args, *rest, **kwargs)\n"
            "lease._git = _move\n") % {"bare": bare}


def host_body(host):
    """A body that makes the command path read `host` as its uname -s, with no shell shim. queue_off reads uname -s only off
    Windows, so its one call runs with on_windows false and the real platform back after it. The rest of the queue (the log's
    byte lock, the CPU meter) keeps the real platform, so a Windows child still runs the Windows arms it runs on."""
    return ("q.uname_s = lambda: %r\n"
            "_real_queue_off = q.queue_off\n"
            "def _queue_off_as_off_windows():\n"
            "    real = q.on_windows\n"
            "    q.on_windows = lambda: False\n"
            "    try:\n"
            "        return _real_queue_off()\n"
            "    finally:\n"
            "        q.on_windows = real\n"
            "q.queue_off = _queue_off_as_off_windows") % (host,)


def kill_quiet(pid):
    """Kill `pid` if it is still there: the cleanup of a child a case leaves running. SIGKILL where the OS has it."""
    try:
        os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))
    except OSError:
        pass


def alive(pid):
    """True while `pid` runs. A zombie has ended, so it reads False. Reads the process state with ps; sends no signal."""
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, encoding="utf-8", errors="replace").stdout.strip()
    return bool(state) and not state.startswith("Z")


class CompileCase(LeaseCase):
    """LeaseCase's bare remote and clone, plus the new store: the bare remote is the store, its own --repo-dir with remote `.`, and no
    clone is used by a queue run. Also a config folder for the queue's log and default store, latch files that hold a run's command, and an
    events file the commands write `<label>-start` and `<label>-end` to. The queue's own variables are stripped for each case, and
    the load per CPU is then pinned quiet: a queued run waits with no cap while the CPU is over the load brake's limit, so the host's
    real load would hold a case's run past the hang guard."""

    def setUp(self):
        super().setUp()
        for key in COMPILE_VARS:
            os.environ.pop(key, None)
        os.environ["COMPILE_QUEUE_LOAD_PER_CPU"] = "0.5"
        os.environ["COMPILE_QUEUE_MEMORY_CRITICAL"] = "0"  # nor the host's memory pressure
        self.latch_dir = os.path.join(self.base, "latchs")
        self.events = os.path.join(self.base, "events.txt")
        os.makedirs(self.latch_dir)
        os.environ["CLAUDE_CONFIG_DIR"] = os.path.join(self.base, "config")
        self.procs, self.latch_names = [], []
        self.addCleanup(self.drain)

    def need_queue(self):
        self.assertTrue(os.path.isfile(queue_path()), "bin/compile-queue is missing: the compile queue does not exist yet")

    def prepend_path(self, name, text):
        """Put a shim named `name` first on PATH for the queue's children. The patched environment restores PATH after the case."""
        folder = write_shim(tempfile.mkdtemp(dir=self.base), text, name)
        os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")

    def slots(self, n):
        """n slots: COMPILE_SLOTS=n, and COMPILE_QUEUE_CPUS=n, so the cap is n on any host (the floor of 3 cannot lift it above n CPUs)."""
        os.environ["COMPILE_QUEUE_CPUS"] = str(n)
        os.environ["COMPILE_SLOTS"] = str(n)

    def queue_env(self, **extra):
        """The queue's variables for a case: one slot, on a host whose id is fixed, so the cell's name is known."""
        env = {"COMPILE_QUEUE_HOST": QUEUE_HOST, "COMPILE_QUEUE_CPUS": "1", "COMPILE_SLOTS": "1"}
        env.update(extra)
        return env

    def queue_module(self):
        """The module the in-process cases call: the stand-in named by --stand-in, else hooks/compile_queue.py."""
        path = module_path()
        self.assertTrue(os.path.isfile(path), QUEUE_MISSING)
        spec = importlib.util.spec_from_file_location("compile_queue_under_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def bare_store(self):
        """The default store's path under this case's config folder: the local bare repo a run with no --repo-dir or --remote takes."""
        return os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "state", "compile-queue.git")

    def cell_refs(self):
        """The compile cell refs on this case's bare repo (the new store), sorted."""
        return git(self.remote, "for-each-ref", "--format=%(refname)", "refs/heads/lease/compile-*").stdout.split()

    def seed_record(self, name, message):
        """Write a record commit with `message` as the lease ref `name` on this case's bare repo, and return its sha. A fixture: no queue
        writes it that way."""
        tree = git(self.remote, "mktree", stdin="").stdout.strip()
        sha = git(self.remote, "commit-tree", tree, "-m", message).stdout.strip()
        git(self.remote, "update-ref", "refs/heads/lease/" + name, sha)
        return sha

    def held(self, name, pid, start, seq=1, holder="run-fixture"):
        """Seed cell `name` as held by `pid`, with the start text `start`: the record a take writes."""
        return self.seed_record(name, "lease %s\nholder: %s\npid: %d\nstart: %s\nat: fixture\nseq: %d" % (name, holder, pid, start, seq))

    def released(self, name):
        """Seed cell `name` as released: the record a give back writes (`expires: 0`)."""
        return self.seed_record(name, "lease %s\nexpires: 0" % name)

    def mark(self, name):
        return os.path.join(self.base, name + ".ran")

    def touch_cmd(self, name):
        """A command that leaves a file behind when it runs: the check that a command ran, or did not."""
        return self.py_touch_cmd(self.mark(name))

    def py_touch_cmd(self, path):
        """A Python command that leaves the file `path` behind when it runs: the check that a command ran."""
        return [sys.executable, "-c", PY_TOUCH, path]

    def ok_cmd(self):
        return [sys.executable, "-c", "pass"]

    def latch_path(self, label):
        return os.path.join(self.latch_dir, label)

    def started_path(self, label):
        """The file that latch_cmd(label) leaves behind when its command starts."""
        return os.path.join(self.base, label + ".started")

    def latch_cmd(self, label, code="0"):
        """A command that logs its start, holds until its latch opens, logs its end, then exits `code` (or kills itself with TERM)."""
        self.latch_names.append(label)
        return [sys.executable, "-c", PY_LATCH, label, self.started_path(label), self.latch_path(label), self.events, code]

    def open_latch(self, label):
        open(self.latch_path(label), "w").close()

    def spawn(self, label, args, cmd, env=None, body="", via="queued", host="Darwin", store=True, cwd=None, pipe=None):
        """Start one queued run as a child process, with its stdout and stderr in label.out and label.err. `args` are the run's own options
        (--wait, --repo-dir, --remote, --work). With `store` and no --repo-dir, the run takes this case's bare repo: the new store, its own
        --repo-dir with remote `.`. via='queued' runs q.queued (the acquire path, on every OS). via='main' runs q.main (the command path:
        refusals, the no-op check, signals), with `host` as the uname -s it reads. `pipe` is launch's."""
        args = list(args)
        if store and "--repo-dir" not in args:
            args += ["--repo-dir", self.remote, "--remote", "."]
        if via == "queued":
            opts = run_options(args)
            code = QUEUED_LAUNCH % {"hooks": HERE, "body": body, "repo": opts.repo_dir, "remote": opts.remote, "cmd": list(cmd),
                                    "wait": RUN_WAIT_S if opts.wait is None else opts.wait}
        else:
            code = MAIN_LAUNCH % {"hooks": HERE, "body": host_body(host) + "\n" + body, "argv": ["run", *args, "--", *cmd]}
        return self.launch(label, code, env, cwd, pipe)

    def launch(self, label, code, env=None, cwd=None, pipe=None):
        """Start `code` as `python -c` in a child, with its stdout and stderr in label.out and label.err, or both on the file
        descriptor `pipe` when given. Drained at cleanup."""
        out = open(os.path.join(self.base, label + ".out"), "w", encoding="utf-8")
        err = open(os.path.join(self.base, label + ".err"), "w", encoding="utf-8")
        try:
            proc = subprocess.Popen([sys.executable, "-c", code], stdout=out if pipe is None else pipe,
                                    stderr=err if pipe is None else pipe, stdin=subprocess.DEVNULL,
                                    env=dict(os.environ, **(env or {})), cwd=cwd)
        finally:
            out.close()
            err.close()
        proc.run_label = label
        self.procs.append(proc)
        return proc

    def text(self, label, kind="err"):
        return read_text(os.path.join(self.base, label + "." + kind))

    def events_list(self):
        return read_text(self.events).split()

    def clock_at(self):
        """The largest fake second a run's events name (`clock-<s>`, one per fake sleep), 0 when none is named yet."""
        seconds = [int(word[len("clock-"):]) for word in self.events_list() if word.startswith("clock-")]
        return max(seconds, default=0)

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
            label = getattr(proc, "run_label", None)
            tail = "" if label is None else self.text(label)[-2000:]  # long enough for the whole CPU wait line of the load brake
            self.fail("a run ran past the hang guard: label %s, stderr tail: %s" % (label or "unknown", tail or "(none read)"))

    def log_path(self):
        return os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "state", "compile-queue.log")

    def log_lines(self):
        return read_text(self.log_path()).splitlines()

    def last_fields(self):
        """The fields of the queue's last log line, as a dict."""
        lines = self.log_lines()
        self.assertTrue(lines, "the run wrote no compile-queue log line")
        return dict(part.split("=", 1) for part in lines[-1].split() if "=" in part)

    def drain(self):
        """Open every latch and end every run still going, so no command outlives its case."""
        for label in self.latch_names:
            self.open_latch(label)
        for proc in self.procs:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=HANG_S)

    def child(self, body, call, **env):
        """Run `call` in a child Python process, after `body`, with the queue's variables set from `env`. A case patches the queue in
        `body`, so no patch or cache outlives its child. -> the finished process."""
        code = LAUNCH % {"hooks": HERE, "body": body, "call": call}
        return subprocess.run([sys.executable, "-c", code], env=dict(os.environ, **env), stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)

    def queued_call(self, repo_dir, remote, cmd, wait_s=5):
        """The call that runs queued() with CMD on the store that --repo-dir and --remote name (both None: the default store)."""
        return "sys.exit(q.queued(argparse.Namespace(repo_dir=%r, remote=%r, work='lint'), %r, %r))" % (repo_dir, remote, cmd, wait_s)


class CompileSlotsTest(CompileCase):
    def wait_two_polls(self, counted, event, what):
        """Wait until the run whose git starts `counted` logs two more store polls (one ls-remote each), or `event` happens. The first poll
        counted after the call may be a take that began before it, so the second settles it. The hang guard is SLOT_WAIT_CAP_S."""
        polls = git_starts(counted).count("ls-remote")
        self.wait_until(lambda: git_starts(counted).count("ls-remote") >= polls + 2 or event in self.events_list(),
                        "%s: %s" % (what, self.events_list()), SLOT_WAIT_CAP_S)

    def ticket_fields(self, name):
        """The fields of the record a take wrote on waiter cell `name`, with seq as an int."""
        message = git(self.remote, "show", "-s", "--format=%B", "refs/heads/lease/" + name).stdout
        fields = dict(line.split(": ", 1) for line in message.splitlines() if ": " in line)
        fields["seq"] = int(fields["seq"])
        return fields

    def test_a_run_past_the_slots_waits_and_starts_only_after_a_slot_is_given_back(self):
        """COMPILE_SLOTS=2 and three runs. A and B start at once; C waits, and starts only after A's command has ended. Each run starts
        once the run before it holds its slot, so no two first takes race on the bare repo."""
        self.need_queue()
        self.slots(2)
        a = self.spawn("A", [], self.latch_cmd("A"))
        self.wait_for("A-start")
        b = self.spawn("B", [], self.latch_cmd("B"))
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
        """One slot held by H. Waiter W1 files its ticket, then waiter W2 files a later one. Once H has ended, the earlier waiter W1 takes
        the slot within two of its polls, and W2 starts only after W1 has given it back. A mutant that makes each waiter wait on every other
        live ticket leaves W1 waiting, so the case fails after two polls, not at the hang guard."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"), env=self.queue_env())
        self.wait_for("H-start")
        counted = os.path.join(self.base, "w1-git-starts.log")
        first = self.spawn("W1", ["--wait", "60"], self.latch_cmd("W1"), env=self.queue_env(), body=count_body(counted))
        self.wait_until(lambda: "waiting:" in self.text("W1"), "W1 never printed its waiting: line")
        second = self.spawn("W2", ["--wait", "60"], self.latch_cmd("W2"), env=self.queue_env())
        self.wait_until(lambda: "waiting:" in self.text("W2"), "W2 never printed its waiting: line")
        self.open_latch("H")
        self.assertEqual(self.finish(holder), 0, "H did not exit 0: " + self.text("H"))
        self.wait_two_polls(counted, "W1-start", "W1 never polled twice after the slot was free")
        self.assertIn("W1-start", self.events_list(),
                      "the earlier waiter W1 did not take the free slot in two polls: %s; W1 said %r; its git starts %s"
                      % (self.events_list(), self.text("W1"), git_starts(counted)))
        self.open_latch("W1")
        self.assertEqual(self.finish(first), 0, "W1 did not exit 0: " + self.text("W1"))
        self.wait_until(lambda: "W2-start" in self.events_list(), "W2 never took the slot W1 gave back", SLOT_WAIT_CAP_S)
        events = self.events_list()
        self.assertLess(events.index("W1-end"), events.index("W2-start"), "W2 started before W1 gave its slot back: %s" % events)
        self.open_latch("W2")
        self.assertEqual(self.finish(second), 0, "W2 did not exit 0: " + self.text("W2"))

    def test_the_queue_is_strict_fifo_a_seeded_earlier_ticket_holds_a_run_back_and_a_later_one_holds_nothing(self):
        """One slot held by H. Two live tickets are seeded on this process, with no waiter behind them: E in the first waiter cell, earlier
        than run R (seq 1), and L in the second, later than R (a seq no clock reads before the year 2255). R files its ticket in the third
        cell. Once H has ended, R does not start while E is live. Once E is released, R takes the slot within two polls although L is still
        live: a later ticket holds nothing back. Without the order, R takes the free slot on its first poll after H ends, and the first
        assertion fails. With `!=`, L holds R back, and the second assertion fails."""
        self.need_queue()
        self.slots(1)
        queue = self.queue_module()
        pid, start = os.getpid(), queue.start_time(os.getpid())
        later_seq = 9 * 10 ** 18
        holder = self.spawn("H", [], self.latch_cmd("H"), env=self.queue_env())
        self.wait_for("H-start")
        earlier, later = waiter_name(QUEUE_HOST, 1), waiter_name(QUEUE_HOST, 2)
        self.held(earlier, pid, start, seq=1, holder="run-earlier")
        self.held(later, pid, start, seq=later_seq, holder="run-later")
        self.assertTrue(queue.alive({"pid": pid, "start": start}), "fixture: the seeded live tickets do not read as live")
        counted = os.path.join(self.base, "r-git-starts.log")
        run = self.spawn("R", ["--wait", "60"], self.latch_cmd("R"), env=self.queue_env(), body=count_body(counted))
        self.wait_until(lambda: "waiting:" in self.text("R"), "R never printed its waiting: line")
        self.assertNotIn("no ticket free", self.text("R"),
                         "R filed no ticket, so the order has nothing to hold it by: %r" % self.text("R"))
        mine = self.ticket_fields(waiter_name(QUEUE_HOST, 3))
        self.assertTrue(1 < mine["seq"] < later_seq, "R's ticket is not between the seeded earlier and later tickets: %s" % mine)
        self.open_latch("H")
        self.assertEqual(self.finish(holder), 0, "H did not exit 0: " + self.text("H"))
        self.wait_two_polls(counted, "R-start", "R never polled twice after the slot was free")
        self.assertNotIn("R-start", self.events_list(),
                         "R took the slot ahead of the earlier live ticket: %s; R said %r; its git starts %s"
                         % (self.events_list(), self.text("R"), git_starts(counted)))
        self.released(earlier)
        self.wait_two_polls(counted, "R-start", "R never polled twice after the earlier ticket was released")
        self.assertIn("R-start", self.events_list(),
                      "R did not take the slot after the earlier ticket was released, with the later ticket still live: %s; R said %r; "
                      "its git starts %s" % (self.events_list(), self.text("R"), git_starts(counted)))
        self.open_latch("R")
        self.assertEqual(self.finish(run), 0, "R did not exit 0: " + self.text("R"))


class CompileWaitTest(CompileCase):
    def test_a_wait_past_wait_exits_1_names_each_holder_and_slot_and_never_runs_the_command(self):
        """Both slots held by live runs; C gives --wait 1 and gives up at fake second 1: not at the default wait, and not never. C exits
        1, its stderr names each holder's pid and each slot, and its command never runs."""
        self.need_queue()
        self.slots(2)
        quiet = {"COMPILE_QUEUE_LOAD_PER_CPU": "0.5", "COMPILE_QUEUE_PLATFORM": "darwin"}
        a = self.spawn("A", [], self.latch_cmd("A"), env=quiet)
        self.wait_for("A-start")
        b = self.spawn("B", [], self.latch_cmd("B"), env=quiet)
        self.wait_for("B-start")
        c = self.spawn("C", ["--wait", "1"], self.touch_cmd("C"), env=quiet, via="main", body=CLOCK_BODY + CLOCK_NOTE_BODY % self.events)
        rc = self.finish(c)
        err = self.text("C")
        self.assertEqual(rc, 1, "a wait past --wait did not exit 1: rc=%s %s" % (rc, err))
        self.assertEqual(self.clock_at(), 1, "an explicit --wait 1 gave up at fake second %d, not at 1: %s" % (self.clock_at(), err))
        self.assertFalse(os.path.exists(self.mark("C")), "the command ran while every slot was held")
        for holder in (a, b):
            self.assertIn(str(holder.pid), err, "stderr does not name the holder pid %d: %s" % (holder.pid, err))
        self.assertRegex(err, r"compile-\S+-1\b", "stderr does not name slot 1: " + err)
        self.assertRegex(err, r"compile-\S+-2\b", "stderr does not name slot 2: " + err)
        self.open_latch("A")
        self.open_latch("B")
        self.finish(a)
        self.finish(b)

    def test_a_queued_run_with_no_wait_is_still_waiting_at_fake_second_600_and_runs_once_its_slot_frees(self):
        """One slot held by live run A. Run C gives no --wait and COMPILE_QUEUE_WAIT_S is unset, so its wait is the default. The
        default is no cap (decision machine-load-brake): C is still waiting at fake second 600, past the old 540 s, and runs its
        command once A has given its slot back. The CPU is pinned quiet, so only the slot holds C."""
        self.need_queue()
        quiet = self.queue_env(COMPILE_QUEUE_LOAD_PER_CPU="0.5", COMPILE_QUEUE_PLATFORM="darwin")
        a = self.spawn("A", [], self.latch_cmd("A"), env=quiet)
        self.wait_for("A-start")
        c = self.spawn("C", [], self.touch_cmd("C"), env=quiet, via="main", body=CLOCK_BODY + CLOCK_NOTE_BODY % self.events)
        self.wait_until(lambda: "waiting:" in self.text("C"), "C never printed its waiting: line")
        self.wait_until(lambda: self.clock_at() >= 600 or c.poll() is not None,
                        "C neither reached fake second 600 nor ended", SLOT_WAIT_CAP_S)
        ended = c.poll()
        self.assertIsNone(ended, "the queued run with no --wait ended at fake second %d, exit %s, while its slot was still held: "
                                 "the default wait is capped" % (self.clock_at(), ended))
        self.assertFalse(os.path.exists(self.mark("C")), "the command ran while its slot was still held")
        self.open_latch("A")
        self.finish(a)
        rc = self.finish(c, SLOT_WAIT_CAP_S)
        self.assertEqual(rc, 0, "the queued run did not exit 0 once its slot freed: rc=%s %s" % (rc, self.text("C")))
        self.assertTrue(os.path.exists(self.mark("C")), "the command did not run once its slot freed")


class CompileLostTakeTest(CompileCase):
    def lost_takes_run(self, label, burst):
        """One queued run on the one slot whose first `burst` puts lose their race (slot takes and ticket takes alike): put returns None,
        and each loss is logged to a file. Each round of losses ends in one poll of the store. The put after the burst lands.
        -> (the run's return code, the losses served)."""
        lost = os.path.join(self.base, label + "-lost-takes.txt")
        body = ("_real_put = lease.put\n"
                "_lost = [0]\n"
                "def _lose_then_real_put(*args, **kwargs):\n"
                "    if _lost[0] < %d:\n"
                "        _lost[0] += 1\n"
                "        with open(%r, 'a', encoding='utf-8') as handle:\n"
                "            handle.write('lost\\n')\n"
                "        return None\n"
                "    return _real_put(*args, **kwargs)\n"
                "lease.put = _lose_then_real_put\n") % (burst, lost)
        run = self.spawn(label, [], self.touch_cmd(label), env=self.queue_env(), body=body)
        rc = self.finish(run, SLOT_WAIT_CAP_S)
        return rc, read_text(lost).splitlines()

    def test_a_burst_of_six_lost_takes_in_a_row_never_refuses_the_run(self):
        """Six takes lose their race in a row. The served count is read first, so a run that ends before any take cannot pass as a
        lost-take case. The run then takes the slot, runs its command and exits 0 with a grant that is not refused."""
        self.need_queue()
        self.slots(1)
        rc, served = self.lost_takes_run("L", 6)
        self.assertTrue(served, "the patch served no lost take: the run ended before its take (exit %s: %s)" % (rc, self.text("L").strip()))
        self.assertEqual(rc, 0, "a burst of six lost takes refused the run: exit %s: %s" % (rc, self.text("L").strip()))
        self.assertTrue(os.path.exists(self.mark("L")), "the run's command did not run after six lost takes")
        self.assertNotEqual(self.last_fields().get("kind"), "refused", "the run's grant is logged as refused after six lost takes")
        self.assertEqual(len(served), 6, "the patch served %d lost takes, want 6" % len(served))

    def test_a_burst_of_four_lost_takes_in_a_row_takes_the_slot_control(self):
        """Control: four takes in a row lose their race and the take after them lands. The run takes the slot and exits 0. It shows the
        lost-take patch reaches the queue's take on this head."""
        self.need_queue()
        self.slots(1)
        rc, served = self.lost_takes_run("C", 4)
        self.assertTrue(served, "the patch served no lost take: the run ended before its take (exit %s: %s)" % (rc, self.text("C").strip()))
        self.assertEqual(rc, 0, "four lost takes in a row refused the run: exit %s: %s" % (rc, self.text("C").strip()))
        self.assertTrue(os.path.exists(self.mark("C")), "the run's command did not run after four lost takes")
        self.assertEqual(len(served), 4, "the patch served %d lost takes, want 4" % len(served))

    def scripted_acquire(self, slots, lose, wait_s):
        """One acquire() on a scripted store, in a child on the synthetic clock: `slots` slot cells, and the slots numbered in `lose`
        lose their take. -> the child's result: `events` in order, then `grant` [slot, kind] or `timeout`."""
        self.need_queue()
        body = CLOCK_BODY + ("SLOTS = %d\nLOSE_N = %r\nWAIT_S = %r\n" % (slots, sorted(lose), float(wait_s))) + SCRIPTED_STORE_BODY
        proc = self.child(body, "")
        self.assertTrue(proc.stdout.strip(), "the scripted acquire printed no result: %s" % proc.stderr.strip()[-300:])
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def test_a_lost_take_on_the_first_free_cell_takes_the_second_from_the_same_read(self):
        """Two free slot cells, read once. The take of the first loses its race, so the run takes the second free cell from that same
        read: one read in all. A run that reads again after a lost take reads twice."""
        module = self.queue_module()
        result = self.scripted_acquire(slots=2, lose=[1], wait_s=60)
        self.assertIn("grant", result, "the run took no slot: %s" % result.get("timeout"))
        reads = [event for event in result["events"] if event[0] == "read"]
        self.assertEqual(len(reads), 1, "a lost take on the first free cell read the store again (%d reads in all), so the run did not "
                         "take the second free cell from the same read: %s" % (len(reads), result["events"]))
        self.assertEqual(result["grant"], [module.cell_name("host-fixture", "2"), "taken"],
                         "the run did not take the second free cell: %s" % result["grant"])

    def test_when_every_free_cell_of_a_read_is_lost_the_run_files_a_ticket_and_reads_again_after_one_poll(self):
        """One free slot cell, and its take loses. The run files its ticket in a waiter cell, then waits one poll of the store before its
        next read, as any waiter does. A run that backs off a random time and reads again at once fails here."""
        module = self.queue_module()
        slot = module.cell_name("host-fixture", "1")
        ticket = module.cell_name("host-fixture", "w1")
        result = self.scripted_acquire(slots=1, lose=[1], wait_s=12)
        events = result["events"]
        self.assertIn(["take", slot, False], events, "precondition: the slot's take never lost: %s" % events)
        after = events[events.index(["take", slot, False]) + 1:]
        self.assertEqual(after[:1], [["take", ticket, True]],
                         "after its lost take the run did not file its ticket first: next events %s" % after[:2])
        self.assertEqual(after[1:2], [["sleep", module.GitStore.poll_s]],
                         "after its ticket the run did not wait one poll before reading again: next events %s" % after[1:3])


# QUEUED_MEMORY_BODY runs q.queued() on the scripted store with critical memory pressure as `_critical` says, after CLOCK_BODY and
# SCRIPTED_CELLS_BODY (LOSE_N empty). HELD_UNTIL: the one slot reads held by the rival before that fake second. TICKET: the rival
# also holds an earlier waiter ticket. LIFTED: queued()'s own flag, a run the owner's grant lifted. The owner's grant is spent by
# the first ask and gone after it, as a one-time grant is. It prints the exit code, the fake second and the asks.
QUEUED_MEMORY_BODY = r'''import argparse, sys
import guard_load_brake
guard_load_brake.read_load_per_cpu = lambda: 0.5
guard_load_brake._read_memory_critical = lambda: CRITICAL
guard_load_brake._read_compressed_share = lambda: None
_asks = []
def _grant_once():
    _asks.append(_clock[0])
    return len(_asks) == 1
guard_load_brake._owner_lift = _grant_once
host = q.host_hash()
slot = q.cell_name(host, "1")
ticket = q.cell_name(host, "w1")


class _Held(_Store):
    def read(self, host):
        if HELD_UNTIL:
            self.cells[slot] = dict(_rival) if _clock[0] < HELD_UNTIL else None
        return _Store.read(self, host)


store = _Held([slot] + [q.cell_name(host, "w%d" % k) for k in range(1, q.WAITER_CELLS + 1)])
if TICKET:
    store.cells[ticket] = dict(_rival)
q.default_store = lambda: store
code = q.queued(argparse.Namespace(repo_dir=None, remote=None, work="compile"), CMD, WAIT_S, lifted=LIFTED)
print(json.dumps({"code": code, "clock": _clock[0], "asks": len(_asks)}))
'''


# GIT_LIFT_BODY runs two lifted runs on a real GitStore over the case's bare repo, at critical memory pressure. A rival holds the one
# slot, so the earlier run files its ticket unlifted; the owner's grant lifts it at its next ask. At its second sleep its ticket is
# read through a fresh GitStore, the slot is freed, and a later lifted run asks for it. The earlier run then goes on.
GIT_LIFT_BODY = r'''import json, os, sys, types
import guard_load_brake
_asks, _sleeps, out = [], [], {}
def _grant_at_second_ask():
    _asks.append(1)
    return len(_asks) > 1
guard_load_brake._owner_lift = _grant_at_second_ask
host = q.host_hash()
slot, ticket = q.cell_name(host, "1"), q.cell_name(host, "w1")
def fresh():
    return q.GitStore(REMOTE, ".")
def entry(holder):
    return {"holder": holder, "pid": os.getpid(), "start": q.start_time(os.getpid()), "at": "fixture"}
rival = fresh()
assert rival.take(slot, entry("run-rival"), None), "fixture: the rival took no slot"


class _Done(Exception):
    pass


def _sleep(seconds):
    _sleeps.append(1)
    if len(_sleeps) == 2:
        cell = fresh().read(host).get(ticket)
        out["ticket"] = cell.entry if cell else None
        rival.give(slot, "run-rival")
        try:
            out["later"] = q.acquire(fresh(), host, 1, entry("run-later"), 0, lifted=True).slot
        except q.Timeout:
            out["later"] = "waits"
    elif len(_sleeps) > 2:
        raise _Done


q.time = types.SimpleNamespace(monotonic=q.time.monotonic, time=q.time.time, time_ns=q.time.time_ns, sleep=_sleep)
try:
    out["earlier"] = q.acquire(fresh(), host, 1, entry("run-earlier"), 600).slot
except _Done:
    out["earlier"] = "waits"
out["slot"] = slot
print(json.dumps(out))
'''


class CompileMemoryTest(CompileCase):
    """The slot line holds at critical memory pressure (owner, 16:46 CST Dec 24 2026, "approved"; decision machine-load-brake).
    Each case runs in a child with the pressure read patched or stood in, so no case reads this Mac's memory or load. The cases
    use the synthetic clock and a scripted store, save the one that reads what GitStore keeps."""

    def queued_at_pressure(self, critical=True, held_until=0, ticket=False, lifted=False, wait_s=30):
        """One queued() run on one slot. -> (the child's result, whether its command ran)."""
        self.need_queue()
        head = ("SLOTS = 1\nLOSE_N = []\nWAIT_S = %r\nCRITICAL = %r\nHELD_UNTIL = %r\nTICKET = %r\nLIFTED = %r\nCMD = %r\n"
                % (float(wait_s), critical, held_until, ticket, lifted, self.touch_cmd("Q")))
        proc = self.child(CLOCK_BODY + head + SCRIPTED_CELLS_BODY + QUEUED_MEMORY_BODY, "",
                          COMPILE_QUEUE_LOAD_PER_CPU="", COMPILE_QUEUE_MEMORY_CRITICAL="", COMPILE_QUEUE_PLATFORM="darwin",
                          **self.queue_env())
        self.assertTrue(proc.stdout.strip(), "the queued run printed no result: %s" % proc.stderr.strip()[-600:])
        return json.loads(proc.stdout.strip().splitlines()[-1]), os.path.exists(self.mark("Q"))

    def test_the_first_run_in_line_takes_no_free_slot_while_pressure_is_critical_keeps_its_ticket_then_takes_it(self):
        module = self.queue_module()
        slot = module.cell_name("host-fixture", "1")
        ticket = module.cell_name("host-fixture", "w1")
        self.need_queue()
        body = CLOCK_BODY + ("SLOTS = 1\nLOSE_N = []\nWAIT_S = 600.0\nimport guard_load_brake\n"
                             "guard_load_brake._read_memory_critical = lambda: _clock[0] < 30\n"
                             "guard_load_brake._read_compressed_share = lambda: None\n") + SCRIPTED_STORE_BODY
        proc = self.child(body, "", COMPILE_QUEUE_MEMORY_CRITICAL="", COMPILE_QUEUE_LOAD_PER_CPU="")
        self.assertTrue(proc.stdout.strip(), "the scripted acquire printed no result: %s" % proc.stderr.strip()[-600:])
        result = json.loads(proc.stdout.strip().splitlines()[-1])
        events = result["events"]
        self.assertEqual(result.get("grant"), [slot, "taken"], "the run did not get the slot once the pressure cleared: %s" % result)
        before = events[:events.index(["take", slot, True])]
        slept = sum(event[1] for event in before if event[0] == "sleep")
        self.assertGreaterEqual(slept, 30, "the run took the free slot after %s fake seconds, while the pressure was critical until "
                                "30: %s" % (slept, events))
        self.assertIn(["take", ticket, True], before, "the held run filed no ticket, so it keeps no place in line: %s" % events)
        self.assertNotIn(["give", ticket], before, "the held run gave its ticket back while it waited: %s" % events)

    def test_a_free_slot_is_not_taken_while_compressed_memory_is_over_the_line_with_a_quiet_cpu(self):
        slot = self.queue_module().cell_name("host-fixture", "1")
        self.need_queue()
        body = CLOCK_BODY + ("SLOTS = 1\nLOSE_N = []\nWAIT_S = 600.0\nimport guard_load_brake\n"
                             "guard_load_brake.read_load_per_cpu = lambda: 0.5\n"
                             "guard_load_brake._read_memory_critical = lambda: False\n"
                             "guard_load_brake._read_compressed_share = lambda: 45.0 if _clock[0] < 30 else 39.9\n"
                             ) + SCRIPTED_STORE_BODY
        proc = self.child(body, "", COMPILE_QUEUE_MEMORY_CRITICAL="", COMPILE_QUEUE_LOAD_PER_CPU="")
        self.assertTrue(proc.stdout.strip(), "the scripted acquire printed no result: %s" % proc.stderr.strip()[-600:])
        result = json.loads(proc.stdout.strip().splitlines()[-1])
        events = result["events"]
        self.assertEqual(result.get("grant"), [slot, "taken"], "the run did not get the slot once the share fell: %s" % result)
        slept = sum(event[1] for event in events[:events.index(["take", slot, True])] if event[0] == "sleep")
        self.assertGreaterEqual(slept, 30, "the run took the free slot after %s fake seconds, while compressed memory was 45%% "
                                "until 30: %s" % (slept, events))

    def test_a_run_lifted_in_the_first_wait_still_takes_its_slot_more_than_ten_minutes_later(self):
        result, ran = self.queued_at_pressure(held_until=700, wait_s=1200)
        self.assertGreaterEqual(result["asks"], 1, "the run spent no grant in the first wait, so it did not hold at critical "
                                "pressure there: %s" % result)
        self.assertEqual((result["code"], ran), (0, True), "a run the owner's grant lifted did not run once its slot freed at fake "
                         "second 700, after the one-time grant had ended: %s" % result)

    def test_a_lifted_run_passes_an_earlier_run_that_memory_holds_when_a_slot_is_free(self):
        result, ran = self.queued_at_pressure(ticket=True, lifted=True)
        self.assertEqual((result["code"], ran), (0, True), "a lifted run stayed behind a run that critical memory holds, with a "
                         "free slot: %s" % result)

    def test_control_a_lifted_run_keeps_its_place_in_line_when_pressure_is_not_critical(self):
        result, ran = self.queued_at_pressure(critical=False, ticket=True, lifted=True)
        self.assertEqual((result["code"], ran), (1, False), "a lifted run passed an earlier waiter that nothing holds: %s" % result)

    def test_a_late_lift_is_kept_by_the_git_store_so_a_later_lifted_run_does_not_pass_the_earlier(self):
        self.need_queue()
        proc = self.child("REMOTE = %r\n" % self.remote + GIT_LIFT_BODY, "", COMPILE_QUEUE_MEMORY_CRITICAL="1", **self.queue_env())
        self.assertTrue(proc.stdout.strip(), "the two runs printed no result: %s" % proc.stderr.strip()[-600:])
        result = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual((result["ticket"] or {}).get("holder"), "run-earlier", "scope: the earlier run filed no ticket: %s" % result)
        self.assertEqual(result["ticket"].get("free"), 1, "a ticket marked as lifted did not read back as lifted from a fresh "
                         "GitStore: %s" % result)
        self.assertEqual(result["later"], "waits", "a later lifted run passed an earlier lifted one: %s" % result)
        self.assertEqual(result["earlier"], result["slot"], "control: the earlier lifted run did not take the freed slot: %s" % result)


# AGED_CLOCK_BODY gives a child's queue a synthetic clock that all processes of one case share: every clock read of the queue and of
# the brake counts from one fixed instant, at the fake second the child starts at (FAKE_AGE, the age of a start made at fake second
# 0). Only a sleep of theirs moves it, and each one logs `clock-<label>-<fake second>` to the events file (%r), so a case reads the
# fake second a command started at. Only their `time` is replaced: git and the lease reads keep the real clock.
AGED_CLOCK_BODY = ("import os, time as _time, types\n"
                   "import guard_load_brake\n"
                   "_real_sleep = _time.sleep\n"
                   "_clock = [float(os.environ['FAKE_AGE'])]\n"
                   "def _aged_sleep(seconds):\n"
                   "    _clock[0] += seconds\n"
                   "    with open(%r, 'a', encoding='utf-8') as handle:\n"
                   "        handle.write('clock-%%s-%%d\\n' %% (os.environ['FAKE_LABEL'], int(_clock[0])))\n"
                   "def _now():\n"
                   "    return 1800000000.0 + _clock[0]\n"
                   "_fake = types.SimpleNamespace(sleep=_aged_sleep, time=_now, monotonic=lambda: 1000000.0 + _clock[0],\n"
                   "    time_ns=lambda: int(_now() * 1e9), strftime=_time.strftime, strptime=_time.strptime,\n"
                   "    gmtime=lambda seconds=None: _time.gmtime(_now() if seconds is None else seconds))\n"
                   "q.time = guard_load_brake.time = _fake\n")
# FROZEN_BODY goes after AGED_CLOCK_BODY: a sleep passes real time and no fake time, so a held run stays held.
FROZEN_BODY = "_fake.sleep = lambda seconds: _real_sleep(0.05)\n"
LIFTED_BODY = ("_inner_queued = q.queued\n"
               "q.queued = lambda *args, **kwargs: _inner_queued(*args, lifted=True, **kwargs)\n")


class CompileStartHoldTest(CompileCase):
    """The queue holds the next build until the last build's load shows (owner, 16:52 CST Dec 30 2026, "a, Yes", card 1463;
    decision machine-load-brake). The last start holds until it is 60 s old while that build's process lives. Until it is 300 s old
    the larger of the 1-minute and 5-minute loads is judged. COMPILE_QUEUE_LOAD_PER_CPU stands in for the 5-minute load and
    COMPILE_QUEUE_NEW_LOAD_PER_CPU for the 1-minute load; both are read at each poll. Each run is a real queue run in its own
    child on the synthetic clock of AGED_CLOCK_BODY."""

    def env(self, label, age, **extra):
        env = self.queue_env(COMPILE_SLOTS="3", COMPILE_QUEUE_CPUS="3", COMPILE_QUEUE_PLATFORM="darwin",
                             COMPILE_QUEUE_LOAD_PER_CPU="0.5", COMPILE_QUEUE_NEW_LOAD_PER_CPU="0.5",
                             FAKE_AGE=str(age), FAKE_LABEL=label)
        env.update(extra)
        return env

    def run_at(self, label, age, args=(), cmd=None, body="", via="queued", **extra):
        """Start run `label` at fake second `age`. Its command ends at once, unless `cmd` is given."""
        if cmd is None:
            cmd = self.latch_cmd(label)
            self.open_latch(label)
        return self.spawn(label, list(args), cmd, env=self.env(label, age, **extra), via=via,
                          body=AGED_CLOCK_BODY % self.events + body)

    def building(self, label="A", cmd=None, **extra):
        """A build that started at fake second 0 and still runs."""
        proc = self.run_at(label, 0, cmd=cmd or self.latch_cmd(label), **extra)
        self.wait_for(label + "-start")
        return proc

    def started_at(self, proc, age):
        """The fake second the command of `proc` started at, once it has ended."""
        label = proc.run_label
        rc = self.finish(proc, SLOT_WAIT_CAP_S)
        self.assertEqual(rc, 0, "%s did not exit 0: %s" % (label, self.text(label)))
        events = self.events_list()
        self.assertIn(label + "-start", events, "%s never ran its command: %s" % (label, self.text(label)))
        prefix = "clock-%s-" % label
        seen = [int(word[len(prefix):]) for word in events[:events.index(label + "-start")] if word.startswith(prefix)]
        return max(seen, default=age)

    def assert_started_once_60_s_old(self, proc, what):
        second = self.started_at(proc, 10)
        self.assertTrue(60 <= second <= 60 + ITEM7_POLL_S, "%s started when the last start was %d s old, not at 60 s: %s"
                        % (what, second, self.text(proc.run_label)))

    def test_a_second_build_starts_only_after_the_first_is_60_s_old(self):
        self.building()
        self.assert_started_once_60_s_old(self.run_at("B", 10), "the second build, with a slot free,")

    def test_a_high_1_minute_load_holds_the_next_build_after_60_s(self):
        self.building()
        second = self.started_at(self.run_at("B", 70, COMPILE_QUEUE_NEW_LOAD_PER_CPU="6.0"), 70)
        self.assertTrue(300 <= second <= 300 + ITEM7_POLL_S, "with a 1-minute load of 6.0 per CPU and a 5-minute load of 0.5, the "
                        "next build started when the last start was %d s old, not at 300 s: %s" % (second, self.text("B")))
        self.assertIn("1-minute load 6.00", self.text("B"), "the wait line does not name the 1-minute load that held the run")

    def test_two_runs_with_two_free_slots_start_one_at_a_time(self):
        """B has read the store and is about to push its first take when A starts its build. B's read is then stale."""
        at_push, go = os.path.join(self.base, "b-at-push"), os.path.join(self.base, "b-go")
        race = ("_real_put, _puts = lease.put, []\n"
                "def _put_after_a(*args, **kwargs):\n"
                "    if not _puts:\n"
                "        _puts.append(1)\n"
                "        open(%r, 'w').close()\n"
                "        for _ in range(400):\n"
                "            if os.path.exists(%r):\n"
                "                break\n"
                "            _real_sleep(0.05)\n"
                "    return _real_put(*args, **kwargs)\n"
                "lease.put = _put_after_a\n") % (at_push, go)
        b = self.run_at("B", 0, body=race)
        self.wait_until(lambda: os.path.exists(at_push) or b.poll() is not None, "B never reached its first push")
        self.assertTrue(os.path.exists(at_push), "scope: B ended before any push: " + self.text("B"))
        self.building()
        open(go, "w").close()
        second = self.started_at(b, 0)
        self.assertGreaterEqual(second, 60, "two runs took two free slots and both started: B's build started when A's was %d s "
                                "old: %s" % (second, self.text("B")))

    def test_a_run_that_waited_for_a_slot_is_judged_again(self):
        """Both slots are held when B arrives. While B waits, the 1-minute load rises and a slot frees."""
        module = self.queue_module()
        two = {"COMPILE_SLOTS": "2", "COMPILE_QUEUE_CPUS": "2"}
        self.building(**two)
        rival = slot_name(QUEUE_HOST, 2)
        self.held(rival, os.getpid(), module.start_time(os.getpid()))
        freed = self.seed_record("fixture-released", "lease %s\nexpires: 0" % rival)
        rise = ("import subprocess as _subprocess\n"
                "_inner_aged = _fake.sleep\n"
                "def _rise_then_sleep(seconds):\n"
                "    if os.environ['COMPILE_QUEUE_NEW_LOAD_PER_CPU'] != '6.0':\n"
                "        os.environ['COMPILE_QUEUE_NEW_LOAD_PER_CPU'] = '6.0'\n"
                "        _subprocess.run(['git', '-C', %r, 'update-ref', 'refs/heads/lease/%s', '%s'], check=True)\n"
                "    _inner_aged(seconds)\n"
                "_fake.sleep = _rise_then_sleep\n") % (self.remote, rival, freed)
        second = self.started_at(self.run_at("B", 70, body=rise, **two), 70)
        self.assertGreaterEqual(second, 300, "a run that waited for a slot took it under a 1-minute load of 6.0 per CPU when the "
                                "last start was %d s old: %s" % (second, self.text("B")))

    def test_the_wait_line_names_the_build(self):
        module = self.queue_module()
        # A Python script, not a shell shim, so it starts on Windows too. Its name tells the build apart from B's command.
        script = os.path.join(self.base, "xcodebuild.py")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write(PY_LATCH)
        latch = self.latch_cmd("A")
        cmd = [latch[0], script] + latch[3:]  # latch[1:3] is `-c` and its code
        a = self.building(cmd=cmd)
        second = self.started_at(self.run_at("B", 10), 10)
        err = self.text("B")
        line = "waiting: the build %s (pid %d) started 10 s ago" % (module.prog_name(cmd), a.pid)
        self.assertIn(line, err, "the held run (started at %d s) did not name the build it waits for" % second)
        self.assertIn("override load-brake", err, "the wait line does not name the owner's override")
        self.assertNotIn("an earlier waiter", err, "a run held by the last start also said that an earlier waiter goes first")

    def test_a_timeout_names_the_build(self):
        a = self.building()
        b = self.run_at("B", 10, args=["--wait", "1"])
        rc = self.finish(b)
        self.assertEqual(rc, 1, "a held run past --wait 1 did not exit 1: rc=%s %s" % (rc, self.text("B")))
        timeout = [line for line in self.text("B").splitlines() if "no slot within" in line]
        self.assertTrue(timeout, "the run printed no timeout line: " + self.text("B"))
        self.assertIn("pid %d" % a.pid, timeout[0], "the timeout line does not name the build it waited for")

    def nested(self, label, age, cmd=None, slot=3, **extra):
        """The `compile-queue run` that sim-test's holder starts: slot `slot` held already, and the simulator marker."""
        return self.run_at(label, age, cmd=cmd, via="main", COMPILE_SLOT_HELD=slot_name(QUEUE_HOST, slot),
                           COMPILE_QUEUE_FROM_SIM_TEST="1", **extra)

    def test_a_nested_sim_build_counts_as_the_last_start(self):
        n = self.nested("N", 0, cmd=self.latch_cmd("N"))
        self.wait_for("N-start")
        self.assertIsNone(n.poll(), "scope: the nested run ended: " + self.text("N"))
        self.assert_started_once_60_s_old(self.run_at("B", 10), "a build after a nested simulator build")

    def test_a_nested_sim_build_waits_for_the_last_start(self):
        self.building()
        self.assert_started_once_60_s_old(self.nested("N", 10), "a nested simulator build")

    def test_the_outer_runs_start_does_not_hold_its_nested_sim_build(self):
        self.building()
        self.assert_not_held(self.nested("N", 10, slot=1), 10, "the last start is that of the run this build is nested in")

    def test_a_second_nested_sim_build_is_not_held_by_the_first_of_the_same_run(self):
        self.building()
        self.started_at(self.nested("N", 0, slot=1), 0)
        self.assert_not_held(self.nested("M", 70, slot=1, COMPILE_QUEUE_NEW_LOAD_PER_CPU="6.0"), 70,
                             "the last start and the load it raised are this run's own, from its first nested build")

    def test_control_a_nested_sim_build_of_another_run_is_held_by_that_start(self):
        module = self.queue_module()
        self.building()
        self.held(slot_name(QUEUE_HOST, 2), os.getpid(), module.start_time(os.getpid()))
        self.started_at(self.nested("N", 0, slot=1), 0)
        second = self.started_at(self.nested("M", 70, slot=2, COMPILE_QUEUE_NEW_LOAD_PER_CPU="6.0"), 70)
        self.assertGreaterEqual(second, 300, "a nested build of another run started under a 1-minute load of 6.0 per CPU when the "
                                "last start was %d s old: %s" % (second, self.text("M")))

    def test_a_lifted_run_passes_an_earlier_run_that_the_start_hold_stops(self):
        self.building()
        self.run_at("H", 10, body=FROZEN_BODY)
        ticket = "refs/heads/lease/" + waiter_name(QUEUE_HOST, 1)
        self.wait_until(lambda: "H-start" in self.events_list() or ticket in self.cell_refs(), "H neither waited nor ran")
        self.assertNotIn("H-start", self.events_list(), "scope: the start hold did not stop the earlier run: " + self.text("H"))
        c = self.run_at("C", 10, body=FROZEN_BODY + LIFTED_BODY)
        self.wait_until(lambda: "C-start" in self.events_list(), "a lifted run stayed behind a run that the start hold stops, with "
                        "slots free: " + self.text("C"), SLOT_WAIT_CAP_S)
        self.assertEqual(self.finish(c), 0, "C did not exit 0: " + self.text("C"))
        self.assertNotIn("H-start", self.events_list(), "the held run started too")

    def browser_cmd(self, label, name=None):
        """A latch command run from a script file that launches Chromium (in a function nothing calls, so no browser opens): the
        browser run of this class. The queue reads the file."""
        latch = self.latch_cmd(label)
        script = os.path.join(self.base, name or "shot_%s.py" % label)
        with open(script, "w", encoding="utf-8") as handle:
            handle.write(PY_LATCH + "\n\ndef _never(chromium):\n    chromium.launch()\n")
        return [latch[0], script] + latch[3:]  # latch[1:3] is `-c` and its code

    def browser(self, label, age, held=False, **extra):
        """Start a browser run through the command path at fake second `age`. It ends at once unless `held`."""
        cmd = self.browser_cmd(label)
        if not held:
            self.open_latch(label)
        return self.run_at(label, age, cmd=cmd, via="main", **extra)

    def test_a_browser_run_does_not_wait_for_the_last_build_start(self):
        self.building()
        self.assert_not_held(self.browser("B", 10), 10, "a browser run that is not a build or a test does not wait for the last start")

    def test_a_browser_run_records_no_start(self):
        a = self.browser("A", 0, held=True)
        self.wait_for("A-start")
        self.assertIsNone(a.poll(), "scope: the browser run ended: " + self.text("A"))
        self.assert_not_held(self.run_at("B", 10), 10, "a browser run records no build start")

    def test_a_browser_run_passes_a_build_that_only_the_start_hold_stops(self):
        self.building()
        self.run_at("H", 10, body=FROZEN_BODY)
        ticket = "refs/heads/lease/" + waiter_name(QUEUE_HOST, 1)
        self.wait_until(lambda: "H-start" in self.events_list() or ticket in self.cell_refs(), "H neither waited nor ran")
        self.assertNotIn("H-start", self.events_list(), "scope: the start hold did not stop the earlier build: " + self.text("H"))
        c = self.browser("C", 10, body=FROZEN_BODY)
        self.wait_until(lambda: "C-start" in self.events_list(), "a browser run stayed behind a build that only the start hold "
                        "stops, with slots free: " + self.text("C"), SLOT_WAIT_CAP_S)
        self.assertEqual(self.finish(c), 0, "C did not exit 0: " + self.text("C"))
        self.assertNotIn("H-start", self.events_list(), "the held build started too")

    def test_control_a_browser_run_still_waits_for_a_busy_cpu(self):
        run = self.browser("B", 10, held=False, body=FROZEN_BODY, COMPILE_QUEUE_LOAD_PER_CPU="6.0")
        self.wait_until(lambda: "the CPU is over" in self.text("B") or run.poll() is not None, "B neither waited nor ended")
        self.assertIsNone(run.poll(), "a browser run did not wait for the CPU: " + self.text("B"))
        self.assertNotIn("B-start", self.events_list(), "a browser run started on a busy CPU")

    def test_control_a_test_file_that_launches_a_browser_keeps_the_start_hold(self):
        self.building()
        cmd = self.browser_cmd("B", name="test_shot.py")
        self.open_latch("B")
        self.assert_started_once_60_s_old(self.run_at("B", 10, cmd=cmd, via="main"), "a browser test file")

    def test_a_third_browser_run_waits_while_a_build_takes_the_third_slot(self):
        """At most 2 live browser runs (owner row, value 2, hooks/limits.json); the queue has 3 slots."""
        for label in ("A", "B"):
            self.browser(label, 70 if label == "B" else 0, held=True)
            self.wait_for(label + "-start")
        c = self.browser("C", 400)
        third = "refs/heads/lease/" + waiter_name(QUEUE_HOST, 1)
        self.wait_until(lambda: "C-start" in self.events_list() or third in self.cell_refs(), "C neither waited nor ran")
        self.assertNotIn("C-start", self.events_list(), "a third browser run took a slot: " + self.text("C"))
        d = self.run_at("D", 500)
        self.assertEqual(self.finish(d, SLOT_WAIT_CAP_S), 0, "the build did not pass the waiting browser run: " + self.text("D"))
        self.assertIn("D-start", self.events_list(), "the build never ran: " + self.text("D"))
        self.assertNotIn("C-start", self.events_list(), "the third browser run started while two still ran")
        self.open_latch("A")
        self.assertEqual(self.finish(c, SLOT_WAIT_CAP_S), 0, "C did not run once a browser run ended: " + self.text("C"))

    def assert_not_held(self, proc, age, why):
        second = self.started_at(proc, age)
        self.assertEqual(second, age, "%s, yet the run waited until the last start was %d s old: %s"
                         % (why, second, self.text(proc.run_label)))

    def test_control_a_dead_build_holds_nobody(self):
        a = self.building()
        a.kill()
        a.wait(timeout=HANG_S)
        self.assert_not_held(self.run_at("B", 10), 10, "the last build's process is dead")

    @unittest.skipIf(os.name == "nt", "bin/sim-lease imports fcntl, which Windows lacks: no run waits for a simulator there")
    def test_control_a_run_that_waits_for_a_simulator_holds_nobody(self):
        a = self.building()
        loader = importlib.machinery.SourceFileLoader("sim_lease_for_case", os.path.join(ROOT, "bin", "sim-lease"))
        sim = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        with mock.patch.object(sys, "dont_write_bytecode", True):
            loader.exec_module(sim)
        # sim-test, a child of the queue run, is what waits in sim-lease's queue. The run's own command stands in for it.
        children = _nowindow.descendants(a.pid)
        self.assertTrue(children, "scope: the building run has no child process")
        waiter = {"pid": children[0], "start": sim.start_time(children[0]), "device": "pro", "session": ""}
        os.makedirs(sim.state_dir())
        with open(os.path.join(sim.state_dir(), "leases.json"), "w", encoding="utf-8") as handle:
            json.dump({"leases": [], "queue": [waiter]}, handle)
        self.assert_not_held(self.run_at("B", 10), 10, "the last start only waits for a simulator")

    def test_control_an_unread_1_minute_load_holds_nobody(self):
        self.building()
        self.assert_not_held(self.run_at("B", 10, COMPILE_QUEUE_NEW_LOAD_PER_CPU="unread"), 10, "the 1-minute load is unread")

    def test_control_an_unread_store_holds_nobody(self):
        self.building()
        unread = ("def _unread(*args, **kwargs):\n"
                  "    raise lease.Unknown('fixture: unread')\n"
                  "lease.listed = _unread\n")
        self.assert_not_held(self.run_at("B", 10, body=unread), 10, "the store is unread")

    def test_control_a_refused_start_push_holds_nobody(self):
        refuse = ("_real_put = lease.put\n"
                  "def _refuse_start(repo, remote, name, *args, **kwargs):\n"
                  "    if name.endswith('-start'):\n"
                  "        raise lease.Refused('fixture: push refused')\n"
                  "    return _real_put(repo, remote, name, *args, **kwargs)\n"
                  "lease.put = _refuse_start\n")
        self.assert_not_held(self.run_at("B", 10, body=refuse), 10, "the push of the start cell is refused")

    def test_control_a_run_that_loses_its_slot_is_not_held_by_its_own_start(self):
        lose = ("import re as _re\n"
                "_real_put, _lost = lease.put, []\n"
                "def _lose_first_slot(repo, remote, name, *args, **kwargs):\n"
                "    if not _lost and _re.search(r'-[0-9]+$', name):\n"
                "        _lost.append(1)\n"
                "        return None\n"
                "    return _real_put(repo, remote, name, *args, **kwargs)\n"
                "lease.put = _lose_first_slot\n")
        one = {"COMPILE_SLOTS": "1", "COMPILE_QUEUE_CPUS": "1"}
        second = self.started_at(self.run_at("B", 0, body=lose, **one), 0)
        self.assertLess(second, 60, "a run that lost its first slot take was held by its own start until %d s: %s"
                        % (second, self.text("B")))

    def test_control_a_lifted_run_is_not_held(self):
        self.building()
        self.assert_not_held(self.run_at("B", 10, body=LIFTED_BODY), 10, "the owner's override lifted the run")

    def test_control_linux_holds_no_start(self):
        self.building()
        self.assert_not_held(self.run_at("B", 10, COMPILE_QUEUE_PLATFORM="linux"), 10, "the platform is Linux")

    def test_control_a_start_over_300_s_old_is_judged_on_the_5_minute_load(self):
        self.building()
        self.assert_not_held(self.run_at("B", 301, COMPILE_QUEUE_NEW_LOAD_PER_CPU="6.0"), 301,
                             "the last start is over 300 s old and the 5-minute load is 0.5")


class CompileTakeoverTest(CompileCase):
    def test_a_dead_holder_on_this_host_is_taken_over_and_logged_as_takeover(self):
        """A holder is killed while its command runs: its pid is gone, its slot record stays. The next run with one slot takes the slot
        over, and the log says so."""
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
        """A reused pid: the holder's pid is alive, but its record holds another start time. Control first: with the start time the record
        holds, the live holder keeps the slot. Then the same pid with another start is taken over, and logged as a takeover."""
        self.need_queue()
        self.slots(1)
        queue = self.queue_module()
        live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
        self.addCleanup(kill_quiet, live.pid)
        env = self.queue_env()
        self.held(slot_name(QUEUE_HOST, 1), live.pid, queue.start_time(live.pid))
        control = self.spawn("K", ["--wait", "1"], self.touch_cmd("K"), env=env)
        self.assertEqual(self.finish(control), 1, "control: a live holder with its own start time kept no slot: " + self.text("K"))
        self.held(slot_name(QUEUE_HOST, 1), live.pid, DEAD_START)
        taker = self.spawn("D", ["--wait", "5"], self.touch_cmd("D"), env=env)
        rc = self.finish(taker)
        self.assertEqual(rc, 0, "a live holder with another start time was not taken over: rc=%s %s" % (rc, self.text("D")))
        self.assertTrue(os.path.exists(self.mark("D")), "the run that took the slot over did not run its command")
        self.assertIn("kind=takeover", "\n".join(self.log_lines()), "the takeover is not logged: %s" % self.log_lines())

    def test_an_unreadable_start_read_counts_the_holder_live_and_takes_no_slot_over(self):
        """The holder is this case's own pid, seeded with a start no live process has, so the start read alone decides it: a read that
        works says dead, and the slot goes to the run. The patch makes the read for that pid unreadable, and a marker file shows the read
        was made. The run waits out its one second on the synthetic clock, exits 1, runs no command and logs no takeover."""
        self.need_queue()
        self.slots(1)
        marker = os.path.join(self.base, "unreadable-read.txt")
        self.held(slot_name(QUEUE_HOST, 1), os.getpid(), DEAD_START)
        body = CLOCK_BODY + ("import git_reads\n"
                             "_real_start = git_reads._process_start_ms\n"
                             "def _unreadable_for_holder(pid):\n"
                             "    if pid == %d:\n"
                             "        open(%r, 'w').close()\n"
                             "        return git_reads.PROCESS_START_UNREADABLE\n"
                             "    return _real_start(pid)\n"
                             "git_reads._process_start_ms = _unreadable_for_holder\n") % (os.getpid(), marker)
        run = self.spawn("U", ["--wait", "1"], self.touch_cmd("U"), env=self.queue_env(), body=body)
        rc = self.finish(run)
        self.assertTrue(os.path.exists(marker), "the holder's start was never read (exit %s: %s)" % (rc, self.text("U").strip()))
        self.assertEqual(rc, 1, "an unreadable start read let the run take the live holder's slot: exit %s: %s" % (rc, self.text("U").strip()))
        self.assertFalse(os.path.exists(self.mark("U")), "the command ran in a slot whose holder is live")
        self.assertNotIn("kind=takeover", "\n".join(self.log_lines()), "the live holder's slot was taken over: %s" % self.log_lines())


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
        self.wait_for("A-start")
        b = self.spawn("B", [], self.latch_cmd("B"), env=same)
        self.wait_for("B-start")
        c = self.spawn("C", ["--wait", "1"], self.touch_cmd("C"), env=same)
        rc = self.finish(c)
        self.assertEqual(rc, 1, "a third run with one session id got a slot with two held: rc=%s %s" % (rc, self.text("C")))
        self.open_latch("A")
        self.open_latch("B")
        self.finish(a)
        self.finish(b)


class CompileNestedTest(CompileCase):
    def test_a_nested_run_takes_nothing_and_gives_nothing_back(self):
        """COMPILE_SLOT_HELD set: the run starts its command at once and takes no slot, and the held slot is still held afterwards. Run on
        the command path, and its log line must say kind=nested, so a run that skips for another reason fails here."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"))
        self.wait_for("H-start")
        nested = self.spawn("N", ["--wait", "0"], self.touch_cmd("N"), env={"COMPILE_SLOT_HELD": "1"}, via="main")
        rc = self.finish(nested)
        self.assertEqual(self.last_fields().get("kind"), "nested", "the nested run is not logged kind=nested: %s" % self.log_lines()[-1:])
        self.assertEqual(rc, 0, "a nested run did not run its command at once: rc=%s %s" % (rc, self.text("N")))
        self.assertTrue(os.path.exists(self.mark("N")), "the nested run did not run its command")
        after = self.spawn("C", ["--wait", "1"], self.touch_cmd("C"))
        rc = self.finish(after)
        self.assertEqual(rc, 1, "the held slot was free after a nested run: rc=%s %s" % (rc, self.text("C")))
        self.open_latch("H")
        self.finish(holder)


class CompileGiveBackTest(CompileCase):
    def tree_cmd(self, label):
        """The command of a tree case: PY_WRAP, whose child is the latch command, the grandchild. The grandchild writes `<label>-start`,
        holds until its latch opens, then writes `<label>-end`. Its pid is in grand_path(label)."""
        return [sys.executable, "-c", PY_WRAP, self.grand_path(label)] + self.latch_cmd(label)

    def grand_path(self, label):
        return os.path.join(self.base, label + ".grand")

    def grand_pid(self, label):
        """The pid of `label`'s grandchild, read from its pid file. The case's cleanup ends it if it still runs."""
        pid = int(read_text(self.grand_path(label)).split()[0])
        self.addCleanup(kill_quiet, pid)
        return pid

    def assert_grandchild_gone(self, label, cause):
        """The grandchild of `label`'s command has ended. See assert_latch_gone."""
        self.assert_latch_gone(label, self.grand_pid(label), cause)

    def assert_latch_gone(self, label, pid, cause):
        """The process `pid`, which runs latch_cmd(label) or its ignoring form, has ended. Its latch opens first: a process the run left
        running writes `<label>-end` as it sees the latch, and a process the stop ended never writes it. A zombie counts as ended."""
        self.open_latch(label)
        self.wait_until(lambda: label + "-end" in self.events_list() or not alive(pid),
                        "the process %d of %s neither ended nor ran on" % (pid, label))
        self.assertNotIn(label + "-end", self.events_list(), cause)

    def ignoring_latch_cmd(self, label):
        """latch_cmd(label) with TERM ignored, set before the latch starts: it ends on KILL or on its latch, never on TERM."""
        cmd = self.latch_cmd(label)
        cmd[2] = TERM_IGNORED + cmd[2]
        return cmd

    def orphan_tree_cmd(self, label):
        """The command of the orphan case: PY_HOLD with TERM ignored (the run's child), whose child is PY_WRAP with TERM at its default (the
        grandchild, which ends on TERM), whose child is ignoring_latch_cmd(label) (the orphan the grandchild leaves when it ends). The
        grandchild's pid is in `<label>.mid`, the orphan's in orphan_path(label)."""
        grandchild = [sys.executable, "-c", TERM_DEFAULT + PY_WRAP, self.orphan_path(label)] + self.ignoring_latch_cmd(label)
        return [sys.executable, "-c", TERM_IGNORED + PY_HOLD, os.path.join(self.base, label + ".mid"), self.latch_path(label)] + grandchild

    def orphan_path(self, label):
        return os.path.join(self.base, label + ".orphan")

    def give_back(self, label, code, signal_to_run=None, via="queued", tree=False):
        """Hold the one slot with a run whose command ends as `code` (or is signalled); check it is held, end it, and check the slot is free.
        `tree` makes the command tree_cmd(label): its grandchild must run before the signal (the scope check)."""
        self.need_queue()
        self.slots(1)
        command = self.tree_cmd(label) if tree else self.latch_cmd(label, code)
        holder = self.spawn(label, [], command, via=via)
        self.wait_for(label + "-start")
        if tree:
            self.wait_until(lambda: os.path.exists(self.grand_path(label)), "the command never started its grandchild")
            self.assertTrue(alive(self.grand_pid(label)), "scope: the command's grandchild is not running before the stop")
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

    @unittest.skipIf(os.name == "nt", TERM_SKIP)
    def test_a_command_killed_by_term_gives_the_slot_back_and_the_run_exits_128_plus_15(self):
        self.assertEqual(self.give_back("T", "TERM"), 143, "the run did not exit 143 for a command killed by TERM")

    @unittest.skipIf(os.name == "nt", INT_SKIP)
    def test_an_interrupt_to_the_run_gives_the_slot_back_and_the_run_exits_nonzero(self):
        """An INT, then a TERM, to the run: each gives the slot back, the run exits nonzero, and the command's grandchild has ended. The run
        TERMs its child whatever signal reached it (`_on_signal`), so the grandchild runs on unless the stop ends the whole tree."""
        for sig, label in ((signal.SIGINT, "I"), (signal.SIGTERM, "T")):
            name = signal.Signals(sig).name
            with self.subTest(signal=name):
                code = self.give_back(label, "0", signal_to_run=sig, via="main", tree=True)
                self.assertNotEqual(code, 0, "the run exited 0 after %s" % name)
                self.assert_grandchild_gone(label, "the run took %s and ended its child, but the child's grandchild ran on" % name)

    @unittest.skipIf(os.name == "nt", TREE_SKIP)
    def test_a_stop_landing_as_the_child_starts_leaves_the_grandchild_to_the_kill_after_the_grace(self):
        """The grant-to-start window: a real TERM lands in the run after Popen has started its child and before run_cmd keeps the child
        (STOP_LANDED_BODY sends it). The child and its grandchild ignore TERM, so the run must keep the child and end it with TERM and the
        KILL after KILL_GRACE_S, which must reach the grandchild too (the same pids the TERM reached). A run that ends at the stop leaves
        the started child running."""
        self.need_queue()
        self.slots(1)
        child_file = os.path.join(self.base, "S.child")
        holder = self.spawn("S", [], self.tree_cmd("S"), via="main", body=STOP_LANDED_BODY, env={"STOP_CHILD_FILE": child_file})
        self.wait_until(lambda: os.path.exists(child_file), "the run never started its child")
        child = int(read_text(child_file).split()[0])
        self.addCleanup(kill_quiet, child)
        self.wait_for("S-start")
        self.assertTrue(alive(child), "scope: the child the stop landed on is not running before the run ends")
        rc = self.finish(holder)
        self.assertFalse(alive(child), "the run ended while the child it started ran on: the stop that landed as the child started did not end it")
        self.assertEqual(rc, 143, "control: the run did not end 143 after its stop: rc=%s %s" % (rc, self.text("S")))
        self.assert_grandchild_gone("S", "the KILL after the grace reached the child but not its grandchild, which ran on")

    @unittest.skipIf(os.name == "nt", TREE_SKIP)
    def test_the_kill_after_the_grace_reaches_an_orphan_the_term_left_running(self):
        """A TERM to the run reaches a tree of three: the run's child ignores TERM, its grandchild ends on TERM and so orphans its own
        child, the orphan, which ignores TERM. The KILL after the grace must reach the orphan, which the child's tree no longer holds, so
        only the pids the TERM reached (`_child['reached']`) can name it."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn("O", [], self.orphan_tree_cmd("O"), via="main")
        self.wait_for("O-start")
        self.assertIsNone(holder.poll(), "scope: the run ended before its tree was up")
        mid, orphan_file = os.path.join(self.base, "O.mid"), self.orphan_path("O")
        self.wait_until(lambda: os.path.exists(mid) and os.path.exists(orphan_file), "the tree never wrote its pids")
        grandchild = int(read_text(mid).split()[0])
        orphan = int(read_text(orphan_file).split()[0])
        self.addCleanup(kill_quiet, orphan)
        holder.send_signal(signal.SIGTERM)
        self.wait_until(lambda: not alive(grandchild), "the TERM did not end the grandchild")
        self.assertTrue(alive(orphan), "scope: the orphan ended on the TERM, so only the KILL after the grace could have been tested")
        self.assertIsNone(holder.poll(), "scope: the run ended on the TERM, before the KILL after the grace")
        rc = self.finish(holder)
        self.assertEqual(rc, 143, "control: the run did not end 143 after its stop: rc=%s %s" % (rc, self.text("O")))
        self.assert_latch_gone("O", orphan, "the KILL after the grace did not reach the orphan the TERM left running")


class CompileSlotCountTest(CompileCase):
    """The slot count is a pure function of the environment and the CPU count: no store is read here."""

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


class CompileDiskTest(CompileCase):
    """The brake's disk floor is read through guard_load_brake.disk_floor(), which reads the home drive through
    guard_load_brake._read_disk. Each case runs the command path (q.main) in a child, with that one read patched: the home drive
    (path None) carries the case's reading and the temp drive reads healthy, so the full-disk refusal is probed in a process of its own."""

    def run_main(self, reading, args, cmd):
        body = host_body("Darwin") + (
            "\nimport guard_load_brake"
            "\nguard_load_brake._read_disk = lambda path=None: %r if path is None else (400.0, 500.0)"
        ) % ((reading["disk_free_gb"], reading["disk_total_gb"]),)
        return self.child(body, "sys.exit(q.main(%r))" % (["run", *args, "--", *cmd],), **self.queue_env())

    def test_a_full_disk_refuses_and_the_command_does_not_run(self):
        full = {"memory_pct": 10.0, "disk_free_gb": 0.5, "disk_total_gb": 500.0}
        done = self.run_main(full, ["--repo-dir", self.remote, "--remote", ".", "--wait", "0"], self.touch_cmd("F"))
        self.assertNotEqual(done.returncode, 0, "a run on a full disk was granted: " + done.stderr)
        self.assertFalse(os.path.exists(self.mark("F")), "the command ran on a full disk")
        self.assertIn("disk", done.stderr, "the refusal does not name the disk: " + done.stderr)

    def test_a_healthy_disk_grants_and_the_command_runs(self):
        healthy = {"memory_pct": 10.0, "disk_free_gb": 400.0, "disk_total_gb": 500.0}
        done = self.run_main(healthy, ["--repo-dir", self.remote, "--remote", ".", "--wait", "0"], self.touch_cmd("G"))
        self.assertEqual(done.returncode, 0, "control: a healthy disk was refused: " + done.stderr)
        self.assertTrue(os.path.exists(self.mark("G")), "control: the command did not run on a healthy disk")

    def test_a_full_disk_refuses_on_the_unread_grant_path_too(self):
        """Remote-only: a bad remote is the unread grant, and a full disk still refuses before that grant."""
        full = {"memory_pct": 10.0, "disk_free_gb": 0.5, "disk_total_gb": 500.0}
        missing = os.path.join(self.base, "no-such.git")
        done = self.run_main(full, ["--repo-dir", self.remote, "--remote", missing, "--wait", "0"], self.touch_cmd("U"))
        self.assertNotEqual(done.returncode, 0, "a full disk was granted on the unread path: " + done.stderr)
        self.assertFalse(os.path.exists(self.mark("U")), "the command ran on a full disk on the unread path")


# The bodies below stand in, inside the queue's process, for what a busy runner can starve: the child's CPU and the time it needs to
# print. bin/verdict's check still judges; only what it reads is supplied. STAND_IN_BODY replaces what load_verdict gives the queue.
STAND_IN_BODY = ("import os, time\n"
                 "_load = q._nowindow.load_verdict\n"
                 "_looks = [0]\n"
                 "def _sample(proc, cpu):\n"
                 "    pid = str(proc.pid)\n"
                 "    return {pid: [pid, '1', 'R', '0:00']}, {pid: cpu}\n"
                 "%s"
                 "def _stand_in():\n"
                 "    verdict = _load()\n"
                 "    _patch(verdict)\n"
                 "    return verdict\n"
                 "q._nowindow.load_verdict = _stand_in\n")
# Each CPU sample reads one second more than the last. The third one, after the first comparison, opens the child's latch.
CPU_ADVANCES_BODY = STAND_IN_BODY % ("def _patch(verdict):\n"
                                     "    def sample(proc):\n"
                                     "        _looks[0] += 1\n"
                                     "        with open(%(looks)r, 'w') as handle:\n"
                                     "            handle.write(str(_looks[0]))\n"
                                     "        if _looks[0] == 3:\n"
                                     "            open(%(latch)r, 'w').close()\n"
                                     "        return _sample(proc, float(_looks[0]))\n"
                                     "    verdict.hang_sample = sample\n")
# The CPU reads flat, so only output can keep the child. Each of the first five looks asks the child for a line and waits for it
# (at most 30 s) before the real check reads the output. The sixth opens the latch and judges nothing.
LINE_PER_LOOK_BODY = STAND_IN_BODY % ("def _patch(verdict):\n"
                                      "    real = verdict.hang_check\n"
                                      "    def check(proc, out, state, hang, now):\n"
                                      "        _looks[0] += 1\n"
                                      "        if _looks[0] > 5:\n"
                                      "            open(%(latch)r, 'w').close()\n"
                                      "            return None\n"
                                      "        size, end = os.fstat(out.fileno()).st_size, time.monotonic() + 30\n"
                                      "        with open(%(asked)r, 'w') as handle:\n"
                                      "            handle.write('x' * _looks[0])\n"
                                      "        while os.fstat(out.fileno()).st_size == size and time.monotonic() < end:\n"
                                      "            time.sleep(0.02)\n"
                                      "        return real(proc, out, state, hang, now)\n"
                                      "    verdict.hang_check = check\n"
                                      "    verdict.hang_sample = lambda proc: _sample(proc, 0.0)\n")


class CompileHangTest(CompileCase):
    """A queued child runs under the hang stop of hooks/_nowindow.py run_until_hang: no output and no CPU for the window ends its tree.
    The window is VERDICT_HANG_SECONDS (1 s here; the default is HANG_SECONDS_DEFAULT, and 0 is off). A child_cmd child writes its pid
    to label.pid, and one that runs to its end writes label.end, so a stop shows as no label.end and a dead pid. The computing case runs
    latch_cmd, which writes neither: its end is the `C-end` event."""
    WINDOW_S = 1
    LONG_S = 8  # past the stop (about 2 N s) and under the hang guard HANG_S

    def child_cmd(self, label, body):
        """A Python command that writes its pid to label.pid, runs `body`, then writes label.end."""
        code = ("import os, sys, time\n"
                "open(%r, 'w').write(str(os.getpid()))\n%s\nopen(%r, 'w').write('x')\n"
                % (os.path.join(self.base, label + ".pid"), body, os.path.join(self.base, label + ".end")))
        return [sys.executable, "-c", code]

    def end_mark(self, label):
        return os.path.exists(os.path.join(self.base, label + ".end"))

    def run_child(self, label, body, window, patch=""):
        self.need_queue()
        self.slots(1)
        env = {} if window is None else {"VERDICT_HANG_SECONDS": str(window)}
        return self.finish(self.spawn(label, [], self.child_cmd(label, body), env=env, via="main", body=patch))

    def test_a_silent_child_is_stopped_with_a_hang_line_and_gives_the_slot_back(self):
        rc = self.run_child("S", "time.sleep(%d)" % self.LONG_S, self.WINDOW_S)
        shown = self.text("S") + self.text("S", "out")
        self.assertFalse(self.end_mark("S"), "scope: the silent child ran to its end, so no hang stop ended it")
        self.assertNotEqual(rc, 0, "a silent child was not stopped: the run exited 0")
        hang = [line for line in shown.splitlines() if line.startswith("HANG ")]
        self.assertEqual(len(hang), 1, "want one HANG line, got %s in: %s" % (hang, shown))
        pid = int(read_text(os.path.join(self.base, "S.pid")))
        self.assertFalse(alive(pid), "the stopped child is still running")
        after = self.spawn("S-after", ["--wait", "1"], self.touch_cmd("S-after"))
        self.assertEqual(self.finish(after), 0, "the slot was not given back after the hang stop: " + self.text("S-after"))

    def test_a_run_whose_own_tree_goes_during_the_wait_keeps_its_hang_stop(self):
        """An install removes the live folder this queue runs from while the run waits (merge/install_from_main.sh prune_trees). The
        window and the check are then gone from the disk, and the run still stops its silent child."""
        self.need_queue()
        self.slots(1)
        tree = os.path.join(self.base, "live")
        for folder, names in (("hooks", ("*.py", "*.json")), ("bin", ("verdict",))):
            os.makedirs(os.path.join(tree, folder))
            for name in names:
                for path in glob.glob(os.path.join(ROOT, folder, name)):
                    shutil.copy(path, os.path.join(tree, folder))
        body = (host_body("Darwin") + "\nimport os, shutil\n_wait = q.wait_for_cpu\n"
                "def _gone(wait_s):\n"
                "    left = _wait(wait_s)\n"
                "    shutil.rmtree(%r)\n"
                "    return left\n"
                "q.wait_for_cpu = _gone\n" % tree)
        argv = ["run", "--repo-dir", self.remote, "--remote", ".", "--", *self.child_cmd("G", "time.sleep(%d)" % self.LONG_S)]
        code = MAIN_LAUNCH % {"hooks": os.path.join(tree, "hooks"), "body": body, "argv": argv}
        rc = self.finish(self.launch("G", code, {"VERDICT_HANG_SECONDS": str(self.WINDOW_S)}))
        self.assertFalse(os.path.exists(tree), "scope: the tree was still there after the wait: " + self.text("G"))
        self.assertTrue(self.text("G", "pid"), "scope: the child never started: " + self.text("G"))
        self.assertFalse(self.end_mark("G"), "the run lost its hang stop with its tree: " + self.text("G"))
        self.assertNotEqual(rc, 0, "a silent child was not stopped: the run exited 0")

    def test_a_child_that_prints_is_not_stopped(self):
        asked, latch = os.path.join(self.base, "P.asked"), self.latch_path("P")
        child = ("seen, end = '', time.monotonic() + 60\n"
                 "while not os.path.exists(%r) and time.monotonic() < end:\n"
                 "    want = open(%r).read() if os.path.exists(%r) else ''\n"
                 "    if len(want) > len(seen):\n"
                 "        seen = want\n"
                 "        print('tick', seen, flush=True)\n"
                 "    time.sleep(0.02)") % (latch, asked, asked)
        rc = self.run_child("P", child, self.WINDOW_S, patch=LINE_PER_LOOK_BODY % {"latch": latch, "asked": asked})
        self.assertTrue(os.path.exists(asked), "scope: the hang stop never looked at the run, so it judged nothing")
        self.assertEqual(rc, 0, "a child that prints was stopped: rc=%s %s" % (rc, self.text("P")))
        self.assertTrue(self.end_mark("P"), "the printing child did not run to its end")
        self.assertIn("tick xxxxx", self.text("P", "out"), "the child's output did not reach the run's stdout")

    @unittest.skipIf(os.name == "nt", "a non-blocking pipe is set with fcntl, a POSIX call")
    def test_a_non_blocking_pipe_read_slowly_gets_every_byte(self):
        """A parent may hand the run a pipe set non-blocking, as node does with 2>&1. A full pipe then makes a write fail with
        EAGAIN, which is no sign that the reader is gone. The reader starts once the pipe is full and the child has ended."""
        import fcntl
        self.need_queue()
        self.slots(1)
        body = "for i in range(40000):\n    print('~' * 100)\nprint('END', flush=True)"
        read, write = os.pipe()
        self.addCleanup(os.close, read)
        try:
            fcntl.fcntl(write, fcntl.F_SETFL, fcntl.fcntl(write, fcntl.F_GETFL) | os.O_NONBLOCK)
            proc = self.spawn("N", [], self.child_cmd("N", body), env={"VERDICT_HANG_SECONDS": "60"}, via="main", pipe=write)
            self.wait_until(lambda: self.end_mark("N") and not select.select([], [write], [], 0)[1],
                            "the child never ended with the run's pipe full")
        finally:
            os.close(write)
        got = bytearray()
        while True:
            self.assertTrue(select.select([read], [], [], HANG_S)[0], "hang guard: the pipe gave no byte and no end of file")
            data = os.read(read, 4096)
            if not data:
                break
            got += data
        rc = self.finish(proc)
        self.assertEqual(got.count(b"~"), 4000000, "output was lost on a full non-blocking pipe")
        self.assertIn(b"END", got, "the child's last line did not arrive")
        self.assertEqual(rc, 0, "the run did not exit 0: rc=%s" % rc)

    def test_a_child_that_computes_is_not_stopped(self):
        looks = os.path.join(self.base, "C.looks")
        patch = CPU_ADVANCES_BODY % {"looks": looks, "latch": self.latch_path("C")}
        self.need_queue()
        self.slots(1)
        run = self.spawn("C", [], self.latch_cmd("C"), env={"VERDICT_HANG_SECONDS": str(self.WINDOW_S)}, via="main", body=patch)
        rc = self.finish(run)
        self.assertTrue(os.path.exists(looks) and int(read_text(looks)) >= 2,
                        "scope: the hang stop never compared two CPU samples, so it judged nothing")
        self.assertEqual(rc, 0, "a child that uses CPU was stopped: rc=%s %s" % (rc, self.text("C")))
        self.assertIn("C-end", self.events_list(), "the computing child did not run to its end")

    def test_a_zero_window_turns_the_stop_off(self):
        rc = self.run_child("Z", "time.sleep(3.5)", 0)
        self.assertEqual(rc, 0, "VERDICT_HANG_SECONDS=0 did not turn the stop off: rc=%s %s" % (rc, self.text("Z")))
        self.assertTrue(self.end_mark("Z"), "the silent child did not run to its end with the stop off")


class CompileUnreadTest(CompileCase):
    """Remote-only: passes --repo-dir and --remote, and needs git on the remote."""

    def test_an_unreadable_remote_grants_at_the_first_failed_read_with_one_stderr_line_and_kind_unread(self):
        self.need_queue()
        self.slots(3)
        missing = os.path.join(self.base, "no-such.git")
        run = self.spawn("U", ["--repo-dir", self.remote, "--remote", missing, "--wait", "5"], self.touch_cmd("U"))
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
        run = self.spawn("P", ["--wait", "5"], self.touch_cmd("P"), body=REFUSED_PUSH_BODY)
        rc = self.finish(run)
        self.assertEqual(rc, 2, "a refused push did not exit 2: rc=%s %s" % (rc, self.text("P")))
        self.assertFalse(os.path.exists(self.mark("P")), "the command ran after a refused push")

    def test_a_ref_that_keeps_changing_ends_in_the_wait_timeout_and_the_command_does_not_run(self):
        """The slot's ref is a released record; every fetch and push moves it. A lost take moves on to the ticket and the wait, as a waiter does,
        so with no slot within the wait it exits 1 with the wait-timeout message, and the command does not run. The run names
        QUEUE_HOST, so the slot the queue reads is the one seeded here."""
        self.need_queue()
        self.slots(1)
        self.released(slot_name(QUEUE_HOST, 1))
        run = self.spawn("K", ["--wait", "5"], self.touch_cmd("K"), env=self.queue_env(), body=moving_body(self.remote))
        rc = self.finish(run, SLOT_WAIT_CAP_S)
        self.assertEqual(rc, 1, "a ref that kept changing did not end at the wait timeout (exit 1): rc=%s %s" % (rc, self.text("K")))
        self.assertIn("no slot within 5s", self.text("K"), "the run did not print the wait-timeout message: " + self.text("K"))
        self.assertFalse(os.path.exists(self.mark("K")), "the command ran without a slot while the ref kept changing")


@unittest.skipIf(os.name == "nt", SIM_BOOT_SKIP)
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
        """Run `cmd` through the command path, with RAN_MARK naming this label's file; `marked` sets the sim-test marker. -> the exit code."""
        self.need_queue()
        env = {"RAN_MARK": self.mark(label)}
        if marked:
            env[self.SIM_MARKER] = "1"
        return self.finish(self.spawn(label, [], cmd, env=env, via="main"))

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


class CompileStaleTicketTest(CompileCase):
    """A ticket holds back a free slot only while its run is live and waits. A ticket whose run holds a slot, or whose pid has ended,
    holds back nothing. The cells are seeded as records on this case's bare repo. The live holders are this process and its parent, alive
    for the whole case; each seeded live record reads as live through the queue's alive() before a run starts. Each newcomer runs on the
    synthetic clock (CLOCK_BODY), so whether its `waiting:` line comes before its deadline reads no real clock."""

    def setUp(self):
        super().setUp()
        os.environ["COMPILE_QUEUE_HOST"] = QUEUE_HOST
        self.slots(3)
        self.own, self.parent = os.getpid(), os.getppid()
        self.queue = self.queue_module()

    def live(self, pid, holder, seq):
        """A record for a live pid, with the start time the queue reads for it, so the queue reads the same start back."""
        start = self.queue.start_time(pid)
        self.assertTrue(self.queue.alive({"pid": pid, "start": start}), "fixture: pid %d does not read as live" % pid)
        return (pid, holder, start, seq)

    def ended(self, holder, seq):
        """A record for a pid that has ended, with a start time no process has."""
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait(timeout=HANG_S)
        self.assertFalse(self.queue.alive({"pid": proc.pid, "start": DEAD_START}), "fixture: an ended pid reads as live")
        return (proc.pid, holder, DEAD_START, seq)

    def seed(self, cells):
        """Seed each cell name with its record: `cells` maps a cell name to (pid, holder, start, seq)."""
        for name, (pid, holder, start, seq) in cells.items():
            self.held(name, pid, start, seq=seq, holder=holder)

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
        newcomer = self.spawn("N", ["--wait", "1"], self.touch_cmd("N"), body=CLOCK_BODY)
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
        newcomer = self.spawn("N", ["--wait", "1"], self.touch_cmd("N"), body=CLOCK_BODY)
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
        newcomer = self.spawn("N", ["--wait", "1"], self.touch_cmd("N"), body=CLOCK_BODY)
        rc = self.finish(newcomer)
        self.assertEqual(rc, 0, "control: an ended run's ticket held back a free slot: rc=%s %s" % (rc, self.text("N")))
        self.assertTrue(os.path.exists(self.mark("N")), "control: the newcomer's command did not run")

    def test_control_a_wait_with_every_slot_held_says_so(self):
        """Control: two slots, both held by live runs. The newcomer waits out --wait and its `waiting:` line says every slot is held.
        The wait also gives the offer a CPU wait gives for a run the web CI can do (guard_load_brake.CPU_PUSH_OFFER)."""
        import guard_load_brake
        self.need_queue()
        self.slots(2)
        self.seed({
            slot_name(QUEUE_HOST, 1): self.live(self.parent, "run-parent", 0),
            slot_name(QUEUE_HOST, 2): self.live(self.own, "run-x", 1),
        })
        newcomer = self.spawn("N", ["--wait", "1"], self.touch_cmd("N"), body=CLOCK_BODY)
        rc = self.finish(newcomer)
        err = self.text("N")
        self.assertEqual(rc, 1, "control: a newcomer with every slot held did not wait out --wait: rc=%s %s" % (rc, err))
        self.assertRegex(err, r"(?i)every slot is held", "control: the wait line does not say every slot is held: " + err)
        self.assertNotIn("the CPU is over", err, "scope: a CPU wait also spoke, so its offer could stand in for the slot wait's: " + err)
        self.assertIn(guard_load_brake.CPU_PUSH_OFFER, err, "the wait for a compile slot does not offer the push to CI: " + err)


class CompileSkipTest(CompileCase):
    """A no-op off a Mac, in CI, in GITHUB_ACTIONS, and in a cloud session: CMD runs at once, nothing is taken, no store is written, and
    each run logs one line with kind=skip. A control runs the same command with no no-op variable on a Mac, and it takes a slot."""

    def test_each_no_op_runs_at_once_takes_nothing_and_logs_one_skip_line_per_run(self):
        self.need_queue()
        self.slots(1)
        control = self.spawn("C", ["--wait", "0"], self.touch_cmd("C"), via="main")
        self.assertEqual(self.finish(control), 0, "control: the run did not exit 0: " + self.text("C"))
        self.assertEqual(self.last_fields().get("kind"), "taken", "control: a Mac run with no no-op variable is not kind=taken")
        before = self.cell_refs()
        modes = (("linux", {}, "Linux"),) + tuple((label, env, "Darwin") for label, env in NO_OP_ENVS)
        for label, env, host in modes:
            with self.subTest(mode=label):
                holder = self.spawn(label + "-H", [], self.latch_cmd(label + "-H"), env=env, via="main", host=host)
                self.wait_for(label + "-H-start")
                run = self.spawn(label + "-W", ["--wait", "0"], self.touch_cmd(label + "-W"), env=env, via="main", host=host)
                rc = self.finish(run)
                self.assertEqual(rc, 0, "no-op (%s): the run did not run at once: rc=%s %s" % (label, rc, self.text(label + "-W")))
                self.assertTrue(os.path.exists(self.mark(label + "-W")), "no-op (%s): the command did not run" % label)
                self.open_latch(label + "-H")
                self.finish(holder)
        self.assertEqual(self.cell_refs(), before, "a no-op run changed the store: %s" % self.cell_refs())
        self.assertFalse(os.path.exists(self.bare_store()), "a no-op run created the default store")
        log = self.log_lines()[1:]
        self.assertEqual(len(log), 2 * len(modes), "want one skip line per run, %d runs: %s" % (2 * len(modes), log))
        self.assertTrue(all("kind=skip" in line for line in log), "a no-op run is not logged as kind=skip: %s" % log)

    def test_a_skip_run_runs_at_once_without_importing_guard_simulator(self):
        """Each no-op runs CMD at once in a child where guard_simulator cannot be imported: a skip run that reaches for the boot check
        raises, and exits non-zero before CMD runs."""
        self.need_queue()
        self.slots(1)
        modes = (("linux", {}, "Linux"),) + tuple((label, env, "Darwin") for label, env in NO_OP_ENVS)
        for label, env, host in modes:
            with self.subTest(mode=label):
                body = "sys.modules['guard_simulator'] = None\n" + host_body(host)
                call = "sys.exit(q.main(%r))" % (["run", "--wait", "0", "--", *self.touch_cmd(label + "-P")],)
                done = self.child(body, call, **env)
                self.assertEqual(done.returncode, 0, "a skip run (%s) did not run at once with guard_simulator unimportable: rc=%s %s"
                                 % (label, done.returncode, done.stderr))
                self.assertTrue(os.path.exists(self.mark(label + "-P")), "the skip run (%s) did not run its command" % label)
                self.assertEqual(self.last_fields().get("kind"), "skip", "the skip run (%s) is not logged kind=skip" % label)


class CompileFaultTest(CompileCase):
    """A fault of the queue itself is logged as kind=error with exit 1: inside the queued run, which also gives the slot back, and
    before the run's try, which still writes the line. Each case runs the queue in a child, so each fault is a patch in that child."""

    def test_a_fault_inside_the_queued_run_logs_kind_error_exit_1_and_gives_the_slot_back(self):
        self.need_queue()
        self.slots(1)
        body = "def _fault(*args, **kwargs):\n    raise RuntimeError('fixture: a fault in the run')\nq.run_cmd = _fault\n"
        done = self.child(body, self.queued_call(self.remote, ".", self.touch_cmd("F"), wait_s=0), **self.queue_env())
        self.assertNotEqual(done.returncode, 0, "the fault did not reach the run's caller: " + done.stderr)
        log = self.log_lines()
        self.assertEqual(len(log), 1, "the faulted run did not log exactly one line: %s" % log)
        self.assertRegex(log[0], r"slot=compile-\S+-1 ", "the faulted run took no slot, so the give-back is not probed: " + log[0])
        self.assertIn("kind=error", log[0], "the faulted run is not logged as kind=error: " + log[0])
        self.assertIn("exit=1", log[0], "the faulted run does not log exit 1: " + log[0])
        self.assertTrue(self.cell_refs(), "the faulted run left no slot record to give back")
        for name in self.cell_refs():
            message = git(self.remote, "log", "-1", "--format=%B", name).stdout
            self.assertIn("expires: 0", message, "the faulted run did not give %s back: %s" % (name, message))

    def test_a_fault_before_the_queued_try_still_logs_kind_error_exit_1(self):
        self.need_queue()
        self.slots(1)
        body = "def _no_store(*args, **kwargs):\n    raise RuntimeError('fixture: the store cannot be built')\nq.GitStore = _no_store\n"
        done = self.child(body, self.queued_call(self.remote, ".", self.touch_cmd("S"), wait_s=0), **self.queue_env())
        self.assertNotEqual(done.returncode, 0, "the fault did not reach the run's caller: " + done.stderr)
        log = self.log_lines()
        self.assertEqual(len(log), 1, "a fault before the queued try wrote no log line: %s" % log)
        self.assertIn("kind=error", log[0], "a fault before the queued try is not logged as kind=error: " + log[0])
        self.assertIn("exit=1", log[0], "a fault before the queued try does not log exit 1: " + log[0])
        self.assertFalse(os.path.exists(self.mark("S")), "the command ran after a fault before the grant")


class CompileDefaultStoreTest(CompileCase):
    """No --repo-dir or --remote named: the default store is the local bare repo under CLAUDE_CONFIG_DIR. On a Mac, not a cloud session and
    not CI, a run takes a compile cell in it and logs kind=taken; a dead holder's cell is taken over and logged kind=takeover. Off a Mac, or in
    CI or a cloud session, it is a no-op: kind=skip, and no store is written. --repo-dir or --remote selects another git store. HOME and
    CLAUDE_CONFIG_DIR are this case's temp folders, never the real ones."""

    def setUp(self):
        super().setUp()
        home = os.path.join(self.base, "home")
        os.makedirs(home)
        os.environ["HOME"] = home  # a build that ignores CLAUDE_CONFIG_DIR writes here, never to the real ~/.claude
        for key in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
            os.environ[key] = "queue-test"
        for key in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
            os.environ[key] = "queue-test@localhost"

    def assert_scope(self):
        """The scope a case probes, asserted before the store: the config folder is this run's, no cloud or CI variable is `true`, and the
        default store does not exist yet."""
        self.assertTrue(os.environ["CLAUDE_CONFIG_DIR"].startswith(RUN_FOLDER), "CLAUDE_CONFIG_DIR is not this run's folder")
        for key in ("CLAUDE_CODE_REMOTE", "CI", "GITHUB_ACTIONS"):
            self.assertNotEqual(os.environ.get(key), "true", "%s is true in the case, so it is not a plain run" % key)
        self.assertFalse(os.path.exists(self.bare_store()), "the default store exists before any run")

    def test_a_mac_run_with_no_store_named_is_logged_as_taken_not_skip(self):
        self.need_queue()
        self.assert_scope()
        self.slots(1)
        run = self.spawn("R", ["--wait", "0"], self.touch_cmd("R"), via="main", store=False, env=self.queue_env())
        self.assertEqual(self.finish(run), 0, "control: the run did not exit 0: " + self.text("R"))
        self.assertTrue(os.path.exists(self.mark("R")), "control: the command did not run")
        log = self.log_lines()
        self.assertTrue(any("kind=taken" in line for line in log), "a Mac run with no store named was not logged kind=taken: %s" % log)

    def test_a_mac_run_with_no_store_named_holds_a_compile_cell_in_the_local_bare_repo(self):
        self.need_queue()
        self.assert_scope()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"), via="main", store=False, env=self.queue_env())
        self.wait_for("H-start")
        bare = self.bare_store()
        self.assertTrue(os.path.isdir(bare), "no local bare repo at %s: the holding run kept its cell elsewhere" % bare)
        refs = git(bare, "for-each-ref", "--format=%(refname)", "refs/heads/lease/compile-*").stdout.split()
        self.assertEqual(len(refs), 1, "the local bare repo holds no compile cell for the holding run: %s" % refs)
        message = git(bare, "log", "-1", "--format=%B", refs[0]).stdout
        self.assertIn("pid: %d" % holder.pid, message, "the cell does not name the holding run: " + message)
        self.open_latch("H")
        self.assertEqual(self.finish(holder), 0, "the holding run did not exit 0: " + self.text("H"))

    def test_a_second_mac_run_with_no_store_named_waits_until_the_first_gives_its_cell_back(self):
        self.need_queue()
        self.assert_scope()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"), via="main", store=False, env=self.queue_env())
        self.wait_for("H-start")
        second = self.spawn("W", ["--wait", "10"], self.touch_cmd("W"), via="main", store=False, env=self.queue_env())
        self.wait_until(lambda: "waiting:" in self.text("W") or second.poll() is not None,
                        "W neither waited nor ended while H held the only cell")
        self.assertIn("waiting:", self.text("W"), "the second run did not wait: it ended while the first held the only cell")
        self.assertFalse(os.path.exists(self.mark("W")), "the second run's command ran while the first held the only cell")
        self.open_latch("H")
        rc = self.finish(second)
        self.assertEqual(rc, 0, "the second run did not exit 0 once the cell was given back: rc=%s %s" % (rc, self.text("W")))
        self.assertEqual(self.finish(holder), 0, "the first run did not exit 0: " + self.text("H"))
        self.assertIn("kind=taken", "\n".join(self.log_lines()), "the queued run is not logged kind=taken: %s" % self.log_lines())

    def test_a_named_repo_dir_and_remote_select_the_git_store_and_leave_the_default_store_alone(self):
        self.need_queue()
        self.assert_scope()
        self.slots(1)
        holder = self.spawn("R", ["--repo-dir", self.remote, "--remote", "."], self.latch_cmd("R"), via="main", env=self.queue_env())
        self.wait_for("R-start")
        self.assertEqual(len(self.cell_refs()), 1, "the named store holds no slot record while R holds it: %s" % self.cell_refs())
        self.assertFalse(os.path.exists(self.bare_store()), "a run with a named store also made the default store")
        self.open_latch("R")
        self.assertEqual(self.finish(holder), 0, "the run did not exit 0: " + self.text("R"))

    def test_off_darwin_with_no_store_named_skips_at_once_and_writes_no_state(self):
        self.need_queue()
        self.assert_scope()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"), via="main", host="Linux", store=False, env=self.queue_env())
        self.wait_for("H-start")
        run = self.spawn("W", ["--wait", "0"], self.touch_cmd("W"), via="main", host="Linux", store=False, env=self.queue_env())
        self.assertEqual(self.finish(run), 0, "a run off Darwin with no store named waited for a cell: " + self.text("W"))
        self.assertTrue(os.path.exists(self.mark("W")), "the command did not run off Darwin")
        self.assertFalse(os.path.exists(self.bare_store()), "a run off Darwin wrote the default store")
        self.open_latch("H")
        self.assertEqual(self.finish(holder), 0, "the holder did not exit 0: " + self.text("H"))
        log = self.log_lines()
        self.assertEqual(len(log), 2, "want one kind=skip line per run, 2 runs: %s" % log)
        self.assertTrue(all("kind=skip" in line for line in log), "a run off Darwin is not logged as kind=skip: %s" % log)

    def test_cloud_and_ci_with_no_store_named_skip_at_once_and_write_no_state(self):
        self.need_queue()
        self.assert_scope()
        self.slots(1)
        for label, env in NO_OP_ENVS:
            with self.subTest(mode=label):
                mode_env = dict(self.queue_env(), **env)
                holder = self.spawn(label + "-H", [], self.latch_cmd(label + "-H"), via="main", store=False, env=mode_env)
                self.wait_for(label + "-H-start")
                run = self.spawn(label + "-W", ["--wait", "0"], self.touch_cmd(label + "-W"), via="main", store=False, env=mode_env)
                rc = self.finish(run)
                self.assertEqual(rc, 0, "no-op (%s) with no store named waited for a cell: rc=%s %s" % (label, rc, self.text(label + "-W")))
                self.assertTrue(os.path.exists(self.mark(label + "-W")), "no-op (%s): the command did not run" % label)
                self.open_latch(label + "-H")
                self.assertEqual(self.finish(holder), 0, "no-op (%s): the holder did not exit 0: %s" % (label, self.text(label + "-H")))
        self.assertFalse(os.path.exists(self.bare_store()), "a no-op run with no store named wrote the default store")
        log = self.log_lines()
        self.assertEqual(len(log), 2 * len(NO_OP_ENVS), "want one kind=skip line per run, %d runs: %s" % (2 * len(NO_OP_ENVS), log))
        self.assertTrue(all("kind=skip" in line for line in log), "a no-op run is not logged as kind=skip: %s" % log)

    def test_a_dead_compile_cell_holder_is_taken_over_and_logged_as_takeover(self):
        """The holder's run is killed while its command runs: its pid is gone, and its cell stays with that pid in the default store. The
        next run with one cell takes the cell over, and the log says so."""
        self.need_queue()
        self.assert_scope()
        self.slots(1)
        pidfile = os.path.join(self.base, "holder.pid")
        command = [sys.executable, "-c", "import os, time\nwith open(%r, 'w') as handle:\n    handle.write(str(os.getpid()))\n"
                   "time.sleep(600)\n" % (pidfile,)]
        holder = self.spawn("H", [], command, via="main", store=False, env=self.queue_env())
        self.wait_until(lambda: read_text(pidfile).strip() != "", "the holder's command never started")
        self.addCleanup(kill_quiet, int(read_text(pidfile).strip()))  # the sleep the command became outlives its run
        holder.kill()
        holder.wait(timeout=HANG_S)
        d = self.spawn("D", ["--wait", "5"], self.touch_cmd("D"), via="main", store=False, env=self.queue_env())
        rc = self.finish(d)
        self.assertEqual(rc, 0, "a dead compile holder's cell was not taken over: rc=%s %s" % (rc, self.text("D")))
        self.assertTrue(os.path.exists(self.mark("D")), "the run that took the cell over did not run its command")
        self.assertIn("kind=takeover", "\n".join(self.log_lines()), "the takeover is not logged: %s" % self.log_lines())


class CompileRecordTest(CompileCase):
    def test_the_taken_record_on_the_remote_holds_no_hostname_user_path_or_calling_repo(self):
        """The slot's record on the bare remote. Its message names no host, user, path, store name or calling repo: the run is started in
        a clone named zz-caller, so there is a calling repo for it to leak."""
        self.need_queue()
        self.slots(1)
        caller = self.clone("zz-caller")
        held = self.spawn("R", [], self.latch_cmd("R"), cwd=caller)
        self.wait_for("R-start")
        refs = self.cell_refs()
        self.assertEqual(len(refs), 1, "no compile slot record on the remote while the slot is held: %s" % refs)
        message = git(self.remote, "log", "-1", "--format=%B", refs[0]).stdout
        for word, what in ((socket.gethostname(), "hostname"), (getpass.getuser(), "user name"), (caller, "repo path"),
                           (self.base, "case path"), ("zz-caller", "calling repo name"),
                           (os.path.basename(self.remote), "store name")):
            self.assertNotIn(word, message, "the record holds the %s: %s" % (what, message))
        self.open_latch("R")
        self.finish(held)


class CompileLogTest(CompileCase):
    def seed_log(self, lines):
        os.makedirs(os.path.dirname(self.log_path()), exist_ok=True)
        with open(self.log_path(), "w", encoding="utf-8") as handle:
            handle.write("".join(line + "\n" for line in lines))

    def test_one_log_line_per_run_with_slot_waited_kind_and_exit(self):
        self.need_queue()
        self.slots(1)
        run = self.spawn("L", ["--wait", "0"], self.touch_cmd("L"), body=CLOCK_BODY)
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


class CompileCostTest(CompileCase):
    """Git starts per take and per wait, counted by a patch of lease._git in the run's child, on the acquire path (q.queued) that the new
    store runs. Item 7 of the CPU queue's plan, as refuter R1 amended it: a no-wait run starts git 13 + 2R times, R being the records it
    reads (one fetch and one log each). A waiting run adds 13 for its ticket and one ls-remote per poll. This re-points the old pin of 3
    (the take alone, on sim-lease), which no longer holds once the take runs through the store."""

    def test_a_take_starts_git_at_most_13_plus_2R_times(self):
        self.need_queue()
        self.slots(1)
        counted = os.path.join(self.base, "git-starts.log")
        run = self.spawn("T", ["--wait", "0"], self.touch_cmd("T"), env=self.queue_env(), body=count_body(counted))
        self.assertEqual(self.finish(run), 0, "control: the take did not exit 0: " + self.text("T"))
        self.assertTrue(any("kind=taken" in line for line in self.log_lines()), "the take is not logged: %s" % self.log_lines())
        starts = git_starts(counted)
        reads = starts.count("fetch")
        self.assertGreaterEqual(len(starts), 1, "the take started no git at all: the store did not run")
        self.assertLessEqual(len(starts), RUN_STARTS_BASE + 2 * reads, "a take started git %d times with %d records read, the pin is 13 + 2R: %s"
                             % (len(starts), reads, starts))

    def test_a_take_that_reads_seeded_records_starts_git_within_13_plus_2R(self):
        """Two released cells on the store are records the run reads (R = 2): a fetch and a log for each, on top of the take's 13."""
        self.need_queue()
        self.slots(1)
        seeded = (slot_name(QUEUE_HOST, 2), waiter_name(QUEUE_HOST, 1))
        for name in seeded:
            self.released(name)
        counted = os.path.join(self.base, "git-starts.log")
        run = self.spawn("T", ["--wait", "0"], self.touch_cmd("T"), env=self.queue_env(), body=count_body(counted))
        self.assertEqual(self.finish(run), 0, "control: the take did not exit 0: " + self.text("T"))
        starts = git_starts(counted)
        reads = starts.count("fetch")
        self.assertEqual(reads, len(seeded), "the take read %d records, want the %d seeded: %s" % (reads, len(seeded), starts))
        self.assertLessEqual(len(starts), RUN_STARTS_BASE + 2 * reads, "a take started git %d times with %d records read: %s"
                             % (len(starts), reads, starts))

    def test_a_waiting_run_starts_git_within_13_plus_2R_plus_one_per_poll(self):
        """A 12 s wait behind one holder, on the synthetic clock (CLOCK_BODY), so the poll count is exact: its ticket adds 13, the holder's
        record is read, and each poll is one ls-remote. Polls are one at the start and one per ITEM7_POLL_S (5 s) after it, at most."""
        self.need_queue()
        self.slots(1)
        holder = self.spawn("H", [], self.latch_cmd("H"), env=self.queue_env())
        self.wait_for("H-start")
        counted = os.path.join(self.base, "git-starts.log")
        wait_s = 12
        waiter = self.spawn("W", ["--wait", str(wait_s)], self.touch_cmd("W"), env=self.queue_env(),
                            body=count_body(counted) + CLOCK_BODY)
        rc = self.finish(waiter)
        self.assertEqual(rc, 1, "control: the waiting run did not exit 1 after its %d s: rc=%s %s" % (wait_s, rc, self.text("W")))
        starts = git_starts(counted)
        reads = starts.count("fetch")
        polls = starts.count("ls-remote")
        self.assertGreaterEqual(reads, 1, "the waiting run read no record of the holder: %s" % starts)
        self.assertLessEqual(polls, 1 + math.ceil(wait_s / ITEM7_POLL_S), "a %d s wait polled the store %d times, the pin is one per 5 s: %s"
                             % (wait_s, polls, starts))
        self.assertLessEqual(len(starts), RUN_STARTS_BASE + 2 * reads + polls, "a %d s wait started git %d times with %d records read and %d polls: %s"
                             % (wait_s, len(starts), reads, polls, starts))
        self.open_latch("H")
        self.finish(holder)


class CompileLocalStoreTest(CompileCase):
    """Step G of the CPU queue. The default store is a local bare repo at CLAUDE_CONFIG_DIR/state/compile-queue.git, used as its own
    --repo-dir with remote `.`. A run on the default store loads no sim-lease. Windows queues only with COMPILE_SLOTS. A stale .lock is
    removed and the run takes; a young .lock reads unread and stays. A give back runs git gc --auto, and git's own thresholds decide what
    it drops. Each run is a child
    Python process with no shell shim, so these cases run on Windows as well.
    """

    def run_store(self, cmd, body="", **extra):
        """One queued run on the fixture bare repo, as its own --repo-dir with remote `.`: the shape of the default store. `extra` adds
        variables to the run's environment (queue_env)."""
        return self.child(body, self.queued_call(self.remote, ".", cmd), **self.queue_env(**extra))

    def cell_dir(self):
        return os.path.join(self.remote, "refs", "heads", "lease")

    def cell_name(self):
        return slot_name(QUEUE_HOST, 1)

    def plant_lock(self, old):
        """The .lock a writer leaves on the cell's ref in the fixture bare repo. Old: its mtime is OLD_MTIME; young: its mtime is the write."""
        path = os.path.join(self.cell_dir(), self.cell_name() + ".lock")
        os.makedirs(self.cell_dir(), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("held by another writer\n")
        if old:
            os.utime(path, (OLD_MTIME, OLD_MTIME))
        return path

    def extra_files(self):
        """The files a run leaves beside the cell's ref: in the cell's ref folder, a .lock other than the cell's ref; in the bare repo's
        root, the renamed copy of a stale .lock, named `<cell>.stale.<pid>.<hex>` when the store moves it away."""
        beside = [name for name in os.listdir(self.cell_dir()) if name != self.cell_name()]
        moved = [name for name in os.listdir(self.remote) if name.startswith(self.cell_name() + ".stale.")]
        return beside + moved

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
        """A run on the default store writes no state/sim-lease/ folder. The case calls queued() in a child, not main(): main() skips on
        Windows, so on a Windows host the store is the one a Mac run would use. The local bare repo is checked first, so the run is shown
        to have taken the default store, and the folder's absence means something."""
        proc = self.child("", self.queued_call(None, None, self.ok_cmd()), **self.queue_env())
        self.assertEqual(proc.returncode, 0, "exit %s: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertTrue(os.path.isdir(self.bare_store()),
                        "the run did not take the default store: no local bare repo at %s" % self.bare_store())
        sim_dir = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "state", "sim-lease")
        self.assertFalse(os.path.exists(sim_dir), "a run on the default store made %s: its cells belong in the local bare repo" % sim_dir)

    @unittest.skipUnless(os.name == "nt", "the Windows queue: COMPILE_SLOTS on Windows is the switch this case names")
    def test_windows_compile_slots_1_second_run_waits(self):
        """On Windows with COMPILE_SLOTS=1, a run that finds the one slot held waits (it prints `waiting:`) and runs its command only after
        the holder gives the slot back. Latches hold each run's command, so the order is fixed by the files, not by a clock."""
        self.spawn("holder", ["--wait", "120"], self.latch_cmd("holder"), env=self.queue_env(), via="main")
        self.wait_until(lambda: os.path.exists(self.started_path("holder")), "the holder's command never started", SLOT_WAIT_CAP_S)
        waiter = self.spawn("waiter", ["--wait", "120"], self.latch_cmd("waiter"), env=self.queue_env(), via="main")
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
        proc = self.spawn("noslots", [], self.ok_cmd(), env={"COMPILE_QUEUE_HOST": QUEUE_HOST}, via="main", store=False)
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

    def test_a_young_lock_swapped_in_before_the_stale_rename_is_kept(self):
        """The stale-lock race. Run A stats a stale .lock. Before A renames it, run B renames that lock away and deletes it, and writer C
        leaves a young .lock at the same path. The patch makes that happen between A's stat and A's rename: on the first rename of the
        lock's path it swaps the lock. A's rename then moves C's young lock, so the young lock must still be on the cell's ref afterwards."""
        lock = self.plant_lock(old=True)
        swapped = os.path.join(self.base, "swapped")
        body = ("import os\n"
                "real_rename = os.rename\n"
                "def swap_then_rename(src, dst, *args, **kwargs):\n"
                "    if os.path.basename(src) == %r and not os.path.exists(%r):\n"
                "        open(%r, 'w').close()\n"
                "        os.remove(src)\n"
                "        with open(src, 'w', encoding='utf-8') as handle:\n"
                "            handle.write('young writer\\n')\n"
                "    return real_rename(src, dst, *args, **kwargs)\n"
                "os.rename = swap_then_rename\n") % (os.path.basename(lock), swapped, swapped)
        proc = self.run_store(self.ok_cmd(), body=body)
        self.assertTrue(os.path.exists(swapped), "the race did not run: no rename of the stale .lock was reached (exit %s: %s)"
                        % (proc.returncode, proc.stderr.strip()))
        self.assertTrue(os.path.exists(lock), "a run renamed away a young .lock that a writer left after its stale check (exit %s)"
                        % proc.returncode)

    def loose_path(self, sha):
        return os.path.join(self.remote, "objects", sha[:2], sha[2:])

    def plant_loose(self, text, mtime):
        """An unreachable blob in the fixture bare repo, written as a loose object dated `mtime`. -> the blob's sha."""
        sha = git(self.remote, "hash-object", "-w", "--stdin", stdin=text).stdout.strip()
        os.utime(self.loose_path(sha), (mtime, mtime))
        return sha

    def cell_message(self, name):
        """The message of the record that the cell's ref names in the fixture bare repo."""
        return git(self.remote, "log", "-1", "--format=%B", "refs/heads/lease/" + name).stdout

    def test_a_new_default_store_turns_off_receive_autogc_and_ref_packing(self):
        """A new default store turns receive.autogc off, so no push starts a gc in it, and gc.packRefs off, so a gc does not pack the
        lease refs. Read from the store's own config file."""
        self.need_queue()
        self.assertFalse(os.path.exists(self.bare_store()), "precondition: the default store exists before its first use")
        self.queue_module().default_store()
        bare = self.bare_store()
        autogc = store_config(bare, "receive.autogc")
        self.assertEqual(autogc, "false", "a new default store does not turn receive.autogc off: %r" % autogc)
        pack_refs = store_config(bare, "gc.packRefs")
        self.assertEqual(pack_refs, "false", "a new default store does not turn gc.packRefs off, so a gc packs the lease refs: %r" % pack_refs)

    def test_a_new_default_store_does_not_set_gc_auto_to_zero(self):
        """A new default store leaves gc.auto to git, so git's own threshold decides when a give back's gc --auto runs."""
        self.need_queue()
        self.assertFalse(os.path.exists(self.bare_store()), "precondition: the default store exists before its first use")
        self.queue_module().default_store()
        self.assertNotEqual(store_config(self.bare_store(), "gc.auto"), "0",
                            "a new default store sets gc.auto=0, so git gc --auto never runs on it")

    def test_a_give_back_runs_git_gc_which_drops_what_is_past_the_expiry_and_keeps_the_rest(self):
        """A give back runs git gc --auto on the store, and git's own thresholds decide what it drops. The fixture sets a low gc.auto, so
        gc runs, and a fixed gc.pruneExpire, so no clock of ours is read. Two unreachable loose objects, both in objects/17: one older
        than the expiry, which gc drops; one newer than it and older than a day, which gc keeps and the old one-day prune drops. The live
        lease ref and its commit stay."""
        bare = self.remote
        for key, value in (("gc.auto", "1"), ("gc.autoDetach", "false"), ("gc.packRefs", "false"),
                           ("gc.pruneExpire", GC_EXPIRY), ("receive.autogc", "false")):
            git(bare, "config", key, value)
        old_text, mid_text = blobs_in_17(2)
        old = self.plant_loose(old_text, OLD_MTIME)
        mid = self.plant_loose(mid_text, MID_MTIME)
        self.assertTrue(old.startswith("17") and mid.startswith("17"),
                        "precondition: the planted objects did not land in objects/17 (%s, %s), so gc --auto has no reason to run" % (old, mid))
        live = self.seed_record(NAME, "lease %s\nholder: session_alpha\npid: 1\nstart: 1\nat: fixture\nseq: 1" % NAME)
        os.utime(self.loose_path(live), (OLD_MTIME, OLD_MTIME))
        proc = self.run_store(self.ok_cmd(), **low_gc_env())
        self.assertEqual(proc.returncode, 0, "exit %s: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertIn("expires: 0", self.cell_message(self.cell_name()), "precondition: the give back did not release the cell")
        self.assertNotEqual(git(bare, "cat-file", "-e", old, check=False).returncode, 0,
                            "an unreachable object older than the expiry survived the give back's gc")
        self.assertEqual(git(bare, "cat-file", "-e", mid, check=False).returncode, 0,
                         "an unreachable object newer than gc.pruneExpire was dropped: the give back used a one-day expiry, not git's")
        self.assertEqual(git(bare, "rev-parse", "-q", "--verify", "refs/heads/lease/" + NAME, check=False).stdout.strip(), live,
                         "the live lease ref moved or was dropped by the give back")
        self.assertEqual(git(bare, "cat-file", "-e", live, check=False).returncode, 0, "the live lease's commit was dropped")

    def test_a_give_back_runs_its_gc_in_the_foreground(self):
        """A give back starts `git gc --auto` with gc.autoDetach=false on the command line, so the gc ends before the run does. The child
        logs each git command the queue starts, through the no-window runner."""
        calls = os.path.join(self.base, "git-calls.txt")
        body = ("real_run = q._nowindow.run\n"
                "def logged_run(cmd, *args, **kwargs):\n"
                "    with open(%r, 'a', encoding='utf-8') as handle:\n"
                "        handle.write(' '.join(map(str, cmd)) + '\\n')\n"
                "    return real_run(cmd, *args, **kwargs)\n"
                "q._nowindow.run = logged_run\n") % calls
        proc = self.run_store(self.ok_cmd(), body)
        self.assertEqual(proc.returncode, 0, "exit %s: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertIn("expires: 0", self.cell_message(self.cell_name()), "precondition: the give back did not release the cell")
        logged = read_log(calls).splitlines()
        gc_calls = [line for line in logged if line.endswith(" gc --auto")]
        self.assertTrue(gc_calls, "the give back started no git gc --auto: %s" % logged)
        self.assertIn("git -c gc.autoDetach=false gc --auto", gc_calls,
                      "the give back's git gc --auto ran without -c gc.autoDetach=false, so git may fork it: %s" % gc_calls)

    def test_a_give_back_writes_no_compile_queue_pruned_marker(self):
        """A give back writes no compile-queue.pruned marker: the queue keeps no daily prune of its own, so no marker holds one off."""
        proc = self.run_store(self.ok_cmd())
        self.assertEqual(proc.returncode, 0, "exit %s: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertIn("expires: 0", self.cell_message(self.cell_name()), "precondition: the give back did not release the cell")
        marker = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "state", "compile-queue.pruned")
        self.assertFalse(os.path.exists(marker), "a give back wrote %s: the queue still runs a daily prune" % marker)

    def test_cannot_lock_ref_unmoved_is_unread_not_refused(self):
        """A push that reports `cannot lock ref` while the ref is unmoved means another writer holds the ref's lock. The run reads the store
        as unread and runs its command with no slot. The patch makes the first push fail that way, and leaves the lock such a writer
        leaves, so no real race is needed."""
        lock = os.path.join(self.cell_dir(), self.cell_name() + ".lock")
        os.makedirs(self.cell_dir(), exist_ok=True)
        mark = os.path.join(self.base, "ran")
        body = ("real = lease._git\n"
                "refused = []\n"
                "def refuse_first_push(repo, args, *rest, **kwargs):\n"
                "    if 'push' in args and not refused:\n"
                "        refused.append(1)\n"
                "        open(%r, 'w').close()\n"
                "        return 1, '', \"error: cannot lock ref 'refs/heads/lease/x': Unable to create the lock: File exists.\"\n"
                "    return real(repo, args, *rest, **kwargs)\n"
                "lease._git = refuse_first_push\n") % lock
        proc = self.child(body, self.queued_call(self.remote, ".", self.py_touch_cmd(mark)), **self.queue_env())
        self.assertEqual(proc.returncode, 0, "exit %s: a `cannot lock ref` push with the ref unmoved refused the run: %s"
                         % (proc.returncode, proc.stderr.strip()))
        self.assertTrue(os.path.exists(mark), "the run's command did not run")
        kind = self.last_fields().get("kind")
        self.assertEqual(kind, "unread", "kind=%s: a `cannot lock ref` push with the ref unmoved, want unread" % kind)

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


# The act a case runs writes its marker, so the marker is the proof the command ran. Its exit is the code the case asks for.
ACT_MARK_CODE = "import sys\nwith open(sys.argv[1], 'w') as handle:\n    handle.write('ran')\nsys.exit(int(sys.argv[2]))\n"
# The act copies the lease record as it stands while the act runs: the record `lease run` made, with its holder, pid and child lines. Then
# it adds `self:` and `parent:`, its own pid and its parent's pid, so the case can compare the child line with the process that is the act,
# or with the stand-in that started it (Windows has no same-pid exec).
ACT_RECORD_CODE = (
    "import os, subprocess, sys\n"
    "remote, name, out, git = sys.argv[1:5]\n"
    "text = subprocess.run([git, '--git-dir', remote, 'log', '-1', '--format=%B', 'refs/heads/lease/' + name],\n"
    "                      capture_output=True, text=True).stdout\n"
    "with open(out, 'w', encoding='utf-8') as handle:\n"
    "    handle.write(text + '\\nself: %d\\nparent: %d\\n' % (os.getpid(), os.getppid()))\n"
)
# The remote's pre-receive hook: it refuses a push whose record names a child, the line the run's second record adds. A shell script, which
# git runs on POSIX and on Windows alike.
ACT_REFUSE_CHILD_HOOK = (
    "#!/bin/sh\n"
    "while read old new ref; do\n"
    "    if git cat-file commit \"$new\" | grep -q '^child: '; then\n"
    "        echo 'fixture: the remote refuses a record that names a child' >&2\n"
    "        exit 1\n"
    "    fi\n"
    "done\n"
    "exit 0\n"
)
# The remote's pre-receive hook for the window between a run's handler and its `go`. On a record that names a child it writes the child's pid
# to the file in ACT_SIGNAL_MARK, sends the run a TERM (the run's pid is the record's pid line), and waits until the stand-in is a zombie, so
# the stand-in is down before the push returns. Other pushes pass. The poll ends the moment the stand-in is down; 400 polls bound a case whose
# TERM never lands.
ACT_SIGNAL_CHILD_HOOK = (
    "#!/bin/sh\n"
    "while read old new ref; do\n"
    "    record=$(git cat-file commit \"$new\")\n"
    "    child=$(printf '%s\\n' \"$record\" | sed -n 's/^child: //p')\n"
    "    if [ -n \"$child\" ]; then\n"
    "        run=$(printf '%s\\n' \"$record\" | sed -n 's/^pid: //p')\n"
    "        echo \"$child\" > \"$ACT_SIGNAL_MARK\"\n"
    "        kill -TERM \"$run\"\n"
    "        n=0\n"
    "        while [ \"$n\" -lt 400 ]; do\n"
    "            state=$(ps -o stat= -p \"$child\" 2>/dev/null)\n"
    "            case \"$state\" in ''|Z*) break ;; esac\n"
    "            n=$((n + 1))\n"
    "            sleep 0.05\n"
    "        done\n"
    "    fi\n"
    "done\n"
    "exit 0\n"
)
# The act writes its pid and its parent's pid where the case can read them, then sleeps until the case ends it. The 60 s only bounds a case
# whose kill never comes.
ACT_SLEEP_CODE = (
    "import os, sys, time\n"
    "tmp = sys.argv[1] + '.tmp'\n"
    "with open(tmp, 'w') as handle:\n"
    "    handle.write('%d %d' % (os.getpid(), os.getppid()))\n"
    "os.replace(tmp, sys.argv[1])\n"
    "time.sleep(60)\n"
)


# The act writes its pid and its parent's pid where the case can read them, then waits. A TERM writes the marker at argv[2] and ends the act
# with code 7.
ACT_TERM_CODE = (
    "import os, signal, sys, time\n"
    "def on_term(number, frame):\n"
    "    with open(sys.argv[2], 'w') as handle:\n"
    "        handle.write('term')\n"
    "    sys.exit(7)\n"
    "signal.signal(signal.SIGTERM, on_term)\n"
    "tmp = sys.argv[1] + '.tmp'\n"
    "with open(tmp, 'w') as handle:\n"
    "    handle.write('%d %d' % (os.getpid(), os.getppid()))\n"
    "os.replace(tmp, sys.argv[1])\n"
    "time.sleep(60)\n"
)


class LeaseActLeaseTest(LeaseCase):
    """An act lease: `lease run NAME -- CMD` holds NAME while CMD runs and gives it back when CMD ends, on pass and on fail. Its record names
    the run's pid, so a lease whose recorded pid is dead reads free to take and to run. A plain take keeps no pid and never expires."""

    def act_argv(self, holder, cmd):
        """The `lease run` argv for this case's clone. Its options come before `--`, so none of them lands in the act's command."""
        return [sys.executable, LEASE_CMD, "run", NAME, "--holder", holder, "--repo-dir", self.repo, "--remote", "origin", "--", *cmd]

    def run_act(self, holder, cmd):
        return subprocess.run(self.act_argv(holder, cmd), cwd=self.repo, capture_output=True, text=True, timeout=HANG_S)

    def marker(self, label):
        """The file the act `label` writes when it runs."""
        return os.path.join(self.base, label + ".mark")

    def mark_cmd(self, label, code=0):
        return [sys.executable, "-c", ACT_MARK_CODE, self.marker(label), str(code)]

    def is_free(self):
        """True when the lease reads free: no ref, or a released record."""
        record = lease.read(self.repo, "origin", NAME)
        return record is None or record.released

    def reads_held(self):
        """True when the lease reads held the way `take` and `show` read it: a record that is live. A released record, or one whose recorded
        pid is dead, reads free."""
        record = lease.read(self.repo, "origin", NAME)
        return record is not None and lease.live(record, NAME)

    def wait_dead(self, pid):
        """Poll until no process has `pid`. An orphan that a kill ended is reaped by its init at that process's own pace, so the case waits for it."""
        deadline = time.monotonic() + HANG_S
        while _test_temp.pid_alive(pid):
            if time.monotonic() > deadline:
                self.fail("pid %d is still alive %d s after it was killed" % (pid, HANG_S))
            time.sleep(0.05)

    def wait_child_recorded(self, act_pid):
        """Poll until the lease record names the act as its child: `act_pid` on POSIX, where the stand-in becomes the act. On Windows the stand-in
        runs the act as its child and its pid is the one named, so the act's parent (`self.act_parent`) is accepted there only. Each poll is
        one read; no clock sets the pace."""
        allowed = {str(act_pid)}
        if os.name == "nt":
            allowed.add(str(self.act_parent))
        deadline = time.monotonic() + HANG_S
        while True:
            record = lease.read(self.repo, "origin", NAME)
            if record is not None and record.fields.get("child") in allowed:
                return
            if time.monotonic() > deadline:
                self.fail("the lease record never named the act's pid %d as its child (accepted: %s)" % (act_pid, sorted(allowed)))
            time.sleep(0.05)  # time-pinned-ok: a poll of the remote's record; it ends the moment the child line lands, and HANG_S caps it

    def install_pre_receive(self, text):
        """Write `text` as this case's remote's pre-receive hook. A fixture: the hook runs on every push the case makes to the remote."""
        hook = os.path.join(self.remote, "hooks", "pre-receive")
        with open(hook, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.chmod(hook, 0o755)

    def refuse_child_records(self):
        """Install ACT_REFUSE_CHILD_HOOK as this case's remote's pre-receive hook, and check it refuses a record that names a child and takes a
        plain one. A fixture."""
        self.install_pre_receive(ACT_REFUSE_CHILD_HOOK)
        self.assertIsNotNone(self.make_record("lease %s\nholder: %s" % (NAME, BETA)), "control: the hook refused a plain record")
        with self.assertRaises(subprocess.CalledProcessError, msg="control: the hook took a record that names a child"):
            self.make_record("lease %s\nholder: %s\nchild: 1" % (NAME, ALPHA))

    def put_act_record(self, holder, pid, host=None):
        """The record a live act makes, with `pid` as its holder pid, and `host` as its host line when one is given. A fixture: the case plants it on the remote."""
        message = "lease %s\nholder: %s\nrepo: fixture\ntaken: fixture\npid: %d" % (NAME, holder, pid)
        if host is not None:
            message += "\nhost: " + host
        return self.put_record(message)

    def dead_pid(self):
        """The pid of a child that has ended and been reaped, so no live process holds it."""
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait(timeout=HANG_S)
        self.assertFalse(_test_temp.pid_alive(child.pid), "control: the reaped child's pid still reads alive")
        return child.pid

    def reap(self, proc):
        """Cleanup: end a `lease run` that the case left running."""
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=HANG_S)

    def start_sleeping_act(self):
        """Start `lease run` for ALPHA over a command that sleeps, and leave both running. -> (the run, the act's pid)."""
        return self.start_act(ACT_SLEEP_CODE)

    def start_act(self, code, *args):
        """Start `lease run` for ALPHA over `python -c CODE PIDFILE ARGS...`, and leave both running. -> (the run, the act's pid). The act writes its
        pid and its parent's pid to PIDFILE; the parent's pid is left in `self.act_parent`. Waits by polling for that file: the poll ends the
        moment the file appears, and a run that ends first fails the case."""
        pid_file = os.path.join(self.base, "act.pid")
        err_path = os.path.join(self.base, "act.err")
        with open(os.path.join(self.base, "act.out"), "w") as out, open(err_path, "w") as err:
            proc = subprocess.Popen(self.act_argv(ALPHA, [sys.executable, "-c", code, pid_file, *args]), cwd=self.repo, stdout=out,
                                    stderr=err)
        self.addCleanup(self.reap, proc)
        deadline = time.monotonic() + HANG_S
        while not os.path.exists(pid_file):
            if proc.poll() is not None:
                self.fail("lease run ended (rc=%s) before its command started: %s" % (proc.returncode, read_log(err_path)))
            if time.monotonic() > deadline:
                self.fail("the command never started within %d s" % HANG_S)
            time.sleep(0.05)
        act_pid, self.act_parent = map(int, read_log(pid_file).split())
        self.addCleanup(kill_quiet, act_pid)
        record = lease.read(self.repo, "origin", NAME)
        self.assertIsNotNone(record, "control: the lease is not held while its act runs")
        self.assertEqual(record.fields.get("holder"), ALPHA, "control: the lease is not held by the run's holder while its act runs")
        return proc, act_pid

    def test_run_takes_the_lease_before_cmd_and_its_record_names_the_holder_host_and_the_run_pid(self):
        self.need()
        marker = self.marker("record")
        proc = subprocess.Popen(self.act_argv(ALPHA, [sys.executable, "-c", ACT_RECORD_CODE, self.remote, NAME, marker, REAL_GIT]),
                                cwd=self.repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        out, err = proc.communicate(timeout=HANG_S)
        self.assertEqual(proc.returncode, 0, "lease run did not exit 0 for a passing command: " + out + err)
        lines = read_log(marker).splitlines()
        self.assertIn("holder: " + ALPHA, lines, "the lease was not held by the run's holder while its command ran")
        self.assertIn("pid: %d" % proc.pid, lines, "the lease record does not name the pid of the run that holds it")
        self.assertIn("host: " + " ".join(socket.gethostname().split()), lines, "the act's lease record does not name the host its pid is on")
        own = [line.split(": ", 1)[1] for line in lines if line.startswith("self: ")]
        parent = [line.split(": ", 1)[1] for line in lines if line.startswith("parent: ")]
        self.assertEqual(len(own), 1, "the command did not write its own pid: " + read_log(marker))
        self.assertEqual(len(parent), 1, "the command did not write its parent's pid: " + read_log(marker))
        recorded = [line.split(": ", 1)[1] for line in lines if line.startswith("child: ")]
        self.assertEqual(len(recorded), 1, "the record the command read before it ran has no child line: " + read_log(marker))
        # On Windows the command's parent is the stand-in that the run starts, so that pid is the child too. On POSIX the parent is the run,
        # which the record already names as its pid, so only the command's own pid is the child there.
        allowed = [own[0], parent[0]] if os.name == "nt" else [own[0]]
        self.assertIn(recorded[0], allowed, "the record the command read before it ran names child %s, which is not one of %s: %s" % (recorded[0], allowed, read_log(marker)))

    def test_run_gives_the_lease_back_when_cmd_passes(self):
        self.need()
        done = self.run_act(ALPHA, self.mark_cmd("pass", 0))
        self.assertEqual(done.returncode, 0, "lease run did not exit 0 for a passing command: " + done.stdout + done.stderr)
        self.assertTrue(os.path.isfile(self.marker("pass")), "the passing command did not run")
        self.assertTrue(self.is_free(), "the lease was not given back when the command passed")
        other = self.clone("other")
        self.assertEqual(lease.take(other, "origin", NAME, BETA).status, "taken", "the lease given back by a pass could not be taken")

    def test_run_gives_the_lease_back_and_exits_with_the_command_code_when_cmd_fails(self):
        self.need()
        done = self.run_act(ALPHA, self.mark_cmd("fail", 3))
        self.assertEqual(done.returncode, 3, "lease run did not exit with the command's code 3: " + done.stdout + done.stderr)
        self.assertTrue(os.path.isfile(self.marker("fail")), "the failing command did not run")
        self.assertTrue(self.is_free(), "the lease was not given back when the command failed")

    def test_a_record_the_remote_refuses_stops_the_command_and_the_run_exits_2(self):
        """The record that names the command's pid is refused: the command never runs, the run exits 2, and the lease is given back."""
        self.need()
        self.refuse_child_records()
        done = self.run_act(ALPHA, self.mark_cmd("refused"))
        self.assertEqual(done.returncode, 2, "a run whose record the remote refused did not exit 2: rc=%s %s" % (done.returncode, done.stdout + done.stderr))
        self.assertFalse(os.path.exists(self.marker("refused")), "the command ran although the record that names its pid was refused")
        self.assertTrue(self.is_free(), "the lease was not given back after the remote refused its act's record")

    def test_a_run_under_the_standing_holder_refuses_and_keeps_its_plain_take(self):
        """A run never treats a held lease as its own, even under the holder that holds it."""
        self.need()
        self.assertEqual(self.command("take", NAME, "--holder", ALPHA).returncode, 0, "control: the plain take did not take the lease")
        before = self.ref_sha()
        done = self.run_act(ALPHA, self.mark_cmd("standing"))
        self.assertEqual(done.returncode, 1, "a run under the standing holder did not refuse the lease it already holds: rc=%s %s" % (done.returncode, done.stdout + done.stderr))
        self.assertFalse(os.path.exists(self.marker("standing")), "the command ran under a lease its holder already held")
        self.assertEqual(self.ref_sha(), before, "the refused run changed the standing take")
        other = self.clone("other")
        self.assertEqual(lease.take(other, "origin", NAME, BETA).status, "held", "the standing take could be taken over after a refused run under its holder")

    def test_a_second_run_while_its_act_holds_the_lease_refuses_and_never_runs_its_command(self):
        """The holder's second run while its own act is live refuses, as a run under another holder does."""
        self.need()
        self.start_sleeping_act()
        before = self.ref_sha()
        done = self.run_act(ALPHA, self.mark_cmd("second"))
        self.assertEqual(done.returncode, 1, "a second lease run under the holder of a live act did not refuse: rc=%s %s" % (done.returncode, done.stdout + done.stderr))
        self.assertFalse(os.path.exists(self.marker("second")), "the second run's command ran while its own live act held the lease")
        self.assertEqual(self.ref_sha(), before, "the refused second run changed the lease record")
        self.assertTrue(self.reads_held(), "the refused second run ended the lease its live act holds")

    def test_run_refuses_a_lease_another_live_holder_holds_and_never_runs_cmd(self):
        self.need()
        self.assertEqual(lease.take(self.repo, "origin", NAME, ALPHA).status, "taken", "control: the plain take did not take the lease")
        before = self.ref_sha()
        done = self.run_act(BETA, self.mark_cmd("held"))
        self.assertEqual(done.returncode, 1, "lease run did not refuse a lease another live holder holds: rc=%s %s" % (done.returncode, done.stdout + done.stderr))
        self.assertIn(ALPHA, done.stdout + done.stderr, "the refusal did not name the holder")
        self.assertFalse(os.path.exists(self.marker("held")), "the command ran although another live holder held the lease")
        self.assertEqual(self.ref_sha(), before, "the refused run changed the lease record")

    def test_a_take_reads_free_when_the_recorded_pid_is_dead_and_a_live_pid_still_holds(self):
        self.need()
        self.assertEqual(self.command("take", NAME, "--holder", ALPHA).returncode, 0, "control: the plain take did not take the lease")
        self.assertEqual(lease.take(self.repo, "origin", NAME, BETA).status, "held",
                         "control: a plain take was freed by its taker's exit")
        self.put_act_record(ALPHA, os.getpid())
        self.assertEqual(lease.take(self.repo, "origin", NAME, BETA).status, "held",
                         "control: a record whose recorded pid is alive did not hold against a take")
        dead = self.dead_pid()
        self.put_act_record(ALPHA, dead)
        result = lease.take(self.repo, "origin", NAME, BETA)
        self.assertEqual(result.status, "taken", "a lease whose recorded pid is dead reads held to take: status %s" % result.status)

    def test_a_run_takes_a_lease_whose_recorded_pid_is_dead(self):
        self.need()
        self.put_act_record(ALPHA, self.dead_pid())
        done = self.run_act(BETA, self.mark_cmd("dead-pid"))
        self.assertEqual(done.returncode, 0, "lease run refused a lease whose recorded pid is dead: " + done.stdout + done.stderr)
        self.assertTrue(os.path.isfile(self.marker("dead-pid")), "the command did not run over a lease whose recorded pid is dead")

    def test_show_reads_free_for_an_act_lease_whose_pid_is_dead(self):
        self.need()
        self.put_act_record(ALPHA, os.getpid())
        live = self.command("show", NAME)
        self.assertEqual(live.returncode, 0, "control: show did not exit 0 for a live act lease: " + live.stdout + live.stderr)
        self.assertIn("held by " + ALPHA, live.stdout, "control: show did not name the holder of a live act lease: " + live.stdout)
        self.put_act_record(ALPHA, self.dead_pid())
        done = self.command("show", NAME)
        self.assertEqual(done.returncode, 0, "show on a dead act lease did not exit 0: " + done.stdout + done.stderr)
        self.assertNotIn("held", done.stdout, "show reads a dead act lease as held, where take reads it free: " + done.stdout)
        self.assertIn("free", done.stdout, "show does not say a dead act lease is free: " + done.stdout)

    def test_give_by_another_holder_on_a_dead_act_lease_reads_free_and_changes_nothing(self):
        self.need()
        self.put_act_record(ALPHA, self.dead_pid())
        before = self.ref_sha()
        done = self.command("give", "back", NAME, "--holder", BETA)
        self.assertEqual(done.returncode, 0, "give by another holder on a dead act lease was refused, where take reads it free: rc=%s %s" % (done.returncode, done.stdout + done.stderr))
        self.assertIn("free", done.stdout, "give did not read the dead act lease as free: " + done.stdout)
        self.assertEqual(self.ref_sha(), before, "a give on a dead act lease moved its record")

    def test_show_reads_unknown_for_an_act_lease_held_on_another_host(self):
        self.need()
        here = " ".join(socket.gethostname().split())
        self.put_act_record(ALPHA, os.getpid(), host=here)
        live = self.command("show", NAME)
        self.assertEqual(live.returncode, 0, "control: show did not exit 0 for a live act lease on this host: " + live.stdout + live.stderr)
        self.assertIn("held by " + ALPHA, live.stdout, "control: show did not name the holder of a live act lease on this host: " + live.stdout)
        self.put_act_record(ALPHA, self.dead_pid(), host="other-host.example")
        done = self.command("show", NAME)
        self.assertEqual(done.returncode, 2, "show did not read an act lease held on another host as UNKNOWN: rc=%s %s" % (done.returncode, done.stdout + done.stderr))
        self.assertNotIn("free", done.stdout + done.stderr, "show read an act lease held on another host as free: " + done.stdout + done.stderr)

    def test_take_and_run_refuse_an_act_lease_held_on_another_host_and_run_nothing(self):
        self.need()
        self.put_act_record(ALPHA, self.dead_pid(), host="other-host.example")
        before = self.ref_sha()
        took = self.command("take", NAME, "--holder", BETA)
        self.assertEqual(took.returncode, 2, "take took an act lease held on another host: rc=%s %s" % (took.returncode, took.stdout + took.stderr))
        self.assertIn("UNKNOWN", took.stdout + took.stderr, "take did not read the act lease on another host as UNKNOWN: " + took.stdout + took.stderr)
        done = self.run_act(BETA, self.mark_cmd("other-host"))
        self.assertEqual(done.returncode, 2, "run did not refuse an act lease held on another host: rc=%s %s" % (done.returncode, done.stdout + done.stderr))
        self.assertFalse(os.path.exists(self.marker("other-host")), "the command ran over an act lease held on another host")
        self.assertEqual(self.ref_sha(), before, "a refused take or run changed the lease record on another host's act lease")

    def test_holds_is_false_for_an_act_lease_whose_recorded_pids_are_dead(self):
        self.need()
        self.put_act_record(ALPHA, os.getpid())
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "control: holds did not pass the holder of a live act lease")
        self.put_act_record(ALPHA, self.dead_pid())
        self.assertFalse(lease.holds(self.repo, "origin", NAME, ALPHA), "holds passed the holder of an act lease whose recorded pid is dead")

    def test_holds_raises_unknown_for_an_act_lease_recorded_on_another_host(self):
        self.need()
        here = " ".join(socket.gethostname().split())
        self.put_act_record(ALPHA, os.getpid(), host=here)
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "control: holds did not pass the holder of a live act lease on this host")
        self.put_act_record(ALPHA, self.dead_pid(), host="other-host.example")
        with self.assertRaises(lease.Unknown, msg="holds did not raise Unknown for an act lease held on another host"):
            lease.holds(self.repo, "origin", NAME, ALPHA)

    def test_a_killed_run_keeps_its_lease_while_its_act_lives_and_frees_it_once_both_are_dead(self):
        self.need()
        proc, act_pid = self.start_sleeping_act()
        if os.name == "nt":
            self.addCleanup(kill_quiet, self.act_parent)  # the stand-in the record names on Windows: a failed case must not leak it
        self.assertTrue(_test_temp.pid_alive(act_pid), "scope: the act is not running when its run is killed")
        self.wait_child_recorded(act_pid)
        proc.kill()
        proc.wait(timeout=HANG_S)
        self.assertTrue(_test_temp.pid_alive(act_pid), "scope: the act ended with its run; the case needs the act still alive")
        self.assertTrue(self.reads_held(), "a lease whose run was killed reads free while its act still lives")
        other = self.clone("other")
        self.assertEqual(lease.take(other, "origin", NAME, BETA).status, "held", "a take by another holder got a lease whose act still lives")
        kill_quiet(act_pid)
        self.wait_dead(act_pid)
        if os.name == "nt":
            # On Windows the record names the stand-in, not the act. It exits once its act has, but not at once, so the case ends it too.
            kill_quiet(self.act_parent)
            self.wait_dead(self.act_parent)
        self.assertFalse(self.reads_held(), "the lease still reads held after its run and its act are both dead")

    def test_a_plain_take_by_the_act_holder_makes_its_lease_standing_so_it_stays_held_after_the_act(self):
        """A plain take by the holder over its own live act lease makes it a standing take: the record loses its pid, so the lease
        stays held after its act ends."""
        self.need()
        proc, act_pid = self.start_sleeping_act()
        self.assertIn("pid", lease.read(self.repo, "origin", NAME).fields, "control: the act's lease record has no pid line before the plain take")
        files = ["hooks/some_long_module_name_%02d.py" % n for n in range(12)]
        self.put_record(self.ref_message().rstrip() + "\nfiles: " + json.dumps(files))
        taken = self.command("take", NAME, "--holder", ALPHA)
        self.assertEqual(taken.returncode, 0, "the plain take by the act's own holder was refused: " + taken.stdout + taken.stderr)
        self.assertNotIn("pid", lease.read(self.repo, "origin", NAME).fields, "the plain take by the act's own holder kept the act's pid: the lease is not standing")
        self.assertEqual(json.loads(lease.read(self.repo, "origin", NAME).fields.get("files", "null")), files,
                         "the act lease made standing lost its files: line")
        kill_quiet(act_pid)
        proc.wait(timeout=HANG_S)
        other = self.clone("other")
        self.assertEqual(lease.take(other, "origin", NAME, BETA).status, "held", "the standing take could be taken over after its act ended")
        self.assertFalse(self.is_free(), "the standing take read free after its act ended")
        self.assertTrue(lease.holds(self.repo, "origin", NAME, ALPHA), "holds did not pass the holder of a standing lease after its act ended")

    @unittest.skipIf(os.name == "nt", "a TERM sent to one process is a POSIX signal: the Windows run is stopped another way")
    def test_a_term_to_the_run_reaches_its_act_and_the_lease_is_given_back(self):
        self.need()
        term_mark = self.marker("term")
        proc, act_pid = self.start_act(ACT_TERM_CODE, term_mark)
        self.assertTrue(_test_temp.pid_alive(act_pid), "scope: the act is not running when the run is sent its TERM")
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=HANG_S)
        self.assertTrue(os.path.isfile(term_mark), "the act did not get the TERM sent to its run")
        self.assertEqual(proc.returncode, 7, "the run did not exit with its act's code after a TERM: rc=%s" % proc.returncode)
        self.assertTrue(self.is_free(), "the lease was not given back after a TERM ended its act")

    @unittest.skipIf(os.name == "nt", "the hook's TERM to the run is a POSIX signal: on Windows a signal to the run is a CTRL_BREAK to the "
                                      "stand-in's group, so this window is not forced there")
    def test_a_term_between_the_handler_and_go_gives_the_lease_back_and_the_command_never_runs(self):
        """The TERM lands while the run pushes its child record: its handler is installed and `go` has not run. The pre-receive hook sends the
        TERM when that record arrives, and waits for the stand-in to be down before it accepts the push, so the order is forced, not raced."""
        self.need()
        signal_mark = os.path.join(self.base, "signalled")
        os.environ["ACT_SIGNAL_MARK"] = signal_mark
        self.install_pre_receive(ACT_SIGNAL_CHILD_HOOK)
        result = self.run_act(ALPHA, self.mark_cmd("never"))
        self.assertTrue(os.path.isfile(signal_mark), "scope: no TERM landed while the child record was in flight, so the window was not reached: "
                        + result.stderr)
        self.assertEqual(result.returncode, 128 + signal.SIGTERM,
                         "the run did not exit 128 plus SIGTERM after a TERM stopped it before its command started: rc=%s" % result.returncode)
        self.assertIn("the command never ran", result.stderr,
                      "the run did not say the command never ran after a TERM stopped it before the command started")
        self.assertNotIn("Traceback", result.stderr, "the run died with a traceback when a TERM stopped it before its command started")
        self.assertFalse(os.path.exists(self.marker("never")), "the command ran after a TERM that landed before it started")
        self.assertTrue(self.is_free(), "the lease was not given back after a TERM stopped the run before its command started")

    def test_a_killed_act_gives_its_lease_back_when_the_run_ends(self):
        self.need()
        proc, act_pid = self.start_sleeping_act()
        self.assertTrue(_test_temp.pid_alive(act_pid), "scope: the act is not running when it is killed")
        kill_quiet(act_pid)
        proc.wait(timeout=HANG_S)
        self.assertTrue(self.is_free(), "the lease was not given back when its killed act ended")


class LeaseFilesTest(LeaseCase):
    """add_files: the lease holds the files its holder edits, on one uncut JSON `files:` line."""

    BRANCH = "lane/fixture-branch"

    def add(self, repo, paths, holder=ALPHA):
        add_files = getattr(lease, "add_files", None)  # absent: nothing is written, and the case fails on the record it reads
        if add_files:
            add_files(repo, "origin", NAME, holder, paths, branch=self.BRANCH)

    def files(self):
        fields = lease.read(self.repo, "origin", NAME).fields
        self.assertIn("files", fields, "the record holds no files: line")
        return sorted(json.loads(fields["files"]))

    def test_the_holders_files_are_unioned_into_one_uncut_line_that_keeps_the_other_fields(self):
        self.need()
        os.environ["CLAUDE_CODE_HOST_SESSION_ID"] = HOST_LOCAL_ID
        lease.take(self.repo, "origin", NAME, HOST_UUID, roster="triage", topic="fix the guard")
        before = lease.read(self.repo, "origin", NAME).fields
        self.assertTrue({"roster", "topic", "local", "taken"} <= set(before), "control: the take wrote too few fields: %r" % before)
        first = ["hooks/some_long_module_name_%02d.py" % n for n in range(12)] + ["docs/two  spaces.md"]
        self.assertGreater(len(json.dumps(first)), 200, "control: the list is not over the 200-character field cap")
        self.add(self.repo, first, HOST_UUID)
        self.assertEqual(self.files(), sorted(first), "a list over 200 characters did not read back whole")
        self.add(self.repo, [first[0], "new.py"], HOST_UUID)
        self.assertEqual(self.files(), sorted(first + ["new.py"]), "a second add did not union the paths, each once")
        self.assertEqual(sum(line.startswith("files: ") for line in self.ref_message().splitlines()), 1,
                         "the record does not hold exactly one files: line")
        after = lease.read(self.repo, "origin", NAME).fields
        self.assertEqual({key: after.get(key) for key in before}, before, "add_files changed or dropped a field of the take")
        self.assertEqual(after.get("branch"), self.BRANCH, "add_files wrote no branch: line")
        self.assertTrue(after.get("touched"), "add_files wrote no touched: line")
        sha = self.ref_sha()
        self.add(self.repo, ["theirs.py"], BETA)
        self.assertEqual(self.ref_sha(), sha, "a session that does not hold the lease wrote to it")
        lease.give(self.repo, "origin", NAME, HOST_UUID)
        sha = self.ref_sha()
        self.add(self.repo, ["late.py"], HOST_UUID)
        self.assertEqual(self.ref_sha(), sha, "add_files wrote to a given-back lease")

    @unittest.skipIf(os.name == "nt", "the race is a POSIX shell shim on PATH")
    def test_two_clones_that_add_at_once_both_keep_their_files(self):
        """The second clone's add runs in the gap between the first add's read and its push, so that push loses and must union again."""
        self.need()
        lease.take(self.repo, "origin", NAME, ALPHA)
        other = self.clone("other")
        folder = write_shim(os.path.join(self.base, "race"), RACE_SHIM)
        script, marker = os.path.join(folder, "race_add.py"), os.path.join(folder, "fired")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write("import sys\nsys.path.insert(0, %r)\nimport lease\n"
                         "lease.add_files(%r, 'origin', %r, %r, ['b.py'], branch=%r)\n" % (HERE, self.repo, NAME, ALPHA, self.BRANCH))
        env = {"PATH": folder + os.pathsep + os.environ.get("PATH", ""), "REAL_GIT": REAL_GIT, "RACE_MARK": marker,
               "RACE_PY": sys.executable, "RACE_SCRIPT": script, "RACE_OUT": os.path.join(folder, "out.txt")}
        with mock.patch.dict(os.environ, env):
            self.add(other, ["a.py"])
        self.assertTrue(os.path.isfile(marker), "no add pushed, so the second clone's add never ran in the gap")
        self.assertEqual(self.files(), ["a.py", "b.py"], "two clones that added different files did not both survive")


class LeaseStepListTest(LeaseCase):
    """`lease take step-<x>` tells the taker of every other live step lease. It holds nothing back."""

    MINE = "step-own-work"

    def plant(self, name, holder, topic, ago_s=60):
        lease_fixture.plant(self.remote, name, lease_fixture.step_text(name, holder, topic, ago_s))

    def plant_not_listed(self):
        """A given-back step lease and a live lease that is no step: neither is another live step lease."""
        lease_fixture.plant(self.remote, "step-given-back", lease_fixture.released_text("step-given-back"))
        self.plant("triage", "session_delta", "triage-topic")

    def test_a_step_take_lists_each_other_live_step_lease_with_topic_holder_and_age(self):
        self.need()
        self.plant_not_listed()
        self.plant("step-fan-motor", BETA, "thermal-cutout", 3 * 86400 + 3600)
        self.plant("step-valve-seat", "session_gamma", "leaks", 5 * 3600 + 600)
        run = self.command("take", self.MINE, "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "the listing changed the take's exit code: " + run.stdout + run.stderr)
        for slug, topic, holder, age in (("fan-motor", "thermal-cutout", BETA, r"\b3 ?d"),
                                         ("valve-seat", "leaks", "session_gamma", r"\b5 ?h")):
            rows = [line for line in run.stdout.splitlines() if slug in line]
            self.assertEqual(len(rows), 1, "the take does not list the live lease step-%s on one line: %r" % (slug, run.stdout))
            self.assertIn(topic, rows[0], "the listed lease does not name its topic")
            self.assertIn(holder, rows[0], "the listed lease does not name its holder")
            self.assertRegex(rows[0], age, "the listed lease does not give its age")
        self.assertNotIn("given-back", run.stdout, "a given-back lease is listed")
        self.assertNotIn("session_delta", run.stdout, "a lease that is no step is listed")
        self.assertEqual(len([line for line in run.stdout.splitlines() if "own-work" in line and "taken by" not in line]), 0,
                         "the take lists the lease it took as another one")
        other = self.command("take", "pr-7", "--holder", ALPHA)
        self.assertNotIn("fan-motor", other.stdout + other.stderr, "a take of a lease that is no step lists the step leases")

    def test_a_step_take_with_no_other_live_step_lease_prints_no_list(self):
        self.need()
        self.plant_not_listed()
        run = self.command("take", self.MINE, "--holder", ALPHA)
        self.assertEqual(run.stdout.splitlines(), ["lease %s: taken by %s" % (self.MINE, ALPHA), "mail to this role: `~/.claude/bin/mail read`"],
                         "a take with no other live step lease printed more than its own result")
        self.assertNotIn("unknown", run.stderr.lower(), "a good listing read printed unknown")

    @unittest.skipIf(os.name == "nt", "the failing git is a POSIX shell shim on PATH")
    def test_a_failed_listing_read_says_unknown_and_keeps_the_takes_exit_code(self):
        self.need()
        self.plant("step-fan-motor", BETA, "thermal-cutout")
        with mock.patch.dict(os.environ, self.shim_env(LIST_FAILS_SHIM)):
            run = self.command("take", self.MINE, "--holder", ALPHA)
        self.assertEqual(run.returncode, 0, "a failed listing read changed the take's exit code: " + run.stdout + run.stderr)
        self.assertEqual(lease.read(self.repo, "origin", self.MINE).fields.get("holder"), ALPHA, "control: the take did not land")
        said = [line for line in (run.stdout + run.stderr).splitlines() if "unknown" in line.lower()]
        self.assertEqual(len(said), 1, "a failed listing read did not print one unknown line: %r" % (run.stdout + run.stderr))


class LeaseGitEnvTest(LeaseBase):
    def test_a_lease_git_read_sets_gcm_interactive_never_as_well_as_a_prompt_off(self):
        """The git child that a lease read starts gets GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never. A prompt switched
        off alone does not stop Git Credential Manager on Windows (a probe waited to its 25 s timeout), so a read needs both.
        The child start is patched, so no git runs and no network is used."""
        self.need()
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("GCM_INTERACTIVE", None)
        os.environ.pop("GIT_TERMINAL_PROMPT", None)
        done = subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")
        with mock.patch.object(lease._nowindow, "run", return_value=done) as run:
            lease._git(HERE, ["ls-remote", "--heads", "origin"], 5)
        self.assertTrue(run.called, "scope: the lease read started no git child")
        env = run.call_args.kwargs.get("env") or {}
        self.assertEqual(env.get("GIT_TERMINAL_PROMPT"), "0", "scope: the lease read's git child has no prompt switched off")
        self.assertEqual(env.get("GCM_INTERACTIVE"), "never",
                         "the lease read's git child can still open a Git Credential Manager window: GCM_INTERACTIVE is %r"
                         % env.get("GCM_INTERACTIVE"))


if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--stand-in" in argv:
        at = argv.index("--stand-in")
        STAND_IN = argv[at + 1]
        del argv[at:at + 2]
    unittest.main(argv=[sys.argv[0]] + argv)
