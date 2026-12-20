#!/usr/bin/env python3
"""The --out check of `merge --reviewed --ledger` (merge/merge.py, main's argument checks): an --out outside the temp roots is refused with
exit 2 before any read or write of the host. The temp roots are realpath(tempfile.gettempdir()) and realpath("/tmp").

Run: python3 merge/test_ledger_out.py

Each case runs merge.main in a fixture checkout (a git init in this run's folder) with a ReadHost. Any attribute read of the host raises,
so a refusal made in the argument checks is the only exit that reads nothing. A case is red when the check accepts an --out it should
refuse, refuses one it should accept, or refuses only after a read of the host.
"""
import contextlib
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent / "lint"))
import merge  # noqa: E402  merge/merge.py, the command under test
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)

# The App folder is one that does not exist, under merge/: nothing is made at import, and merge.main reads no App key in this suite.
os.environ["CLAUDE_MERGE_APP_DIR"] = os.path.join(str(HERE), "claude-merge-app-none")
os.environ["CLAUDE_GH_APPS_DIR"] = os.path.join(str(HERE), "claude-gh-apps-none")  # the gh shim's App folder: missing, as above
os.environ["CLAUDE_GH_APP_API"] = "http://127.0.0.1:9"  # the gh shim's mint seam: a closed port, as above
RUN_FOLDER = None  # made in setUpModule, not at import, so a helper that imports this file leaks no folder


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


class HostRead(BaseException):
    """Raised by ReadHost on its first read. A BaseException, so no `except Exception` in merge.py swallows the stop."""


class ReadHost:
    """A host whose every attribute read is recorded and stops the run at once."""

    def __init__(self):
        self.reads = []

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        self.reads.append(name)
        raise HostRead(name)


def under(path, root):
    """True when `path` lies at or below `root`. Both are real paths, so a sibling whose name starts with `root`'s text is not under it."""
    try:
        return os.path.commonpath([os.path.realpath(path), root]) == root
    except ValueError:  # on Windows, a path on another drive lies under no root
        return False


def temp_roots():
    """-> the temp roots the check accepts: realpath(tempfile.gettempdir()), and realpath("/tmp") where /tmp is a folder."""
    roots = [os.path.realpath(tempfile.gettempdir())]
    if os.path.isdir("/tmp") and os.path.realpath("/tmp") not in roots:
        roots.append(os.path.realpath("/tmp"))
    return roots


class LedgerOutRoot(unittest.TestCase):
    """`merge --reviewed --ledger --out FILE` writes FILE, and no prompt comes before that write, so the tool refuses an --out outside the
    temp roots before any read or write. A refusal is the usage exit 2 from main's argument checks, which run before any read of the host."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(self.tmp.name, "checkout")
        os.mkdir(self.repo)
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)  # main reads the checkout at the process directory, so each run starts in one

    def refusal_run(self, out):
        """-> (exit code, stderr, host reads) of `merge --reviewed --live f --ledger --out OUT --verdicts v` run in the fixture checkout."""
        argv = ["--reviewed", "--live", "f", "--ledger", "--out", out, "--verdicts", "v"]
        host = ReadHost()
        err = io.StringIO()
        prior = os.getcwd()
        os.chdir(self.repo)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                try:
                    merge.main(list(argv), host=host)
                    code = "returned"
                except SystemExit as e:
                    code = e.code
                except HostRead:
                    code = "read the host"
                except Exception as e:  # not a usage exit: the run failed some other way
                    code = f"raised {type(e).__name__}"
        finally:
            os.chdir(prior)
        return code, err.getvalue(), host.reads

    def assert_refused(self, out):
        code, err, reads = self.refusal_run(out)
        self.assertEqual(code, 2, f"--out {out} is not refused by the argument checks (exit {code!r}): {err}")
        self.assertEqual(reads, [], f"--out {out} is refused, but only after the tool reads the host ({reads})")
        self.assertFalse(os.path.exists(out), f"--out {out} was written")

    def test_an_out_outside_the_temp_roots_is_refused_before_any_read_or_write(self):
        out = os.path.join(os.path.sep, f"no-such-dir-merge-probe-{os.getpid()}", "lost-prs.json")  # its folder does not exist, so no write can land
        self.assertFalse(any(under(out, root) for root in temp_roots()), "the probe path lies under a temp root, so the case would test nothing")  # scope before subject
        self.assert_refused(out)

    def test_a_sibling_of_a_temp_root_is_refused(self):
        """A path made of a temp root's text and `X/x` lies beside the root, not under it, so it is refused. A prefix test accepts it."""
        for root in temp_roots():
            out = root + "X/x"
            with self.subTest(root=root):
                self.assertFalse(under(out, root), "the sibling path lies under its temp root, so the case would test nothing")  # scope before subject
                self.assert_refused(out)

    def test_an_out_under_realpath_tmp_is_not_refused(self):
        """/tmp is a temp root the tool accepts: the session scratchpad lives under it. The case makes its folder under /tmp and removes it."""
        if not os.path.isdir("/tmp"):
            self.skipTest("no /tmp folder on this platform")
        tmp_root = os.path.realpath("/tmp")
        scratch = tempfile.mkdtemp(dir=tmp_root)
        self.addCleanup(shutil.rmtree, scratch, True)
        out = os.path.join(scratch, "lost-prs.json")
        self.assertTrue(under(out, tmp_root), "the case's --out does not lie under realpath('/tmp'), so the case would test nothing")  # scope before subject
        code, err, reads = self.refusal_run(out)
        self.assertNotEqual(reads, [], f"--out under realpath('/tmp') is refused before any read (exit {code!r}): {err}")
        self.assertFalse(os.path.exists(out), f"--out under realpath('/tmp') was written before any read: {out}")

    def test_control_an_out_under_the_temp_root_is_not_refused(self):
        """The control for the cases above: an --out under the temp root passes the check, so the run goes on to its first read."""
        out = os.path.join(RUN_FOLDER, "lost-prs.json")
        self.assertTrue(under(out, os.path.realpath(tempfile.gettempdir())), "the control's --out lies outside the temp root")  # scope before subject
        code, err, reads = self.refusal_run(out)
        self.assertNotEqual(reads, [], f"--out under the temp root is refused before any read (exit {code!r}): {err}")
        self.assertFalse(os.path.exists(out), f"--out under the temp root was written before any read: {out}")


if __name__ == "__main__":
    unittest.main()
