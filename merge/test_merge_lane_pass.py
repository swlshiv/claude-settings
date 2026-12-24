#!/usr/bin/env python3
"""PASS comment and hand-in cases of `merge --lane-lint` (decision merge-split-by-family): classes LintPostsPassComment, LintCheckReviewed, LintCheckJoin,
LintCheckRollup, ReplacedAtHandIn, ReplacedUsage and ReplacedDocs, moved out of merge/test_lane_lint.py. Their bodies are unchanged.

Run: python3 merge/test_merge_lane_pass.py
One class: python3 merge/test_merge_lane_pass.py LintCheckJoin

The fixtures stay in merge/test_lane_lint.py, the one home, and are read here as `tl.<name>`; no TestCase there is bound by name, so this
file collects only the classes below.
Cost of the process: that of test_lane_lint.py, with its import-time setup.
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_lane_lint.py patches
import test_merge as tm  # noqa: E402  the git half's fixture and fakes (merge/test_merge.py): importing it runs none of its cases
import test_lane_lint as tl  # noqa: E402  the lane lint's fixtures and bases (merge/test_lane_lint.py), one home: importing it runs none of its cases; it also sets the lint, hooks and testing paths
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py)
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py)
from shared_names import GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN  # noqa: E402  the owner's login and its fallback (hooks/shared_names.py): the tokens' logins, and the name a "will not count" line gives
from required_check import REQUIRED_CHECK  # noqa: E402  the one home of the required check's name (hooks/required_check.py)
from test_merge import LANE_LINT_MARKER, NOT_OWNER, lint_comment  # noqa: E402  the lint comment's one form, in test_merge.py (decision lanes-run-no-full-ci-job)


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


def rollup_skip_lines(text):
    """-> the `merge:` lines that say the lane lint was skipped. One line carries the words, so a case reads its keywords off one line."""
    return [line for line in text.splitlines() if line.startswith("merge:") and re.search(r"(?i)\blint\b", line) and re.search(r"(?i)\bskip", line)]


def rollup_by_run(runs):
    """-> (checks_seq, runs_seq) for a head whose all-jobs-passed rows come from `runs`: (run id, bucket) pairs, oldest first. Each row links its
    run, as GitHub's check run does, and the run list names the same runs, newest first, as gh lists them. A head whose rows name no run is
    built with the state of refused_with_rollup, not with this."""
    seq = [("checks", "pass", ""), *[(REQUIRED_CHECK, bucket, tm.job_link(rid, 1)) for rid, bucket in runs]]
    listed = [("checks", *tl.RUN_STATE[bucket], rid, 7) for rid, bucket in reversed(runs)]
    return [seq], [listed]


def other_comment(cid, n=7):
    """A comment that is no lint: the filler that pushes a later comment onto the next page."""
    return {"id": cid, "created_at": "2026-10-02T00:00:00Z", "issue_url": f"https://api.github.com/repos/o/r/issues/{n}",
            "body": "LGTM", "user": {"login": NOT_OWNER["login"]}, "author_association": NOT_OWNER["association"]}


class LintPostsPassComment(tl.CiJobStub, tm.CloudSession):
    """`merge --lane-lint <pr>` posts one comment on the pull request when the lint passes (decision lanes-run-no-full-ci-job): the marker, the
    head the lint read, and the verdict. A FAIL, an unknown (with or without a reason) and a commit target post nothing. The lint still runs
    once, through lane_lint. The fake host's post_comment records each post; the real-Host case reads its comment through the gh shim.
    setUp mirrors LaneLint.setUp, because subclassing LaneLint would run its cases again."""

    OWNER_TOKEN = "lintpass-owner-token-7c2e91d4"  # a fake token, unique to this suite: the owner's login's token in the fake gh
    FALLBACK_TOKEN = "lintpass-fallback-token-3d19a7f0"  # a fake token, unique to this suite: the fallback login's token in the fake gh

    @classmethod
    def setUpClass(cls):
        unittest.TestCase.setUpClass()  # not CloudSession's: it would make a second run folder
        cls.run_dir = tl.RUN_FOLDER

    def setUp(self):
        with unittest.mock.patch.object(tempfile, "tempdir", tl.RUN_FOLDER):
            super().setUp()
        self.lock = tl.NoLock()
        self.init_stub()
        self.posts = []
        self.host.post_comment = lambda n, body: self.posts.append((n, body))  # the fake host's seam, recorded for each case

    def lane_streams(self, *argv, host=None, ambient=None):
        """-> (rc, stdout, stderr) of merge in the lane checkout, outside the cloud as LaneLint runs it. host None is the fake. The caller's GH_TOKEN and
        GITHUB_TOKEN are unset, so a case sees only the token its fake gh seeds. `ambient` ({name: value}) sets more of the parent's environment for this run."""
        out, err = io.StringIO(), io.StringIO()
        with self.cloud(**{"CLAUDE_CODE_REMOTE": None, "GH_TOKEN": None, "GITHUB_TOKEN": None, **(ambient or {})}):
            try:
                rc = self.run_merge(*argv, host=host, stdout=out, stderr=err)[0]
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue(), err.getvalue()

    def lane(self, *argv, host=None):
        """-> (rc, stdout and stderr together) of merge in the lane checkout, outside the cloud as LaneLint runs it. host None is the fake."""
        # Named by class, not self.lane_streams: a class that borrows this lane (ReplacedAtHandIn) has a lane_streams of its own, which takes no host.
        rc, out, err = LintPostsPassComment.lane_streams(self, *argv, host=host)
        return rc, out + err

    def seed_owner_token(self, **more):
        """Seed the fake gh with OWNER_TOKEN for the owner's login, and turn its call labels on (labels.log). `more` is more fake state, such as checks_seq."""
        tm.GhHalf.set(self, auth_tokens={GH_DEFAULT_LOGIN: self.OWNER_TOKEN}, label_calls=True, **more)

    def seed_owner_and_fallback_tokens(self, **more):
        """Seed the fake gh with OWNER_TOKEN for the owner's login and FALLBACK_TOKEN for the fallback login, and turn the call labels on. `more` is more fake state, such as post_not_found_logins."""
        tm.GhHalf.set(self, auth_tokens={GH_DEFAULT_LOGIN: self.OWNER_TOKEN, GH_FALLBACK_LOGIN: self.FALLBACK_TOKEN}, label_calls=True, **more)

    def call_labels(self):
        """Each gh call the fake answered, with labels on: {argv, label, input_has_token}, oldest first. label is owner, none or other (test_merge.py label_call)."""
        path = os.path.join(self.state, "labels.log")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    @staticmethod
    def is_pass_post(argv):
        """True for the lane-lint PASS post: a POST to the comments of pull request 7."""
        return "POST" in argv and any(x.endswith("/issues/7/comments") for x in argv)

    def post_labels(self):
        """The label of each PASS post the fake answered, oldest first."""
        return [c["label"] for c in self.call_labels() if self.is_pass_post(c["argv"])]

    def post_logins(self):
        """The login whose token each PASS post carried, oldest first, a refused post too (None when the post carried no seeded token)."""
        return [c["login"] for c in self.call_labels() if self.is_pass_post(c["argv"])]

    def files_with(self, marker):
        """-> the files under this case's folder that hold `marker`, by path from it. The fake gh's state folder is left out: its seed holds the marker, and its logs are read as argv."""
        state, hits = os.path.abspath(self.state), []
        for root, _, names in os.walk(self.t):
            here = os.path.abspath(root)
            if here == state or here.startswith(state + os.sep):
                continue
            for name in names:
                path = os.path.join(root, name)
                try:
                    with open(path, "rb") as f:
                        if marker.encode() in f.read():
                            hits.append(os.path.relpath(path, self.t))
                except OSError:
                    pass
        return hits

    def assert_pass_comment(self, posts, head, out):
        """`posts` holds one (pull request, body) pair: the body opens with the marker, names the head the lint read, and says PASS."""
        self.assertEqual(len(posts), 1, "lane-lint on a PASS posted %d comments, want one:\n%s" % (len(posts), out))
        n, body = posts[0]
        self.assertEqual(int(n), 7, "the comment went to pull request %s, not #7" % n)
        lines = body.splitlines()
        self.assertEqual(lines[:1], [LANE_LINT_MARKER], "the comment does not open with the lane-lint marker:\n" + body)
        self.assertIn(f"Head: {head}", lines, "the comment does not name the head the lint read:\n" + body)
        self.assertIn("Result: PASS", lines, "the comment does not say PASS:\n" + body)

    def token_leaks(self, out, err):
        """-> the places the owner token reached in one run: stdout, stderr, the argv of each gh call, the --input file of a call, the calls log,
        each posted body, and each file under this case's folder. [] when it reached none."""
        marker, labels = self.OWNER_TOKEN, self.call_labels()
        posted = "\n".join(p["body"] for p in (tm.GhHalf.gh_state(self, "posted") or []))
        places = {"stdout": out, "stderr": err, "the argv of each gh call": "\n".join(json.dumps(c["argv"]) for c in labels),
                  "calls.log": tm.GhHalf.calls(self), "the posted body": posted}
        leaked = [name for name, text in places.items() if marker in text]
        if any(c["input_has_token"] for c in labels):
            leaked.append("the --input file of a gh call")
        return leaked + ["a file under this case's folder: " + p for p in self.files_with(marker)]

    def failed_pass_post(self, post_fail):
        """The lane-lint PASS as the real Host, with the owner's token seeded and its post refused with `post_fail` (the text the fake gh prints).
        -> (rc, stdout, stderr). Scope first: the one post went out under the owner's token, and the lint named that it was not posted."""
        tm.install_gh_shim(self)
        self.seed_owner_token(checks_seq=[[("touched", "pass", "")]], post_fail=post_fail)
        self.use_ci_job(tl.PASSING, 0)
        tmp = os.path.join(self.t, "tmp-seen")  # the product's temp files land here, so token_leaks reads them
        os.makedirs(tmp)
        with unittest.mock.patch.object(tempfile, "tempdir", tmp):
            rc, out, err = self.lane_streams("--lane-lint", "7", host=merge.Host())
        self.assertEqual(self.post_labels(), ["owner"], "precondition: the refused post did not carry the owner's token:\n" + out + err)
        self.assertIn("was not posted", out, "the refused post named no reason it was not posted:\n" + out + err)
        return rc, out, err

    def test_a_pass_posts_one_comment_naming_the_marker_the_head_and_the_verdict(self):
        head = self.head("feat")
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        self.assert_pass_comment(self.posts, head, out)

    def test_a_real_host_posts_the_pass_as_one_rest_comment_on_the_pull_request(self):
        tm.install_gh_shim(self)
        self.seed_owner_token(checks_seq=[[("touched", "pass", "")]])  # the draft's touched job passed: the lint's read of the head's draft run
        head = self.head("feat")
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(rc, 0, out)
        posted = [(p["n"], p["body"]) for p in (tm.GhHalf.gh_state(self, "posted") or [])]
        self.assert_pass_comment(posted, head, out)
        self.assertEqual(self.post_labels(), ["owner"], "the lane-lint PASS post did not carry the owner's token, the one `gh auth token --user <owner login>` prints:\n" + out)

    def test_no_other_gh_call_gets_the_owner_token_and_no_call_switches_the_account(self):  # control: green on the old code, since nothing posts with a token yet
        tm.install_gh_shim(self)
        self.seed_owner_token(checks_seq=[[("touched", "pass", "")]])
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(self.post_labels()), 1, "precondition: the lane-lint PASS posted no comment:\n" + out)
        others = [c for c in self.call_labels() if not self.is_pass_post(c["argv"])]
        self.assertTrue(others, "precondition: the lane lint made no other gh call:\n" + out)
        leaked = [(c["label"], c["argv"][:3]) for c in others if c["label"] != "none"]
        self.assertEqual(leaked, [], "a gh call other than the PASS post ran with a token in its environment:\n" + out)
        switches = [c["argv"] for c in self.call_labels() if c["argv"][:2] == ["auth", "switch"]]
        self.assertEqual(switches, [], "a gh auth switch ran; the owner's token must travel per command, never as an account switch:\n" + out)

    def test_when_the_owner_token_read_fails_the_pass_posts_as_the_active_login_and_says_it_will_not_count(self):  # no owner token is seeded, so `gh auth token --user <owner login>` exits 1
        tm.install_gh_shim(self)
        tm.GhHalf.set(self, checks_seq=[[("touched", "pass", "")]], label_calls=True)
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.post_labels(), ["none"], "the PASS post did not go under the active login with no token once the token read failed:\n" + out)
        lines = [l for l in out.splitlines() if "will not count" in l]
        self.assertTrue(any(GH_DEFAULT_LOGIN in l for l in lines), "no line says the PASS will not count and names %s:\n%s" % (GH_DEFAULT_LOGIN, out))

    def test_when_the_token_read_fails_on_the_owners_own_login_no_line_says_it_will_not_count(self):  # red on the old code: the line prints whatever the active login; its green control is the case above, whose active login is not the owner's
        tm.install_gh_shim(self)
        tm.GhHalf.set(self, login=GH_DEFAULT_LOGIN, checks_seq=[[("touched", "pass", "")]], label_calls=True)  # the active login is the owner's; no owner token is seeded, so the read fails
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.post_labels(), ["none"], "precondition: the PASS post did not go under the active login with no token:\n" + out)
        lines = [l for l in out.splitlines() if "will not count" in l]
        self.assertEqual(lines, [], "the active login is the owner's, so the PASS counts, and a line still says it will not:\n" + out)

    def test_when_the_token_read_fails_on_the_owners_fallback_login_no_line_says_it_will_not_count(self):  # the fallback login's MEMBER comment counts, so a "will not count" line is false for it; its green control is the case above
        tm.install_gh_shim(self)
        tm.GhHalf.set(self, login=GH_FALLBACK_LOGIN, checks_seq=[[("touched", "pass", "")]], label_calls=True)  # the active login is the owner's fallback; no owner token is seeded
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.post_labels(), ["none"], "precondition: the PASS post did not go under the active login with no token:\n" + out)
        lines = [l for l in out.splitlines() if "will not count" in l]
        self.assertEqual(lines, [], "the active login is the owner's fallback, so the PASS counts, and a line still says it will not:\n" + out)

    def test_the_owner_token_reaches_no_stream_argv_file_or_comment_body(self):  # the scope (the owner-token post) is checked first; the leak checks below it are a guard, green on the old code, which posts with no token
        tm.install_gh_shim(self)
        self.seed_owner_token(checks_seq=[[("touched", "pass", "")]])
        self.use_ci_job(tl.PASSING, 0)
        tmp = os.path.join(self.t, "tmp-seen")  # the product's temp files land here, so the walk below reads them
        os.makedirs(tmp)
        with unittest.mock.patch.object(tempfile, "tempdir", tmp):
            rc, out, err = self.lane_streams("--lane-lint", "7", host=merge.Host())
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.post_labels(), ["owner"], "precondition: the PASS post did not carry the owner's token, so there is no token to keep out:\n" + out)
        leaked = self.token_leaks(out, err)
        self.assertEqual(leaked, [], "the owner token reached: " + ", ".join(leaked))

    def test_a_refused_post_that_echoes_the_owner_token_keeps_it_out_of_every_stream(self):  # control: green on the old code, since a 4xx's text is scrubbed before its Stop
        rc, out, err = self.failed_pass_post(tm.rest_err(422, f"Validation Failed {self.OWNER_TOKEN}"))
        self.assertEqual(rc, 0, out + err)
        leaked = self.token_leaks(out, err)
        self.assertEqual(leaked, [], "a refused post that echoed the owner token let it reach: " + ", ".join(leaked))

    def test_a_network_stop_on_the_post_that_echoes_the_owner_token_keeps_it_out_of_every_stream(self):  # red on the old code: a network stop skips the scrub, and lane_lint prints the stop
        rc, out, err = self.failed_pass_post(tm.rest_err(502, f"Bad Gateway {self.OWNER_TOKEN}"))
        self.assertEqual(rc, 0, out + err)
        leaked = self.token_leaks(out, err)
        self.assertEqual(leaked, [], "a network stop on the post that echoed the owner token let it reach: " + ", ".join(leaked))

    def test_a_rejected_owner_token_retries_the_post_once_under_the_active_login_and_says_it_will_not_count(self):  # red on the old code: the refused post is not retried
        tm.install_gh_shim(self)
        self.seed_owner_token(checks_seq=[[("touched", "pass", "")]], post_rejects_token=True)  # GitHub answers 401 to a post that carries the owner's token
        head = self.head("feat")
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.post_labels(), ["owner", "none"], "a post GitHub refused for the owner's token did not retry once under the active login:\n" + out)
        posted = [(p["n"], p["body"]) for p in (tm.GhHalf.gh_state(self, "posted") or [])]
        self.assert_pass_comment(posted, head, out)
        lines = [l for l in out.splitlines() if "will not count" in l]
        self.assertTrue(any(GH_DEFAULT_LOGIN in l for l in lines), "the retried PASS posted under the active login, and no line says it will not count and names %s:\n%s" % (GH_DEFAULT_LOGIN, out))

    def test_a_pass_post_the_owner_login_answers_not_found_posts_once_more_as_the_fallback_login(self):  # red on the old code: the 404 is no retry, so the PASS is not posted
        tm.install_gh_shim(self)
        self.seed_owner_and_fallback_tokens(checks_seq=[[("touched", "pass", "")]], post_not_found_logins=[GH_DEFAULT_LOGIN])  # GitHub answers 404 Not Found to a post that carries the owner's token
        head = self.head("feat")
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(self.post_logins(), [GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN], "a post GitHub answered 404 Not Found for the owner's token did not post once more as the fallback login:\n" + out)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("was not posted", out, "the fallback login's post went through, and a line still says the PASS was not posted:\n" + out)
        posted = [(p["n"], p["body"]) for p in (tm.GhHalf.gh_state(self, "posted") or [])]
        self.assert_pass_comment(posted, head, out)

    def test_a_pass_post_that_the_owner_login_and_the_fallback_login_both_answer_not_found_stops_after_the_second(self):  # red on the old code: one post is attempted, not two
        tm.install_gh_shim(self)
        self.seed_owner_and_fallback_tokens(checks_seq=[[("touched", "pass", "")]], post_not_found_logins=[GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN])
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(self.post_logins(), [GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN], "a 404 on the owner's token and then on the fallback's did not make exactly those two posts, in that order:\n" + out)
        self.assertIn("was not posted", out, "the second 404 did not stop the PASS post with its reason:\n" + out)
        self.assertEqual(tm.GhHalf.gh_state(self, "posted") or [], [], "a comment was kept though both posts were refused:\n" + out)

    def test_a_rejected_owner_token_retries_under_the_active_login_never_the_fallback_login(self):  # control: green on the old code, since the 401 path is unchanged; the fallback token is seeded, so a retry widened to it would post a second 401 and no comment
        tm.install_gh_shim(self)
        self.seed_owner_and_fallback_tokens(checks_seq=[[("touched", "pass", "")]], post_rejects_token=True)  # GitHub answers 401 to a post that carries the owner's token, and to one that carries the fallback's
        head = self.head("feat")
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(self.post_logins(), [GH_DEFAULT_LOGIN, None], "a post GitHub rejected for the owner's token did not retry once under the active login, or the retry went under another login:\n" + out)
        self.assertEqual(rc, 0, out)
        posted = [(p["n"], p["body"]) for p in (tm.GhHalf.gh_state(self, "posted") or [])]
        self.assert_pass_comment(posted, head, out)

    def test_the_token_read_takes_no_gh_token_from_the_parent_environment(self):  # red on the old code: `gh auth token --user` inherits the parent's GH_TOKEN
        tm.install_gh_shim(self)
        self.seed_owner_token(checks_seq=[[("touched", "pass", "")]])
        self.use_ci_job(tl.PASSING, 0)
        ambient = "ambient-gh-token-4e8b13c9"  # a GH_TOKEN the parent holds, and not the owner's: the token read must not carry it
        rc, out, err = self.lane_streams("--lane-lint", "7", host=merge.Host(), ambient={"GH_TOKEN": ambient})
        self.assertEqual(rc, 0, out + err)
        reads = [c for c in self.call_labels() if c["argv"][:2] == ["auth", "token"]]
        self.assertEqual(len(reads), 1, "precondition: the owner's token was read once, by `gh auth token --user`:\n" + out + err)
        self.assertEqual(reads[0]["label"], "none", "`gh auth token --user` ran with GH_TOKEN from the parent environment, not with none:\n" + out + err)
        self.assertEqual(self.post_labels(), ["owner"], "the owner's token read did not reach the PASS post:\n" + out + err)

    def test_a_fail_posts_no_comment_and_refuses(self):  # control: green on the old code
        self.use_ci_job(tl.FAILING, 1)
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.posts, [], "a FAIL posted a comment:\n" + out)

    def test_an_unknown_posts_no_comment_and_refuses(self):  # control: green on the old code
        self.use_ci_job(tl.UNKNOWN, 2)
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.posts, [], "an unknown posted a comment:\n" + out)

    def test_an_unknown_lifted_by_a_reason_posts_no_comment(self):  # control: green on the old code
        self.use_ci_job(tl.UNKNOWN, 2)
        rc, out = self.lane("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not installed on this machine")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.posts, [], "an unknown lifted by a reason posted a comment:\n" + out)

    def test_a_commit_target_that_passes_posts_no_comment(self):  # control: green on the old code
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", self.head("feat"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.posts, [], "a commit target posted a comment, and it has no pull request:\n" + out)

    def test_a_failed_post_after_a_pass_prints_the_pass_and_a_reason_and_exits_zero(self):
        tm.install_gh_shim(self)
        tm.GhHalf.set(self, post_fail=tm.rest_err(502, "Bad Gateway"), checks_seq=[[("touched", "pass", "")]])
        head = self.head("feat")
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7", host=merge.Host())
        self.assertEqual(rc, 0, "a PASS whose comment failed to post did not exit 0:\n" + out)
        self.assertTrue(tl.pass_lines(out), "a PASS whose comment failed to post printed no PASS line:\n" + out)
        reasons = [l for l in out.splitlines() if "was not posted" in l]
        self.assertTrue(reasons, "a PASS whose comment failed to post printed no reason line that says the lane-lint comment was not posted:\n" + out)
        printed = out[out.index(reasons[0]):]  # the reason on, where the comment body to post by hand must print
        for part in (LANE_LINT_MARKER, "PR: #7", f"Head: {head}", "Result: PASS"):
            self.assertIn(part, printed, "a failed post printed no `%s` line of the comment body to post by hand, after the reason:\n%s" % (part, out))
        self.assertEqual(tm.GhHalf.gh_state(self, "posted") or [], [], "the failed post was kept as a posted comment")


