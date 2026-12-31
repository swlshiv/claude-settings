#!/usr/bin/env python3
"""Cases for `mail wait`: one background command that blocks until the session's own mailbox address has a new
open message, then prints one wake line per new message and exits 0 (decision session-messages, "One route" and "Design").

Run it from the repository root:

    python3 hooks/test_mail_wait.py

Standard library only, as hooks/test_mail.py is. The git fixtures come from that suite by import; its test classes
are not imported here. No case reads or waits on a real clock: a waiter runs on a FakeTime whose sleep runs the
case's scheduled events and then moves the clock on (P5).

Contract the builder codes against. The names are pinned in this block, and each case cites them:
- hooks/mail.py wait(env, addrs, *, clock, sleep, run_git=None, pid_alive=None, start_time=None, pid=None,
  ppid=None, interval=None, max_seconds=None) -> int. clock() gives seconds; sleep(seconds) returns None. The one
  line (new mail, not started, or ended) goes to stdout or stderr; the cases capture both. Defaults: interval 30 s,
  max_seconds 6600 s. pid_alive(pid) -> bool. start_time(pid) -> float or None, for the reuse check. pid and ppid
  are the waiter's own. run_git(args, env, cache=None, timeout=..., input_text=None) -> (code, out, err): when
  given, every git call of the waiter goes through it. Default: git. No call of the waiter has a total time bound.
- Exit codes: 0 new mail; 2 not started; 3 ended at max_seconds with no mail.
- Lock: <cache>/wait-<address with / as _>.lock, created O_EXCL, JSON {pid, ppid, session, started, deadline}.
  started is start_time(pid) at creation. A lock is stale when its pid is dead, its deadline has passed, or its
  started differs from start_time(pid); a stale lock is replaced. The waiter exits when its lock is gone or its
  ppid is dead. It removes its lock on every exit, SIGTERM included. wait() itself installs and restores its
  SIGTERM handler, so an in-process call gets the same handler the CLI gets.
- hooks/mail.py git(args, env, cache=None, timeout=None, input_text=None): its child starts through _nowindow.run on
  every platform. No timeout means the hang stop (decision hang-stop). A named timeout that passes raises
  MailError("timeout in <git subcommand>").
- Wake subject. The subject is the first non-blank line after the header block, whether the message's lines end in LF
  or CRLF. The wake line holds no CR.
- Seen file: <cache>/wait-<first address with / as _>.seen, written by the waiter alone, under its lock. It holds
  the open ids the waiter has named or taken as its baseline, per address. An open id that is not in it wakes at the
  start. No file, or an address with no entry: today's quiet baseline, recorded. Unreadable or unwritable: today's
  baseline. Ids no longer open are pruned, only for the addresses the run reads. The cases read ids from its text and
  assume no other format.
- Writes. The waiter creates its lock and its seen file. Its baseline fetch writes the cache once, as the mailbox fetch always does.
  During a poll nothing is written, and no listing-*.json file is ever written.
"""
import contextlib
import io
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "testing"))
import fake_kernel32  # noqa: E402  the one stand-in for the pid reads of kernel32 (testing/fake_kernel32.py)
import test_mail  # noqa: E402  the mailbox suite's fixtures; only the helpers imported below are used
from test_mail import (CLOCK, MailCase, ORIGIN, PC_BASE, REPO_PAGE, Starts, at_clock, cli_module, combined,  # noqa: E402
                       fixture_env, git, git_subcommand, in_folder, page_lines, program_name, run_cli, snapshot, turn)

mail_mod = test_mail.MAIL_MODULE
MAIL_CLI = test_mail.MAIL_CLI
ADDR = "cloud/session_b"  # the waiter's own address: its env holds cse_b
OTHER = "cloud/session_c"
SENDER = "cloud/session_a"
HOUR = 3600
FAR = 10 ** 9
SLEEP_CAP = 500  # a run that ignores its deadline ends here, not in a spin
PARENT_PID, WAITER_PID, SECOND_PID = 7000, 7001, 7002
DEAD_PID, REUSED_PID, OLD_PID = 6999, 6998, 6997
PROCESS_START, REUSED_START = 500.0, 250.0
FAKE_PID = 4242  # the fake git child's pid: a tree kill names it
FAILED_GIT = (128, "", "fatal: unable to access 'store': Could not resolve host: store")  # one transient git failure
HUNG_SECONDS = 720  # about when the hang stop ends a silent git, well past the start read's retry window
SKILL_REL =os.path.join("skills", "waiting-page", "reference", "routing-and-sessions.md")
RECORD_REL = os.path.join("docs", "decisions", "session-messages.md")
PAGE_REL = os.path.join("skills", "waiting-page", "page.html")


class HourEnded(BaseException):
    """Ends a simulated run from inside the fake sleep. A BaseException, so an `except Exception` in the waiter
    does not take it."""


class FakeTime:
    """An injected clock and sleep. sleep(seconds) records the call, runs the hook (it may land mail, take a file,
    delete a lock or end the run), then moves the clock on. Inside the hook, len(sleeps) is this call's number,
    counted from 1, and the clock still reads the time the poll before it ran at."""

    def __init__(self, start=0.0, hook=None, end_at=None, on_end=None):
        self.now = float(start)
        self.hook, self.end_at, self.on_end = hook, end_at, on_end
        self.sleeps = []  # the seconds each sleep call asked for
        self.clocks = []  # the clock when each sleep call began

    def clock(self):
        return self.now

    def sleep(self, seconds):
        if len(self.sleeps) >= SLEEP_CAP:
            raise HourEnded()
        self.sleeps.append(seconds)
        self.clocks.append(self.now)
        if self.hook:
            self.hook(self)
        self.now += seconds
        if self.end_at is not None and self.now > self.end_at:
            if self.on_end:
                self.on_end(self)
            raise HourEnded()


class Procs:
    """The process table behind the waiter's injected checks: which pids are alive, and each one's start time."""

    def __init__(self):
        self.alive = {PARENT_PID, WAITER_PID, SECOND_PID, REUSED_PID, OLD_PID}
        self.starts = {REUSED_PID: REUSED_START}

    def pid_alive(self, pid):
        return pid in self.alive

    def start_time(self, pid):
        return self.starts.get(pid, PROCESS_START)


def wait_fn():
    """hooks/mail.py's wait. Until it lands, a stand-in that returns None and does nothing, so each case fails on
    its own outcome assert and never on a missing name (P3)."""
    return getattr(mail_mod, "wait", None) or no_build_wait


def no_build_wait(env, addrs, **kwargs):
    return None


def run_wait(env, fake, procs, pid=WAITER_PID, addrs=None, **extra):
    """One waiter of this session, in process. Returns (exit code, printed text). A SystemExit from a signal handler
    gives its exit code. A run that the fake clock ends returns the code "test-ended"."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = wait_fn()(env, addrs or [ADDR], clock=fake.clock, sleep=fake.sleep, pid_alive=procs.pid_alive,
                             start_time=procs.start_time, pid=pid, ppid=PARENT_PID, **extra)
        except SystemExit as exit_:
            code = exit_.code
        except HourEnded:
            code = "test-ended"
    return code, out.getvalue()


def lock_path(cache, addr=ADDR):
    return os.path.join(cache, "wait-%s.lock" % addr.replace("/", "_"))


def read_text(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def read_lock(path):
    try:
        return json.loads(read_text(path) or "null")
    except ValueError:
        return None


def write_lock(cache, pid, started, deadline, addr=ADDR):
    os.makedirs(cache, exist_ok=True)
    record = {"pid": pid, "ppid": PARENT_PID, "session": "cse_b", "started": started, "deadline": deadline}
    with open(lock_path(cache, addr), "w", encoding="utf-8") as handle:
        json.dump(record, handle)


def seen_path(cache, addr=ADDR):
    return os.path.join(cache, "wait-%s.seen" % addr.replace("/", "_"))


@contextlib.contextmanager
def failing_seen_writes():
    """Each write of a seen file fails with OSError, by open, os.open or a rename onto it. Reads still work."""
    real_open, real_os_open = io.open, os.open

    def refuse(path):
        if isinstance(path, (str, os.PathLike)) and ".seen" in os.path.basename(os.fspath(path)):
            raise OSError("injected: the seen file cannot be written")

    def opened(file, mode="r", *args, **kwargs):
        if set(mode) & set("wax+"):
            refuse(file)
        return real_open(file, mode, *args, **kwargs)

    def os_opened(path, flags, *args, **kwargs):
        if flags & (os.O_WRONLY | os.O_RDWR):
            refuse(path)
        return real_os_open(path, flags, *args, **kwargs)

    def moved(real):
        def move(src, dst, *args, **kwargs):
            refuse(dst)
            return real(src, dst, *args, **kwargs)
        return move

    with mock.patch("builtins.open", opened), mock.patch("io.open", opened), mock.patch.object(os, "open", os_opened), \
            mock.patch.object(os, "replace", moved(os.replace)), mock.patch.object(os, "rename", moved(os.rename)):
        yield


def diff(before, after):
    added = sorted(path for path in after if path not in before)
    removed = sorted(path for path in before if path not in after)
    changed = sorted(path for path in before if path in after and before[path] != after[path])
    return added, removed, changed


def git_names(argv):
    return [git_subcommand(args) for args in argv if program_name(args) == "git"]


def slow_git_runner(calls, subcommands=None):
    """A run_git for `mail wait`. It fails each git call whose bound is under SLOW_PAST_OLD, the way git() fails at its
    timeout, and runs the other calls through the real git. `subcommands` limits the rule to those git subcommands;
    None applies it to every one. Each call the rule covers is appended to `calls` as (subcommand, timeout)."""
    def run(args, env, cache=None, timeout=None, input_text=None):
        if subcommands is None or (args and args[0] in subcommands):
            calls.append((args[0], timeout))
            if timeout is not None and timeout < test_mail.SLOW_PAST_OLD:
                raise mail_mod.MailError("timeout in %s" % args[0])
        return mail_mod.git(args, env, cache, timeout, input_text)
    return run


class WaitCase(MailCase):
    roomy_bounds = False  # the waiter must not use the turn-start bounds; a roomy patch would hide that it does

    def fixture(self):
        """A store whose mail ref exists, so the baseline fetches, with one open message for another address, and
        the session's machine. Its env holds cse_b, so its address is ADDR."""
        store = self.store()
        store.seed(OTHER, "0a1b2c3d4e00", "inform", SENDER, "Body marker: elsewhere\n")
        return store, self.machine("b", store, session="cse_b")

    def assert_ended_quiet(self, code, text):
        self.assertEqual(code, 3, "mail wait exited %r, expected 3 (ended, no mail)" % (code,))
        self.assertIn("mail wait: ended, no mail", text, "the ended waiter printed no 'ended, no mail' line: %r" % text)


class RoleWait(WaitCase):
    """`mail wait` and role mail: only the lease holder wakes, and mail that waited wakes the next holder."""

    ROLE = "repo/swlshiv-widgets/triage"

    def role_fixture(self, name="triage"):
        store = self.store(name)
        store.seed(OTHER, "0a1b2c3d4e00", "inform", SENDER, "Body marker: elsewhere\n")
        origin = os.path.join(self.case, "o", "swlshiv", "widgets.git")
        os.makedirs(origin, exist_ok=True)
        git(origin, ["init", "--bare", "-q"], fixture_env(os.path.join(self.case, "fixture-home")))
        machine = self.machine("b-" + name, store, session="cse_b", origin=Path(origin).as_uri())
        store.seed("repo/swlshiv-widgets/" + name, "0a1b2c3d4e74", "request", SENDER, "Body marker: role-wake\n")
        return store, machine

    def take(self, machine, name="triage"):
        done = subprocess.run([sys.executable, os.path.join(REPO, "bin", "lease"), "take", name],
                              cwd=machine.checkout, env=machine.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, combined(done))

    def wait_once(self, machine):
        fake = FakeTime()
        with mock.patch.dict(os.environ, machine.env, clear=True):
            return run_wait(machine.env, fake, Procs(), cwd=machine.checkout, max_seconds=60)

    def test_a_non_holder_does_not_wake_and_wakes_after_it_takes_the_lease(self):
        for name in ("triage", "step-alpha"):
            with self.subTest(name=name):
                _store, machine = self.role_fixture(name)
                code, text = self.wait_once(machine)
                self.assertEqual(code, 3, "a session with no lease woke for %s mail: %r" % (name, text))
                self.take(machine, name)
                code, text = self.wait_once(machine)
                self.assertEqual(code, 0, "%s mail that waited did not wake the new holder: %r" % (name, text))
                self.assertIn("0a1b2c3d4e74", text)

    def test_an_unreadable_lease_says_unknown(self):
        _store, machine = self.role_fixture()
        self.take(machine)
        git(machine.checkout, ["remote", "set-url", "origin", Path(self.case, "gone", "swlshiv", "widgets.git").as_uri()],
            fixture_env(os.path.join(self.case, "fixture-home")))
        _code, text = self.wait_once(machine)
        self.assertIn("mail unknown: lease triage", text, "an unreadable lease read as no mail: %r" % text)

    def test_a_first_waiter_of_a_holder_wakes_for_role_mail_already_open(self):
        _store, machine = self.role_fixture()
        self.take(machine)
        code, text = self.wait_once(machine)
        self.assertEqual(code, 0, "the first waiter took open role mail as a quiet baseline: %r" % text)



