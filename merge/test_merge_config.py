#!/usr/bin/env python3
"""Config cases of the merge tool (decision merge-split-by-family): the .github/stamp.json read from the base, the head stamp check on a
confirm, and the job cap found by check-run name, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_config.py
One class: python3 merge/test_merge_config.py ConfigFile

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p` and the ready checks read no live CPU load or disk.
"""
import inspect
import json
import os
import subprocess
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    CONFIG, RE_CAP, at, cap_workflow, check, cpu_wait, disk_floor, head_takes_base, install_model_guard, merge,
    push_base, put, put_base_config, run, sh,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


def put_base_bytes(env, data):
    """Commit raw `data` as .github/stamp.json on origin's main, as put_base_config does for text."""
    o = env.other
    sh(o, "git", "fetch", "-q", "origin")
    sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
    path = os.path.join(o, ".github/stamp.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    sh(o, "git", "commit", "-qam", "base config, raw bytes")
    sh(o, "git", "push", "-q", "origin", "main")
    head_takes_base(env)


class ConfigFile(tm.Env):
    """The merge block and defaultBranch come from the base branch's .github/stamp.json, never the local checkout.
    A base file that is broken stops with one line that names the file, never the defaults."""
    def stops_on(self, problem):
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        lines = [l for l in out.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1, out)
        self.assertIn(".github/stamp.json", lines[0])
        self.assertIn(problem, lines[0])
        self.assertNotIn("defaults", out)

    def test_bad_json_on_the_base_stops_with_one_line_naming_the_file(self):
        put_base_config(self, "{not json")
        self.stops_on("line 1")

    def test_a_base_file_that_is_not_utf8_stops_with_one_line_naming_the_file(self):
        put_base_bytes(self, json.dumps(CONFIG).encode("utf-16"))  # BOM + UTF-16 bytes, not UTF-8
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        lines = [l for l in out.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1, out)
        self.assertIn(".github/stamp.json", lines[0])
        self.assertNotIn("Traceback", out)

    def one_merge_line(self, out):
        lines = [l for l in out.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("merge:"), out)
        self.assertNotIn("Traceback", out)
        return lines[0]

    def test_a_bad_deadlineMinutes_or_ignoreChecks_stops_with_one_line_naming_it_and_no_lock(self):
        """One validator per field, many inputs. Rows: deadlineMinutes of the wrong type, zero or negative, past the
        360 cap (GitHub's longest job run; 10**400 too), each at preview and at confirm; ignoreChecks null, a list as a
        name, a null reason, a non-string name (a check name is a string; 5 never matches one). Each row stops with one
        merge line naming the field, with no traceback, no TypeError, no OverflowError and no lock taken. A deadlineMinutes
        preview row also names the config file, the line the refusal at load has always printed."""
        rows = [("deadlineMinutes", v) for v in ("45", True, 0, -5, 361, 10 ** 400)]
        rows += [("ignoreChecks", v) for v in (None,
                                              [{"name": ["checks"], "reason": "x"}],
                                              [{"name": "design", "reason": None}],
                                              [{"name": 5, "reason": "x"}])]
        for field, bad in rows:
            text = json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], **{field: bad})))
            args_list = (("7",), ("7", "--confirm")) if field == "deadlineMinutes" else (("7",),)
            for args in args_list:
                with self.subTest(field=field, value=repr(bad)[:40], args=args):
                    self.setUp()  # a fresh checkout per row: the same config text twice is "nothing to commit"
                    put_base_config(self, text)
                    rc, out = self.run_merge(*args)
                    self.assertEqual(rc, 1, out)
                    line = self.one_merge_line(out)
                    self.assertIn(field, line)
                    if args == ("7",) and field == "deadlineMinutes":
                        self.assertIn(".github/stamp.json", line)
                    self.assertNotIn("TypeError", out)
                    self.assertNotIn("OverflowError", out)
                    self.assertFalse(self.lock_ref())

    def test_deadlineMinutes_360_is_accepted_at_preview_and_confirm(self):  # the cap's edge: a guard
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], deadlineMinutes=360))))
        for args in (("7",), ("7", "--confirm")):
            with self.subTest(args=args):
                rc, out = self.run_merge(*args)
                self.assertEqual(rc, 0, out)

    def config_text(self, fields=None, **top):
        """A complete merge block (no defaults notice), with `fields` replaced and `top` keys set at the top level."""
        block = dict({"method": "merge", "deadlineMinutes": 5, "requiredChecks": ["checks"], "afterMerge": [], "deleteBranch": True}, **(fields or {}))
        return json.dumps(dict(CONFIG, merge=block, **top))

    def refused_at_preview(self, text, field):
        """One `merge:` line naming the field, at preview, before any lock, claim or merge."""
        put_base_config(self, text)
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        self.assertIn(field, self.one_merge_line(out))
        self.assertEqual(self.refs(), before)  # no claim pushed, no lock taken
        self.assertFalse(getattr(self.host, "merged", False))

    def test_a_bad_value_of_a_merge_field_is_refused_at_preview_naming_the_field(self):
        """One validator, many inputs. Each row is one bad value of one field: refused at preview, one line naming the
        field, before any lock, claim or merge. Rows: afterMerge (wrong type); requiredChecks (wrong shape; only
        "protection" or a non-empty list of non-empty strings); deleteBranch (not a bool); method (not merge, squash or
        rebase); defaultBranch (not a non-empty string; "" must not fall back to the host, so the host is patched)."""
        rows = [("afterMerge", self.config_text({"afterMerge": v})) for v in (None, 5, True, [1], [""])]
        rows += [("requiredChecks", self.config_text({"requiredChecks": v})) for v in ([["checks"]], [{}], [1, "checks"], [], "checks", [""])]
        rows += [("deleteBranch", self.config_text({"deleteBranch": v})) for v in ("false", 1)]
        rows += [("method", self.config_text({"method": v})) for v in ("admin", "Squash")]
        for i, (field, text) in enumerate(rows):
            with self.subTest(field=field, row=i):
                self.setUp()
                self.refused_at_preview(text, field)
        for v in (5, ""):
            with self.subTest(field="defaultBranch", value=v), unittest.mock.patch.object(merge, "host_default_branch", return_value="main"):
                self.setUp()
                self.refused_at_preview(self.config_text(defaultBranch=v), "defaultBranch")

    def test_a_valid_config_with_every_field_is_accepted_at_preview(self):  # the control
        for fields in ({"method": "squash", "requiredChecks": "protection", "afterMerge": ["true"], "deleteBranch": False},
                       {"method": "rebase", "requiredChecks": ["checks"], "afterMerge": ["true", "echo x"], "deleteBranch": True}):
            with self.subTest(fields=fields):
                put_base_config(self, self.config_text(fields))
                rc, out = self.run_merge("7")
                self.assertEqual(rc, 0, out)

    def test_requiredChecks_none_is_accepted_at_preview(self):
        put_base_config(self, self.config_text({"requiredChecks": "none"}))
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)

    def test_ready_checks_is_a_merge_field(self):  # decision: merge.readyChecks names the ready checks of the draft step
        self.assertIn("readyChecks", merge.MERGE_FIELDS)

    def test_ready_checks_has_no_default(self):  # the control: a repo that declares nothing keeps today's merge block
        self.assertNotIn("readyChecks", merge.MERGE_DEFAULTS)

    def test_a_bad_readyChecks_is_refused_at_preview_as_not_valid(self):
        """A non-empty list of non-blank step names. Each bad value stops at preview with one line saying the key is not
        valid. Until the key joins MERGE_FIELDS, main refuses it as an unknown field, which this case does not accept."""
        for value in ("checks", True, [], [""], ["  "], ["ok", " "], [7]):
            with self.subTest(value=value):
                self.setUp()
                self.refused_at_preview(self.config_text({"readyChecks": value}), "merge.readyChecks is not valid")

    def test_a_valid_ready_checks_list_is_accepted_at_preview(self):
        for names in (["check invariants"], ["check invariants", "records page"]):  # one name, then two
            with self.subTest(names=names):
                self.setUp()
                put_base_config(self, self.config_text({"readyChecks": names}))
                rc, out = self.run_merge("7")
                self.assertEqual(rc, 0, out)

    def test_lint_suites_is_a_merge_field(self):  # decision: merge.lintSuites names the CI steps that lane lint runs when a change reaches them
        self.assertIn("lintSuites", merge.MERGE_FIELDS)

    def test_lint_suites_has_no_default(self):  # the control: a repo that declares nothing keeps today's merge block
        self.assertNotIn("lintSuites", merge.MERGE_DEFAULTS)

    def test_a_bad_lintSuites_is_refused_at_preview_naming_it(self):
        """A list of non-blank step names; the empty list is allowed. Each bad value stops at preview with one line that names
        merge.lintSuites, before any lock, claim or merge."""
        for value in ("checks", [7], None, [""]):
            with self.subTest(value=value):
                self.setUp()
                self.refused_at_preview(self.config_text({"lintSuites": value}), "merge.lintSuites")

    def test_a_valid_lintSuites_list_is_accepted_at_preview(self):
        for names in ([], ["Listed scanner suite"], ["checks:Record stamp engine fixture suite", "Scanner trap suite"]):  # empty, bare, qualified
            with self.subTest(names=names):
                self.setUp()
                put_base_config(self, self.config_text({"lintSuites": names}))
                rc, out = self.run_merge("7")
                self.assertEqual(rc, 0, out)

    def test_lint_jobs_is_a_merge_field(self):  # merge.lintJobs names the checks.yml jobs of the lint family that lane lint reads
        self.assertIn("lintJobs", merge.MERGE_FIELDS)

    def test_a_bad_lintJobs_is_refused_at_preview_naming_it(self):
        """A list of job names. A value that is no list, an empty list, or a list with a blank or non-string name stops at preview
        with one line that names merge.lintJobs, before any lock, claim or merge."""
        for value in ("checks", True, None, [], [""], [1]):
            with self.subTest(value=value):
                self.setUp()
                self.refused_at_preview(self.config_text({"lintJobs": value}), "merge.lintJobs")

    def test_a_lintJobs_list_without_checks_is_refused_at_preview_naming_it(self):
        """The lint family must name `checks`, the job lane lint runs: a list without it stops at preview, naming merge.lintJobs,
        before any lock, claim or merge."""
        for names in (["checks-2"], ["checks-2", "checks-3"]):
            with self.subTest(names=names):
                self.setUp()
                self.refused_at_preview(self.config_text({"lintJobs": names}), "merge.lintJobs")

    def test_a_valid_lintJobs_list_is_accepted_at_preview(self):
        for names in (["checks", "checks-2", "checks-3"],):  # the family the split checks job makes
            with self.subTest(names=names):
                self.setUp()
                put_base_config(self, self.config_text({"lintJobs": names}))
                rc, out = self.run_merge("7")
                self.assertEqual(rc, 0, out)

    def test_an_unknown_merge_field_stops_with_one_line_naming_it(self):
        put_base_config(self, json.dumps({"merge": {"methd": "squash"}}))
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        lines = [l for l in out.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1, out)
        self.assertIn("unknown field", lines[0])
        self.assertIn("methd", lines[0])

    def test_the_merge_block_comes_from_the_base_not_the_checkout(self):
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], method="squash"))))  # the checkout keeps "merge"
        methods = []
        real = self.host.merge
        self.host.merge = lambda n, m, sha: (methods.append(m), real(n, m, sha))[1]
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(methods, ["squash"])
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))

    def test_defaultBranch_comes_from_the_base_not_the_checkout(self):
        put_base_config(self, json.dumps(dict(CONFIG, defaultBranch="trunk")))  # the checkout says "main"
        rc, out = self.run_merge("7")
        self.assertIn("main is not the default branch (trunk)", out)


    def test_a_ref_lock_loss_on_the_config_s_fetch_of_the_base_is_retried_and_the_config_loads(self):
        put_base_config(self, json.dumps(dict(CONFIG, merge={"deadlineMinutes": 7})))
        fetches = self.script_git(lambda words: words[0] == "fetch" and tm.BASE_REFSPEC in words, [tm.LOCK_LOSS])
        cfg = stopped = None
        try:
            cfg = merge.load_config(self.co, "main", merge.DEFAULT_CONFIG)
        except merge.Stop as e:
            stopped = str(e)
        self.assertGreaterEqual(len(fetches), 1, "precondition: the config's fetch of main never ran, so the lock loss was not injected")
        self.assertIsNone(stopped, "one ref lock loss on the config's fetch of main stopped the run instead of a retry")
        self.assertEqual(cfg["merge"]["deadlineMinutes"], 7, "the config is not the one origin's main holds, so the retried fetch did not bring it")
        self.assertEqual(len(fetches), 2, "the config's fetch of main did not run exactly twice after one lock loss")