class LintCheckReviewed(tm.ReviewEnv):
    """`merge --reviewed` leaves a pull request not done unless a lane-lint PASS names its live head (decision lanes-run-no-full-ci-job). The
    one review record here is done, so only the lint comment decides. A PASS for an older head, a FAIL, and a PASS by a non-owner each leave
    the pull request not done, and name `merge --lane-lint 7`. The lint comments come from the one comment list read the records use (decision
    pr-review-record, the cost)."""

    def listing(self, comments, head=tm.REVIEW_HEAD, draft=False):
        """-> (rc, stdout and stderr, host) of `merge --reviewed` for pull request 7 at `head`: one done review record, then `comments`. `draft` marks pull request 7 as a draft."""
        record = tm.review_comment(1, 7, tm.record_text(rounds=tm.REVIEW_PASS))
        host = tm.PullsHost([tm.batch_pull(7, head, draft=draft)], {}, comments=[record, *comments])
        rc, out, err = self.run_args("--reviewed", host=host)
        return rc, out + err, host

    def assert_not_ready(self, out):
        self.assertNotIn(" done: ", tm.list_line(self, out, 7), "#7 reads done with no lane-lint PASS at its live head:\n" + out)
        self.assertIn("merge --lane-lint 7", out, "#7 is not ready, and no line names `merge --lane-lint 7`:\n" + out)

    def unreadable_lint(self):
        """A lint comment at the live head with no Result line: its lint is unknown."""
        return dict(lint_comment(2, tm.REVIEW_HEAD), body=f"{LANE_LINT_MARKER}\nPR: #7\nHead: {tm.REVIEW_HEAD}\n")

    def test_a_lint_result_with_no_readable_verdict_shows_lint_unknown_and_is_not_done(self):
        unreadable = self.unreadable_lint()
        rc, out, host = self.listing([unreadable])
        self.assertEqual(rc, 0, out)
        line = tm.list_line(self, out, 7)
        self.assertIn("lint unknown", line, "#7 does not read lint unknown when its lint comment at the live head has no readable result:\n" + out)
        self.assertNotIn(" done: ", line, "#7 reads done with an unreadable lint result at its live head:\n" + out)

    def test_a_done_record_with_no_lint_pass_is_not_ready_and_names_the_lane_lint(self):
        rc, out, host = self.listing([])
        self.assertEqual(rc, 0, out)
        self.assert_not_ready(out)
        tm.assert_shared_proof_wording(self, tm.list_line(self, out, 7))

    def test_a_lint_pass_at_the_live_head_leaves_a_done_record_done_with_no_remedy(self):  # control: green on the old code
        rc, out, host = self.listing([lint_comment(2, tm.REVIEW_HEAD)])
        self.assertEqual(rc, 0, out)
        self.assertIn(" done: ", tm.list_line(self, out, 7), out)
        self.assertNotIn("merge --lane-lint 7", out, "a pull request with its lint PASS at the live head is told to lint again:\n" + out)

    def test_a_lint_pass_for_an_older_head_does_not_make_the_live_head_ready(self):
        rc, out, host = self.listing([lint_comment(2, tm.REVIEW_OLD_HEAD)])
        self.assertEqual(rc, 0, out)
        self.assert_not_ready(out)

    def test_a_lint_fail_at_the_live_head_does_not_make_it_ready(self):
        rc, out, host = self.listing([lint_comment(2, tm.REVIEW_HEAD, verdict="FAIL")])
        self.assertEqual(rc, 0, out)
        self.assert_not_ready(out)

    def test_a_lint_pass_by_a_non_owner_does_not_make_the_live_head_ready(self):
        rc, out, host = self.listing([lint_comment(2, tm.REVIEW_HEAD, by=NOT_OWNER)])
        self.assertEqual(rc, 0, out)
        self.assert_not_ready(out)

    def test_a_reviewed_draft_with_no_lint_pass_reads_ready_with_merge_ready_as_its_next_act(self):
        rc, out, host = self.listing([], draft=True)
        self.assertEqual(rc, 0, out)
        line = tm.list_line(self, out, 7)
        self.assertRegex(line, rf"^#7 feat7 {tm.REVIEW_HEAD[:9]} ready: ", "a reviewed draft with no lint PASS does not read ready:\n" + out)
        self.assertIn("next: merge --ready", line, "a reviewed draft with no lint PASS names no `merge --ready` as its next act:\n" + out)

    def test_a_reviewed_draft_with_no_lint_pass_names_no_lane_lint_before_ready(self):
        rc, out, host = self.listing([], draft=True)
        self.assertEqual(rc, 0, out)
        tm.list_line(self, out, 7)  # the #7 line must exist first: with no such line, the absence below passes
        self.assertNotIn("merge --lane-lint 7", out, "a reviewed draft with no lint PASS is told to lint before it goes ready, though `merge --ready` reads no lint:\n" + out)

    def test_a_reviewed_draft_with_a_lint_pass_reads_ready_with_merge_ready_as_its_next_act(self):
        rc, out, host = self.listing([lint_comment(2, tm.REVIEW_HEAD)], draft=True)
        self.assertEqual(rc, 0, out)
        line = tm.list_line(self, out, 7)
        self.assertRegex(line, rf"^#7 feat7 {tm.REVIEW_HEAD[:9]} ready: ", "a reviewed draft with a lint PASS at its head does not read ready:\n" + out)
        self.assertIn("next: merge --ready", line, "a reviewed draft with a lint PASS at its head names no `merge --ready` as its next act:\n" + out)

    def test_a_reviewed_draft_with_an_unreadable_lint_reads_ready_with_merge_ready_as_its_next_act(self):
        rc, out, host = self.listing([self.unreadable_lint()], draft=True)
        self.assertEqual(rc, 0, out)
        line = tm.list_line(self, out, 7)
        self.assertRegex(line, rf"^#7 feat7 {tm.REVIEW_HEAD[:9]} ready: ", "a reviewed draft with an unreadable lint does not read ready, though an unreadable lint is no finding:\n" + out)
        self.assertIn("next: merge --ready", line, "a reviewed draft with an unreadable lint names no `merge --ready` as its next act:\n" + out)

    def test_a_reviewed_draft_with_a_lint_fail_does_not_read_ready_and_names_no_merge_ready_as_its_next_act(self):
        rc, out, host = self.listing([lint_comment(2, tm.REVIEW_HEAD, verdict="FAIL")], draft=True)
        self.assertEqual(rc, 0, out)
        line = tm.list_line(self, out, 7)
        self.assertNotRegex(line, rf"^#7 feat7 {tm.REVIEW_HEAD[:9]} ready: ", "a reviewed draft with a lint FAIL reads ready, though a lint FAIL is a finding:\n" + out)
        self.assertNotIn("next: merge --ready", line, "a reviewed draft with a lint FAIL names `merge --ready` as its next act, though a lint FAIL is a finding:\n" + out)