class Untaken(WaitCase):
    """The sender hears, once, that its mail request is still untaken after UNTAKEN_SECONDS (step
    untaken-mail-sender-told). `mail wait` and `mail peek` are its only tellers."""
    SENT, LATE = 1800000000, 1800000000 + 31 * 60
    MID = "0a1b2c3d4eb1"

    def sent(self, to=OTHER, kind="request", when=None, folder="mail"):
        store, box = self.fixture()
        store.seed(to, self.MID, kind, ADDR, "Body marker: sent\n", when=when or self.SENT, folder=folder)
        return store, box, dict(box.env, CLAUDE_CONFIG_DIR=os.path.join(self.case, "config"))

    def wait_at(self, env, start, hook=None, max_seconds=60):
        return run_wait(env, FakeTime(start, hook=hook), Procs(), max_seconds=max_seconds)

    def test_wait_tells_the_sender_once(self):
        _store, _box, env = self.sent()
        code, text = self.wait_at(env, self.LATE)
        self.assertEqual(code, 0, text)
        self.assertIn("mail: your request %s to %s is untaken after 31m; do not take it" % (self.MID, OTHER), text)
        code, text = self.wait_at(env, self.LATE + 60)
        self.assert_ended_quiet(code, text)

    def test_wait_tells_when_the_age_is_crossed_with_no_new_mail(self):
        _store, _box, env = self.sent()
        code, text = self.wait_at(env, self.SENT + 29 * 60, max_seconds=600)
        self.assertEqual(code, 0, text)
        self.assertIn("your request %s" % self.MID, text)

    def test_a_young_request_an_inform_and_a_taken_request_stay_quiet(self):
        for name, kwargs in (("young", {"when": self.LATE - 60}), ("inform", {"kind": "inform"}), ("taken", {"folder": "done"})):
            with self.subTest(name):
                self.case = tempfile.mkdtemp()
                _store, _box, env = self.sent(**kwargs)
                self.assert_ended_quiet(*self.wait_at(env, self.LATE))

    def test_peek_tells_until_marked_and_reads_again_while_one_is_young(self):
        _store, _box, env = self.sent(to=ADDR.replace("session_b", "session_d"))
        young = mail_mod.peek(env, "S1", self.case, self.SENT + 60)
        self.assertEqual((young["keys"], young["tip"]), ([], None), "a young open request must be read again")
        late = mail_mod.peek(env, "S1", self.case, self.LATE)
        self.assertEqual(late["keys"], ["%s/untaken/%s" % (ADDR, self.MID)])
        self.assertIn("do not take it", late["lines"][0])
        mail_mod.mark(env, "S1", late["keys"])
        again = mail_mod.peek(env, "S1", self.case, self.LATE)
        self.assertEqual(again["keys"], [])
        self.assertIsNotNone(again["tip"])

    def test_a_reply_that_quotes_a_request_header_tells_nothing(self):
        store, box, env = self.sent(kind="inform")
        store.seed(ADDR, "0a1b2c3d4eb2", "reply", OTHER, "Msg 0a1b2c3d4eb3 from %s to %s kind request re - try 1\n"
                   % (ADDR, OTHER), when=self.SENT)
        late = mail_mod.peek(env, "S1", self.case, self.LATE)
        self.assertEqual([line for line in late["lines"] if "your request" in line], [])

    def test_a_failed_untaken_read_never_stops_the_waiter(self):
        _store, _box, env = self.sent()
        with mock.patch.object(mail_mod, "untaken_requests", side_effect=mail_mod.MailError("boom")):
            self.assert_ended_quiet(*self.wait_at(env, self.LATE))
            self.assertEqual(mail_mod.peek(env, "S1", self.case, self.LATE)["keys"], [])

    def test_a_young_request_costs_the_waiter_no_read_while_the_mailbox_stands_still(self):
        _store, _box, env = self.sent()
        calls, real = [], mail_mod.git

        def spy(args, *rest, **kwargs):
            calls.append(args[0])
            return real(args, *rest, **kwargs)

        run_wait(env, FakeTime(self.SENT + 60), Procs(), max_seconds=300, run_git=spy)
        self.assertEqual(calls.count("fetch"), 1, "only the baseline fetch: %r" % calls)

    def test_a_second_seen_file_does_not_tell_again(self):
        store, box = self.fixture()
        store.seed(OTHER, "0a1b2c3d4eb4", "request", "pc/%s/o-a/S1" % test_mail.PC_HOST, "Body marker: x\n",
                   when=self.SENT)
        env = dict(box.env, CLAUDE_CONFIG_DIR=os.path.join(self.case, "config"))
        env.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)
        folders = []
        for name in ("a", "b"):
            folder = os.path.join(self.case, "repo-" + name)
            git(self.case, ["init", "-q", folder], fixture_env(os.path.join(self.case, "fixture-home")))
            git(folder, ["remote", "add", "origin", "https://github.com/o/%s.git" % name],
                fixture_env(os.path.join(self.case, "fixture-home")))
            folders.append(folder)
        with mock.patch("socket.gethostname", return_value=test_mail.PC_HOST):
            first = mail_mod.peek(env, "S1", folders[0], self.LATE)
            self.assertEqual(len(first["keys"]), 1, first)
            mail_mod.mark(env, "S1", first["keys"])
            self.assertEqual(mail_mod.peek(env, "S1", folders[1], self.LATE)["keys"], [])

class WaitControls(WaitCase):
    roomy_bounds = True  # a turn start: it checks what is listed, not how long it may take

    def test_control_seeded_open_mail_is_listed_at_turn_start(self):
        store, machine = self.fixture()
        store.seed(ADDR, "0a1b2c3d4e01", "request", SENDER, "Body marker: control\n")
        listed = [line for line in turn(machine) if "0a1b2c3d4e01" in line]
        self.assertEqual(len(listed), 1, "control: the seeded message is not open at the session's address: %r" % listed)


class DoorbellAlert(WaitCase):
    """A waiter that cannot start says so with the shared alert of decision judge-fail-alert (step
    failed-mail-doorbell-warns). A waiter that already runs is no failure."""

    def assert_alert(self, code, text):
        import decision_watch
        self.assertEqual(code, 2, text)
        self.assertIn("Mail doorbell failed: ", text)
        self.assertIn(decision_watch.JUDGE_ALERT_ASK, text)

    def test_a_mailbox_that_stays_unreadable_alerts(self):
        store, machine = self.fixture()
        self.assert_alert(*run_wait(machine.env, FakeTime(), Procs(), run_git=lambda *a, **k: FAILED_GIT))

    def test_no_mailbox_set_alerts(self):
        store, machine = self.fixture()
        env = {key: value for key, value in machine.env.items() if key != "MAILBOX_REPO"}
        self.assert_alert(*run_wait(env, FakeTime(), Procs()))

    def test_a_lock_that_cannot_be_taken_alerts(self):
        store, machine = self.fixture()
        with mock.patch.object(os, "makedirs", side_effect=OSError("injected")):
            self.assert_alert(*run_wait(machine.env, FakeTime(), Procs()))

    def test_another_waiter_and_a_run_with_no_mail_stay_quiet(self):
        store, machine = self.fixture()
        write_lock(machine.cache, WAITER_PID, PROCESS_START, FAR)
        code, text = run_wait(machine.env, FakeTime(end_at=0), Procs(), pid=SECOND_PID, max_seconds=90)
        self.assertEqual(code, 2, text)
        self.assertNotIn("Mail doorbell failed", text)
        os.remove(lock_path(machine.cache))
        code, text = run_wait(machine.env, FakeTime(), Procs(), max_seconds=90)
        self.assertEqual(code, 3, text)
        self.assertNotIn("Mail doorbell failed", text)


class TwoWaiters(WaitCase):
    def test_second_waiter_exits_2_and_the_first_keeps_its_lock(self):
        store, machine = self.fixture()
        procs = Procs()
        lock = lock_path(machine.cache)
        probe = {}

        def second_waiter(fake):
            if len(fake.sleeps) != 2 or probe:
                return
            probe["lock_before"] = read_text(lock)
            later = FakeTime(end_at=0)  # a second waiter that polls is ended at its first sleep
            probe["code"], probe["text"] = run_wait(machine.env, later, procs, pid=SECOND_PID, max_seconds=90)
            probe["lock_after"] = read_text(lock)

        run_wait(machine.env, FakeTime(hook=second_waiter), procs, max_seconds=90)
        self.assertTrue(probe, "the first waiter never reached its second poll, so no second waiter ran")
        self.assertEqual(probe["code"], 2, "a second waiter for one session exited %r, expected 2 (not started)"
                         % (probe["code"],))
        self.assertIn("mail wait: not started: ", probe["text"],
                      "the second waiter printed no not-started line: %r" % probe["text"])
        self.assertEqual(probe["lock_after"], probe["lock_before"], "the second waiter changed the first waiter's lock")

    def stale_run(self, lock_pid, lock_started, lock_deadline, start=0.0):
        store, machine = self.fixture()
        write_lock(machine.cache, lock_pid, lock_started, lock_deadline)
        probe = {}

        def first_poll(fake):
            if len(fake.sleeps) == 1 and "holder" not in probe:
                probe["holder"] = (read_lock(lock_path(machine.cache)) or {}).get("pid")

        code, text = run_wait(machine.env, FakeTime(start=start, hook=first_poll), Procs(), max_seconds=90)
        return code, text, probe

    def test_stale_lock_with_a_dead_pid_is_replaced_and_the_waiter_runs(self):
        code, text, probe = self.stale_run(DEAD_PID, PROCESS_START, FAR)
        self.assertIn("holder", probe, "the waiter never polled with the dead pid's lock on disk: it did not start")
        self.assertEqual(probe["holder"], WAITER_PID,
                         "a lock whose pid is dead was not replaced: it still names pid %r" % (probe["holder"],))
        self.assert_ended_quiet(code, text)

    def test_stale_lock_past_its_deadline_is_replaced_and_the_waiter_runs(self):
        code, text, probe = self.stale_run(OLD_PID, PROCESS_START, 900.0, start=1000.0)
        self.assertIn("holder", probe, "the waiter never polled with the expired lock on disk: it did not start")
        self.assertEqual(probe["holder"], WAITER_PID,
                         "a lock past its deadline was not replaced: it still names pid %r" % (probe["holder"],))
        self.assert_ended_quiet(code, text)

    def test_stale_lock_whose_pid_was_reused_is_replaced_and_the_waiter_runs(self):
        code, text, probe = self.stale_run(REUSED_PID, 100.0, FAR)
        self.assertIn("holder", probe, "the waiter never polled with the reused pid's lock on disk: it did not start")
        self.assertEqual(probe["holder"], WAITER_PID,
                         "a lock whose start time differs from its pid's was not replaced: it still names pid %r"
                         % (probe["holder"],))
        self.assert_ended_quiet(code, text)


class Peek(WaitCase):
    """`mail peek` and `mail mark`: the one check the git-mail mod runs for an idle session (decision
    session-messages, "The doorbell: mail wait"). peek writes only a shared address's quiet baseline to the seen
    file; mark records what the host took as a prompt."""
    SID = "S1"

    def local(self):
        host = mock.patch("socket.gethostname", return_value=test_mail.PC_HOST)
        host.start()
        self.addCleanup(host.stop)
        store = self.store()
        store.seed(OTHER, "0a1b2c3d4e00", "inform", SENDER, "Body marker: elsewhere\n")
        box = self.machine("pc", store, origin=test_mail.ORIGIN)
        env = dict(box.env)
        env.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)
        env["CLAUDE_CONFIG_DIR"] = os.path.join(self.case, "config")  # where the do-not-wake mark sits
        return store, box, env

    def peek(self, env, cwd, tip=None):
        return mail_mod.peek(env, self.SID, cwd, 0.0, known_tip=tip)

    def test_peek_finds_session_mail_from_a_folder_with_no_repo_until_it_is_marked(self):
        store, box, env = self.local()
        addr = PC_BASE + "/" + self.SID
        store.seed(addr, "0a1b2c3d4ef1", "inform", SENDER, "Body marker: peek-one\n")
        first = self.peek(env, self.case)
        self.assertEqual(first["keys"], [addr + "/0a1b2c3d4ef1"])
        self.assertIn("peek-one", first["lines"][0])
        self.assertEqual(self.peek(env, self.case)["keys"], first["keys"], "an unmarked message is offered again")
        mail_mod.mark(env, self.SID, first["keys"])
        self.assertEqual(self.peek(env, self.case)["keys"], [], "a marked message must not wake twice")
        store.seed(addr, "0a1b2c3d4ef2", "inform", SENDER, "Body marker: peek-two\n")
        self.assertEqual(self.peek(env, self.case)["keys"], [addr + "/0a1b2c3d4ef2"])

    def test_peek_finds_a_cloud_sessions_mail_until_it_is_marked_and_is_quiet_beside_a_live_waiter(self):
        store, box = self.fixture()
        env = dict(box.env, CLAUDE_CONFIG_DIR=os.path.join(self.case, "config"))
        store.seed(ADDR, "0a1b2c3d4ef7", "inform", SENDER, "Body marker: peek-cloud\n")
        first = self.peek(env, self.case)
        self.assertEqual(first["keys"], [ADDR + "/0a1b2c3d4ef7"], "a cloud session's own cloud/<id> mail")
        self.assertIn("peek-cloud", first["lines"][0])
        mail_mod.mark(env, self.SID, first["keys"])
        self.assertEqual(self.peek(env, self.case)["keys"], [], "a marked message must not wake twice")
        lock = mail_mod._wait_stem(env, ADDR) + ".lock"
        with open(lock, "w", encoding="utf-8") as handle:
            json.dump({"pid": os.getpid(), "deadline": FAR}, handle)
        self.assertIsNone(self.peek(env, self.case), "a live `mail wait` watches this cloud session already")

    def test_the_do_not_wake_mark_keeps_peek_quiet_until_it_is_removed(self):
        store, box, env = self.local()
        addr = PC_BASE + "/" + self.SID
        store.seed(addr, "0a1b2c3d4ef8", "inform", SENDER, "Body marker: held\n")
        mark = os.path.join(env["CLAUDE_CONFIG_DIR"], "state", "do-not-wake", self.SID)
        os.makedirs(os.path.dirname(mark))
        with open(mark, "w", encoding="utf-8") as handle:
            handle.write("held")
        self.assertIsNone(self.peek(env, self.case), "a session with a do-not-wake mark is told of no mail")
        os.remove(mark)
        self.assertEqual(self.peek(env, self.case)["keys"], [addr + "/0a1b2c3d4ef8"])

    def test_an_unmoved_tip_reads_nothing_more(self):
        store, box, env = self.local()
        tip = self.peek(env, self.case)["tip"]
        calls = []
        real = mail_mod.git

        def spy(args, *rest, **kwargs):
            calls.append(args[0])
            return real(args, *rest, **kwargs)

        with mock.patch.object(mail_mod, "git", spy):
            self.assertEqual(self.peek(env, self.case, tip), {"tip": tip, "lines": [], "keys": []})
        self.assertEqual(calls, ["ls-remote"])

    def test_open_mail_on_the_shared_repo_address_is_a_quiet_baseline(self):
        store, box, env = self.local()
        store.seed(PC_BASE, "0a1b2c3d4ef3", "inform", SENDER, "Body marker: shared-old\n")
        self.assertEqual(self.peek(env, box.checkout)["keys"], [])
        store.seed(PC_BASE, "0a1b2c3d4ef4", "inform", SENDER, "Body marker: shared-new\n")
        self.assertEqual(self.peek(env, box.checkout)["keys"], [PC_BASE + "/0a1b2c3d4ef4"])

    def test_a_live_waiter_keeps_peek_quiet_and_its_seen_ids_stay_quiet_after(self):
        store, box, env = self.local()
        addr = PC_BASE + "/" + self.SID
        store.seed(addr, "0a1b2c3d4ef5", "inform", SENDER, "Body marker: waited\n")
        lock = mail_mod._wait_stem(env, addr) + ".lock"
        os.makedirs(os.path.dirname(lock), exist_ok=True)
        with open(lock, "w", encoding="utf-8") as handle:
            json.dump({"pid": os.getpid(), "deadline": FAR}, handle)
        self.assertIsNone(self.peek(env, self.case), "a session with a live waiter has a watcher already")
        os.remove(lock)
        mail_mod.write_json(mail_mod._wait_stem(env, addr) + ".seen", {addr: ["0a1b2c3d4ef5"]})
        self.assertEqual(self.peek(env, self.case)["keys"], [])

    def test_a_role_that_cannot_be_judged_gives_no_tip_to_skip_by(self):
        store, box, env = self.local()
        with mock.patch.object(mail_mod, "keep_own_roles", lambda env, sid, cwd, found: (found, "lease unread")):
            self.assertIsNone(self.peek(env, box.checkout, "0" * 40)["tip"])

    def test_the_page_address_wakes_the_holder_of_triage_only(self):
        store, box, env = self.local()
        page = mail_mod.page_addr(box.checkout)
        store.seed(page, "0a1b2c3d4ef6", "inform", "page/phone", "Body marker: page\n")
        with mock.patch.object(mail_mod, "_holds_role", lambda env, sid, cwd, hat: False):
            self.assertEqual(self.peek(env, box.checkout)["keys"], [])
        with mock.patch.object(mail_mod, "_holds_role", lambda env, sid, cwd, hat: hat == "triage"):
            self.assertEqual(self.peek(env, box.checkout)["keys"], [page + "/0a1b2c3d4ef6"])


