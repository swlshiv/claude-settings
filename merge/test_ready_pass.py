"""Suite for the ready pass: the open-PR clash is read before any ci-job run, and one ready pass per machine holds a lock.

Cases run merge.run_ready_checks, the draft step's entry, with merge.ci_job_run, the clash read and the debt read stubbed.
Why a new suite: merge/test_merge.py cannot run on the machine that writes these cases, and a push to a branch starts no checks run,
so this small suite is the one that runs alone and shows its red here. It shares no fixture with test_merge.py. The seam is
merge.ci_job_run, not ReadyChecksRun's helper, because that helper lives in the file this machine must not run.

Cases:
- ClashReadFirst.test_a_counted_clash_refuses_before_any_ci_job_run (red on the old code): a clash that fails or reads unknown refuses
  with 0 ci-job calls. The printed rows name the clash and one `not run NAME` line per ready check and for `debt retire`.
- ClashReadFirst.test_a_clean_clash_read_runs_every_ready_check (control): a clean clash read runs each ready check once.
- ReadyPassLock.test_a_second_ready_pass_refuses_naming_the_holder_and_starts_no_ci_job (red on the old code, POSIX only).
- ReadyPassLock.test_the_lock_frees_when_its_handle_closes (control, POSIX only).
- ReadyPassLock.test_an_unread_lock_runs_the_pass_and_prints_the_unread_line (red on the old code).

The holder is a child Python process. It takes the lock with flock and with a whole-file lockf, so the case does not depend on which
of the two the pass uses: POSIX record locks never conflict inside one process. The holder writes fake holder text: a fake PR
number, its own pid and a fixed start time. The refusal must name that PR number and that pid; the format is otherwise the pass's.
Each POSIX case starts one child process. The test reads the child's `held` line with a 60 s cap and never sleeps.
The cases run several passes in one process, so they assume a pass frees the lock when it returns. A lock held to process exit
would refuse every case after the first.
Temp files: each case's folder sits under this run's folder (lint/_test_temp.py); CLAUDE_CONFIG_DIR points into it, so no case
reads or writes the real ~/.claude.
"""
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import types
import unittest
import unittest.mock as mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import merge  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: this suite's folders come from the run folder (lint/_test_temp.py)

try:
    import fcntl
except ImportError:  # Windows: the msvcrt path is not pinned by these cases (plan Fix 1, open question)
    fcntl = None

RUN_FOLDER = _test_temp.run_folder()  # one run folder for the module; every case's folder is made in it
CHECKS = ["check invariants", "lint:records page"]  # two jobs: `checks` and `lint`
LOCK_NAME = "merge-ready.lock"
READY_PREFIX = merge.READY_PASS_FMT.split(" (")[0]  # "merge: the ready checks"
CAP = 60  # seconds: a hang guard, well above a holder's start or stop
HOLDER = r'''
import fcntl, os, sys
path = sys.argv[1]
os.makedirs(os.path.dirname(path), exist_ok=True)
fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o644)
try:
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB, 0, 0)
except OSError:
    print("unheld", flush=True)
    sys.exit(0)
os.ftruncate(fd, 0)
os.write(fd, ("PR 4242 pid %d started 2026-12-01T07:00:00Z" % os.getpid()).encode())
print("held", flush=True)
sys.stdin.readline()  # returns when the parent closes stdin; the locks go with the exit
'''


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def make_repo(folder):
    """A one-commit repo on main, the tree a ready pass reads (run_ready_checks prints its HEAD)."""
    wt = tempfile.mkdtemp(dir=folder)
    git(wt, "init", "-q")
    git(wt, "checkout", "-q", "-B", "main")
    with open(os.path.join(wt, "a.txt"), "w", encoding="utf-8") as f:
        f.write("a\n")
    git(wt, "add", "-A")
    git(wt, "-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit", "-qm", "a")
    return wt