class LintCheckJoin(tm.CloudSession):
    """The join: `merge <pr> --confirm` in a cloud session with a merge role refuses a pull request whose live head has
    no lane-lint PASS (decision lanes-run-no-full-ci-job). The refusal comes before any claim, push or merge, and names `merge --lane-lint <pr>`.
    The comment list is read through the gh shim, the list the review record reads. A failed read of it refuses the join as lane lint unknown. GhHalf's helpers are called unbound and its setUp is mirrored: subclassing GhHalf would run its cases again. RecordsEnv's tool_page, use_fake_records and assert_page_scope are called unbound for the same reason."""

    def setUp(self):
        super().setUp()
        tm.gh_case_setup(self)  # GhHalf's setUp: the shim on PATH, the wait's clock, and one green check
        self.put_role("lane", step="feat")  # the joining session is the lane of this head

    def join(self, comments, ran_on=None, once=False, remote=True, required=("checks",), **state):
        """-> (rc, stdout and stderr) of `merge 7 --confirm --head <ran_on>` run by this session, with `comments` as the repo's issue comments.
        `ran_on` defaults to the live head of feat, read when the call is made (main's named_confirm does the same). once: one run of
        merge, so a join that pushes its claim stops there (two-step confirm), where the default runs both steps. remote=False runs the join
        as a local session (CLAUDE_CODE_REMOTE unset). Under "none" that run merges in the one run that pushes its claim, so its cases pass once=True:
        the second run would find the merged pull request and stop. required: the Host's merge.requiredChecks, the value the base's stamp gives it."""
        tm.GhHalf.set(self, issue_comments=comments, **state)
        ran_on = ran_on or self.head("feat")
        run = self.run_merge_once if once else self.run_merge
        with self.cloud(**({} if remote else {"CLAUDE_CODE_REMOTE": None})):
            return run("7", "--confirm", "--head", ran_on, host=tm.GhHalf.gh_host(self, required=required, repo=merge.LANE_MERGE_REPO))

    def claim_steps(self, linted, claimed, kind="a claim-only commit", page=None):
        """Two joins of a claim-only head, with a record still pending, so the first join pushes its own claim (two-step confirm). The lane-lint
        PASS carries across the claim commits: the first join does not refuse for lane lint, and it stops at its claim without reading that
        claim's check runs. Those are read at the second join, on the claim head, which merges once its checks answer green. `kind` names the
        commits above the linted head in a failure. `page`: the records-page commit the case pushed on the head, or None for a claim-only head.
        The lint's proof of that page is read on its first parent, which the fake gh answers only once it is shown (a claim-only head has no
        page, so nothing is shown for it)."""
        if page:
            tm.GhHalf.set(self, shown=[tm.sh(self.co, "git", "rev-parse", f"{page}^1")])
        rc, out = self.join([lint_comment(2, linted)], once=True)
        self.assertNotIn("merge --lane-lint 7", out, f"the lane lint refused {kind} on the linted head:\n" + out)
        self.assertEqual(rc, 0, "the first join refused instead of stopping at the claim it pushes:\n" + out)
        self.assertTrue(tm.claim_pushed_line(out), "the first join has no stop line for its claim:\n" + out)
        self.assertNotIn("PUT pulls/7/merge", tm.GhHalf.calls(self), "the first join merged in one run:\n" + out)
        new_head = self.head("feat")
        self.assertNotEqual(new_head, claimed, "the first join pushed no claim")
        self.assertNotIn(f"commits/{new_head}/check-runs", tm.GhHalf.calls(self), "the first join read the check runs of its own claim commit")
        rc, out = self.join([lint_comment(2, linted)], once=True)
        self.assertEqual(rc, 0, "the second join refused its claim head:\n" + out)
        self.assertIn("PUT pulls/7/merge", tm.GhHalf.calls(self), out)

    def assert_refused(self, comments, cause, **state):
        """The join with `comments` and `state` is refused: rc 1, the remedy named, no merge call, no push. `cause` names the case in a failure. -> the output."""
        before = self.refs()
        rc, out = self.join(comments, **state)
        self.assertEqual(rc, 1, f"{cause}: the join went ahead:\n{out}")
        self.assertNotIn("PUT pulls/7/merge", tm.GhHalf.calls(self), f"{cause}: the join merged #7:\n{out}")  # before the text: a merge that ends in a stop also reads rc 1
        self.assertIn("merge --lane-lint 7", out, f"{cause}: the refusal does not name `merge --lane-lint 7`:\n{out}")
        self.assertEqual(self.refs(), before, f"{cause}: the join pushed to origin before it refused")
        return out

    def test_a_join_with_no_lint_pass_at_the_live_head_is_refused_before_any_push(self):
        out = self.assert_refused([], "no lane-lint PASS on the pull request")
        tm.assert_shared_proof_wording(self, out)
        self.assertNotIn("hands off only a head that passes", out, "the refusal still says only a lint passes a head on, against its own remedy:\n" + out)

    def test_a_join_on_a_lint_pass_for_an_older_head_is_refused(self):
        self.assert_refused([lint_comment(2, tm.REVIEW_OLD_HEAD)], "a lane-lint PASS for an older head")

    def test_a_join_on_a_lint_pass_by_a_non_owner_is_refused(self):
        self.assert_refused([lint_comment(2, self.head("feat"), by=NOT_OWNER)], "a lane-lint PASS by a non-owner")

    def test_a_join_on_a_lint_fail_at_the_live_head_is_refused(self):
        self.assert_refused([lint_comment(2, self.head("feat"), verdict="FAIL")], "a lane-lint FAIL at the live head")

    def test_a_join_on_a_lint_pass_at_the_live_head_merges(self):  # control: green on the old code
        rc, out = self.join([lint_comment(2, self.head("feat"))])
        self.assertEqual(rc, 0, out)
        self.assertIn("PUT pulls/7/merge", tm.GhHalf.calls(self), out)

    def test_a_lint_pass_on_a_later_comment_page_still_joins(self):  # control: green on the old code, a page-two read by the new one
        comments = [other_comment(i) for i in range(1, 101)] + [lint_comment(200, self.head("feat"))]
        rc, out = self.join(comments)
        self.assertEqual(rc, 0, out)
        self.assertIn("PUT pulls/7/merge", tm.GhHalf.calls(self), out)

    def test_a_failed_comment_read_refuses_the_join_as_lane_lint_unknown(self):
        out = self.assert_refused([], "a failed comment read", comments_fail=tm.rest_err(500, "Server Error"))
        self.assertIn("lane lint unknown", out, "a failed comment read was refused with no line that reads `lane lint unknown`:\n" + out)
        tm.assert_shared_proof_wording(self, out)

    def set_main_required_checks(self, value):
        """origin/main's stamp with merge.requiredChecks set to `value`; the lane's head takes main in (put_base_config). Scope first: the stamp reads back as `value`."""
        tm.put_base_config(self, tl.config_on_main(self, requiredChecks=value))
        self.assertEqual(json.loads(tl.main_config_text(self))["merge"]["requiredChecks"], value, "scope: origin/main's stamp does not set requiredChecks to %r" % (value,))

    def test_a_local_join_under_none_with_no_lint_pass_is_refused_before_any_push(self):
        """Why: under merge.requiredChecks "none" no CI gates a merge, so the lane lint is the proof of the head (decision private-repos-no-ci). A local
        session runs the same lint check a cloud join runs, so a pull request with no PASS at the live head is refused before any claim, push or merge."""
        self.set_main_required_checks("none")
        self.assert_refused([], "a local join under none with no lane-lint PASS", remote=False, required="none", once=True)

    def test_a_local_join_under_none_on_a_lint_pass_at_the_live_head_merges(self):  # control: green on the old code
        self.set_main_required_checks("none")
        rc, out = self.join([lint_comment(2, self.head("feat"))], remote=False, required="none", once=True)
        self.assertEqual(rc, 0, out)
        self.assertIn("PUT pulls/7/merge", tm.GhHalf.calls(self), out)

    def test_a_local_join_under_a_list_with_no_lint_pass_is_not_refused_for_lane_lint(self):  # control: green on the old code
        self.set_main_required_checks(["checks"])
        # under a list a base merge's checks are proven on its first parent, which the fake gh answers once shown (as GhHalf.proven_parent teaches it)
        head = self.head("feat")
        tm.GhHalf.set(self, shown=[head, tm.sh(self.co, "git", "rev-parse", f"{head}^1")])
        rc, out = self.join([], remote=False)
        self.assertNotIn("merge --lane-lint 7", out, "a local join under a list was refused for lane lint:\n" + out)
        self.assertEqual(rc, 0, out)
        self.assertIn("PUT pulls/7/merge", tm.GhHalf.calls(self), out)

    def test_the_join_reads_the_comment_list_once_a_page(self):
        # one read per page of the comment list, and no second read: 101 comments are two pages at per_page 100
        comments = [other_comment(i) for i in range(1, 101)] + [lint_comment(200, self.head("feat"))]
        rc, out = self.join(comments)
        self.assertEqual(rc, 0, out)
        reads = [l for l in tm.GhHalf.calls(self).splitlines() if l.startswith("GET issues/comments ")]
        # two runs (the claim run, the merge run), each reading two pages: the calls log holds no run split, so the total is pinned
        self.assertEqual(len(reads), 2 * len(self.run_texts), "the join read the comment list %d times, want 2 per run, one per page:\n%s" % (len(reads), "\n".join(reads)))

    def test_a_head_that_moves_after_the_lint_read_is_refused_before_the_merge(self):
        # The lint reads the head the PR shows first, and the PASS names it. The branch then moves in origin, and the first head read still
        # shows the linted head (the lag). confirm reads the PR again under the lock, so the join must refuse the new head before any merge call.
        linted = self.head("feat")
        self.competitor_push()
        # ran_on is the linted head: a live head would be refused by the join's head check before the lint, and confirm's recheck would not run
        rc, out = self.join([lint_comment(2, linted)], ran_on=linted, lag={"n": 1, "prior": linted})
        self.assertEqual(rc, 1, "a join whose head moved after the lint read went ahead and merged the new head unchecked:\n" + out)
        self.assertNotIn("PUT pulls/7/merge", tm.GhHalf.calls(self), "the join merged a head the lint did not read:\n" + out)

    def test_a_rival_claim_commit_on_a_non_record_file_that_lands_after_the_lint_read_is_refused_by_the_lane_lint_head_check(self):
        # relayed_head_holds reads only the Record-claim trailer, so the join's head check and confirm's relayed-yes check both pass this commit.
        # Only confirm's linted_head check refuses it, so the refusal must be the linted-head one, not HEAD_MOVED.
        linted = self.head("feat")
        new = self.feat_commit({"rival.py": "rival = 1\n"}, "Add a rival change", "Record-claim: D-907")
        out = self.assert_refused([lint_comment(2, linted)], "a Record-claim commit on a non-record file that lands after the lint read", ran_on=linted, lag={"n": 1, "prior": linted})
        moved = [line for line in out.splitlines() if "moved from" in line]
        self.assertTrue(moved, "the refusal is not the linted-head refusal (no line says the head moved):\n" + out)
        self.assertIn(linted[:9], moved[0], "the moved-head refusal does not name the linted head:\n" + out)
        self.assertIn(new[:9], moved[0], "the moved-head refusal does not name the new head:\n" + out)
        tm.assert_shared_proof_wording(self, out)
        self.assertNotIn("since the owner's yes was relayed", out, "the refusal is HEAD_MOVED, so the lane-lint head check did not refuse:\n" + out)


    def integration_body(self):
        """The body batch_build writes on an integration PR: its freeze block alone, so no session line names a lane."""
        base = tm.sh(self.other, "git", "rev-parse", "origin/main")
        return "\n".join(merge.freeze_lines(tl.INTEGRATION_NAME, {6: base})) + "\n"

    @contextlib.contextmanager
    def integration_pr(self):
        """PR #7 is a batch integration PR for the duration of the block: its body is the freeze block (set by the caller in the join's state), and
        its head branch is the integration branch, which origin holds at feat's head. The gh shim names feat for every head ref, so the Host read
        of PR #7 is rewritten to the integration branch, as the real pull request names it. Its base is `integ`, not the default branch, so a
        join claims no record numbers and pushes nothing to the head, and the shim's head (feat) is the head the join sees move."""
        branch = merge.integration_branch(tl.INTEGRATION_NAME)
        tm.sh(self.other, "git", "fetch", "-q", "origin")
        tm.sh(self.other, "git", "push", "-q", "origin", f"{self.head('feat')}:refs/heads/{branch}")
        tm.sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/integ")
        tm.GhHalf.set(self, base="integ")
        self.put_role("lane", step=branch)  # the lane of the integration branch, so the join owes no standing review
        real = merge.Host.pr

        def pr(host, n):
            info = real(host, n)
            return {**info, "branch": branch} if n == 7 else info

        with unittest.mock.patch.object(merge.Host, "pr", pr):
            yield branch

    def test_a_join_with_all_jobs_passed_green_on_the_live_head_skips_the_lane_lint_and_says_so(self):
        """Why: the join needs a lane-lint PASS only to prove the head was checked. When the all-jobs-passed rollup is green on the exact head
        the merge takes, CI already proved it on that head (rule roles-each-layer-proves-once), so the join skips the local lane lint and its
        merge line names the skip, the rollup and the head. This is a batch integration PR; a lane PR skips the same way (the lane case below).
        Control: green on the old code, which already skipped for an integration PR."""
        head = self.head("feat")
        with self.integration_pr():
            rc, out = self.join([], body=self.integration_body(), checks_seq=[[("checks", "pass", ""), (REQUIRED_CHECK, "pass", "")]])
        self.assertEqual(rc, 0, "a join with all-jobs-passed green on the live head was refused for the lane lint, not merged:\n" + out)
        self.assertIn("PUT pulls/7/merge", tm.GhHalf.calls(self), "a join with all-jobs-passed green on the live head did not merge #7:\n" + out)
        skips = rollup_skip_lines(out)
        self.assertTrue(skips, "the merge printed no line that says the lane lint was skipped:\n" + out)
        self.assertIn(REQUIRED_CHECK, skips[0], "the skip line does not name the all-jobs-passed rollup:\n" + out)
        self.assertIn("green", skips[0], "the skip line does not say the rollup is green:\n" + out)
        self.assertIn(head[:9], skips[0], "the skip line does not name the head it skipped:\n" + out)

    def refused_with_rollup(self, name, seq, integration=True, **state):
        """The join of a pull request whose live head shows the rollup in `seq` (no lint PASS): refused, with no skip line. `integration` picks a
        batch integration PR (the default) or a lane PR, which has no freeze block. `state` adds the fake's workflow runs (runs_seq, from
        rollup_by_run) for a head whose rollup rows name their runs."""
        kind = "an integration PR" if integration else "a lane PR"
        scope = self.integration_pr() if integration else contextlib.nullcontext()
        extra = {"body": self.integration_body()} if integration else {}
        with scope:
            out = self.assert_refused([], f"all-jobs-passed {name} on the live head of {kind}", checks_seq=seq, **extra, **state)
        self.assertEqual(rollup_skip_lines(out), [], f"all-jobs-passed {name} on the live head of {kind} printed a line that says the lane lint was skipped:\n{out}")

    def test_an_integration_pr_with_no_all_jobs_passed_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a rollup that is absent does not clear the lint on an integration PR. The join names `merge --lane-lint 7` and merges and pushes
        nothing. Red under a mutant that reads every rollup as green: the join then skips the lint and merges."""
        self.refused_with_rollup("absent", [[("checks", "pass", "")]])

    def test_an_integration_pr_with_a_red_all_jobs_passed_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a red rollup on the live head does not clear the lint on an integration PR. Red under a mutant that reads every rollup as green."""
        self.refused_with_rollup("red", [[("checks", "pass", ""), (REQUIRED_CHECK, "fail", "https://x/y")]])

    def test_an_integration_pr_with_a_pending_all_jobs_passed_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a pending rollup on the live head does not clear the lint on an integration PR. Red under a mutant that reads every rollup as green."""
        self.refused_with_rollup("pending", [[("checks", "pass", ""), (REQUIRED_CHECK, "pending", "")]])

    def test_an_integration_pr_with_a_skipped_all_jobs_passed_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a skipped rollup (a draft run skips it) does not clear the lint on an integration PR. Red under a mutant that reads every rollup
        as green."""
        self.refused_with_rollup("skipped", [[("checks", "pass", ""), (REQUIRED_CHECK, "skipping", "")]])

    def joined_on_rollup_skip(self, seq, runs):
        """The join of an integration PR whose live head shows the rollup rows `seq` and the workflow runs `runs`: merged, with a skip line that
        names the rollup and the head. -> the output."""
        head = self.head("feat")
        with self.integration_pr():
            rc, out = self.join([], body=self.integration_body(), checks_seq=seq, runs_seq=runs)
        self.assertEqual(rc, 0, "a join whose rollup rows name a newer pass was refused, not merged:\n" + out)
        self.assertIn("PUT pulls/7/merge", tm.GhHalf.calls(self), "a join whose rollup rows name a newer pass did not merge #7:\n" + out)
        skips = rollup_skip_lines(out)
        self.assertTrue(skips, "the merge printed no line that says the lane lint was skipped:\n" + out)
        self.assertIn(REQUIRED_CHECK, skips[0], "the skip line does not name the all-jobs-passed rollup:\n" + out)
        self.assertIn("green", skips[0], "the skip line does not say the rollup is green:\n" + out)
        self.assertIn(head[:9], skips[0], "the skip line does not name the head it skipped:\n" + out)
        return out

    def test_an_integration_pr_whose_newest_all_jobs_passed_run_passes_clears_an_older_run_that_skipped_on_the_live_head(self):
        """Why: a draft run skips the rollup job, and the ready run after it passes the job, so both rows sit on the live head. The newer run
        decides: its pass proves the head, and the older skip does not hold the lane lint. The join skips the lint, and its merge line names the
        skip, the rollup and the head. Red on the old code: rollup_green needs every rollup row to pass, so the older skip refuses the join with
        `merge --lane-lint 7` and merges nothing."""
        self.joined_on_rollup_skip(*rollup_by_run([(100, "skipping"), (200, "pass")]))

    def test_an_integration_pr_whose_newest_all_jobs_passed_run_skipped_still_needs_the_lane_lint_over_an_older_pass(self):
        """Why: the newer run decides, so a newer run that skips the rollup does not take an older run's pass. The join names `merge --lane-lint 7`
        and merges nothing. Red under a mutant that lets an older run's pass clear the rollup."""
        seq, runs = rollup_by_run([(100, "pass"), (200, "skipping")])
        self.refused_with_rollup("skipped newest run beside an older pass", seq, runs_seq=runs)

    def test_an_integration_pr_whose_newest_all_jobs_passed_run_failed_still_needs_the_lane_lint_over_an_older_pass(self):
        """Why: the newer run decides, so a newer run that fails the rollup does not take an older run's pass.
        Red under a mutant that lets an older run's pass clear the rollup."""
        seq, runs = rollup_by_run([(100, "pass"), (200, "fail")])
        self.refused_with_rollup("failed newest run beside an older pass", seq, runs_seq=runs)

    def test_an_integration_pr_whose_newest_all_jobs_passed_run_pending_still_needs_the_lane_lint_over_an_older_pass(self):
        """Why: the newer run decides, so a newer run still pending on the rollup does not take an older run's pass.
        Red under a mutant that lets an older run's pass clear the rollup."""
        seq, runs = rollup_by_run([(100, "pass"), (200, "pending")])
        self.refused_with_rollup("pending newest run beside an older pass", seq, runs_seq=runs)

    def test_an_integration_pr_whose_newest_all_jobs_passed_run_passes_clears_an_older_run_that_failed_on_the_live_head(self):
        """Why: the newer run decides, so a newer pass clears an older run's red rollup row, as it clears an older skip. The merge check reads
        the newest run per check name, so the head's rollup is green, and the join skips the lane lint as it does for a plain newer pass. Its
        merge line names the skip, the rollup and the head. Red under a mutant that keeps an older run's fail in the rollup decision: the join
        then refuses with `merge --lane-lint 7`."""
        self.joined_on_rollup_skip(*rollup_by_run([(100, "fail"), (200, "pass")]))

    def test_an_integration_pr_with_an_unlinked_all_jobs_passed_fail_beside_a_newer_pass_still_needs_the_lane_lint(self):
        """Why: a rollup row that names no run cannot be placed in a newer run, so it decides whatever the newest run says, and its fail holds
        the rollup red. Red under a mutant that leaves rows that name no run out of the decision."""
        seq, runs = rollup_by_run([(200, "pass")])
        self.refused_with_rollup("unlinked failed row beside a newer pass", [[*seq[0], (REQUIRED_CHECK, "fail", "")]], runs_seq=runs)

    def test_an_integration_pr_whose_run_ids_differ_in_width_reads_the_newer_run_by_value_and_skips_the_lint(self):
        """Why: a run id orders by its value, so 100 is the newer run beside 99. Read as text, 99 would be the newer run, and its skip would hold
        the rollup. The join skips the lint and its merge line names the skip, the rollup and the head. Red under a mutant that compares run ids
        as text."""
        self.joined_on_rollup_skip(*rollup_by_run([(99, "skipping"), (100, "pass")]))

    def test_an_integration_pr_with_all_jobs_passed_rows_that_name_no_run_still_needs_every_row_to_pass(self):
        """Why: a rollup row with no run link cannot be placed in a newer run, so rows that name no run keep the all-must-pass rule: a pass beside
        a skip is not green. Red under a mutant that takes the newest of rows that name no run as the verdict."""
        self.refused_with_rollup("pass beside a skip, neither row naming a run", [[("checks", "pass", ""), (REQUIRED_CHECK, "pass", ""), (REQUIRED_CHECK, "skipping", "")]])

    def test_a_lane_pr_with_an_absent_all_jobs_passed_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a lane PR's rollup that is absent does not clear its lint. Control: green on the old code, which refuses every lane PR's lint need."""
        self.refused_with_rollup("absent", [[("checks", "pass", "")]], integration=False)

    def test_a_lane_pr_with_a_red_all_jobs_passed_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a red rollup on a lane PR's live head does not clear its lint. Control: green on the old code."""
        self.refused_with_rollup("red", [[("checks", "pass", ""), (REQUIRED_CHECK, "fail", "https://x/y")]], integration=False)

    def test_a_lane_pr_with_a_pending_all_jobs_passed_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a pending rollup on a lane PR's live head does not clear its lint. Control: green on the old code."""
        self.refused_with_rollup("pending", [[("checks", "pass", ""), (REQUIRED_CHECK, "pending", "")]], integration=False)

    def test_a_lane_pr_with_a_skipped_all_jobs_passed_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a skipped rollup on a lane PR's live head does not clear its lint. Control: green on the old code."""
        self.refused_with_rollup("skipped", [[("checks", "pass", ""), (REQUIRED_CHECK, "skipping", "")]], integration=False)

    def test_a_lane_pr_whose_newest_all_jobs_passed_run_skipped_still_needs_the_lane_lint_over_an_older_pass(self):
        """Why: the newer run decides for a lane PR too, so a newer skipped run does not take an older run's pass. Control: green on the old code."""
        seq, runs = rollup_by_run([(100, "pass"), (200, "skipping")])
        self.refused_with_rollup("skipped newest run beside an older pass", seq, integration=False, runs_seq=runs)

    def moved_after_green_skip(self):
        """A batch integration PR whose head moves after its green-rollup read: -> (rc, out) of its join. The first head read shows the linted head;
        a claim commit then moves feat, which confirm's read under the lock sees. The claim is a Record-claim commit, so confirm's relayed-yes
        check passes it and only the linted-head check can refuse the join."""
        linted = self.head("feat")
        with self.integration_pr() as branch:
            moved = self.feat_commit({"rival.py": "rival = 1\n"}, "Add a rival change", "Record-claim: D-907")
            tm.sh(self.other, "git", "push", "-q", "origin", f"{moved}:refs/heads/{branch}")  # the integration branch is the PR's head: it moves with feat
            return self.join([], body=self.integration_body(), ran_on=linted, lag={"n": 1, "prior": linted},
                             checks_seq=[[("checks", "pass", ""), (REQUIRED_CHECK, "pass", "")]])

    def test_a_head_that_moves_after_a_green_rollup_skip_is_refused_before_the_merge(self):
        """Why: a skip on a green rollup must still hand the head it read to confirm, which sets `checked` from it. A head that moves before the
        lock is then refused by the linted-head check, before any merge call. The refusal names the move."""
        rc, out = self.moved_after_green_skip()
        self.assertEqual(rc, 1, "a head that moved after a green-rollup skip went ahead:\n" + out)
        self.assertTrue([l for l in out.splitlines() if "moved from" in l], "the moved head was not refused by the linted-head check:\n" + out)
        self.assertNotIn("PUT pulls/7/merge", tm.GhHalf.calls(self), "a head that moved after a green-rollup skip was merged:\n" + out)

    def test_the_moved_head_refusal_on_a_green_rollup_skip_does_not_say_a_lint_was_read(self):
        """Why: on the skip path no lane lint was read, so the refusal line that names the moved head must not say a lint was read. The
        refusal's wording is the builder's fix; this case holds the line to the claim it can make. Red on the code that words the refusal
        with the lane-lint's read: the refusal line says `after its lane-lint was read` on the skip path."""
        rc, out = self.moved_after_green_skip()
        moved = [l for l in out.splitlines() if "moved from" in l]
        self.assertTrue(moved, "the moved head was not refused by the linted-head check, so the wording is not read:\n" + out)
        self.assertNotIn("lint was read", moved[0], "the moved-head refusal on a green-rollup skip says a lint was read, though none was:\n" + out)

    def test_a_lane_pr_with_all_jobs_passed_green_on_the_live_head_skips_the_lane_lint_and_says_so(self):
        """Why: the skip is for every pull request, a lane PR's included (rule roles-each-layer-proves-once). CI proved the live head on its rollup,
        so the join needs no lane-lint PASS: no `merge --lane-lint 7` refusal, and a skip line that names the rollup, the green verdict and the head.
        Red on the old code: lint_check refuses a lane PR for its missing lane-lint PASS, whatever CI shows."""
        head = self.head("feat")
        rc, out = self.join([], checks_seq=[[("checks", "pass", ""), (REQUIRED_CHECK, "pass", "")]], once=True)
        self.assertNotIn("merge --lane-lint 7", out, "a lane PR with all-jobs-passed green on the live head was refused for the lane lint:\n" + out)
        self.assertEqual(rc, 0, "a lane PR with all-jobs-passed green on the live head was refused:\n" + out)
        skips = rollup_skip_lines(out)
        self.assertTrue(skips, "the lane PR printed no line that says the lane lint was skipped:\n" + out)
        self.assertIn(REQUIRED_CHECK, skips[0], "the skip line does not name the all-jobs-passed rollup:\n" + out)
        self.assertIn("green", skips[0], "the skip line does not say the rollup is green:\n" + out)
        self.assertIn(head[:9], skips[0], "the skip line does not name the head it skipped:\n" + out)

    def feat_commit(self, files, subject, trailer=None):
        """One commit on feat, pushed from the second clone: `files` maps a path to its text, and `trailer` (a Record-claim line, or None) ends
        the message. -> its sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        for path, text in files.items():
            tm.put(os.path.join(o, path), text)
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", subject, *(["-m", trailer] if trailer else []))
        tm.sh(o, "git", "push", "-q", "origin", "feat")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def test_a_pass_under_one_claim_commit_lets_the_join_go_ahead(self):
        # the join resumed after a claim push: the PASS names the head before the claim, and the newest commit is the claim alone
        linted = self.head("feat")
        self.feat_commit({"docs/decisions/d901.md": tm.record("D-901", "d901")}, "Claim record numbers", "Record-claim: D-901")
        self.claim_steps(linted, self.head("feat"))

    def test_a_pass_under_two_stacked_claim_commits_lets_the_join_go_ahead(self):
        linted = self.head("feat")
        self.feat_commit({"docs/decisions/d901.md": tm.record("D-901", "d901")}, "Claim record numbers", "Record-claim: D-901")
        self.feat_commit({"docs/decisions/d902.md": tm.record("D-902", "d902")}, "Claim record numbers", "Record-claim: D-902")
        self.claim_steps(linted, self.head("feat"))

    def test_a_pass_under_one_records_page_commit_lets_the_join_go_ahead(self):
        # the page commit the merge tool pushes after review: the records page alone, under PAGE_SUBJECT, with no Record-claim trailer, and the page
        # the generator writes for its tree (claim_only carries a page commit only when page_is_generated proves it)
        linted = self.head("feat")
        tm.RecordsEnv.use_fake_records(self)
        page = tm.RecordsEnv.tool_page(self, linted)
        tm.RecordsEnv.assert_page_scope(self, page, linted)
        tm.sh(self.co, "git", "push", "-q", "origin", f"{page}:refs/heads/feat")
        self.claim_steps(linted, self.head("feat"), "a records-page commit", page=page)

    def test_a_pass_under_a_claim_commit_and_a_records_page_commit_lets_the_join_go_ahead(self):
        linted = self.head("feat")
        claim = self.feat_commit({"docs/decisions/d901.md": tm.record("D-901", "d901")}, "Claim record numbers", "Record-claim: D-901")
        tm.RecordsEnv.use_fake_records(self)
        tm.sh(self.co, "git", "fetch", "-q", "origin")  # the claim was pushed from the other clone: the page is built on it here
        page = tm.RecordsEnv.tool_page(self, claim)
        tm.RecordsEnv.assert_page_scope(self, page, claim)
        tm.sh(self.co, "git", "push", "-q", "origin", f"{page}:refs/heads/feat")
        self.claim_steps(linted, self.head("feat"), "a claim commit and a records-page commit", page=page)

    def test_a_hand_page_under_the_page_subject_does_not_let_the_join_go_ahead(self):  # control: the generator's bytes, not the subject, make the carry
        linted = self.head("feat")
        tm.RecordsEnv.use_fake_records(self)
        page = tm.RecordsEnv.tool_page(self, linted, rebuild=False, hand=tm.page("rebuilt"))
        tm.RecordsEnv.assert_page_scope(self, page, linted)
        tm.sh(self.co, "git", "push", "-q", "origin", f"{page}:refs/heads/feat")
        self.assert_refused([lint_comment(2, linted)], "a hand-written records page under PAGE_SUBJECT")


    def side_commit(self):
        """A commit on a branch of its own, off main: in origin, and in no history of feat. -> its sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "side", "origin/main")
        tm.put(os.path.join(o, "side.txt"), "side\n")
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", "A side commit")
        tm.sh(o, "git", "push", "-q", "origin", "side")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def test_a_forged_claim_trailer_on_a_non_record_file_is_refused(self):
        # a trailer alone is no claim: the newer commit must touch only record files
        linted = self.head("feat")
        self.feat_commit({"notes.txt": "forged\n"}, "Claim record numbers", "Record-claim: D-903")
        self.assert_refused([lint_comment(2, linted)], "a Record-claim trailer on a commit that touches a non-record file")

    def test_a_record_only_commit_with_no_trailer_is_refused(self):
        linted = self.head("feat")
        self.feat_commit({"docs/decisions/d904.md": "# D904\n"}, "Add a decision")
        self.assert_refused([lint_comment(2, linted)], "a commit that touches only record files and has no Record-claim trailer")

    def test_a_normal_commit_after_a_claim_commit_is_refused(self):
        linted = self.head("feat")
        self.feat_commit({"docs/decisions/d905.md": "# D905\n"}, "Claim record numbers", "Record-claim: D-905")
        self.feat_commit({"notes.txt": "normal\n"}, "Fix the notes")
        self.assert_refused([lint_comment(2, linted)], "a normal commit after a claim commit")

    def test_a_pass_for_a_head_the_live_head_does_not_descend_from_is_refused(self):
        # the newer commits are claim-only, so only the ancestry of the PASS's head is wrong: it is a commit of its own branch
        side = self.side_commit()
        self.feat_commit({"docs/decisions/d906.md": "# D906\n"}, "Claim record numbers", "Record-claim: D-906")
        self.assert_refused([lint_comment(2, side)], "a lint PASS for a head that is not an ancestor of the live head")

    def test_a_records_page_commit_that_also_touches_another_file_is_refused(self):  # control: green on the old code
        # page_only needs the records page alone: a commit under PAGE_SUBJECT that also writes notes.txt carries no lint
        linted = self.head("feat")
        self.feat_commit({merge.RECORDS_PAGE: tm.page("rebuilt"), "notes.txt": "normal\n"}, merge.PAGE_SUBJECT)
        self.assert_refused([lint_comment(2, linted)], "a records-page subject on a commit that also touches notes.txt")

    def test_a_records_page_only_commit_with_another_subject_and_no_trailer_is_refused(self):  # control: green on the old code
        linted = self.head("feat")
        self.feat_commit({merge.RECORDS_PAGE: tm.page("rebuilt")}, "Fix the records page")
        self.assert_refused([lint_comment(2, linted)], "a records-page-only commit with another subject and no Record-claim trailer")

    def test_a_records_page_commit_that_does_not_descend_from_the_linted_head_is_refused(self):  # control: green on the old code
        side = self.side_commit()
        self.feat_commit({merge.RECORDS_PAGE: tm.page("rebuilt")}, merge.PAGE_SUBJECT)
        self.assert_refused([lint_comment(2, side)], "a lint PASS for a head that is not an ancestor of a records-page commit")