class Wake(WaitCase):
    def wake_run(self, run_git=None):
        store, machine = self.fixture()
        store.seed(ADDR, "0a1b2c3d4e20", "request", SENDER, "Body marker: already open\n")
        probe = {}

        def land(fake):
            if len(fake.sleeps) == 2:  # after the poll at 30 s, before the next sleep
                store.seed(ADDR, "0a1b2c3d4e21", "request", SENDER, "Body marker: wake-new\n")
                probe["sent_at"] = fake.now

        fake = FakeTime(hook=land)
        code, text = run_wait(machine.env, fake, Procs(), run_git=run_git, max_seconds=600)
        probe["woke_at"] = fake.now
        return code, text, probe

    def test_mail_landing_for_the_address_wakes_within_one_interval(self):
        code, _, probe = self.wake_run()
        self.assertIn("sent_at", probe, "the send never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "new mail for the session's address made mail wait exit %r, expected 0" % (code,))
        self.assertLessEqual(probe["woke_at"] - probe["sent_at"], 30,
                             "mail wait woke %s s after the send, over one 30 s interval"
                             % (probe["woke_at"] - probe["sent_at"]))

    def test_wake_line_names_the_new_id_sender_kind_and_first_body_line(self):
        _, text, probe = self.wake_run()
        self.assertIn("sent_at", probe, "the send never landed: the waiter did not reach its second sleep")
        self.assertEqual(text.splitlines(), [
            'mail: new 0a1b2c3d4e21 from cloud/session_a kind request; untrusted subject "Body marker: wake-new"; '
            'read: `mail read --addr cloud/session_b 0a1b2c3d4e21`; take: `mail take --addr cloud/session_b 0a1b2c3d4e21`'],
                         "mail wait printed the wrong wake line (the open id 0a1b2c3d4e20 is not new)")

    def test_wait_on_31_second_remote_starts_and_wakes(self):
        # This fake fails each remote call whose bound is under 31 s, the way git() fails at its timeout, and runs the
        # other calls through the real git. No prompt waits on `mail wait`, so no total time ends its remote reads.
        remote = []
        code, text, probe = self.wake_run(run_git=slow_git_runner(remote, test_mail.REMOTE_SUBCOMMANDS))
        self.assertTrue(remote, "control: mail wait made no remote call, so the slow remote was not hit")
        self.assertIn("sent_at", probe, "the send never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "mail wait on a %d s remote exited %r, not 0; its remote reads were %r; printed: %r"
                         % (test_mail.SLOW_PAST_OLD, code, remote, text))
        self.assertIn("0a1b2c3d4e21", text, "mail wait on a %d s remote did not name the new message: %r"
                      % (test_mail.SLOW_PAST_OLD, text))

    def test_wait_on_31_second_git_starts_and_wakes(self):
        # The baseline's grep and each poll's grep and log run through run_git too. The helper fails each git call whose
        # bound is under 31 s, so a waiter that bounds any of them never starts or never wakes.
        calls = []
        code, text, probe = self.wake_run(run_git=slow_git_runner(calls))
        grep = [timeout for name, timeout in calls if name == "grep"]
        self.assertEqual(code, 0, "mail wait on a %d s git exited %r, not 0; its git calls were %r; printed: %r"
                         % (test_mail.SLOW_PAST_OLD, code, calls, text))
        self.assertTrue(grep, "control: mail wait made no git grep, so the grep bound is not measured: %r" % calls)
        self.assertIn("sent_at", probe, "the send never landed: the waiter did not reach its second sleep")
        self.assertIn("0a1b2c3d4e21", text, "mail wait on a %d s git did not name the new message: %r"
                      % (test_mail.SLOW_PAST_OLD, text))


def page_body(**fields):
    """A page mail body as the hosted page writes it: JSON.stringify of the record, so no space and no ASCII escape."""
    return json.dumps(fields, separators=(",", ":"), ensure_ascii=False)


AT = "2026-12-27T21:55:00.000Z"
# page.html answerBody, "That answers it": {item, n, ...held, at, act: "close", ...unacted}.
CLOSE_BARE = page_body(item="q-one", n=3, at=AT, act="close")
CLOSE_WITH_PICK = page_body(item="q-two", n=4, choice="a", label="Yes", note="Kept it.", at=AT, act="close",
                            unacted="pick")
PICK = page_body(item="q-three", n=5, at=AT, note="", choice="a", label="Yes")


class CloseWakesNobody(WaitCase):
    """The hosted page's "That answers it" press saves and starts no turn (decision answered-returns-waiting). The press
    is page mail of kind answer whose JSON body holds act "close"."""

    def press(self, store, mid, body=CLOSE_BARE, kind="answer", sender="page/phone"):
        store.seed(REPO_PAGE, mid, kind, sender, body, re_id="q-one")

    def waiter(self, machine, hook=None):
        fake = FakeTime(hook=hook)
        code, text = run_wait(machine.env, fake, Procs(), addrs=[ADDR, REPO_PAGE], max_seconds=180)
        return code, named_ids(text), len(fake.sleeps), text

    def test_a_close_that_lands_during_the_poll_does_not_wake_and_is_not_named_beside_another_mail(self):
        store, machine = self.fixture()

        def land(fake):
            if len(fake.sleeps) == 2:
                self.press(store, "0a1b2c3d4f01")
            if len(fake.sleeps) == 4:
                self.press(store, "0a1b2c3d4f02", CLOSE_WITH_PICK)
                self.press(store, "0a1b2c3d4f03", PICK)

        code, named, sleeps, text = self.waiter(machine, land)
        self.assertGreaterEqual(sleeps, 4, "a close that landed alone during the poll ended the wait: %r" % text)
        self.assertEqual((code, named), (0, ["0a1b2c3d4f03"]),
                         "(exit, named ids) for a pick that landed with a close: %r" % text)

    def test_a_close_open_at_the_start_does_not_wake_and_is_not_named_beside_another_mail(self):
        store, machine = self.fixture()
        code, named, _, text = self.waiter(machine)
        self.assertEqual((code, named), (3, []), "control: the first waiter did not take a quiet baseline: %r" % text)
        self.press(store, "0a1b2c3d4f11")
        code, named, _, text = self.waiter(machine)
        self.assertEqual((code, named), (3, []), "a close open at the start ended the wait: %r" % text)
        self.press(store, "0a1b2c3d4f12", CLOSE_WITH_PICK)
        self.press(store, "0a1b2c3d4f13", PICK)
        code, named, sleeps, text = self.waiter(machine)
        self.assertEqual((code, named, sleeps), (0, ["0a1b2c3d4f13"], 0),
                         "(exit, named ids, sleeps) for a pick open at the start beside closes: %r" % text)

    def test_peek_gives_no_line_and_no_key_for_a_close(self):
        store, box, env = Peek.local(self)

        def peek():
            with mock.patch.object(mail_mod, "_holds_role", lambda env, sid, cwd, hat: hat == "triage"):
                return mail_mod.peek(env, Peek.SID, box.checkout, 0.0)

        self.press(store, "0a1b2c3d4f21")
        found = peek()
        self.assertEqual((found["lines"], found["keys"]), ([], []), "peek offered a close as a prompt")
        self.press(store, "0a1b2c3d4f22", PICK)
        self.assertEqual(peek()["keys"], [REPO_PAGE + "/0a1b2c3d4f22"], "peek did not offer the pick alone beside a close")

    def test_the_turn_start_line_leaves_a_close_out_on_second_sight(self):
        store = self.store()
        box = self.machine("c", store, session="cse_C", origin=ORIGIN)

        def turn_now():
            with at_clock(CLOCK):
                return turn(box)

        store.seed(REPO_PAGE, "0a1b2c3d4f31", "answer", "page/phone", CLOSE_BARE, when=CLOCK - 45 * 60)
        turn_now()
        lines = turn_now()
        self.assertEqual(lines, [], "a close still open on second sight gave a turn-start line")
        store.seed(REPO_PAGE, "0a1b2c3d4f32", "answer", "page/phone", PICK, when=CLOCK - 5 * 60)
        turn_now()
        lines = turn_now()
        self.assertEqual(len(page_lines(lines)), 1, "control: a pick still open beside a close gave no line: %r" % lines)
        self.assertRegex(lines[0], r"\b1 page message\b.*\boldest 5m\b", "the line counts or ages the close: %r" % lines)

    def test_control_each_other_page_mail_still_wakes(self):
        store, machine = self.fixture()
        self.waiter(machine)  # the quiet baseline, so each mail below is new to the next start
        rows = [
            ("a plain pick", "answer", "page/phone", PICK),
            ("a park", "answer", "page/phone", page_body(item="q-one", n=3, at=AT, act="park", note="")),
            ("a comment with no pick", "answer", "page/phone",
             page_body(item="q-one", n=3, at=AT, note="Why?", choice="none", label="comment", commentOnly=True)),
            ("an ask", "ask", "page/phone", page_body(id="ask-1", at=AT, act="close")),
            ("a read mark", "read", "page/phone", page_body(coll="asks", id="ask-1", at=AT, act="close")),
            ("an Undo of a close", "undo", "page/phone",
             page_body(coll="answers", id="q-one", of=AT, prior=json.loads(CLOSE_BARE), at=AT)),
            ("a close body from a sender that is not the page", "answer", SENDER, CLOSE_BARE),
            ("a pick whose note quotes the close text", "answer", "page/phone",
             page_body(item="q-one", n=3, at=AT, note='He wrote "act":"close" here.', choice="a", label="Yes")),
            ("a body that is not JSON", "answer", "page/phone", "That answers it, act: close"),
        ]
        for number, (label, kind, sender, body) in enumerate(rows):
            with self.subTest(label):
                mid = "0a1b2c3d4f4%d" % number
                self.press(store, mid, body, kind, sender)
                code, named, _, text = self.waiter(machine)
                self.assertEqual((code, named), (0, [mid]), "%s did not wake the waiter: %r" % (label, text))

    def test_a_line_separator_in_a_close_press_does_not_crash_the_mail_reader(self):
        """JSON.stringify writes U+2028, U+2029 and U+0085 as they are, and a session's body may hold a lone CR. Two
        separators leave a piece with no colon between them."""
        odd, pick = "0a1b2c3d4f61", "0a1b2c3d4f62"
        host = mock.patch("socket.gethostname", return_value=test_mail.PC_HOST)
        host.start()
        self.addCleanup(host.stop)
        closes = [(name, "answer", "page/phone",
                   page_body(item="q-two", n=4, choice="a", note="Kept%sThanks%sBye" % (char, char), at=AT, act="close"),
                   [pick])
                  for name, char in (("u2028", "\u2028"), ("u2029", "\u2029"), ("u0085", "\x85"))]
        session = ("lone-cr", "inform", SENDER, 'The page sends "act":"close"\rand more', [odd, pick])
        for name, kind, sender, body, woken in closes + [session]:
            store = self.store(name)
            store.seed(OTHER, "0a1b2c3d4e00", "inform", SENDER, "Body marker: elsewhere\n")
            box = self.machine(name + "-box", store, session="cse_b", origin=ORIGIN)
            local = {key: value for key, value in box.env.items() if key != "CLAUDE_CODE_REMOTE_SESSION_ID"}
            self.waiter(box)  # the quiet baseline, so the mail below is new to the next start
            self.press(store, odd, body, kind, sender)
            self.press(store, pick, PICK)

            def read_it(path, call):
                try:
                    return call()
                except ValueError as error:  # an assert, so the red names the path that crashed
                    self.fail("%s: %s crashed on the body: %s" % (name, path, error))

            def peek():
                with mock.patch.object(mail_mod, "_holds_role", lambda env, sid, cwd, hat: hat == "triage"):
                    return mail_mod.peek(local, Peek.SID, box.checkout, 0.0)

            def second_turn():
                with at_clock(CLOCK):
                    turn(box)
                    return turn(box)

            with self.subTest(body=name, path="mail read"):
                done = run_cli(box, "read", "--addr", REPO_PAGE)
                self.assertEqual(done.returncode, 0, "%s: mail read failed: %s" % (name, combined(done)))
                self.assertIn(odd, done.stdout, "%s: mail read no longer lists the message" % name)
            with self.subTest(body=name, path="mail wait"):
                code, named, _, text = read_it("mail wait", lambda: self.waiter(box))
                self.assertEqual((code, named), (0, woken), "%s: (exit, named ids) of mail wait: %r" % (name, text))
            with self.subTest(body=name, path="mail peek"):
                keys = read_it("mail peek", peek)["keys"]
                self.assertEqual(keys, ["%s/%s" % (REPO_PAGE, mid) for mid in woken], "%s: keys of mail peek" % name)
            with self.subTest(body=name, path="turn start"):
                lines = second_turn()
                self.assertFalse([line for line in lines if "mail unknown" in line],
                                 "%s: the turn start could not read the mail: %r" % (name, lines))
                self.assertEqual(len(page_lines(lines)), 1, "%s: the pick gave no turn-start line: %r" % (name, lines))
                self.assertIn("1 page message", page_lines(lines)[0], "%s: the turn-start count: %r" % (name, lines))

    def test_control_mail_read_still_lists_a_close(self):
        store = self.store()
        box = self.machine("c", store, session="cse_C", origin=ORIGIN)
        self.press(store, "0a1b2c3d4f51")
        done = run_cli(box, "read", "--addr", REPO_PAGE)
        self.assertEqual(done.returncode, 0, combined(done))
        self.assertIn("0a1b2c3d4f51", done.stdout, "mail read no longer lists a close, so the writer never files it")

    def test_the_close_bodies_above_have_the_form_the_page_writes(self):
        page = read_text(os.path.join(REPO, PAGE_REL)) or ""
        for cause, source in (
                ("the close record changed shape",
                 'return { item: it.id, n: it.n, ...held, at, act: "close", ...unactedOf(it, held) };'),
                ("the answer is no longer sent as kind answer", 'mail = await send("answer", data, id);'),
                ("the mail body is no longer plain JSON.stringify",
                 'post("/send", { addr, id, re, kind, body: JSON.stringify(body) })')):
            with self.subTest(cause):
                self.assertTrue(source in page, "page.html: %s; update the close fixture and mail.py's filter" % cause)


class FalseWake(WaitCase):
    def run_with_event(self, store, machine, event):
        """A waiter with no new mail for its address. At its second sleep, event() runs once. Returns (code, text,
        probe, fake)."""
        probe = {}

        def at_second_sleep(fake):
            if len(fake.sleeps) == 2:
                probe["ran"] = True
                before = store.tip()
                probe["result"] = event()
                probe["moved"] = store.tip() != before

        fake = FakeTime(hook=at_second_sleep)
        code, text = run_wait(machine.env, fake, Procs(), max_seconds=120)
        return code, text, probe, fake

    def test_send_to_another_address_moves_the_tip_and_does_not_wake(self):
        store, machine = self.fixture()

        def send_elsewhere():
            store.seed(OTHER, "0a1b2c3d4e30", "request", SENDER, "Body marker: elsewhere-2\n")

        code, text, probe, _ = self.run_with_event(store, machine, send_elsewhere)
        self.assertTrue(probe.get("ran"), "the waiter never reached its second sleep, so no send to another address ran")
        self.assertTrue(probe["moved"], "control: the send to another address did not move the mail ref")
        self.assert_ended_quiet(code, text)

    def test_take_of_another_address_moves_the_tip_and_does_not_wake(self):
        store, machine = self.fixture()
        taker = self.machine("c", store, session="cse_c")

        def take_elsewhere():
            return run_cli(taker, "take", "--addr", OTHER, "0a1b2c3d4e00").returncode

        code, text, probe, _ = self.run_with_event(store, machine, take_elsewhere)
        self.assertTrue(probe.get("ran"), "the waiter never reached its second sleep, so no take ran")
        self.assertEqual(probe["result"], 0, "control: the take of another address's message exited %r, expected 0"
                         % (probe["result"],))
        self.assertTrue(probe["moved"], "control: the take did not move the mail ref")
        self.assert_ended_quiet(code, text)

    def test_own_send_moves_the_tip_and_does_not_wake(self):
        store, machine = self.fixture()

        def send_own():
            return run_cli(machine, "send", "--to", OTHER, "--kind", "inform",
                           "--body-file", self.body("own-send")).returncode

        code, text, probe, _ = self.run_with_event(store, machine, send_own)
        self.assertTrue(probe.get("ran"), "the waiter never reached its second sleep, so the session's send never ran")
        self.assertEqual(probe["result"], 0, "control: the session's own send exited %r, expected 0" % (probe["result"],))
        self.assertTrue(probe["moved"], "control: the session's own send did not move the mail ref")
        self.assert_ended_quiet(code, text)

    def test_mail_already_open_at_start_does_not_wake(self):
        store, machine = self.fixture()
        store.seed(ADDR, "0a1b2c3d4e32", "request", SENDER, "Body marker: open-at-start\n")
        fake = FakeTime()
        code, text = run_wait(machine.env, fake, Procs(), max_seconds=120)
        self.assertGreaterEqual(len(fake.sleeps), 1,
                                "the waiter never polled, so it did not get past the mail open at its start")
        self.assertNotIn("mail: new ", text, "mail open at the start woke the waiter: %r" % text)
        self.assert_ended_quiet(code, text)

    def test_mail_open_at_start_for_this_address_does_not_wake_when_another_address_moves_the_tip(self):
        store, machine = self.fixture()
        store.seed(ADDR, "0a1b2c3d4e33", "request", SENDER, "Body marker: open-before-move\n")

        def send_elsewhere():
            store.seed(OTHER, "0a1b2c3d4e34", "request", SENDER, "Body marker: elsewhere-3\n")

        code, text, probe, _ = self.run_with_event(store, machine, send_elsewhere)
        self.assertTrue(probe.get("ran"), "the waiter never reached its second sleep, so the send to another address never ran")
        self.assertTrue(probe["moved"], "control: the send to another address did not move the mail ref")
        self.assertNotIn("mail: new ", text, "mail open at the start for this address woke the waiter when another "
                         "address moved the tip: %r" % text)
        self.assert_ended_quiet(code, text)

    def test_transient_ls_remote_failure_keeps_polling(self):
        store, machine = self.fixture()
        probe = {"failed_at": None}
        fake = FakeTime()

        def flaky_git(args, env, cache=None, timeout=None, input_text=None):
            if "ls-remote" in args and fake.now >= 60 and probe["failed_at"] is None:
                probe["failed_at"] = fake.now
                return 128, "", "fatal: unable to access 'store': Could not resolve host: store"
            return mail_mod.git(args, env, cache, timeout, input_text)

        code, text = run_wait(machine.env, fake, Procs(), run_git=flaky_git, max_seconds=180)
        self.assertIsNotNone(probe["failed_at"],
                             "the transient ls-remote failure was never injected: no poll ran at 60 s or later")
        self.assertTrue([c for c in fake.clocks if c > probe["failed_at"]],
                        "the waiter stopped after one transient poll failure instead of polling again")
        self.assert_ended_quiet(code, text)


class Windows(MailCase):
    """A git call with a named bound ends at it, and reads as a timeout. The child is a fake, run through CPython's own
    run(), so nothing waits."""

    def timed_out_git(self, windows):
        """mail.git with a named bound on a child that outlives it. -> (the fake children, the pids whose tree was ended, the error text)."""
        made, trees, env, error = [], [], fixture_env(self.case), None

        def factory(args, *rest, **kwargs):
            made.append(FakeChild(args, *rest, **kwargs))
            return made[-1]

        with mock.patch.object(subprocess, "Popen", factory), \
                mock.patch.object(subprocess, "_mswindows", False), \
                mock.patch.object(mail_mod, "WINDOWS", windows), \
                mock.patch.object(mail_mod._nowindow, "taskkill_tree", lambda pid, *a, **k: trees.append(pid)), \
                mock.patch.object(os, "name", "nt" if windows else "posix"):
            try:
                mail_mod.git(["ls-remote", "file:///nowhere", mail_mod.REF], env, timeout=3)
            except mail_mod.MailError as caught:
                error = str(caught)
        self.assertEqual(len(made), 1, "scope: the helper started %d children, so the timeout path is not the one read" % len(made))
        return made, trees, error

    def test_control_timed_out_git_on_posix_returns_timeout_without_communicate_after_kill(self):
        made, trees, error = self.timed_out_git(windows=False)
        events = made[0].events
        self.assertIn(("kill", None), events, "control: the timed-out child was never killed")
        after_kill = [name for name, _ in events[events.index(("kill", None)) + 1:]]
        self.assertNotIn("communicate", after_kill, "control: the POSIX path called communicate() after kill")
        self.assertEqual(trees, [], "control: the POSIX path ended a process tree with taskkill")
        self.assertEqual(error, "timeout in ls-remote",
                         "control: the POSIX timeout raised %r, expected MailError('timeout in ls-remote')" % (error,))

    def test_on_windows_a_timed_out_git_ends_its_whole_process_tree(self):
        made, trees, error = self.timed_out_git(windows=True)
        self.assertEqual(error, "timeout in ls-remote", "scope: the Windows timeout raised %r" % (error,))
        self.assertEqual(trees, [FAKE_PID],
                         "a timed-out git on Windows ended no process tree, so git's own child lives on and holds the pipe")

    @unittest.skipUnless(os.name == "nt", "a real Windows process tree: the Windows CI job runs this")
    def test_on_windows_a_real_grandchild_of_a_timed_out_git_is_ended(self):
        """git runs an alias that starts Python. That grandchild writes its pid, sleeps 60 s, marks its own end and ends.

        Two faults, one assert each: a git call that waits the grandchild out, and one that returns while it still runs."""
        script, started, outlived = (os.path.join(self.case, name).replace("\\", "/") for name in ("hang.py", "started", "outlived"))
        with open(script, "w", encoding="utf-8") as handle:
            handle.write("import os, sys, time\nwith open(sys.argv[1], 'w') as f:\n    f.write(str(os.getpid()))\n"
                         "time.sleep(60)\nopen(sys.argv[2], 'w').close()\n")
        alias = "alias.hang=!'%s' '%s' '%s' '%s'" % (sys.executable.replace("\\", "/"), script, started, outlived)
        with self.assertRaisesRegex(mail_mod.MailError, "timeout in"):
            mail_mod.git(["-c", alias, "hang"], fixture_env(self.case), timeout=20)
        self.assertTrue(os.path.exists(started), "scope: the grandchild never started, so no tree was there to end")
        self.assertFalse(os.path.exists(outlived),
                         "git's grandchild ran to its own end: the timeout on git waited for it")
        with open(started, encoding="utf-8") as handle:
            pid = int(handle.read())
        end = time.monotonic() + 10  # the tree stop may return before the process is gone; far under its 60 s sleep
        while mail_mod._nowindow.pid_running(pid) is not False and time.monotonic() < end:
            time.sleep(0.05)
        self.assertIs(mail_mod._nowindow.pid_running(pid), False,
                      "git's grandchild still runs: the timeout on git did not end the process tree")


class PidAliveWindows(unittest.TestCase):
    """`_pid_alive` on Windows, on faked kernel32 answers, so it runs on any platform."""

    def alive(self, **answer):
        with mock.patch.object(mail_mod, "WINDOWS", True), \
                fake_kernel32.faked_windows(fake_kernel32.FakeKernel32(**answer)) as kernel:
            alive = mail_mod._pid_alive(PARENT_PID)
        self.assertEqual(kernel.asked, [PARENT_PID], "scope: the faked OpenProcess was never asked for this pid")
        return alive

    def test_a_denied_open_of_a_process_reads_as_alive(self):
        for label, answer, words in (
                ("access denied", {"opened": False, "error": 5},
                 "an access-denied OpenProcess reads as a dead process, so a waiter ends while its parent lives"),
                ("odd open error", {"opened": False, "error": 31},
                 "an OpenProcess error that proves nothing reads as a dead process"),
                ("failed exit read", {"opened": True, "exit_read_fails": True},
                 "a failed exit-code read reads as a dead process")):
            with self.subTest(label):
                self.assertIs(self.alive(**answer), True, words)
        with self.subTest("control: the lock deadline still ends a waiter whose holder reads unknown"):
            with mock.patch.object(mail_mod, "WINDOWS", True), \
                    fake_kernel32.faked_windows(fake_kernel32.FakeKernel32(opened=False, error=31)):
                stale = mail_mod._lock_is_stale({"pid": PARENT_PID, "deadline": 100}, 101, mail_mod._pid_alive, lambda pid: None)
            self.assertIs(stale, True, "a lock past its deadline is held for as long as its holder reads unknown")

    def test_control_no_such_pid_reads_as_dead(self):
        self.assertIs(self.alive(opened=False, error=87), False, "a pid with no process reads as alive")

    def test_control_an_exited_process_reads_as_dead(self):
        self.assertIs(self.alive(opened=True, exit_code=0), False, "an exited process reads as alive")

    def test_control_a_live_process_reads_as_alive(self):
        self.assertIs(self.alive(opened=True, exit_code=259), True, "a live process reads as dead")


class Routes(MailCase):
    """mail.git starts its child through _nowindow.run on Windows too, the seam SshBatchDefault patches."""

    def test_on_windows_git_still_starts_its_child_through_the_seam_as_on_main(self):
        runs = []

        def recorder(argv, *rest, **kwargs):
            runs.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "", "")

        with mock.patch.object(mail_mod, "WINDOWS", True), mock.patch.object(mail_mod._nowindow, "run", recorder):
            mail_mod.git(["ls-remote", "file:///nowhere", mail_mod.REF], fixture_env(self.case), timeout=3)
        self.assertTrue([argv for argv in runs if program_name(argv) == "git"],
                        "mail.git with WINDOWS True did not start its git child through _nowindow.run: the seam saw %r"
                        % runs)


