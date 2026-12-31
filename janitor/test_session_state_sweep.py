#!/usr/bin/env python3
"""Cases for the sweep of old session-state refs in janitor/sweep.py (decision session-state-ref, "Expiry").

Run it from the repository root:

    python3 janitor/test_session_state_sweep.py

Each case runs the real `sweep.main` with --confirm on one fixture repository, with MAILBOX_REPO a bare store on a
file:// URL, or named only by a fixture settings file, and every read of the real machine stubbed. A ref's age is set both in its record's `at` and in
its commit date.
"""
import contextlib
import io
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
sys.path.insert(0, HERE)
import test_mail as tm  # noqa: E402  the mailbox fixtures: Store, Machine and its stand-in git
import test_sweep as ts  # noqa: E402  the full-run stubs
from test_session_state import state_message  # noqa: E402  the one home of a fixture state commit
import sweep  # noqa: E402

_COUNT = [0]


class StateRefSweep(unittest.TestCase):
    def setUp(self):
        _COUNT[0] += 1
        self.dir = os.path.join(tm.ROOT, "sweep-%d" % _COUNT[0])
        os.makedirs(self.dir)
        self.store = tm.Store(self.dir)
        self.machine = tm.Machine(self.dir, "pc", self.store.url, stub=os.name != "nt")

    def bare(self, *args, env=None, input_text=None):
        return tm.git(self.store.path, list(args), env or self.store.env, input_text=input_text).strip()

    def commit(self, message, days):
        then = datetime.now(timezone.utc) - timedelta(days=days)
        env = dict(self.store.env, GIT_COMMITTER_DATE="%d +0000" % then.timestamp())
        return self.bare("commit-tree", self.bare("mktree", input_text=""), "-m", message, env=env)

    def state(self, sid, state, days):
        then = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.bare("update-ref", "refs/heads/state/%s" % sid, self.commit(state_message(sid, state, then), days))

    def names(self):
        rows = self.bare("for-each-ref", "--format=%(refname)", "refs/heads/state/")
        return {row.rsplit("/", 1)[1] for row in rows.splitlines()}

    def run_sweep(self, cloud=False, mailbox=None, settings=None):
        """`mailbox` replaces MAILBOX_REPO, and False unsets it. `settings` stands in for the sweep's settings file."""
        base = self.machine.home
        env = {k: v for k, v in self.machine.env.items() if k != "CLAUDE_CODE_REMOTE"}
        if mailbox is False:
            env.pop("MAILBOX_REPO", None)
        elif mailbox is not None:
            env["MAILBOX_REPO"] = mailbox
        if cloud:
            env["CLAUDE_CODE_REMOTE"] = "true"
        out = io.StringIO()
        stubs = ts.machine_tiers_stubbed(base)  # glossary-ok: the existing name of test_sweep's helper
        with mock.patch.dict(os.environ, env, clear=True), stubs, \
                mock.patch.object(sweep, "temp_pass", return_value=0), \
                mock.patch.object(sweep, "derived_data_pass", return_value=0), \
                mock.patch.object(sweep, "stray_test_pass", return_value=[]), \
                mock.patch.object(sweep, "draft_idle_pass"), \
                mock.patch.object(sweep, "default_settings_path",
                                  return_value=settings or sweep.default_settings_path()), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = sweep.main(["--restore-log", os.path.join(self.dir, "restore.log"), "--confirm",
                               self.machine.checkout])
        self.assertEqual(code, 0, "the sweep exited %r: %s" % (code, out.getvalue()[-600:]))

    def test_each_age_limit(self):
        rows = [("wait29", "waiting", 29, True), ("wait31", "waiting", 31, False),
                ("stop8", "stopped", 8, False), ("work8", "working", 8, False), ("done6", "done", 6, True)]
        for sid, state, days, _ in rows:
            self.state(sid, state, days)
        self.store.seed("cloud/x", "m1", "inform", "cloud/y", "body")
        mail = self.store.tip()
        self.run_sweep()
        self.assertEqual(self.names(), {sid for sid, _, _, stays in rows if stays})
        self.assertEqual(self.store.tip(), mail, "the sweep moved the mail ref")

    def test_the_daily_job_reads_the_mailbox_from_settings(self):
        # The launchd and Task Scheduler jobs get no `env` from settings.json: only a Claude Code session does.
        settings = os.path.join(self.dir, "settings.json")
        with open(settings, "w", encoding="utf-8") as handle:
            json.dump({"env": {"MAILBOX_REPO": self.store.url}}, handle)
        self.state("old", "stopped", 8)
        self.state("new", "stopped", 1)
        self.run_sweep(mailbox="", settings=settings)
        self.assertEqual(self.names(), {"old", "new"}, "a MAILBOX_REPO set empty must switch the pass off")
        self.run_sweep(mailbox=False, settings=settings)
        self.assertEqual(self.names(), {"new"}, "with MAILBOX_REPO unset, the pass did not use the settings' address")

    def test_the_cloud_never_sweeps(self):
        self.state("old", "stopped", 100)
        self.run_sweep(cloud=True)
        self.assertEqual(self.names(), {"old"}, "a cloud run deleted a state ref")
        self.run_sweep()
        self.assertEqual(self.names(), set(), "control: a local run kept a 100-day-old ref")

    def test_a_ref_that_moved_after_the_read_stays(self):
        if os.name == "nt":
            self.skipTest(tm.NT_NO_STUB)
        self.state("moved", "stopped", 8)
        self.state("still", "stopped", 8)
        fresh = self.commit("state moved\n{}", 0)
        self.bare("update-ref", "refs/heads/held", fresh)  # the object stays reachable
        once = os.path.join(self.dir, "once")
        self.machine.stub_actions({"push": {
            "kind": "before", "once": once, "record": once + ".json", "env": self.store.env,
            "argv": [tm.REAL_GIT, "--git-dir", self.store.path, "update-ref", "refs/heads/state/moved", fresh]}})
        self.run_sweep()
        self.assertTrue(os.path.exists(once), "the sweep never pushed a delete")
        self.assertEqual(self.names(), {"moved"}, "the moved ref must stay, and the still one must go")
        self.assertEqual(self.bare("rev-parse", "refs/heads/state/moved"), fresh)

    def test_a_ref_with_no_readable_record_stops_nothing(self):
        # Probe leftover: refs/heads/state/probe-off-artifacts-1 is an empty tree with no record.
        for sid, message in (("probe-off-artifacts-1", "probe"), ("bad-json", "state bad-json\nnot json"),
                             ("no-at", "state no-at\n[]")):
            self.bare("update-ref", "refs/heads/state/%s" % sid, self.commit(message, 0))
        self.state("zz-old", "stopped", 8)
        self.state("zz-new", "stopped", 1)
        self.run_sweep()
        self.assertNotIn("zz-old", self.names(), "an unreadable record stopped the sweep")
        self.assertIn("zz-new", self.names())


if __name__ == "__main__":
    unittest.main()
