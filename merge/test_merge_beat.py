"""merge.py beats into STALL_WATCH_BEAT in every phase (decision stall-watch).

Red cases: batch 138 and batch 139 build attempt 4, a batch build quiet for 300 s in a phase that printed nothing, drew a STALL.
"""
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import merge  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "lint"))
import _test_temp  # noqa: E402  test-temp-standard: this suite's folders come from the run folder (lint/_test_temp.py)

# The App folder is one that does not exist, under merge/: nothing is made at import, and merge.main reads no App key in this suite.
os.environ["CLAUDE_MERGE_APP_DIR"] = os.path.join(HERE, "claude-merge-app-none")
os.environ["CLAUDE_GH_APPS_DIR"] = os.path.join(HERE, "claude-gh-apps-none")  # the gh shim's App folder: missing, as above
os.environ["CLAUDE_GH_APP_API"] = "http://127.0.0.1:9"  # the gh shim's mint seam: a closed port, as above
RUN_FOLDER = _test_temp.run_folder()  # one run folder for the module; every beat file of a case is made in it

WATCH = os.path.join(ROOT, "hooks", "stall_watch.py")
PY = sys.executable


def silent_phase(until=None, seen=None):
    """A stand-in for a batch build's silent phase inside main: no output, no CPU. build_parser is the first call main makes, so the
    silent phase sits inside the run. It lasts until the event `until` is set. SystemExit ends the run as a usage error does."""
    def run(*_a, **_k):
        if seen is not None:
            seen.append(threading.active_count())
        if until is not None:
            until.wait(timeout=60)  # a hang guard: the case's own assert fails when the event never comes
        raise SystemExit(0)
    return run


def run_main():
    try:
        merge.main([])
    except SystemExit:
        pass


class PhaseBeat(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.beat = os.path.join(d, "beat")
        open(self.beat, "w").close()

    def lines(self):
        with open(self.beat) as f:
            return f.read().splitlines()

    def open_counter(self, beats):
        """(patch of open, the mode of each open of the beat file, the event set at open number `beats`)."""
        opens, reached, real = [], threading.Event(), open

        def counting_open(path, *a, **k):
            if path == self.beat:
                opens.append(a[0] if a else "r")
                if len(opens) >= beats:
                    reached.set()
            return real(path, *a, **k)
        return mock.patch("builtins.open", counting_open), opens, reached

    def test_silent_phase_appends_beats(self):
        env = {"STALL_WATCH_BEAT": self.beat, "MERGE_HEARTBEAT": "0.2"}
        counting, _, two_beats = self.open_counter(2)
        with mock.patch.dict(os.environ, env), counting, mock.patch.object(merge, "build_parser", silent_phase(two_beats)):
            run_main()
        self.assertGreaterEqual(len(self.lines()), 2)
        self.assertTrue(all(l.startswith("merge: still working") for l in self.lines()))

    def test_no_beat_file_set_starts_no_thread(self):
        before = threading.active_count()
        env = {k: v for k, v in os.environ.items() if k != "STALL_WATCH_BEAT"}
        seen = []
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(merge, "build_parser", silent_phase(seen=seen)):
            run_main()
        self.assertEqual(seen, [before])

    def test_cost_one_thread_and_one_append_per_beat(self):
        """Cost: one thread a run, joined at return; one append per beat, nothing else written."""
        env = {"STALL_WATCH_BEAT": self.beat, "MERGE_HEARTBEAT": "0.3"}
        before = threading.active_count()
        seen = []
        counting, opens, two_beats = self.open_counter(2)
        with mock.patch.dict(os.environ, env), counting, mock.patch.object(
                merge, "build_parser", silent_phase(two_beats, seen)):
            run_main()
        self.assertEqual(seen, [before + 1])
        self.assertEqual(threading.active_count(), before)
        n = len(self.lines())
        self.assertEqual(opens, ["a"] * n)
        time.sleep(0.8)
        self.assertEqual(len(self.lines()), n, "no beat after the run returns")

    def test_the_beat_interval_defaults_to_120_seconds(self):
        """Cost: one append every 120 s at most. The wait between appends is 120 s when MERGE_HEARTBEAT is unset, empty, not a number or not positive."""
        real_wait = threading.Event.wait
        for value in (None, "", "soon", "0", "-5"):
            waits = []

            def recording_wait(self, timeout=None):
                if timeout is None:  # Thread.start waits on its own event with no limit
                    return real_wait(self)
                waits.append(timeout)
                return True  # the beat thread ends at once, so no append is made
            env = {k: v for k, v in os.environ.items() if k != "MERGE_HEARTBEAT"}
            env["STALL_WATCH_BEAT"] = self.beat
            if value is not None:
                env["MERGE_HEARTBEAT"] = value
            with self.subTest(value=value), mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(threading.Event, "wait", recording_wait), \
                    mock.patch.object(merge, "build_parser", silent_phase()):
                run_main()
            self.assertEqual(waits, [120], "MERGE_HEARTBEAT=%r waited %r" % (value, waits))

    def test_watcher_draws_no_stall_in_a_silent_phase(self):
        """A job silent for 6 s with a 2 s quiet window and no CPU: the watcher reads the beat and reports no STALL."""
        log = os.path.join(os.path.dirname(self.beat), "log")
        job = (f"import sys, time; sys.path.insert(0, {HERE!r}); import merge; "
               f"merge.build_parser = lambda *a, **k: (time.sleep(6), sys.exit(0)); merge.main([])")
        env = dict(os.environ, STALL_WATCH_BEAT=self.beat, MERGE_HEARTBEAT="1")
        with open(log, "w") as lf:
            proc = subprocess.Popen([PY, "-c", job], env=env, stdout=lf, stderr=subprocess.STDOUT)
            out = subprocess.run([PY, WATCH, "--watch-pid", str(proc.pid), "--log", log, "--quiet", "2", "--beat", self.beat],
                                 capture_output=True, text=True, timeout=60)
            proc.wait()
        self.assertNotIn("STALL", out.stdout)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_same_silent_job_without_the_beat_is_a_stall(self):
        """Control: the same job with no beat is a stall, so the test above proves the beat."""
        log = os.path.join(os.path.dirname(self.beat), "log2")
        with open(log, "w") as lf:
            proc = subprocess.Popen([PY, "-c", "import time; time.sleep(6)"], stdout=lf, stderr=subprocess.STDOUT)
            out = subprocess.run([PY, WATCH, "--watch-pid", str(proc.pid), "--log", log, "--quiet", "2", "--beat", self.beat],
                                 capture_output=True, text=True, timeout=60)
            proc.wait()
        self.assertEqual(out.returncode, 3, out.stdout)
        self.assertIn("STALL", out.stdout)


if __name__ == "__main__":
    unittest.main()