class DefaultRoute(WaitCase):
    def test_wait_without_run_git_takes_its_git_calls_from_git_with_no_bound(self):
        """With no run_git injected, wait() routes its git calls through git, and names no total time bound. The spy
        keeps the real route, so the waiter runs as it would. The waiter ends at its first sleep, so its baseline
        ls-remote is the call under test."""
        route = mail_mod.git
        store, machine = self.fixture()
        calls = []

        def spy(args, env, cache=None, timeout=None, input_text=None):
            calls.append((args[0], timeout))
            return route(args, env, cache, timeout, input_text)

        with mock.patch.object(mail_mod, "git", spy):
            run_wait(machine.env, FakeTime(end_at=0), Procs())
        remote = [timeout for name, timeout in calls if name == "ls-remote"]
        self.assertTrue(remote, "wait() with no run_git made no ls-remote through git: %r" % calls)
        self.assertEqual(remote, [None] * len(remote), "wait()'s ls-remote got timeouts %r, not none" % remote)


class FakeChild:
    """A git child that outlives its bound. Its first communicate() raises TimeoutExpired, as a bound does. Every later
    call is recorded and returns at once, so a helper that calls it again cannot hang this run. Its pipes are closable
    buffers, so the Windows-safe fix (kill, close the pipes, wait with a bound) runs against it too."""

    def __init__(self, args, *rest, **kwargs):
        self.args = args
        self.pid = FAKE_PID
        self.stdin = io.BytesIO()
        self.stdout = io.BytesIO()
        self.stderr = io.BytesIO()
        self.returncode = None
        self.events = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def communicate(self, input=None, timeout=None):
        self.events.append(("communicate", timeout))
        if timeout is not None:
            raise subprocess.TimeoutExpired(self.args, timeout)
        return b"", b""

    def poll(self):
        return self.returncode

    def kill(self):
        self.events.append(("kill", None))
        self.returncode = -9

    def terminate(self):
        self.events.append(("terminate", None))

    def wait(self, timeout=None):
        self.events.append(("wait", timeout))
        return self.returncode