class FetchLockLoss(unittest.TestCase):
    """stamp_git's fetch (the head-stamp read) loses a ref lock to another session's fetch: one retry, and no other."""

    script_git = tm.Env.script_git  # the scripted git child, one home; it waits for no retry pause

    def test_a_fetch_retries_one_lost_ref_lock_and_no_other_failure(self):
        other = (128, "fatal: fixture: the remote hung up")
        for name, replies, want, tries in (("lock then pass", [tm.LOCK_LOSS, (0, "")], 0, 2),
                                           ("two lost locks", [tm.LOCK_LOSS, tm.LOCK_LOSS], tm.LOCK_LOSS[0], 2),
                                           ("another failure", [other, (0, "")], other[0], 1)):
            with self.subTest(name):
                fetches = self.script_git(lambda words: words[0] == "fetch", replies)
                code, _text = merge.stamp_git(HERE, "fetch", "-q", "origin")  # glossary-ok: the stamp tool in actions/stamp, the name merge.py carries
                self.doCleanups()
                self.assertEqual((code, len(fetches)), (want, tries), "%s: (exit code, fetches)" % name)


UNKNOWN_REQUIRED_CHECKS = "second-proof"  # a requiredChecks value merge.PINNED_STRINGS does not hold: the running tool refuses a stamp that sets it