class LintCheckRollup(unittest.TestCase):
    """lint_check's rollup read is per head. The host is the real Host, with its check runs read per sha from tm.PullsHost, so no gh shim
    answers for the live head: one head is green, and the live head has no check run."""

    def integration_info(self, live, old):
        """The info of a batch integration PR whose head is `live` and whose freeze block names the head `old`."""
        return {"head": live, "branch": merge.integration_branch(tl.INTEGRATION_NAME), "base": "main", "created": None,
                "body": "\n".join(merge.freeze_lines(tl.INTEGRATION_NAME, {6: old})) + "\n"}

    def lane_info(self, live):
        """The info of a lane PR whose head is `live`: no freeze block, so it is no batch integration PR."""
        return {"head": live, "branch": "feat", "base": "main", "created": None, "body": ""}

    def lint_refusal(self, host, info, cause):
        """lint_check on `info` raises Stop, and the Stop names `merge --lane-lint 7`: the lane lint is still owed. `cause` names the case in a failure."""
        root = tempfile.mkdtemp(prefix="lint-rollup-", dir=tl.RUN_FOLDER)
        self.addCleanup(shutil.rmtree, root, True)
        with self.assertRaises(merge.Stop) as cm:
            merge.lint_check(host, 7, info, root, ".claude/merge.json")
        self.assertIn("merge --lane-lint 7", str(cm.exception), f"{cause}: the lane lint was cleared: {cm.exception}")

    def test_a_green_rollup_on_an_older_head_does_not_clear_the_live_head(self):
        """Why: when the head moved, the live head's lane lint is still owed. Green on the old head proves nothing about the new head, which has
        its own run. Read for a batch integration PR and for a lane PR. Red under a mutant that reads every rollup as green: the lint is skipped on
        the live head."""
        old, live = "1" * 40, "2" * 40
        host = tm.PullsHost([], {old: [tm.batch_run(REQUIRED_CHECK, status="completed", conclusion="success")], live: []})
        self.assertEqual(len(host.pages(f"commits/{old}/check-runs", "check_runs")), 1, "precondition: the older head has no green rollup row, so the case probes nothing")
        self.assertEqual(host.pages(f"commits/{live}/check-runs", "check_runs"), [], "precondition: the live head has a check run, so the case probes nothing")
        for integration in (True, False):
            with self.subTest(integration=integration):
                info = self.integration_info(live, old) if integration else self.lane_info(live)
                self.assertEqual(merge.is_integration_pr(info), integration, "precondition: the info is not the kind of pull request the subtest names, so it probes the wrong rollup")
                self.lint_refusal(host, info, "a green rollup on an older head of " + ("a batch integration PR" if integration else "a lane PR"))

    def test_a_lane_pr_with_a_green_rollup_on_the_live_head_skips_the_lane_lint_and_says_so(self):
        """Why: the skip is for every pull request, a lane PR's included (rule roles-each-layer-proves-once). CI proved the live head on its rollup, so
        lint_check returns with no lane-lint comment, and prints the skip line that names the rollup and the head. Red on the old code: the lane PR's
        lint is owed, and lint_check raises Stop."""
        live = "2" * 40
        host = tm.PullsHost([], {live: [tm.batch_run(REQUIRED_CHECK, status="completed", conclusion="success")]})
        info = self.lane_info(live)
        self.assertFalse(merge.is_integration_pr(info), "precondition: the info is a batch integration PR, so the case probes no lane skip")
        self.assertEqual(len(host.pages(f"commits/{live}/check-runs", "check_runs")), 1, "precondition: the live head lacks its one green rollup check run, so the case probes nothing")
        root = tempfile.mkdtemp(prefix="lint-rollup-", dir=tl.RUN_FOLDER)
        self.addCleanup(shutil.rmtree, root, True)
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                merge.lint_check(host, 7, info, root, ".claude/merge.json")
        except merge.Stop as e:
            self.fail(f"a lane PR's green rollup on its live head did not clear its lane lint: {e}")
        skips = rollup_skip_lines(out.getvalue())
        self.assertTrue(skips, "the lane PR's lint was not skipped with a line that says so:\n" + out.getvalue())
        self.assertIn(REQUIRED_CHECK, skips[0], "the skip line does not name the all-jobs-passed rollup:\n" + out.getvalue())
        self.assertIn(live[:9], skips[0], "the skip line does not name the head it skipped:\n" + out.getvalue())

    def test_a_lane_pr_whose_all_jobs_passed_is_not_green_on_the_live_head_still_needs_the_lane_lint(self):
        """Why: a lane PR's lint is owed unless the rollup is green on its live head. Absent, red, pending, skipped, and a rollup that cannot be read
        each keep the lint owed: lint_check raises Stop, and the Stop names `merge --lane-lint 7`. Control: green on the old code, which refuses
        every lane PR."""
        live = "2" * 40
        info = self.lane_info(live)
        cases = {"absent": [],
                 "red": [tm.batch_run(REQUIRED_CHECK, status="completed", conclusion="failure")],
                 "pending": [tm.batch_run(REQUIRED_CHECK, status="in_progress")],
                 "skipped": [tm.batch_run(REQUIRED_CHECK, status="completed", conclusion="skipped")]}
        for name, rows in cases.items():
            with self.subTest(rollup=name):
                self.lint_refusal(tm.PullsHost([], {live: rows}), info, f"a lane PR with an {name} all-jobs-passed on its live head")
        with self.subTest(rollup="unreadable"):
            host = tm.PullsHost([], {live: [tm.batch_run(REQUIRED_CHECK, status="completed", conclusion="success")]})
            with unittest.mock.patch.object(host, "checks", side_effect=merge.Stop("the check runs could not be read")):
                self.lint_refusal(host, info, "a lane PR whose all-jobs-passed read fails")