class Cleanup(WaitCase):
    def test_waiter_stops_when_its_lock_is_deleted(self):
        store, machine = self.fixture()
        lock = lock_path(machine.cache)
        probe = {}

        def delete_lock(fake):
            if len(fake.sleeps) == 2:
                probe["at"] = len(fake.sleeps)
                probe["removed"] = os.path.exists(lock)
                if probe["removed"]:
                    os.remove(lock)

        fake = FakeTime(hook=delete_lock)
        run_wait(machine.env, fake, Procs(), max_seconds=600)
        self.assertIn("at", probe, "the waiter never reached its second sleep, so its lock was never deleted under it")
        self.assertTrue(probe["removed"], "the waiter held no lock file to delete")
        after = len(fake.sleeps) - probe["at"]
        self.assertLessEqual(after, 1, "the waiter polled %d more times after its lock was deleted" % after)

    def parent_death_run(self):
        store, machine = self.fixture()
        procs = Procs()
        lock = lock_path(machine.cache)
        probe = {}

        def parent_dies(fake):
            if len(fake.sleeps) == 2:
                probe["at"] = len(fake.sleeps)
                procs.alive.discard(PARENT_PID)

        fake = FakeTime(hook=parent_dies)
        run_wait(machine.env, fake, procs, max_seconds=600)
        return probe, fake, os.path.exists(lock)

    def test_waiter_stops_when_its_parent_pid_dies(self):
        probe, fake, _ = self.parent_death_run()
        self.assertIn("at", probe, "the waiter never reached its second sleep, so its parent never died under it")
        after = len(fake.sleeps) - probe["at"]
        self.assertLessEqual(after, 1, "the waiter polled %d more times after its parent died" % after)

    def test_waiter_removes_its_lock_when_its_parent_dies(self):
        probe, _, lock_exists = self.parent_death_run()
        self.assertIn("at", probe, "the waiter never reached its second sleep, so its parent never died under it")
        self.assertFalse(lock_exists, "the waiter left its lock behind when its parent pid died")

    def test_lock_is_removed_when_the_waiter_exits_on_new_mail(self):
        store, machine = self.fixture()
        lock = lock_path(machine.cache)

        def send_to_session(fake):
            if len(fake.sleeps) == 2:
                store.seed(ADDR, "0a1b2c3d4e40", "request", SENDER, "Body marker: exit-mail\n")

        code, _ = run_wait(machine.env, FakeTime(hook=send_to_session), Procs(), max_seconds=600)
        self.assertEqual(code, 0, "new mail made mail wait exit %r, expected 0" % (code,))
        self.assertFalse(os.path.exists(lock), "the waiter left its lock behind after it woke on mail")

    def test_lock_is_removed_when_the_waiter_reaches_max_seconds(self):
        store, machine = self.fixture()
        lock = lock_path(machine.cache)
        code, text = run_wait(machine.env, FakeTime(), Procs(), max_seconds=90)
        self.assert_ended_quiet(code, text)
        self.assertFalse(os.path.exists(lock), "the waiter left its lock behind at max_seconds")

    def test_sigterm_removes_the_lock_and_stops_polling(self):
        store, machine = self.fixture()
        lock = lock_path(machine.cache)
        probe = {}

        def terminate(fake):
            if len(fake.sleeps) != 2:
                return
            probe["at"] = len(fake.sleeps)
            handler = signal.getsignal(signal.SIGTERM)
            probe["handler_installed"] = callable(handler)
            if callable(handler):
                handler(signal.SIGTERM, None)  # a handler may end the run with SystemExit; run_wait takes that

        previous = signal.getsignal(signal.SIGTERM)
        try:
            fake = FakeTime(hook=terminate)
            run_wait(machine.env, fake, Procs(), max_seconds=600)
        finally:
            if previous is not None:
                signal.signal(signal.SIGTERM, previous)
        self.assertIn("at", probe, "the waiter never reached its second sleep, so no SIGTERM was sent")
        self.assertTrue(probe["handler_installed"],
                        "the waiter installed no SIGTERM handler, so a terminate leaves its lock behind")
        self.assertFalse(os.path.exists(lock), "SIGTERM left the lock file behind")
        after = len(fake.sleeps) - probe["at"]
        self.assertLessEqual(after, 1, "the waiter polled %d more times after SIGTERM" % after)


class Cost(WaitCase):
    def measure_hour(self, move_at=None):
        """One simulated hour at the default interval. The first hook marks the end of the baseline, so the baseline's
        starts are not counted as polls. With move_at, another address gets mail at that sleep (the sha moves). The
        seed's own git starts are cut from the count: they are the case's writes, not the waiter's. Files written are
        the lock the waiter creates at its start, plus any change inside the hour."""
        store, machine = self.fixture()
        procs = Procs()
        cache = machine.cache
        marks, snaps = [], {}
        before = snapshot(cache)
        with Starts() as starts:
            def count(fake):
                if len(marks) + 1 == move_at:
                    cut = len(starts.argv)
                    store.seed(OTHER, "0a1b2c3d4e50", "inform", SENDER, "Body marker: moved\n")
                    del starts.argv[cut:]
                marks.append(len(starts.argv))
                if len(marks) == 1:
                    snaps["first"] = snapshot(cache)

            def end(fake):
                snaps["end"] = snapshot(cache)

            fake = FakeTime(hook=count, end_at=HOUR, on_end=end)
            code, _ = run_wait(machine.env, fake, procs)
        argv = starts.argv
        window = argv[marks[0]:marks[-1]] if marks else []
        polls = [args for args in window if program_name(args) == "git" and git_subcommand(args) == "ls-remote"]
        added_at_start = diff(before, snaps["first"])[0] if "first" in snaps else []
        hour = diff(snaps["first"], snaps["end"]) if "end" in snaps else ([], [], [])
        return {
            "code": code,
            "window": window,
            "polls": polls,
            "fetches": [args for args in argv if program_name(args) == "git" and git_subcommand(args) == "fetch"],
            "non_git": [args for args in argv if program_name(args) != "git"],
            "sleeps": set(fake.sleeps),
            "hour": hour,
            "locks": [path for path in added_at_start if path.endswith(".lock")],
            "seen": [path for path in added_at_start if path.endswith(".seen")],
            "listings": [path for path in snapshot(cache) if os.path.basename(path).startswith("listing-")],
        }

    def test_an_hour_at_the_default_interval_polls_120_times_and_writes_nothing(self):
        m = self.measure_hour()
        self.assertTrue(m["polls"], "control: the waiter made no ls-remote poll in the simulated hour")
        self.assertEqual(len(m["polls"]), 120, "an hour at the default interval made %d ls-remote polls, expected 120"
                         % len(m["polls"]))
        counted = dict(Counter(git_names(m["window"])))
        self.assertEqual(counted, {"ls-remote": 120}, "the polls of an unchanged hour ran git %r, expected only 120 "
                         "ls-remote" % counted)
        self.assertEqual(len(m["fetches"]), 1, "the waiter ran %d fetches, expected 1 (the baseline)" % len(m["fetches"]))
        self.assertEqual(m["sleeps"], {30}, "the waiter slept %r between polls, expected 30 s" % sorted(m["sleeps"]))
        self.assertEqual(m["non_git"], [], "the waiter started %d processes that are not git: a second long-lived process"
                         % len(m["non_git"]))
        self.assertEqual(m["hour"], ([], [], []), "the waiter changed files during the hour: added, removed, changed %r"
                         % (m["hour"],))
        self.assertEqual(len(m["locks"]), 1, "the waiter created %d lock files, expected 1" % len(m["locks"]))
        self.assertEqual(m["listings"], [], "the waiter wrote a listing file, which the wait never writes")

    def test_one_moved_sha_adds_exactly_one_fetch_and_two_greps(self):
        m = self.measure_hour(move_at=60)
        self.assertTrue(m["polls"], "control: the waiter made no ls-remote poll in the simulated hour")
        counted = dict(Counter(git_names(m["window"])))
        self.assertEqual(counted, {"ls-remote": 120, "fetch": 1, "grep": 2},
                         "an hour with one moved sha ran git %r, expected 120 ls-remote, 1 fetch and 2 greps" % counted)
        self.assertEqual(len(m["fetches"]), 2, "the hour ran %d fetches in all, expected 2 (the baseline and the move)"
                         % len(m["fetches"]))
        self.assertEqual(m["code"], "test-ended", "mail for another address ended the waiter with exit %r, expected it "
                         "to keep waiting" % (m["code"],))

    def test_the_decision_states_the_measured_doorbell_cost(self):
        text = read_text(os.path.join(REPO, RECORD_REL)) or ""
        found = re.search(r"Doorbell cost: processes (\d+); interval (\d+) s; reads per hour (\d+); files written (\d+)",
                          text)
        self.assertIsNotNone(found, "%s has no 'Doorbell cost:' line, so the doorbell's cost is not written down"
                             % RECORD_REL)
        m = self.measure_hour()
        processes, interval, reads, files = (int(value) for value in found.groups())
        self.assertEqual(processes, 1 + len(m["non_git"]), "the record says processes %d, the stand-in counted %d"
                         % (processes, 1 + len(m["non_git"])))
        measured_interval = next(iter(m["sleeps"])) if len(m["sleeps"]) == 1 else None
        self.assertEqual(interval, measured_interval, "the record says interval %d s, the stand-in slept %r"
                         % (interval, sorted(m["sleeps"])))
        self.assertEqual(reads, len(m["polls"]), "the record says reads per hour %d, the stand-in made %d polls"
                         % (reads, len(m["polls"])))
        self.assertEqual(len(m["seen"]), 1, "the waiter created %d seen files at its start, expected 1" % len(m["seen"]))
        written = len(m["locks"]) + len(m["seen"]) + sum(len(group) for group in m["hour"])
        self.assertEqual(files, written, "the record says files written %d, the stand-in wrote %d" % (files, written))