class HeadConfigOnConfirm(tm.Env):
    """`merge <pr> --confirm` on a ready pull request, with a green rollup and no lane lint: the head's .github/stamp.json is judged with the running
    tool's parser when the diff against the base touches it (merge.head_config_refusal), as the ready path judges it. A refused head stamp stops the
    merge before anything is claimed or merged. A head that leaves the stamp alone merges as before."""

    def lane_writes_config(self, text):
        """The lane's head gains one commit that sets .github/stamp.json to `text`. -> the head."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        put(os.path.join(o, ".github/stamp.json"), text)
        sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-qm", "lane: the stamp")
        sh(o, "git", "push", "-q", "origin", "feat")
        return self.head("feat")

    def test_a_ready_pull_request_whose_head_config_the_running_tool_refuses_is_not_merged(self):
        self.assertNotIn(UNKNOWN_REQUIRED_CHECKS, merge.PINNED_STRINGS, "premise: the running tool takes %r, so the head stamp is one it does not refuse" % UNKNOWN_REQUIRED_CHECKS)
        head = self.lane_writes_config(json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks=UNKNOWN_REQUIRED_CHECKS))) + "\n")
        sh(self.other, "git", "fetch", "-q", "origin")
        names = sh(self.other, "git", "diff", "--name-only", "origin/main...%s" % head).split()
        self.assertIn(".github/stamp.json", names, "precondition: the PR's diff against origin/main does not touch the stamp, so the case probes nothing")
        self.assertFalse(self.host.draft, "precondition: the PR is a draft, so the confirm takes the draft step, not the ready path under test")
        self.assertEqual(self.host.state, "green", "precondition: the PR's rollup is not green, so the refusal would not be the only thing that stops the merge")
        self.assertEqual(self.host.posted, [], "precondition: a lane lint posted a comment, so the PR had a lint of its own")
        rc, out, err = self.run_args("7", "--confirm")
        self.assertNotEqual(rc, 0, "the confirm of a ready PR passed a head stamp the running tool refuses: " + out + err)
        self.assertFalse(getattr(self.host, "merged", False), "the confirm merged a ready PR whose head stamp the running tool refuses: " + out + err)
        self.assertIn("merge.requiredChecks is not valid: '%s'" % UNKNOWN_REQUIRED_CHECKS, out + err,
                      "the refusal does not quote the parser's reason for the head stamp: " + out + err)

    def test_a_ready_pull_request_that_leaves_the_config_alone_merges(self):  # the control: passes on the old code too
        self.assertEqual(self.host.state, "green", "precondition: the PR's rollup is not green")
        rc, out, err = self.run_args("7", "--confirm")
        self.assertEqual(rc, 0, "a ready PR that leaves the stamp alone was refused: " + out + err)
        self.assertTrue(getattr(self.host, "merged", False), "a ready PR that leaves the stamp alone did not merge: " + out + err)

    def head_config_read_fails(self, fail, is_read=lambda args: "diff" in args and "--name-status" in args and merge.DEFAULT_CONFIG in args):
        """Patch merge.sh so one head-config read fails. `is_read(args)` picks that git call; by default it is the `--name-status` diff whose path is
        the stamp (merge.head_config_refusal). `fail(args)` returns (rc, text) or raises. -> the list of args it saw. Every other git call runs for real."""
        real_sh, seen = merge.sh, []
        def stub(args, cwd=None, input=None, env=None, stdout_only=False, **kw):  # kw: as in PageRepublishLine.unreadable
            if is_read(args):
                seen.append(args)
                return fail(args)
            return real_sh(args, cwd=cwd, input=input, env=env, stdout_only=stdout_only, **kw)
        patch = unittest.mock.patch.object(merge, "sh", stub)
        patch.start(); self.addCleanup(patch.stop)
        return seen

    def assert_unknown_and_nothing_claimed(self, rc, out, err, claims_before):
        """The confirm refused the head as unknown: a non-zero exit, nothing merged, no claim pushed, the merge lock free."""
        self.assertNotEqual(rc, 0, "a head stamp that could not be read was let through: " + out + err)
        self.assertFalse(getattr(self.host, "merged", False), "the confirm merged a head stamp that could not be read: " + out + err)
        self.assertEqual(self.claims(), claims_before, "the confirm claimed record numbers for a head stamp that could not be read: " + out + err)
        self.assertFalse(self.lock_ref(), "the confirm left the merge lock held after refusing an unread head stamp: " + out + err)
        self.assertIn("could not be read", out + err, "the refusal does not say the head stamp could not be read: " + out + err)
        self.assertIn("unknown, not clear", out + err, "the refusal does not call the head stamp unknown: " + out + err)

    def test_a_failed_head_config_read_refuses_as_unknown_and_claims_nothing(self):
        self.lane_writes_config(json.dumps(CONFIG) + "\n")  # a stamp the running tool takes: only the read is broken
        self.assertFalse(self.host.draft, "precondition: the PR is a draft, so the confirm takes the draft step, not the ready path under test")
        self.assertEqual(self.host.state, "green", "precondition: the PR's rollup is not green, so the refusal would not be the only thing that stops the merge")
        seen = self.head_config_read_fails(lambda args: (128, "fatal: bad revision"))
        claims_before = self.claims()
        rc, out, err = self.run_args("7", "--confirm")
        self.assertTrue(seen, "the head-config read never ran, so the stub probed nothing: " + out + err)
        self.assert_unknown_and_nothing_claimed(rc, out, err, claims_before)

    def test_a_timed_out_head_config_read_refuses_as_unknown_and_no_timeout_escapes(self):
        self.lane_writes_config(json.dumps(CONFIG) + "\n")  # a stamp the running tool takes: only the read is broken
        self.assertFalse(self.host.draft, "precondition: the PR is a draft, so the confirm takes the draft step, not the ready path under test")
        self.assertEqual(self.host.state, "green", "precondition: the PR's rollup is not green, so the refusal would not be the only thing that stops the merge")
        def slow(args):
            raise subprocess.TimeoutExpired(args, 1)
        seen = self.head_config_read_fails(slow)
        claims_before = self.claims()
        try:
            rc, out, err = self.run_args("7", "--confirm")
        except subprocess.TimeoutExpired as e:  # a read that times out is an unknown refusal, never an exception out of the merge tool
            self.fail("the head-config read's TimeoutExpired escaped the confirm instead of refusing as unknown: %s" % e)
        self.assertTrue(seen, "the head-config read never ran, so the stub probed nothing: " + out + err)
        self.assert_unknown_and_nothing_claimed(rc, out, err, claims_before)

    def test_a_timed_out_head_config_show_refuses_as_unknown_and_claims_nothing(self):
        head = self.lane_writes_config(json.dumps(CONFIG) + "\n")  # a stamp the running tool takes: only the head's `git show` of it is broken
        self.assertFalse(self.host.draft, "precondition: the PR is a draft, so the confirm takes the draft step, not the ready path under test")
        self.assertEqual(self.host.state, "green", "precondition: the PR's rollup is not green, so the refusal would not be the only thing that stops the merge")
        def slow(args):
            raise subprocess.TimeoutExpired(args, 1)
        def head_config_show(args):  # the read head_config_refusal makes, not the same stamp read that load_config's head_none_stamp makes first
            return f"{head}:{merge.DEFAULT_CONFIG}" in args and any(f.function == "head_config_refusal" for f in inspect.stack()[1:])
        seen = self.head_config_read_fails(slow, is_read=head_config_show)
        claims_before = self.claims()
        try:
            rc, out, err = self.run_args("7", "--confirm")
        except subprocess.TimeoutExpired as e:  # a read that times out is an unknown refusal, never an exception out of the merge tool
            self.fail("the head's `git show` of the stamp timed out, and its TimeoutExpired escaped the confirm instead of refusing as unknown: %s" % e)
        self.assertTrue(seen, "the head's `git show` of the stamp never ran, so the stub probed nothing: " + out + err)
        self.assert_unknown_and_nothing_claimed(rc, out, err, claims_before)

    def test_a_timed_out_workflow_listing_at_the_head_refuses_as_unknown_and_claims_nothing(self):
        head = self.lane_writes_config(json.dumps(CONFIG) + "\n")  # a stamp the running tool takes: only the workflow listing parse_config reads at the head is broken
        self.assertFalse(self.host.draft, "precondition: the PR is a draft, so the confirm takes the draft step, not the ready path under test")
        self.assertEqual(self.host.state, "green", "precondition: the PR's rollup is not green, so the refusal would not be the only thing that stops the merge")
        def slow(args):
            raise subprocess.TimeoutExpired(args, 1)
        seen = self.head_config_read_fails(slow, is_read=lambda args: "ls-tree" in args and head in args and ".github/workflows" in args)
        claims_before = self.claims()
        try:
            rc, out, err = self.run_args("7", "--confirm")
        except subprocess.TimeoutExpired as e:  # a read that times out is an unknown refusal, never an exception out of the merge tool
            self.fail("the workflow listing at the head timed out, and its TimeoutExpired escaped the confirm instead of refusing as unknown: %s" % e)
        self.assertTrue(seen, "the workflow listing at the head never ran, so the stub probed nothing: " + out + err)
        self.assert_unknown_and_nothing_claimed(rc, out, err, claims_before)


# ------------------------------------------------------------------ CI time caps: matrix legs
# A matrix job's cap is keyed by its unexpanded name, `run (${{ matrix.os }})`, while its check run and job are named `run (windows-latest)`.
# Two callers look a cap up by that name: Host.buckets (the check rows) and clear_rule.red_jobs (the jobs API rows), both through cap_minutes.
# The cases pin those callers, so a fix may match at lookup time.
MATRIX_LEGS = ("run (windows-latest)", "run (macos-latest)")


def api_job(name, conclusion, minutes):
    """One Actions job as the jobs API lists it: started at START, finished `minutes` later."""
    return {"name": name, "status": "completed", "conclusion": conclusion, "started_at": at(0), "completed_at": at(minutes),
            "html_url": "https://github.com/swlshiv/claude-settings/actions/runs/100/job/201"}


class JobCapByCheckName(tm.Env):
    """The cap of a matrix leg is found by its check-run name, as the callers look it up. The job is keyed by its name text, and
    `get` matches `run (windows-latest)` against that key; an exact key wins. The fixture's matrix job caps at 60 minutes, and a plain job id still maps."""
    read = tm.JobCapWarning.read  # the one step that captures what a caller prints (JobCapWarning)

    def setUp(self):
        super().setUp()
        # Fixture caps, not lane-touched-tests.yml: its run job has no cap since ruling 102a (owner, 15:30 CST Dec 4, 2026).
        push_base(self, {".github/workflows/matrix.yml": cap_workflow(60, job="run", name="run (${{ matrix.os }})"),
                         ".github/workflows/touched.yml": cap_workflow(5, job="touched")})

    def test_checks_warns_a_matrix_leg_over_70_percent_of_its_cap(self):
        for leg in MATRIX_LEGS:
            with self.subTest(leg=leg):
                host = tm.CapsHost(self.co, [check("checks", "pass", 5), check(leg, "pass", 50)], [run("success")])
                _, out = self.read(host, lambda h: h.checks(7))
                hits = [l for l in out.splitlines() if f"job {leg}:" in l]
                self.assertEqual(len(hits), 1, f"no 70% line for {leg} at 50 of its 60-minute cap: {out}")
                self.assertIn("50 of 60 min", hits[0], out)

    def test_red_jobs_reads_a_matrix_leg_cancelled_at_its_cap_as_a_timeout(self):
        for leg in MATRIX_LEGS:
            with self.subTest(leg=leg):
                got, _, _ = tm.CapsHost(self.co, [], [run("success")]).red_jobs([api_job(leg, "cancelled", 60)])
                (bucket, _), = got[leg]
                self.assertIn(RE_CAP, bucket, f"{leg} cancelled at its 60-minute cap reads as {bucket!r}, not a timeout")

    def test_a_plain_job_name_still_maps_to_its_cap_on_both_callers(self):
        host = tm.CapsHost(self.co, [check("checks", "pass", 5), check("touched", "pass", 4)], [run("success")])
        _, out = self.read(host, lambda h: h.checks(7))
        self.assertIn("job touched: 4 of 5 min", out)
        got, _, _ = tm.CapsHost(self.co, [], [run("success")]).red_jobs([api_job("touched", "cancelled", 5)])
        (bucket, _), = got["touched"]
        self.assertIn(RE_CAP, bucket)

    def test_an_exact_key_wins_over_a_matrix_pattern_and_a_matrix_leg_finds_its_cap(self):
        caps = merge.job_caps([cap_workflow(30, job="plain", name="run (foo)"),
                               cap_workflow(60, job="legs", name="run (${{ matrix.os }})")])
        self.assertIn("run (foo)", caps, "the plain job's name is not a key")
        self.assertIn("run (${{ matrix.os }})", caps, "the matrix job's name is not a key")
        self.assertEqual(caps.get("run (foo)"), 30, "a matrix pattern took the plain job's own cap")
        self.assertEqual(caps.get("run (windows-latest)"), 60, "a matrix leg finds no cap by its check-run name")

    def test_a_plain_jobs_stored_cap_is_its_own_in_both_read_orders(self):
        matrix = cap_workflow(60, job="legs", name="run (${{ matrix.os }})")
        plain = cap_workflow(30, job="plain", name="run (foo)")
        for order, texts in (("matrix file first", [matrix, plain]), ("plain file first", [plain, matrix])):
            with self.subTest(order=order):
                stored = merge.job_caps(texts)
                self.assertEqual(dict.get(stored, "run (${{ matrix.os }})"), 60, "the matrix job's own cap is not stored")
                self.assertEqual(dict.get(stored, "run (foo)"), 30, "the write path stored a matrix job's cap under a plain job's name")


if __name__ == "__main__":
    unittest.main()