class ReplacedAtHandIn(tl.LaneFixture):
    """The lane lint's two replaced-pull-request acts, on the real Host through the gh shim (step close-replaced-at-open; decision session-tiers).
    A hand-in whose body names an open pull request that it replaces is refused, with the plain refusal and no override line. An integration PR's
    freeze block names its lanes: each open lane closes at the hand-in, with a pointer comment to the integration PR, and a dropped lane is reopened
    at the next pass only when the tool closed it (its pointer is on it). Subclasses LaneFixture, not
    LaneLint or LintPostsPassComment, so no case of either runs twice; the lane helper is LintPostsPassComment.lane, called unbound."""

    def setUp(self):
        super().setUp()
        tm.install_gh_shim(self)
        tm.GhHalf.set(self, checks_seq=[[("touched", "pass", "")]])  # the draft's touched job passed: the lint's read of the head's draft run

    def lane(self, *argv):
        return LintPostsPassComment.lane(self, *argv, host=merge.Host())

    def integration_pr(self, lanes, dropped=(), pr_extra=None, stray=(), carries=()):
        """Seed integration PR #7 on batch `x`: a freeze block of `lanes` ({PR: head}, the `dropped` ones marked), a `Carries #N` line for each of `carries`,
        one open-list row for each lane and each `stray` number, the batch branch on origin (fetch_pr_head fetches it), and a passing stub ci-job.
        `pr_extra` gives a pull request its state when it is not open. -> the body."""
        self.push_branch(merge.integration_branch("x"))
        body = self.body_of(lanes, dropped, carries)
        self.assertTrue(merge.is_integration_pr({"body": body, "branch": merge.integration_branch("x")}), "precondition: the case reads as a lane PR, so it probes no integration hand-in")
        tm.GhHalf.set(self, head_ref=merge.integration_branch("x"), body=body,
                      open_prs=[[f"lane-{n}", self.head("main"), "main", n] for n in [*lanes, *stray]], pr_extra=pr_extra or {})
        self.use_ci_job(tl.PASSING, 0)
        return body

    def body_of(self, lanes, dropped=(), carries=()):
        """The body of integration PR #7 with freeze block `lanes`, `dropped` marked, and a `Carries #N` line above the block for each of `carries`."""
        return "\n".join([*(f"Carries #{n}" for n in carries), *merge.freeze_lines("x", lanes, dropped=dropped)])

    def set_body(self, lanes, dropped=(), carries=()):
        """Give integration PR #7 a new body, as an edit of its freeze block does before the next pass (the open list stays as it is)."""
        tm.GhHalf.set(self, body=self.body_of(lanes, dropped, carries))

    def closed_by_the_old_tool(self, lanes, by=7):
        """Each lane in `lanes` closed as replaced by pull request `by` at an earlier pass, as a batch from before the close moved to the merge left it:
        its state is closed, and its newest comment is the tool's pointer, the marker line and `Replaced by #by`, which the reopen step reads.
        Owner goal, 10:47 CST Nov 20: members close only after the integration PR merges, so the current PASS closes no lane and this seeds one."""
        rows = [{"body": f"{merge.REPLACED_MARKER}\nReplaced by #{by}, which carries this work. This PR is closed and its branch stays.",
                 "issue_url": f"https://api.github.com/repos/o/r/issues/{n}", "created_at": "2026-11-13T00:00:00Z",
                 "updated_at": "2026-11-13T00:00:00Z", "author_association": "NONE"} for n in lanes]
        tm.GhHalf.set(self, issue_comments=rows, pr_extra={str(n): {"state": "closed"} for n in lanes})

    def reads_lane(self, n):
        """Whether the pass read pull request n's state (one `GET pulls/<n>`, a query string on the line does not change that)."""
        return any(re.fullmatch(rf"GET pulls/{n}(?: .*)?", line) for line in tm.GhHalf.calls(self).splitlines())

    def posts_on(self, n):
        """The comment bodies posted on pull request n."""
        return [p["body"] for p in tm.GhHalf.gh_state(self, "posted") or [] if p["n"] == n]

    def lint_proofs(self):
        """The lane-lint comments posted on the integration PR #7, in order."""
        return [p["body"] for p in tm.GhHalf.gh_state(self, "posted") or [] if p["n"] == 7 and p["body"].startswith(LANE_LINT_MARKER)]

    def test_a_hand_in_that_names_an_open_pull_request_it_replaces_is_refused(self):
        tm.GhHalf.set(self, body="Replaces #1636", open_prs=[["old-lane", self.head("main"), "main", 1636]])
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a hand-in whose body names #1636 as replaced, and #1636 is open:\n" + out)
        self.assertIn("#1636", out, "the refusal does not name #1636:\n" + out)
        self.assertIn("No override lifts this refusal", out, "the refusal offers an override line, and it is a plain refusal:\n" + out)
        rc, out = self.lane("--lane-lint", "7", "--lint-unknown-ok", "a reason to lift it")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted the refusal that names #1636:\n" + out)

    def test_a_hand_in_that_names_a_pull_request_already_closed_passes(self):  # control: green on the old code
        tm.GhHalf.set(self, body="Replaces #1636", open_prs=[["old-lane", self.head("main"), "main", 1636]], pr_extra={"1636": {"state": "closed"}})
        self.use_ci_job(tl.PASSING, 0)
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)

    def test_an_integration_pass_closes_none_of_its_open_lanes(self):  # owner goal, 10:47 CST Nov 20: members close only after it merges
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes)
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        calls = tm.GhHalf.calls(self).splitlines()
        for n in lanes:
            with self.subTest(n=n):
                self.assertNotIn(f"PATCH pulls/{n} state=closed", calls, f"the integration PASS closed lane #{n}, before #7 merged:\n{out}")
                self.assertEqual(self.posts_on(n), [], f"the integration PASS commented on lane #{n}, before #7 merged:\n{out}")

    def test_a_dropped_lane_the_tool_closed_is_reopened_once_with_a_pointer_at_the_next_pass(self):  # control: green on the old code
        lanes = {3301: "a" * 40, 3302: "b" * 40, 3303: "c" * 40}
        self.integration_pr(lanes)
        self.closed_by_the_old_tool([3302, 3303])  # owner goal, 10:47 CST Nov 20: the PASS closes no lane, so an older tool's close is seeded
        before = {n: len(self.posts_on(n)) for n in (3302, 3303)}
        self.set_body(lanes, dropped=[3302, 3303])
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        calls = tm.GhHalf.calls(self).splitlines()
        for n in (3302, 3303):
            with self.subTest(n=n):
                self.assertEqual(calls.count(f"PATCH pulls/{n} state=open"), 1, f"the dropped lane #{n}, closed by the tool, was not reopened once at the PASS:\n{out}")
                new = self.posts_on(n)[before[n]:]
                self.assertEqual(len(new), 1, f"the reopened lane #{n} did not get one pointer comment:\n{out}")
                self.assertIn("#7", new[0], f"the pointer on #{n} does not name the integration PR #7:\n{new[0]}")
                self.assertIn("dropped", new[0].lower(), f"the pointer on #{n} does not say it was dropped from the batch:\n{new[0]}")

    def test_a_dropped_lane_closed_by_hand_is_not_reopened_and_gets_no_comment_at_any_pass(self):
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes, dropped=[3302], pr_extra={"3302": {"state": "closed"}})  # closed with no pointer: not the tool's close
        for attempt in (1, 2):
            with self.subTest(attempt=attempt):
                rc, out = self.lane("--lane-lint", "7")
                self.assertEqual(rc, 0, out)
                self.assertTrue(self.reads_lane(3302), f"precondition: the PASS did not read lane #3302's state, so the reopen step never reached it:\n{out}")
                self.assertNotIn("PATCH pulls/3302 state=open", tm.GhHalf.calls(self).splitlines(), f"the lane #3302, closed by hand and not by the tool, was reopened at PASS {attempt}:\n{out}")
                self.assertEqual(self.posts_on(3302), [], f"the lane #3302, closed by hand, got a pointer comment at PASS {attempt}:\n{out}")

    def test_a_refused_reopen_then_its_retry_leaves_one_pointer_on_the_lane(self):
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes)
        self.closed_by_the_old_tool([3302])  # owner goal, 10:47 CST Nov 20: the PASS closes no lane, so an older tool's close is seeded
        self.set_body(lanes, dropped=[3302])
        before = len(self.posts_on(3302))
        tm.GhHalf.set(self, close_fail={"3302": tm.rest_err(422, "Unprocessable Entity")})  # refuses the reopen of #3302 (the PATCH is the same call)
        rc, out = self.lane("--lane-lint", "7")
        self.assertNotEqual(rc, 0, "precondition: the refused reopen of #3302 did not stop the PASS:\n" + out)
        tm.GhHalf.set(self, close_fail=None)
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        new = self.posts_on(3302)[before:]
        self.assertEqual(len(new), 1, f"lane #3302 got {len(new)} pointer comments across a refused reopen and its retry; want one:\n{out}")

    def test_a_dropped_lane_that_a_carries_line_names_is_never_closed_or_reopened_at_the_pass(self):  # owner goal, 10:47 CST Nov 20: no member closes at the PASS
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes, dropped=[3302], carries=[3302])
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        calls = tm.GhHalf.calls(self).splitlines()
        self.assertEqual(len(self.lint_proofs()), 1, "precondition: the PASS posted no lane-lint proof on #7, so it did not run:\n" + out)
        self.assertNotIn("PATCH pulls/3302 state=closed", calls, f"the dropped lane #3302, named by a Carries line, was closed at the PASS:\n{out}")
        self.assertNotIn("PATCH pulls/3302 state=open", calls, f"the dropped lane #3302 was closed and then reopened at the PASS:\n{out}")
        self.assertEqual(self.posts_on(3302), [], f"the dropped lane #3302 got a pointer comment at the PASS:\n{out}")

    def test_a_dropped_lane_that_is_open_merged_or_unnamed_and_a_kept_closed_lane_are_not_reopened(self):  # control: green on the old code
        lanes = {3301: "a" * 40, 3302: "b" * 40, 3303: "c" * 40}
        self.integration_pr(lanes, dropped=[3302, 3303], stray=[3399],
                            pr_extra={"3301": {"state": "closed"}, "3303": {"state": "closed", "merged": True}, "3399": {"state": "closed"}})
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        calls = tm.GhHalf.calls(self).splitlines()
        for n in (3301, 3302, 3303, 3399):
            with self.subTest(n=n):
                self.assertNotIn(f"PATCH pulls/{n} state=open", calls, f"#{n} was reopened, though it is not a closed dropped lane:\n{out}")
                self.assertEqual(self.posts_on(n), [], f"#{n} got a comment, though it is not a closed dropped lane:\n{out}")

    def test_a_dropped_lane_that_is_open_is_never_closed_at_the_hand_in(self):  # control: green on the old code; owner goal, 10:47 CST Nov 20
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes, dropped=[3302])
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        calls = tm.GhHalf.calls(self).splitlines()
        self.assertEqual(len(self.lint_proofs()), 1, "precondition: the PASS posted no lane-lint proof on #7, so it did not run:\n" + out)
        self.assertNotIn("PATCH pulls/3302 state=closed", calls, f"the dropped lane #3302 was closed at the hand-in:\n{out}")
        self.assertEqual(self.posts_on(3302), [], f"the dropped lane #3302 got a pointer comment at the hand-in:\n{out}")

    def test_a_refused_close_armed_at_an_integration_pass_is_never_sent(self):  # owner goal, 10:47 CST Nov 20: the PASS closes no member
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes)
        tm.GhHalf.set(self, close_fail={"3301": tm.rest_err(422, "Unprocessable Entity")})
        rc, out = self.lane("--lane-lint", "7")
        self.assertNotIn("PATCH pulls/3301 state=closed", tm.GhHalf.calls(self).splitlines(), "the PASS sent the close of #3301, before #7 merged:\n" + out)
        self.assertEqual(rc, 0, "the PASS stopped on a close it should never send, so the lane reads as refused:\n" + out)
        self.assertNotIn("Traceback", out)

    def test_the_lint_proof_is_posted_when_a_refused_close_is_armed_at_the_pass(self):  # owner goal, 10:47 CST Nov 20: the PASS closes no member
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes)
        tm.GhHalf.set(self, close_fail={"3301": tm.rest_err(422, "Unprocessable Entity")})
        rc, out = self.lane("--lane-lint", "7")
        proofs = self.lint_proofs()
        self.assertEqual(len(proofs), 1, "the lane-lint PASS was not posted on #7:\n" + out)
        self.assertIn("Result: PASS", proofs[0].splitlines(), "the comment on #7 is not the PASS proof:\n" + proofs[0])
        self.assertNotIn("PATCH pulls/3301 state=closed", tm.GhHalf.calls(self).splitlines(), "the PASS sent the close of #3301, before #7 merged:\n" + out)

    def test_the_lint_proof_is_posted_when_a_refused_pointer_is_armed_at_the_pass(self):  # owner goal, 10:47 CST Nov 20: the PASS posts no pointer
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes)
        tm.GhHalf.set(self, post_fail={"3301": tm.rest_err(422, "Unprocessable Entity")})
        rc, out = self.lane("--lane-lint", "7")
        proofs = self.lint_proofs()
        self.assertEqual(len(proofs), 1, "the lane-lint PASS was not posted on #7:\n" + out)
        self.assertIn("Result: PASS", proofs[0].splitlines(), "the comment on #7 is not the PASS proof:\n" + proofs[0])
        self.assertEqual(rc, 0, "the PASS stopped on a pointer comment it should never post before #7 merged:\n" + out)
        self.assertNotIn("PATCH pulls/3301 state=closed", tm.GhHalf.calls(self).splitlines(), "the PASS closed #3301, before #7 merged:\n" + out)

    def test_a_refused_close_armed_at_the_pass_sends_no_call_to_a_lane_in_either_run(self):  # owner goal, 10:47 CST Nov 20: the PASS closes no member
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.integration_pr(lanes)
        tm.GhHalf.set(self, close_fail={"3302": tm.rest_err(422, "Unprocessable Entity")})
        rc, out = self.lane("--lane-lint", "7")
        self.assertNotIn("PATCH pulls/3302 state=closed", tm.GhHalf.calls(self).splitlines(), "the PASS sent the close of #3302, before #7 merged:\n" + out)
        self.assertEqual(rc, 0, out)
        before = len(tm.GhHalf.calls(self).splitlines())
        tm.GhHalf.set(self, close_fail=None)
        rc, out = self.lane("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        retry = tm.GhHalf.calls(self).splitlines()[before:]
        self.assertEqual([l for l in retry if any(re.search(rf"(?:pulls|issues)/{n}(?:\s|/|$)", l) for n in lanes)], [],
                         f"the retry sent a call to a lane, before #7 merged:\n{out}")
        for n in lanes:
            with self.subTest(n=n):
                self.assertEqual(self.posts_on(n), [], f"#{n} got a pointer comment at a pass before #7 merged:\n{out}")


class ReplacedUsage(unittest.TestCase):
    """The lane lint's usage text says what an integration PR's PASS does to the lanes its freeze block names, and that a hand-in which names an open
    replaced pull request is refused (step close-replaced-at-open; decision session-tiers). Two sources hold that text: the module docstring's
    `merge --lane-lint` entry and the lane_lint function's docstring. Each case finds both sources first (the scope), then asserts each one says it."""

    def sources(self):
        """-> [(name, text)] of the two sources of the lane-lint text, each one found (a missing one fails here, with its name)."""
        usage = tl.lane_lint_usage()
        self.assertIsNotNone(usage, "the module docstring has no `merge --lane-lint` entry")
        self.assertIsNotNone(merge.lane_lint.__doc__, "merge.lane_lint has no docstring")
        return [("the module docstring", usage), ("the lane_lint docstring", merge.lane_lint.__doc__)]

    def assert_says(self, pattern, claim):
        for name, text in self.sources():
            with self.subTest(source=name):
                self.assertTrue(re.search(pattern, " ".join(text.split())), f"the lane-lint text in {name} does not say {claim}")

    def assert_sentence_says(self, words, claim):
        """Each source holds one sentence, with no period between its words, that matches every regex in `words`: the claim is one sentence, not two."""
        for name, text in self.sources():
            with self.subTest(source=name):
                sentences = " ".join(text.split()).split(".")
                self.assertTrue(any(all(re.search(w, s) for w in words) for s in sentences), f"the lane-lint text in {name} does not say {claim}")

    def test_an_integration_merge_posts_a_pointer_on_each_lane_it_closes(self):  # owner goal, 10:47 CST Nov 20: members close only after it merges
        self.assert_sentence_says([r"\bintegration\b", r"\bmerge[sd]?\b", r"\bpointer\b"],
                                  "that an integration PR's merge posts a pointer comment on each lane it closes")

    def test_an_integration_merge_closes_each_open_lane_its_freeze_block_names(self):  # owner goal, 10:47 CST Nov 20: members close only after it merges
        self.assert_sentence_says([r"\bintegration\b", r"\bmerge[sd]?\b", r"\bcloses\b", r"\breplaced\b"],
                                  "that an integration PR's merge closes each open lane its freeze block names as replaced")

    def test_an_integration_pass_reopens_each_dropped_lane(self):
        self.assert_says(r"\bintegration\b[^.]*\breopens\b[^.]*\bdropped\b", "that an integration PR's PASS reopens each dropped lane")

    def test_a_hand_in_that_names_an_open_replaced_pull_request_is_refused(self):
        self.assert_says(r"\brefus\w*\b[^.]*\breplaced\b", "that a hand-in naming an open replaced pull request is refused")


class ReplacedDocs(unittest.TestCase):
    """The two docs that describe the replaced-pull-request close say what the tool does: step 8 of skill `ci-hygiene` reopens a lane marked Dropped at a
    lint pass, and the session-tiers decision names the integration PR, not a combined pull request. Each case finds its step or bullet first (the
    scope), then asserts on it. The docs are text; these checks read the words, not the tool's behaviour (the cases above read that)."""

    def step_8(self):
        """The text of step 8 (Batch lanes) of skills/ci-hygiene/SKILL.md, from its heading to step 9, with whitespace joined."""
        with open(os.path.join(os.path.dirname(HERE), "skills", "ci-hygiene", "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        start, end = text.find("8. **Batch lanes.**"), text.find("9. **Wait without loops.**")
        self.assertNotEqual(start, -1, "skills/ci-hygiene/SKILL.md has no step 8 (Batch lanes)")
        self.assertNotEqual(end, -1, "skills/ci-hygiene/SKILL.md has no step 9 after step 8, so step 8's end is unknown")
        return " ".join(text[start:end].split())

    def closes_bullet(self):
        """The session-tiers bullet that says a pull request closes as replaced, with whitespace joined."""
        with open(os.path.join(os.path.dirname(HERE), "docs", "decisions", "session-tiers.md"), encoding="utf-8") as f:
            text = f.read()
        hits = [" ".join(line.split()) for line in text.splitlines() if "A pull request closes as replaced when" in line]
        self.assertEqual(len(hits), 1, f"docs/decisions/session-tiers.md has {len(hits)} bullets that say a pull request closes as replaced, want one")
        return hits[0]

    def test_step_8_reopens_a_lane_marked_dropped_at_a_lint_pass(self):
        self.assertTrue(re.search(r"\breopen\w*\b[^.]*\bDropped\b[^.]*\blint pass\b", self.step_8()),
                        "step 8 of skills/ci-hygiene/SKILL.md does not say a lane marked Dropped at a lint pass is reopened")

    def test_step_8_does_not_tie_the_reopen_to_the_integration_pr_being_dropped(self):
        self.assertFalse("if the integration PR is dropped" in self.step_8(),
                         "step 8 of skills/ci-hygiene/SKILL.md ties the reopen to the integration PR being dropped, not to a lane marked Dropped")

    def test_session_roles_names_the_integration_pr_at_the_hand_in(self):
        self.assertTrue("integration PR" in self.closes_bullet(),
                        "the session-tiers bullet that says a pull request closes as replaced does not name the integration PR")

    def test_session_roles_does_not_say_combined_pull_request(self):
        self.assertFalse("combined pull request" in self.closes_bullet(),
                         "the session-tiers bullet that says a pull request closes as replaced still says combined pull request")


if __name__ == "__main__":
    unittest.main()