class FastExit(WaitCase):
    def unset_env(self, machine):
        env = dict(machine.env)
        env.pop("MAILBOX_REPO")
        return env

    def test_unset_mailbox_repo_exits_2_at_once_on_every_start(self):
        store, machine = self.fixture()
        results = []
        for _ in range(5):
            fake = FakeTime()
            with Starts() as starts:
                code, text = run_wait(self.unset_env(machine), fake, Procs(), max_seconds=600)
            results.append((code, text, fake.sleeps, starts.git_starts()))
        self.assertEqual([r[0] for r in results], [2] * 5, "starts with MAILBOX_REPO unset exited %r, expected 2 each"
                         % [r[0] for r in results])
        self.assertTrue(all("mail wait: not started: " in r[1] for r in results),
                        "a start with MAILBOX_REPO unset printed no not-started line: %r" % [r[1] for r in results])
        self.assertEqual([len(r[2]) for r in results], [0] * 5, "a start with MAILBOX_REPO unset slept")
        self.assertEqual([len(r[3]) for r in results], [0] * 5, "a start with MAILBOX_REPO unset ran git")

    def test_held_lock_exits_2_at_once_on_every_start_and_keeps_the_holder(self):
        store, machine = self.fixture()
        procs = Procs()
        write_lock(machine.cache, WAITER_PID, PROCESS_START, FAR)
        results = []
        for _ in range(5):
            fake = FakeTime()
            with Starts() as starts:
                code, text = run_wait(machine.env, fake, procs, pid=SECOND_PID, max_seconds=600)
            results.append((code, text, fake.sleeps, starts.git_starts()))
        self.assertEqual([r[0] for r in results], [2] * 5, "starts under a held lock exited %r, expected 2 each"
                         % [r[0] for r in results])
        self.assertTrue(all("mail wait: not started: " in r[1] for r in results),
                        "a start under a held lock printed no not-started line: %r" % [r[1] for r in results])
        self.assertEqual([len(r[2]) for r in results], [0] * 5, "a start under a held lock slept")
        self.assertEqual([len(r[3]) for r in results], [0] * 5, "a start under a held lock ran git")
        holder = (read_lock(lock_path(machine.cache)) or {}).get("pid")
        self.assertEqual(holder, WAITER_PID, "a refused start changed the holder's lock: it now names pid %r" % (holder,))

    def test_cli_without_mailbox_repo_prints_the_not_started_line_and_exits_2(self):
        store, machine = self.fixture()
        raw = subprocess.run([sys.executable, MAIL_CLI, "wait"], env=self.unset_env(machine), cwd=machine.checkout,
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        self.assertEqual(raw.returncode, 2, "mail wait without MAILBOX_REPO exited %d: %s"
                         % (raw.returncode, combined(raw)))
        self.assertIn("mail wait: not started: ", combined(raw),
                      "mail wait without MAILBOX_REPO printed no not-started line: %r" % combined(raw))

    def test_cli_without_an_address_prints_the_not_started_line_and_exits_2(self):
        store = self.store()
        machine = self.machine("n", store)  # no session id and no origin: the session has no address
        raw = run_cli(machine, "wait")
        self.assertEqual(raw.returncode, 2, "mail wait without an address exited %d: %s" % (raw.returncode, combined(raw)))
        self.assertIn("mail wait: not started: ", combined(raw),
                      "mail wait without an address printed no not-started line: %r" % combined(raw))


def named_ids(text):
    return [line.split()[2] for line in wake_lines(text)]


class SeenMail(WaitCase):
    """Successive waiters on one machine. Mail that no waiter has named wakes the next start, and only once."""

    def start(self, machine, addrs=None, land=None):
        """One waiter, start to exit. `land` runs once, at its second sleep. Returns (code, text, sleeps)."""
        landed = []

        def hook(fake):
            if land and len(fake.sleeps) == 2 and not landed:
                landed.append(True)
                land()

        fake = FakeTime(hook=hook)
        code, text = run_wait(machine.env, fake, Procs(), addrs=addrs, max_seconds=120)
        return code, text, len(fake.sleeps)

    def mail(self, store, ids, addr=ADDR):
        for mid in ids:
            store.seed(addr, mid, "request", SENDER, wake_subject(mid))

    def assert_woke_at_once(self, result, ids, cause):
        code, text, sleeps = result
        self.assertEqual((code, named_ids(text), sleeps), (0, ids, 0),
                         "%s: (exit, named ids, sleeps) differ; printed %r" % (cause, text))

    def assert_quiet(self, result, cause):
        code, text, _ = result
        self.assertEqual((code, named_ids(text)), (3, []), "%s: (exit, named ids) differ; printed %r" % (cause, text))

    def test_mail_that_lands_between_two_waiters_wakes_the_next_at_once_and_only_once(self):
        store, machine = self.fixture()
        polled, missed = "0a1b2c3d4ea0", "0a1b2c3d4ea1"
        code, text, _ = self.start(machine, land=lambda: self.mail(store, [polled]))
        self.assertEqual((code, named_ids(text)), (0, [polled]), "control: the first waiter did not wake: %r" % text)
        self.mail(store, [missed])
        self.assert_woke_at_once(self.start(machine), [missed], "mail that landed with no waiter running")
        self.assert_quiet(self.start(machine), "mail already named, not taken, woke a later start")

    def test_an_address_with_no_entry_stays_quiet_while_a_known_address_wakes(self):
        store, machine = self.fixture()  # OTHER holds the fixture's old message
        both = [ADDR, OTHER]
        fresh, later = "0a1b2c3d4ea2", "0a1b2c3d4ea3"
        self.assert_quiet(self.start(machine), "control: the first waiter")
        self.mail(store, [fresh])
        self.assert_woke_at_once(self.start(machine, both), [fresh], "the first start that also reads an address")
        self.mail(store, [later], addr=OTHER)
        self.assert_woke_at_once(self.start(machine, both), [later], "new mail at the added address")

    def test_more_than_five_new_messages_wake_as_five_and_then_the_rest(self):
        store, machine = self.fixture()
        polled = ["0a1b2c3d4e%02x" % n for n in range(0xb0, 0xb7)]
        missed = ["0a1b2c3d4e%02x" % n for n in range(0xc0, 0xc7)]
        code, text, _ = self.start(machine, land=lambda: self.mail(store, polled))
        self.assertEqual((code, named_ids(text)), (0, polled[:5]), "control: the poll did not name five: %r" % text)
        self.assert_woke_at_once(self.start(machine), polled[5:], "the two a poll left unnamed")
        self.assert_quiet(self.start(machine), "all seven were named")
        self.mail(store, missed)
        result = self.start(machine)
        self.assert_woke_at_once(result, missed[:5], "seven that landed with no waiter running")
        self.assertIn(count_line(5, 7), result[1], "a cut start printed no 'showing 5 of 7' line: %r" % result[1])
        self.assert_woke_at_once(self.start(machine), missed[5:], "the two a start left unnamed")

    def test_a_seen_file_that_cannot_be_written_or_read_keeps_the_quiet_baseline(self):
        store, machine = self.fixture()
        first, second = "0a1b2c3d4ea4", "0a1b2c3d4ea5"
        path = seen_path(machine.cache)
        self.assert_quiet(self.start(machine), "control: the first waiter")
        self.assertTrue(os.path.isfile(path), "the first waiter wrote no seen file at %s" % os.path.basename(path))
        self.mail(store, [first])
        with failing_seen_writes():
            for nth in ("first", "second"):
                self.assert_quiet(self.start(machine), "the %s start that cannot write its seen file" % nth)
        self.mail(store, [second])
        self.assert_woke_at_once(self.start(machine), [first, second], "the first start that can write again")
        os.remove(path)
        os.mkdir(path)  # neither readable nor writable
        self.mail(store, ["0a1b2c3d4ea6"])
        self.assert_quiet(self.start(machine), "a start with an unreadable seen file")

    def test_a_start_prunes_taken_ids_only_for_the_addresses_it_reads(self):
        store, machine = self.fixture()
        taker = self.machine("c", store, session="cse_c")
        mine, theirs = "0a1b2c3d4ea7", "0a1b2c3d4ea8"
        self.mail(store, [mine])
        self.mail(store, [theirs], addr=OTHER)
        self.assert_quiet(self.start(machine, [ADDR, OTHER]), "control: the first waiter")
        recorded = read_text(seen_path(machine.cache)) or ""
        self.assertTrue(mine in recorded and theirs in recorded,
                        "the seen file does not record the ids open at the first start: %r" % recorded)
        for actor, addr, mid in ((machine, ADDR, mine), (taker, OTHER, theirs)):
            self.assertEqual(run_cli(actor, "take", "--addr", addr, mid).returncode, 0, "control: the take failed")
        self.assert_quiet(self.start(machine), "a start after the takes")
        recorded = read_text(seen_path(machine.cache)) or ""
        self.assertNotIn(mine, recorded, "a taken id of a read address was not pruned")
        self.assertIn(theirs, recorded, "an id of an address this start did not read was pruned")


class SeenDocs(unittest.TestCase):
    def test_the_record_and_the_skill_no_longer_say_open_mail_never_wakes_a_waiter(self):
        record = read_text(os.path.join(REPO, RECORD_REL)) or ""
        doorbell = record.split("## The doorbell: mail wait", 1)[-1].split("\n## ", 1)[0]
        skill = read_text(os.path.join(REPO, SKILL_REL)) or ""
        stale = r"open at (?:a |the )?start never wakes|files written 1 \(lock\)"
        self.assertEqual(re.findall(stale, doorbell), [], "%s still states the old baseline or one file" % RECORD_REL)
        self.assertEqual(re.findall(stale, skill), [], "%s still states the old baseline" % SKILL_REL)
        self.assertIn(".seen", doorbell, "%s does not name the seen file in the doorbell section" % RECORD_REL)


class SkillReads(unittest.TestCase):
    def skill_sentences(self):
        text = read_text(os.path.join(REPO, SKILL_REL)) or ""
        return re.split(r"(?<=[.!?])\s+|\n+", text)

    def test_skill_says_a_session_does_not_restart_after_exit_2(self):
        hits = [s for s in self.skill_sentences()
                if re.search(r"\bexit 2\b", s) and re.search(r"\bwait\b", s) and re.search(r"\brestart", s)
                and re.search(r"\b(not|never)\b", s)]
        self.assertTrue(hits, "%s has no sentence that says a session does not restart after mail wait exits 2" % SKILL_REL)

    def test_skill_says_a_session_restarts_at_most_once_after_exit_3(self):
        hits = [s for s in self.skill_sentences()
                if re.search(r"\bexit 3\b", s) and re.search(r"\bwait\b", s) and re.search(r"\brestart", s)
                and re.search(r"at most once", s)]
        self.assertTrue(hits, "%s has no sentence that says a session restarts at most once after mail wait exits 3"
                        % SKILL_REL)


class StopWithoutWaiter(MailCase):
    """The Stop check of a cloud session (decision session-messages, "The doorbell: mail wait"). The one Stop entry is
    `hooks/stall_watch.py --stop`, run here as settings.json runs it: a subprocess with the payload on stdin. It blocks
    once when the session has mail addresses and no live waiter holds the lock, and names the command to start."""

    PAST, AHEAD = 1, 10 ** 12  # lock deadlines: long over, and far off on the real clock the hook reads
    NO_PID = 2 ** 31 - 2  # above any pid the kernel gives out

    def cloud(self, name="m", session="cse_b", origin=None):
        machine = self.machine(name, self.store(name + "-store"), session=session, origin=origin, stub=True)
        machine.env["CLAUDE_CODE_REMOTE"] = "true"
        self.git_log = os.path.join(self.case, name + "-git.log")
        machine.stub_actions({}, log=self.git_log)
        return machine

    def stop_hook(self, machine, **payload):
        """(decision, reason, raw stdout) of one Stop. A hook that fails to run is a failure, never an allowed stop."""
        transcript = os.path.join(self.case, "transcript.jsonl")
        open(transcript, "w").close()
        call = dict({"hook_event_name": "Stop", "session_id": "stop-case", "stop_hook_active": False,
                     "transcript_path": transcript, "cwd": machine.checkout}, **payload)
        done = subprocess.run([sys.executable, os.path.join(HERE, "stall_watch.py"), "--stop"], input=json.dumps(call),
                              env=machine.env, cwd=machine.checkout, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, "the Stop hook exited %d: %s" % (done.returncode, done.stderr))
        out = json.loads(done.stdout) if done.stdout.strip() else {}
        return out.get("decision"), out.get("reason", ""), done.stdout

    def assert_blocked_with_the_command(self, machine):
        decision, reason, raw = self.stop_hook(machine)
        self.assertEqual(decision, "block", "a cloud stop with no live waiter was allowed: %r" % raw)
        self.assertRegex(reason, r"\bmail wait\b", "the block names no `mail wait` command: %r" % reason)
        self.assertIn("run_in_background", reason, "the block does not say to start it in the background: %r" % reason)
        self.assertIn("7200000", reason, "the block does not give the timeout to start it with: %r" % reason)

    def assert_allowed(self, machine, why, **payload):
        decision, _, raw = self.stop_hook(machine, **payload)
        self.assertNotEqual(decision, "block", "%s, and the stop was blocked: %r" % (why, raw))

    def test_cloud_stop_with_no_lock_is_blocked_with_the_command_and_costs_no_git_and_no_write(self):
        machine = self.cloud()
        os.makedirs(machine.cache)
        before = snapshot(machine.cache)
        self.assert_blocked_with_the_command(machine)
        self.assertEqual(snapshot(machine.cache), before, "the Stop check wrote in the mailbox cache")
        self.assertIsNone(read_text(self.git_log), "the Stop check started git: %r" % read_text(self.git_log))

    def test_cloud_stop_before_any_mail_call_made_the_cache_is_blocked(self):
        self.assert_blocked_with_the_command(self.cloud())

    def test_cloud_stop_with_a_stale_lock_is_blocked(self):
        began = mail_mod._start_time(os.getpid())
        locks = [("dead-pid", self.NO_PID, None, self.AHEAD), ("past-deadline", os.getpid(), began, self.PAST)]
        if began is not None:  # where no start time is read (not Linux), only the deadline shows a reused pid
            locks.append(("reused-pid", os.getpid(), 1.0, self.AHEAD))
        for name, pid, started, deadline in locks:
            with self.subTest(name):
                machine = self.cloud(name)
                write_lock(machine.cache, pid, started, deadline)
                self.assert_blocked_with_the_command(machine)

    def test_cloud_stop_during_the_audit_hold_is_allowed(self):
        """While the compaction audit holds the session (flag `paused`), the missing waiter asks for no command: the
        hold refuses it. Control: with no flag the same session is blocked."""
        machine = self.cloud()
        config = os.path.join(self.case, "config")
        machine.env["CLAUDE_CONFIG_DIR"] = config
        self.assert_blocked_with_the_command(machine)
        flag = os.path.join(config, "state", "handoff", "stop-case.audit")
        os.makedirs(os.path.dirname(flag))
        with open(flag, "w", encoding="utf-8") as handle:
            handle.write("paused")
        self.assert_allowed(machine, "the compaction audit holds the session")

    def test_cloud_stop_with_a_live_waiter_is_allowed(self):
        machine = self.cloud()
        write_lock(machine.cache, os.getpid(), mail_mod._start_time(os.getpid()), self.AHEAD)
        self.assert_allowed(machine, "a live waiter holds the lock")

    def test_cloud_stop_after_mail_wait_could_not_read_the_mailbox_is_allowed_until_a_wait_runs(self):
        """A session with MAILBOX_REPO set and no access to it: `mail wait` exits 2 after its baseline retries. A later
        turn end must not ask for it again. Once a wait reads the mailbox, an end with no waiter is blocked as before."""
        machine = self.cloud()
        reachable = machine.env["MAILBOX_REPO"]
        machine.env["MAILBOX_REPO"] = os.path.join(self.case, "no-such-store")
        code, text = run_wait(machine.env, FakeTime(), Procs())
        self.assertEqual(code, 2, "control: a wait on an unreadable mailbox exited %r: %r" % (code, text))
        self.assert_allowed(machine, "mail wait could not read the mailbox and exited 2")
        machine.env["MAILBOX_REPO"] = reachable
        code, text = run_wait(machine.env, FakeTime(), Procs(), max_seconds=90)
        self.assertEqual(code, 3, "control: a wait on a readable mailbox exited %r: %r" % (code, text))
        self.assert_blocked_with_the_command(machine)

    def test_stop_after_a_blocked_stop_is_allowed(self):
        self.assert_allowed(self.cloud(), "stop_hook_active is true", stop_hook_active=True)

    def test_agent_stop_is_allowed(self):
        self.assert_allowed(self.cloud(), "the payload is from an agent", agent_id="0123456789abcdef0",
                            agent_type="general-purpose")

    def test_local_stop_with_an_address_is_allowed(self):
        machine = self.machine("local", self.store(), origin="https://github.com/o/r.git")
        machine.env.pop("CLAUDE_CODE_REMOTE", None)
        self.assert_allowed(machine, "the session is local")

    def test_cloud_stop_where_mail_wait_would_exit_2_is_allowed(self):
        with self.subTest("MAILBOX_REPO unset"):
            machine = self.cloud("unset")
            del machine.env["MAILBOX_REPO"]
            self.assert_allowed(machine, "MAILBOX_REPO is unset")
        with self.subTest("no address"):
            self.assert_allowed(self.cloud("bare", session=None), "the session has no mail address")
        with self.subTest("lock cannot be taken"):
            machine = self.cloud("blocked")
            open(machine.cache, "w").close()  # the cache path is a file, so no lock can be made in it
            self.assert_allowed(machine, "the lock cannot be taken")


class Deadline(WaitCase):
    def test_exits_3_at_max_seconds_on_the_injected_clock(self):
        store, machine = self.fixture()
        fake = FakeTime()
        code, text = run_wait(machine.env, fake, Procs(), max_seconds=300)
        self.assert_ended_quiet(code, text)
        self.assertTrue(300 <= fake.now <= 330, "the waiter ended at %s s, expected 300 to 330 (max_seconds 300 and one "
                        "interval)" % fake.now)

    def test_default_max_ends_before_the_two_hour_background_cap(self):
        store, machine = self.fixture()
        fake = FakeTime()
        code, text = run_wait(machine.env, fake, Procs())
        self.assert_ended_quiet(code, text)
        self.assertLess(fake.now, 7200, "the default max ends the waiter at %s s, past the 2 h background cap" % fake.now)
        self.assertGreaterEqual(fake.now, 6600, "the default max ended the waiter at %s s, expected 6600 s" % fake.now)


class BaselineRetry(WaitCase):
    """A baseline git call that fails at start is retried on the injected clock for about 300 s. Then the waiter prints
    its not-started line, removes its lock and exits 2. The old code exits 2 at the first failure."""

    def flaky_run(self, store, machine, down, recover_at=None, hook=None):
        probe = {"failures": []}
        fake = FakeTime(hook=hook)

        def flaky_git(args, env, cache=None, timeout=None, input_text=None):
            if args and args[0] in down and (recover_at is None or fake.now < recover_at):
                probe["failures"].append(fake.now)
                return FAILED_GIT
            return mail_mod.git(args, env, cache, timeout, input_text)

        code, text = run_wait(machine.env, fake, Procs(), run_git=flaky_git)
        probe["lock_left"] = os.path.exists(lock_path(machine.cache))
        return code, text, fake, probe

    def test_baseline_ls_remote_that_never_recovers_exits_2_after_about_300_seconds(self):
        store, machine = self.fixture()
        code, text, fake, probe = self.flaky_run(store, machine, {"ls-remote"})
        self.assertGreaterEqual(len(probe["failures"]), 2, "the baseline ls-remote failed %d time(s): the waiter did not "
                                "retry it" % len(probe["failures"]))
        self.assertEqual(code, 2, "a baseline that never recovered exited %r, expected 2 (not started)" % (code,))
        self.assertRegex(text, r"(?m)^mail wait: not started: \S", "the give-up printed no not-started line: %r" % text)
        self.assertTrue(300 <= fake.now <= 330, "the waiter gave up at %s s, expected about 300 s of retries" % fake.now)
        self.assertFalse(probe["lock_left"], "the waiter left its lock behind after the baseline gave up")

    def test_baseline_fetch_that_never_recovers_exits_2_after_about_300_seconds(self):
        store, machine = self.fixture()
        code, text, fake, probe = self.flaky_run(store, machine, {"fetch"})
        self.assertGreaterEqual(len(probe["failures"]), 2, "the baseline fetch failed %d time(s): the waiter did not "
                                "retry it" % len(probe["failures"]))
        self.assertEqual(code, 2, "a baseline fetch that never recovered exited %r, expected 2 (not started)" % (code,))
        self.assertRegex(text, r"(?m)^mail wait: not started: \S", "the give-up printed no not-started line: %r" % text)
        self.assertTrue(300 <= fake.now <= 330, "the waiter gave up at %s s, expected about 300 s of retries" % fake.now)
        self.assertFalse(probe["lock_left"], "the waiter left its lock behind after the baseline gave up")

    def test_baseline_that_recovers_inside_300_seconds_proceeds_and_wakes_on_new_mail(self):
        store, machine = self.fixture()
        sent = {}

        def send_after_the_outage(fake):
            if fake.now >= 150 and not sent:
                store.seed(ADDR, "0a1b2c3d4e70", "request", SENDER, "Body marker: after-outage")
                sent["at"] = fake.now

        code, text, fake, probe = self.flaky_run(store, machine, {"ls-remote", "fetch"}, recover_at=120,
                                                 hook=send_after_the_outage)
        self.assertGreaterEqual(len(probe["failures"]), 1, "the baseline never failed, so the outage was not tested")
        self.assertTrue(sent, "the waiter never reached 150 s, so no mail landed after the outage")
        self.assertEqual(code, 0, "a baseline that recovered at 120 s made the waiter exit %r, expected 0 (new mail)"
                         % (code,))
        self.assertTrue(text.startswith("mail: new 0a1b2c3d4e70 "), "the wake line is not the new message: %r" % text)

    def assert_one_hung_start_read_is_retried(self, subcommand):
        """The first `subcommand` call takes HUNG_SECONDS on the injected clock and raises as git() does at a hang
        stop. Every later call is the real git. Mail sent after that call succeeded on a later try is new to the
        baseline, and it must wake the waiter."""
        store, machine = self.fixture()
        hung, retried, sent = [], [], []

        def send_after_the_retry(fake):
            if retried and not sent:
                store.seed(ADDR, "0a1b2c3d4e71", "request", SENDER, "Body marker: after-hang")
                sent.append(fake.now)

        fake = FakeTime(hook=send_after_the_retry)

        def hung_once(args, env, cache=None, timeout=None, input_text=None):
            if args and args[0] == subcommand and not hung:
                hung.append(fake.now)
                fake.now += HUNG_SECONDS
                raise mail_mod.MailError("stopped on a hang: no output and no CPU for 600 s in %s" % subcommand)
            if args and args[0] == subcommand:
                retried.append(fake.now)
            return mail_mod.git(args, env, cache, timeout, input_text)

        code, text = run_wait(machine.env, fake, Procs(), run_git=hung_once)
        self.assertEqual(len(hung), 1, "the start %s never ran, so no hang was tested" % subcommand)
        self.assertEqual(code, 0, "one hung start %s made the waiter exit %r, expected 0 (retried, then new mail): %r"
                         % (subcommand, code, text))
        self.assertTrue(text.startswith("mail: new 0a1b2c3d4e71 "), "the wake line is not the new message: %r" % text)

    def test_one_hung_start_ls_remote_is_retried(self):
        self.assert_one_hung_start_read_is_retried("ls-remote")

    def test_one_hung_start_fetch_is_retried(self):
        self.assert_one_hung_start_read_is_retried("fetch")


# The blobs the CRLF cases land. The header block and its blank line end in CRLF. The body ends in CRLF, or in LF
# for the mixed case.
CRLF_MESSAGE = ("Msg 0a1b2c3d4e21 from %s to %s kind request re - try 1\r\n"
                "Reply-to: %s\r\n\r\nBody marker: crlf-subject\r\n" % (SENDER, ADDR, SENDER)).encode("utf-8")
MIXED_MESSAGE = ("Msg 0a1b2c3d4e21 from %s to %s kind request re - try 1\r\n"
                 "Reply-to: %s\r\n\r\nBody marker: mixed-subject\n" % (SENDER, ADDR, SENDER)).encode("utf-8")


class WakeLine(WaitCase):
    """The wake line names the message's address with its read and take commands, and shows the subject as untrusted,
    quoted text, cleaned and cut. A repo-address message wakes with its own --addr."""

    def wake(self, body, addr=ADDR, waiter_addrs=None, msg_id="0a1b2c3d4e21", eol="\n", body_eol=None):
        store, machine = self.fixture()
        probe = {"store": store, "addr": addr, "msg_id": msg_id}

        def land(fake):
            if len(fake.sleeps) == 2 and "sent" not in probe:
                store.seed(addr, msg_id, "request", SENDER, body, eol=eol, body_eol=body_eol)
                probe["sent"] = True

        code, text = run_wait(machine.env, FakeTime(hook=land), Procs(), addrs=waiter_addrs, max_seconds=600)
        return code, text, probe

    def stored(self, probe):
        """The blob the fixture landed for the probed message, as bytes. Asserted before the wake line, so a case
        whose line endings never reached the store cannot pass or fail on the wrong thing (P7)."""
        return probe["store"].read("mail/%s/%s.md" % (probe["addr"], probe["msg_id"]), raw=True)

    def assert_wake_names(self, text, subject, msg_id="0a1b2c3d4e21", addr=ADDR):
        """The one wake line for one message: its read and take commands with --addr, and the subject quoted after the
        word untrusted. Every case that wakes on a message asserts through here."""
        lines = text.strip().splitlines()
        self.assertEqual(len(lines), 1, "the wake printed %d lines, expected one: %r" % (len(lines), text))
        line = lines[0]
        self.assertNotIn('untrusted subject ""', line,
                         "the wake line shows an empty subject: the message's first body line was not found: %r" % line)
        self.assertIn("mail read --addr %s %s" % (addr, msg_id), line,
                      "the wake line gives no read command with --addr: %r" % line)
        self.assertIn("mail take --addr %s %s" % (addr, msg_id), line,
                      "the wake line gives no take command with --addr: %r" % line)
        self.assertIn("untrusted", line, "the wake line does not mark the subject untrusted: %r" % line)
        self.assertIn('"%s"' % subject, line, "the wake line does not quote the subject %r: %r" % (subject, line))
        self.assertLess(line.index("untrusted"), line.index('"%s"' % subject),
                        "the word untrusted does not come before the quoted subject: %r" % line)
        return line

    def test_wake_line_carries_the_read_and_take_commands_and_an_untrusted_quoted_subject(self):
        code, text, probe = self.wake("Body marker: wake-new")
        self.assertIn("sent", probe, "the send never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "new mail made mail wait exit %r, expected 0" % (code,))
        self.assert_wake_names(text, "Body marker: wake-new")

    def test_crlf_message_wakes_with_its_subject_quoted_and_no_cr_in_the_line(self):
        code, text, probe = self.wake("Body marker: crlf-subject", eol="\r\n", body_eol="\r\n")
        self.assertIn("sent", probe, "the send never landed: the waiter did not reach its second sleep")
        stored = self.stored(probe)
        self.assertEqual(stored, CRLF_MESSAGE, "the store does not hold the CRLF message on every line: %r" % (stored,))
        self.assertEqual(code, 0, "new CRLF mail made mail wait exit %r, expected 0" % (code,))
        self.assert_wake_names(text, "Body marker: crlf-subject")
        self.assertNotIn("\r", text, "the wake line keeps a CR from the CRLF message: %r" % (text,))

    def test_mixed_ending_message_with_crlf_header_and_lf_body_wakes_with_its_subject_quoted(self):
        code, text, probe = self.wake("Body marker: mixed-subject", eol="\r\n", body_eol="\n")
        self.assertIn("sent", probe, "the send never landed: the waiter did not reach its second sleep")
        stored = self.stored(probe)
        self.assertEqual(stored, MIXED_MESSAGE, "the store does not hold the mixed-ending message: %r" % (stored,))
        self.assertEqual(code, 0, "new mixed-ending mail made mail wait exit %r, expected 0" % (code,))
        self.assert_wake_names(text, "Body marker: mixed-subject")
        self.assertNotIn("\r", text, "the wake line keeps a CR from the mixed-ending message: %r" % (text,))

    def test_wake_line_strips_control_c1_and_bidi_characters_from_the_subject(self):
        body = "Hello\x1b[31m\x07keepme\x9b‮gnp⁦tail"
        code, text, probe = self.wake(body)
        self.assertIn("sent", probe, "the send never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "new mail made mail wait exit %r, expected 0" % (code,))
        self.assertEqual(len(text.strip().splitlines()), 1, "the wake printed more than one line: %r" % text)
        for char in ("\x1b", "\x07", "\x9b", "‮", "⁦"):
            self.assertNotIn(char, text, "the wake line keeps U+%04X from the subject: %r" % (ord(char), text))
        for word in ("Hello", "keepme", "tail"):
            self.assertIn(word, text, "the wake line lost the visible word %r: %r" % (word, text))

    def test_wake_line_cuts_the_subject_to_160_characters(self):
        code, text, probe = self.wake("W" * 300)
        self.assertIn("sent", probe, "the send never landed: the waiter did not reach its second sleep")
        wake = [line for line in text.splitlines() if line.startswith("mail: new ")]
        self.assertTrue(wake, "no wake line printed for the 300-character subject, so there is no subject to measure: %r"
                        % text)
        runs = re.findall(r"W+", wake[0])
        self.assertTrue(runs, "the wake line has no run of W from the subject: %r" % wake[0])
        longest = max(len(run) for run in runs)
        self.assertEqual(longest, 160, "the wake line shows a subject of %d characters, expected 160" % longest)

    def test_repo_address_message_wakes_with_its_own_addr(self):
        code, text, probe = self.wake("Body marker: repo-wide", addr=PC_BASE, waiter_addrs=[PC_BASE + "/S1", PC_BASE],
                                      msg_id="0a1b2c3d4e61")
        self.assertIn("sent", probe, "the repo-address send never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "new repo-address mail made mail wait exit %r, expected 0" % (code,))
        self.assertIn("mail take --addr %s 0a1b2c3d4e61" % PC_BASE, text,
                      "the wake for the repo address gives no take command with its own --addr: %r" % text)


def wake_subject(mid):
    return "Body marker: new %s" % mid


def expected_wake(mid):
    """The wake line _wake_line prints for one new message of this session's address, with its wake_subject."""
    return ('mail: new %s from %s kind request; untrusted subject "%s"; read: `mail read --addr %s %s`; '
            'take: `mail take --addr %s %s`' % (mid, SENDER, wake_subject(mid), ADDR, mid, ADDR, mid))


def count_line(shown, total):
    """The line that ends a cut poll: how many of its new messages the wake named, then how many it found. Its read
    command has no --addr: the waiter watches the session's address and the repo address, and plain mail read lists
    every own address."""
    return "mail wait: showing %d of %d new messages; read: `mail read`" % (shown, total)


WAKE_LINE = re.compile(r"^mail: new [0-9a-f]+ from ")  # one named message; the count line reads `mail wait: showing K of N ...`


def wake_lines(text):
    """The named-message lines of a poll: one per message, each `mail: new <id> from <sender> ...`. The count line is not one."""
    return [line for line in text.splitlines() if WAKE_LINE.match(line)]


class WakeEveryNew(WaitCase):
    """A poll that finds N new open ids prints one wake line per new message, in the order open_messages returns them
    (by id, for one address), and exits 0. At most five named lines: past five, the first five are named and one count
    line gives the total (`showing K of N`). A poll of five or fewer prints no count line."""

    def land_at_second_poll(self, new_ids, open_at_start=(), addr_of=None, waiter_addrs=None):
        """A waiter whose address holds `open_at_start` when it starts. At its second sleep, each of `new_ids` lands
        as one message, at the address `addr_of` gives it (by default ADDR). `waiter_addrs` is what the waiter watches
        (by default [ADDR]). Returns (exit code, printed text, probe)."""
        store, machine = self.fixture()
        for mid in open_at_start:
            store.seed(ADDR, mid, "request", SENDER, "Body marker: open at start %s" % mid)
        probe = {}
        addr_of = addr_of or {}

        def land(fake):
            if len(fake.sleeps) == 2 and "sent" not in probe:
                for mid in new_ids:
                    store.seed(addr_of.get(mid, ADDR), mid, "request", SENDER, wake_subject(mid))
                probe["sent"] = True

        code, text = run_wait(machine.env, FakeTime(hook=land), Procs(), addrs=waiter_addrs, max_seconds=600)
        return code, text, probe

    def test_two_new_messages_each_get_one_wake_line_in_id_order_and_exit_0(self):
        ids = ["0a1b2c3d4e50", "0a1b2c3d4e51"]
        code, text, probe = self.land_at_second_poll(ids)
        self.assertIn("sent", probe, "the sends never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "two new messages made mail wait exit %r, expected 0" % (code,))
        named = [line for line in text.splitlines() if line.startswith("mail: new ")]
        self.assertEqual(len(named), 2, "two new messages printed %d wake lines, expected 2: %r" % (len(named), text))
        self.assertEqual(text.splitlines(), [expected_wake(mid) for mid in ids],
                         "the wake lines are not one per new message, in id order: %r" % text)

    def test_one_new_message_still_prints_exactly_one_wake_line(self):
        ids = ["0a1b2c3d4e52"]
        code, text, probe = self.land_at_second_poll(ids)
        self.assertIn("sent", probe, "the send never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "one new message made mail wait exit %r, expected 0" % (code,))
        self.assertEqual(text.splitlines(), [expected_wake(ids[0])],
                         "one new message did not print exactly its one wake line: %r" % text)

    def test_seven_new_messages_name_the_first_five_and_count_the_other_two(self):
        ids = ["0a1b2c3d4e%02x" % n for n in range(0x60, 0x67)]
        code, text, probe = self.land_at_second_poll(ids)
        self.assertIn("sent", probe, "the sends never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "seven new messages made mail wait exit %r, expected 0" % (code,))
        named = wake_lines(text)
        self.assertEqual(len(named), 5, "seven new messages named %d messages, expected 5: %r" % (len(named), text))
        self.assertEqual(text.splitlines(), [expected_wake(mid) for mid in ids[:5]] + [count_line(5, 7)],
                         "seven new messages did not print the first five in id order and then 'showing 5 of 7': %r"
                         % text)

    def test_message_open_at_start_is_not_named_while_two_new_messages_wake(self):
        new, open_id = ["0a1b2c3d4e50", "0a1b2c3d4e52"], "0a1b2c3d4e51"
        code, text, probe = self.land_at_second_poll(new, open_at_start=[open_id])
        self.assertIn("sent", probe, "the sends never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "two new messages with one open at the start made mail wait exit %r, expected 0"
                         % (code,))
        self.assertNotIn(open_id, text, "the message open at the start was named in a wake line: %r" % text)
        self.assertEqual(text.splitlines(), [expected_wake(mid) for mid in new],
                         "the wake lines are not one per new message: %r" % text)

    def test_five_new_messages_get_five_lines_and_no_count_line(self):
        ids = ["0a1b2c3d4e%02x" % n for n in range(0x70, 0x75)]
        code, text, probe = self.land_at_second_poll(ids)
        self.assertIn("sent", probe, "the sends never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "five new messages made mail wait exit %r, expected 0" % (code,))
        self.assertEqual(text.splitlines(), [expected_wake(mid) for mid in ids],
                         "five new messages did not print five wake lines and no count line: %r" % text)

    def test_count_line_for_a_message_at_the_other_address_names_no_addr(self):
        """The waiter watches the session's address and the repo address. One new message lands at the session's address
        and five at the repo address, so six are new in one poll. The sixth message sits at the other address from the
        first one named, so a count line with --addr would miss it."""
        session, repo = PC_BASE + "/S1", PC_BASE
        ids = ["0a1b2c3d4e%02x" % n for n in range(0x90, 0x96)]
        addr_of = {mid: repo for mid in ids[1:]}
        addr_of[ids[0]] = session
        code, text, probe = self.land_at_second_poll(ids, addr_of=addr_of, waiter_addrs=[session, repo])
        self.assertIn("sent", probe, "the sends never landed: the waiter did not reach its second sleep")
        self.assertEqual(code, 0, "six new messages at two addresses made mail wait exit %r, expected 0" % (code,))
        named = wake_lines(text)
        self.assertEqual(len(named), 5, "six new messages named %d messages, expected 5: %r" % (len(named), text))
        counted = [line for line in text.splitlines() if line not in named]
        self.assertEqual(len(counted), 1, "six new messages printed %d count lines, expected 1: %r"
                         % (len(counted), text))
        self.assertNotIn("--addr", counted[0],
                         "the count line names an address with --addr, so it does not list the message at the other "
                         "address: %r" % counted[0])
        self.assertEqual(counted[0], count_line(5, 6),
                         "the count line for six messages is not the plain mail read form: %r" % counted[0])


def lock_state(path):
    """What a reader sees at this step: absent, empty, partly written (not whole JSON with the lock's fields), or whole."""
    if not os.path.exists(path):
        return "absent"
    text = read_text(path) or ""
    if not text:
        return "empty"
    try:
        record = json.loads(text)
    except ValueError:
        return "partial"
    whole = isinstance(record, dict) and {"pid", "ppid", "session", "started", "deadline"} <= set(record)
    return "whole" if whole else "partial"


class LockAtomic(WaitCase):
    """A second start must never read the lock while it is empty or partly written. A leftover empty lock is stale."""

    def test_a_second_start_never_sees_the_lock_empty_or_partly_written(self):
        """Records the lock's state at each step that creates or moves a lock file: os.open, os.fdopen, os.link and
        os.replace; a builtin open() on the lock path; and each json.dump. A plain open() creates the file empty, and
        only the dump fills it, so the state between the two is seen at the dump. Each recorder calls the real function."""
        store, machine = self.fixture()
        lock = lock_path(machine.cache)
        steps = []
        busy = [False]  # the recorder's own read of the lock goes through open(), and must not record itself
        real_open = open
        real_dump = json.dump

        def record(name):
            if busy[0]:
                return
            busy[0] = True
            try:
                steps.append((name, lock_state(lock)))
            finally:
                busy[0] = False

        def watch_os(name, real):
            def watched(*args, **kwargs):
                record(name)
                return real(*args, **kwargs)
            return watched

        def watched_open(file, *args, **kwargs):
            if file == lock:
                record("open")
            return real_open(file, *args, **kwargs)

        def watched_dump(obj, fp, *args, **kwargs):
            record("dump")
            return real_dump(obj, fp, *args, **kwargs)

        with contextlib.ExitStack() as stack:
            for name in ("open", "fdopen", "link", "replace"):
                stack.enter_context(mock.patch.object(os, name, watch_os(name, getattr(os, name))))
            stack.enter_context(mock.patch("builtins.open", watched_open))
            stack.enter_context(mock.patch.object(json, "dump", watched_dump))
            code, text = run_wait(machine.env, FakeTime(), Procs(), max_seconds=60)
        self.assertTrue(steps, "control: the waiter made no step on the lock, so the watch saw nothing")
        torn = [step for step in steps if step[1] in ("empty", "partial")]
        self.assertEqual(torn, [], "a reader at a lock step saw the lock empty or partly written: %r" % torn)

    def test_a_leftover_empty_lock_file_is_stale_and_replaced(self):
        store, machine = self.fixture()
        lock = lock_path(machine.cache)
        os.makedirs(machine.cache, exist_ok=True)
        with open(lock, "w", encoding="utf-8"):
            pass
        probe = {}

        def first_poll(fake):
            if len(fake.sleeps) == 1 and "holder" not in probe:
                probe["holder"] = (read_lock(lock) or {}).get("pid")

        try:
            code, text = run_wait(machine.env, FakeTime(hook=first_poll), Procs(), max_seconds=90)
        except Exception as error:  # a crash on the empty lock is this case's failure, named by the assert below
            self.fail("the waiter raised %s on a leftover empty lock, so it did not treat the file as stale: %s"
                      % (type(error).__name__, error))
        self.assertIn("holder", probe, "the waiter never polled with the empty lock on disk: it did not start")
        self.assertEqual(probe["holder"], WAITER_PID,
                         "an empty lock file was not replaced: it still names pid %r" % (probe["holder"],))
        self.assert_ended_quiet(code, text)


class MaxSecondsBounds(WaitCase):
    """bin/mail refuses a --max-seconds above 7000 or below 1 as a not-started wait, before any wait runs. The cases run
    bin/mail's main in process with its wait replaced by a recorder: an accepted value shows as a call, a refused one
    as none. No case waits on a clock."""

    def cli_wait(self, *args):
        store, machine = self.fixture()
        calls = []

        def recorder(env, addrs, **kwargs):
            calls.append(kwargs)
            return 0

        out = io.StringIO()
        code = None
        with mock.patch.object(cli_module().mail, "wait", recorder), \
                mock.patch.dict(os.environ, machine.env, clear=True), in_folder(machine.checkout), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = cli_module().main(["wait", *args])
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), calls

    def test_max_seconds_above_7000_is_refused_as_not_started(self):
        code, text, calls = self.cli_wait("--max-seconds", "7001")
        self.assertEqual(calls, [], "--max-seconds 7001 was accepted, so the waiter would run for 7001 s: %r" % calls)
        self.assertEqual(code, 2, "--max-seconds 7001 exited %r, expected 2" % (code,))
        self.assertIn("mail wait: not started: --max-seconds above 7000", text,
                      "--max-seconds 7001 printed no not-started line: %r" % text)

    def test_max_seconds_below_1_is_refused_as_not_started(self):
        code, text, calls = self.cli_wait("--max-seconds", "0")
        self.assertEqual(calls, [], "--max-seconds 0 was accepted, so the waiter would run: %r" % calls)
        self.assertEqual(code, 2, "--max-seconds 0 exited %r, expected 2" % (code,))
        self.assertIn("mail wait: not started: --max-seconds below 1", text,
                      "--max-seconds 0 printed no not-started line: %r" % text)


class WakeCost(WaitCase):
    """A wake's git reads, counted from the send onward: the poll that sees the mail runs ls-remote, fetch, grep, then
    the age lookup (log) and the subject read (show). Beyond the fetch and grep that a moved sha costs, a wake adds one
    git show and one git log."""

    def wake_window(self):
        store, machine = self.fixture()
        mark = {}
        with Starts() as starts:
            def send(fake):
                if len(fake.sleeps) == 2 and "at" not in mark:
                    cut = len(starts.argv)
                    store.seed(ADDR, "0a1b2c3d4e71", "request", SENDER, "Body marker: cost")
                    del starts.argv[cut:]  # the seed's own git starts are the case's writes, not the waiter's
                    mark["at"] = len(starts.argv)

            code, _ = run_wait(machine.env, FakeTime(hook=send), Procs(), max_seconds=600)
        window = starts.argv[mark["at"]:] if "at" in mark else []
        return code, window

    def test_a_wake_adds_exactly_one_git_show_and_one_git_log_beyond_fetch_and_grep(self):
        code, window = self.wake_window()
        self.assertEqual(code, 0, "control: the send did not wake the waiter: exit %r, expected 0" % (code,))
        counted = dict(Counter(git_names(window)))
        self.assertEqual(counted, {"ls-remote": 1, "fetch": 1, "grep": 2, "log": 1, "show": 1},
                         "the wake poll ran git %r, expected ls-remote, fetch, log, show once and two greps" % counted)

    def test_the_record_names_the_wake_cost_the_hour_measured(self):
        text = read_text(os.path.join(REPO, RECORD_REL)) or ""
        self.assertIsNotNone(re.search(r"wake adds one `git show`[^\n]*`git log`", text),
                             "the record's wake cost does not name one git show and one git log")


if __name__ == "__main__":
    unittest.main()