def steps_of(call):
    return [call[i + 1] for i, a in enumerate(call) if a == "--step"]


def fake_ci_job_run(calls):
    """Stands for merge.ci_job_run: records each call's argv, and answers PASS for every step it was asked for."""
    def run(wt, *args, raw=None, **_kw):
        calls.append(list(args))
        if raw is not None:
            raw.extend("PASS " + s for s in steps_of(args))
        return "pass", [], [], False
    return run


def stop_holder(proc):
    try:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()  # the holder's readline returns and it exits, freeing its locks
        proc.wait(timeout=CAP)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    finally:
        if proc.stdout:
            proc.stdout.close()


class ReadyPassCase(unittest.TestCase):
    """Each case: its own folder, CLAUDE_CONFIG_DIR isolated under it, and one repo. run_pass is the one home of the stubs."""

    def setUp(self):
        self.case = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.case, True)
        cm = _test_temp.isolated_config(self.case)
        self.cfg = cm.__enter__()
        self.addCleanup(cm.__exit__, None, None, None)
        self.lock = os.path.join(self.cfg, "state", LOCK_NAME)
        self.wt = make_repo(self.case)

    def run_pass(self, pre=None, clash=("pass", "open-PR clash", "")):
        """Runs merge.run_ready_checks on the repo with the ready checks, the clash read and the debt read stubbed.
        -> a namespace: refusal (the Stop it raised, or None), calls (ci-job argv lists), clash_calls, printed (every say line), pushes (sh calls with push)."""
        calls, clash_calls, printed, pushes = [], [], [], []
        real_sh = merge.sh

        def sh_spy(args, *a, **k):
            if "push" in args:
                pushes.append(list(args))
            return real_sh(args, *a, **k)

        def clash_stub(*_a, **_k):
            clash_calls.append(1)
            return clash

        def debt_stub(*_a, **_k):
            return ("pass", "debt retire", "")

        def say_spy(*lines):
            printed.extend(lines)

        refusal = None
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(merge, "ci_job_run", fake_ci_job_run(calls)))
            stack.enter_context(mock.patch.object(merge, "clash_verdict", clash_stub))
            stack.enter_context(mock.patch.object(merge, "debt_verdict", debt_stub))
            stack.enter_context(mock.patch.object(merge, "say", say_spy))
            stack.enter_context(mock.patch.object(merge, "sh", sh_spy))
            try:
                merge.run_ready_checks(self.wt, 7, "main", CHECKS, pre=pre)
            except merge.Stop as e:
                refusal = e
        return types.SimpleNamespace(refusal=refusal, calls=calls, clash_calls=clash_calls, printed=printed, pushes=pushes)

    def start_holder(self):
        """A child process that holds the lock. -> the Popen; it is stopped at cleanup."""
        proc = subprocess.Popen([sys.executable, "-c", HOLDER, self.lock], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(stop_holder, proc)
        got = []
        reader = threading.Thread(target=lambda: got.append(proc.stdout.readline()), daemon=True)
        reader.start()
        reader.join(CAP)
        line = got[0].strip() if got else ""
        if line != "held":
            self.fail("the holder child did not take the lock: %r" % line)
        return proc


class ClashReadFirst(ReadyPassCase):
    def test_a_counted_clash_refuses_before_any_ci_job_run(self):
        pre = (self.wt, None, {"head": "h1", "body": ""})
        for verdict, expected in (("fail", merge.LintFail), ("unknown", merge.Stop)):
            with self.subTest(verdict=verdict):
                run = self.run_pass(pre=pre, clash=(verdict, "open-PR clash", "two open PRs touch the same file"))
                self.assertEqual(len(run.clash_calls), 1, "the clash read did not run once: %d call(s)" % len(run.clash_calls))
                self.assertEqual(run.calls, [], "a %s clash ran %d ci-job call(s) before it refused" % (verdict, len(run.calls)))
                self.assertTrue(any(l.startswith(verdict + " open-PR clash") for l in run.printed), "the clash row is not printed: %r" % run.printed)
                not_run = [l[len("not run "):].split(": ", 1)[0] for l in run.printed if l.startswith("not run ")]
                self.assertEqual(sorted(not_run), sorted([*CHECKS, "debt retire"]), "the not-run lines are not one per ready check and debt retire: %r" % not_run)
                self.assertIs(type(run.refusal), expected, "the refusal type changed for a %s clash: %r" % (verdict, run.refusal))

    def test_a_clean_clash_read_runs_every_ready_check(self):
        run = self.run_pass(pre=(self.wt, None, {"head": "h1", "body": ""}))
        self.assertIsNone(run.refusal, "a clean clash read refused the pass: %s" % run.refusal)
        self.assertEqual(len(run.calls), 2, "the ready checks did not run one ci-job call per job: %r" % run.calls)
        self.assertEqual(sorted(s for c in run.calls for s in steps_of(c)), sorted(["check invariants", "records page"]), "a ready check did not run: %r" % run.calls)
        self.assertTrue(any(l.startswith(READY_PREFIX) and " pass on " in l for l in run.printed), "no ready-pass line printed: %r" % run.printed)


class ReadyPassLock(ReadyPassCase):
    @unittest.skipIf(fcntl is None, "the POSIX lock path is pinned on Linux and macOS; the Windows msvcrt path is open in plan Fix 1")
    def test_a_second_ready_pass_refuses_naming_the_holder_and_starts_no_ci_job(self):
        holder = self.start_holder()
        run = self.run_pass()
        self.assertIsNotNone(run.refusal, "a second ready pass ran while another pass held the lock: no refusal")
        seen = str(run.refusal) + "\n" + "\n".join(run.printed)
        self.assertEqual(run.calls, [], "a refused ready pass still made %d ci-job call(s)" % len(run.calls))
        self.assertIn("4242", seen, "the refusal does not name the holder's PR: %r" % seen)
        self.assertIn(str(holder.pid), seen, "the refusal does not name the holder's pid: %r" % seen)
        self.assertFalse([l for l in run.printed if l.startswith(READY_PREFIX)], "a refused ready pass printed a ready-pass line")
        self.assertEqual(run.pushes, [], "a refused ready pass ran a push")

    @unittest.skipIf(fcntl is None, "the POSIX lock path is pinned on Linux and macOS; the Windows msvcrt path is open in plan Fix 1")
    def test_the_lock_frees_when_its_handle_closes(self):
        holder = self.start_holder()
        stop_holder(holder)  # the holder's handle closes with its exit
        run = self.run_pass()
        self.assertIsNone(run.refusal, "the pass refused after the holder closed its handle: %s" % run.refusal)
        self.assertEqual(len(run.calls), 2, "the pass did not run one ci-job call per job after the handle closed: %r" % run.calls)
        self.assertTrue(any(l.startswith(READY_PREFIX) and " pass on " in l for l in run.printed), "no ready-pass line printed: %r" % run.printed)

    def test_an_unread_lock_runs_the_pass_and_prints_the_unread_line(self):
        os.makedirs(self.lock)  # a directory where the lock file goes: it cannot be opened, on either OS
        run = self.run_pass()
        self.assertIsNone(run.refusal, "an unread lock refused the pass: %s" % run.refusal)
        self.assertEqual(len(run.calls), 2, "an unread lock stopped the pass: %d ci-job call(s)" % len(run.calls))
        self.assertTrue(any(l.startswith(READY_PREFIX) and " pass on " in l for l in run.printed), "no ready-pass line printed: %r" % run.printed)
        unread = [l for l in run.printed if "unread" in l and "merge-ready.lock" in l]
        self.assertEqual(len(unread), 1, "no single line says the lock was unread: %r" % run.printed)


if __name__ == "__main__":
    unittest.main()
