#!/usr/bin/env python3
"""Tests for bin/native-check-post, the one poster of the commit status `native-check` (decision
iphone-runs-in-two-places). The status says a commit's native checks passed, on the owner's Mac or on a GitHub Mac.

Each case runs the tool in a real git checkout, with a fake `gh` and a fake `uname` first on PATH. No case reaches
GitHub.

Run: python3 lint/test_native_check_post.py"""
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run

RUN = _test_temp.run_folder()
TOOL = os.path.join(ROOT, "bin", "native-check-post")
REPO = "owner/app"
RUN_URL = "https://github.com/owner/app/actions/runs/4242"
IN_A_JOB = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": REPO, "GITHUB_RUN_ID": "4242",
            "GITHUB_SERVER_URL": "https://github.com"}

GH = r'''
import json, os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(args) + "\n")
fail = os.environ.get("FAKE_FAIL", "")
if args[:2] == ["repo", "view"]:
    sys.exit("fake gh: no repo") if fail == "repo" else print("owner/app")
elif args[:1] == ["api"]:
    post = any("/statuses/" in a for a in args)
    if fail == ("post" if post else "read"):
        sys.exit("fake gh: HTTP 422 No commit found")
    print("{}")
else:
    sys.exit("fake gh: unknown call")
'''


class NativeCheckPost(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.join(RUN, self.id().rsplit(".", 1)[-1])
        shutil.rmtree(self.dir, ignore_errors=True)
        self.repo = os.path.join(self.dir, "repo")
        self.bin = os.path.join(self.dir, "bin")
        self.log = os.path.join(self.dir, "gh.log")
        os.makedirs(self.repo)
        os.makedirs(self.bin)
        self.fake("gh", "#!%s\n%s" % (sys.executable, GH))
        self.fake("uname", '#!/bin/sh\necho "$FAKE_UNAME"\n')
        config = os.path.join(self.dir, "gitconfig")
        with open(config, "w") as f:
            f.write("[user]\n\tname = t\n\temail = t@example.invalid\n")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GH_", "GITHUB_", "GIT_", "RUNNER_"))}
        self.env.update(PATH=self.bin + os.pathsep + self.env["PATH"], FAKE_LOG=self.log, FAKE_UNAME="Darwin",
                        GIT_CONFIG_GLOBAL=config, GIT_CONFIG_NOSYSTEM="1", HOME=self.dir)
        self.git("init", "-q", "-b", "main")
        self.write(".gitignore", "build/\n")
        self.write("app.swift", "one\n")
        self.old = self.commit("one")
        self.write("app.swift", "two\n")
        self.head = self.commit("two")

    def fake(self, name, text):
        path = os.path.join(self.bin, name)
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, 0o755)

    def git(self, *args):
        return subprocess.run(["git", "-C", self.repo, *args], env=self.env, check=True, capture_output=True,
                              text=True).stdout.strip()

    def write(self, name, text):
        path = os.path.join(self.repo, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def post(self, *args, cwd=None, **env):
        """(exit code, output, gh calls) of one run of the tool."""
        self.assertTrue(os.path.isfile(TOOL), "bin/native-check-post is not there: no shared poster of native-check")
        if os.path.exists(self.log):
            os.remove(self.log)
        code, out, stopped = _nowindow.run_until_hang(
            [sys.executable, TOOL, *args], cwd=cwd or self.repo, env=dict(self.env, **env),
            stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        self.assertFalse(stopped, "the tool hung: %s\n%s" % (stopped, out))
        calls = []
        if os.path.exists(self.log):
            with open(self.log) as f:
                calls = [json.loads(line) for line in f]
        return code, out, calls

    def statuses(self, calls):
        """[(path, fields)] of each call that posts a status."""
        found = []
        for call in calls:
            path = [a.lstrip("/") for a in call if "/statuses/" in a]
            if not path:
                continue
            fields = {}
            for flag, value in zip(call, call[1:]):
                if flag in ("-f", "-F", "--field", "--raw-field"):
                    key, _, text = value.partition("=")
                    fields[key] = text
            found.append((path[0], fields))
        return found

    def posted(self, result, context="native-check"):
        """The fields of the one status a run posted on the head."""
        code, out, calls = result
        self.assertEqual(code, 0, out)
        found = self.statuses(calls)
        self.assertEqual([path for path, _ in found], ["repos/%s/statuses/%s" % (REPO, self.head)],
                         "not one status on the head:\n" + out)
        fields = found[0][1]
        self.assertEqual((fields.get("state"), fields.get("context")), ("success", context), out)
        return fields

    def refused(self, result, why):
        code, out, calls = result
        self.assertEqual(self.statuses(calls), [], "a status was posted although " + why)
        self.assertNotEqual(code, 0, "exit 0 although %s:\n%s" % (why, out))
        self.assertIn("native-check-post: FAIL:", out, "no one-line refusal although " + why)

    def test_a_clean_head_on_the_mac_posts_success(self):
        fields = self.posted(self.post("--sha", self.head))
        self.assertNotIn("target_url", fields, "a Mac run has no Actions run to link")
        # What a build leaves in ignored folders, a detached checkout and a subfolder are all fine.
        self.write("build/App.app/bin", "x")
        self.write("docs/a.md", "a\n")
        self.head = self.commit("docs")
        self.git("checkout", "-q", "--detach")
        self.posted(self.post("--sha", self.head, cwd=os.path.join(self.repo, "docs")))

    def test_a_github_mac_job_posts_success_with_its_run_url(self):
        fields = self.posted(self.post("--sha", self.head, **IN_A_JOB))
        self.assertEqual(fields.get("target_url"), RUN_URL, "a reader cannot check which run posted it")
        for key in ("GITHUB_RUN_ID", "GITHUB_REPOSITORY"):
            with self.subTest(missing=key):
                self.refused(self.post("--sha", self.head, **dict(IN_A_JOB, **{key: ""})), "the job has no " + key)

    def test_a_part_and_a_description_are_posted_as_given(self):
        fields = self.posted(self.post("--sha", self.head, "--part", "swift", "--description", "3 classes"),
                             "native-check/swift")
        self.assertEqual(fields.get("description"), "3 classes")
        for part in ("", "Swift", "a/b", "../x", "swift passed"):
            with self.subTest(part=part):
                self.refused(self.post("--sha", self.head, "--part", part), "the part name is %r" % part)

    def test_no_argument_can_change_the_state_or_the_context(self):
        for extra in (["--state", "failure"], ["--state=success"], ["--context", "all-jobs-passed"], ["failure"],
                      ["--sha", self.old]):
            with self.subTest(extra=extra):
                self.refused(self.post("--sha", self.head, *extra), "it was given %s" % extra)

    def test_a_sha_that_is_not_the_checked_out_head_is_refused(self):
        for args, why in (([], "no --sha"), (["--sha", "HEAD"], "--sha is a name"),
                          (["--sha", self.head[:12]], "--sha is short"),
                          (["--sha", self.old], "HEAD moved after the run started"),
                          (["--sha", "a" * 40], "--sha is another commit")):
            with self.subTest(why=why):
                self.refused(self.post(*args), why)

    def test_a_tree_that_differs_from_the_head_is_refused(self):
        def edited():
            self.write("app.swift", "three\n")

        def staged():
            edited()
            self.git("add", "app.swift")

        def untracked():
            self.write("new.swift", "x\n")

        def hidden_untracked():
            self.git("config", "status.showUntrackedFiles", "no")
            untracked()

        for change in (edited, staged, untracked, hidden_untracked):
            with self.subTest(change=change.__name__):
                change()
                self.refused(self.post("--sha", self.head), "the tree is " + change.__name__)
                self.git("reset", "-q", "--hard")
                self.git("clean", "-qfd")

    def test_a_run_that_is_not_on_a_mac_is_refused(self):
        for env in ({}, IN_A_JOB):
            with self.subTest(in_a_job=bool(env)):
                self.refused(self.post("--sha", self.head, FAKE_UNAME="Linux", **env), "the host is Linux")

    def test_preflight_checks_the_run_and_posts_nothing(self):
        code, out, calls = self.post("--sha", self.head, "--preflight")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.statuses(calls), [], "preflight posted a status")
        self.assertTrue([c for c in calls if any(a.endswith("commits/" + self.head) for a in c)],
                        "preflight did not ask GitHub for the head")
        self.refused(self.post("--sha", self.head, "--preflight", FAKE_FAIL="read"), "GitHub has no such head")
        self.refused(self.post("--sha", self.old, "--preflight"), "HEAD is not --sha")

    def test_a_failed_gh_call_is_a_failure(self):
        code, out, _ = self.post("--sha", self.head, FAKE_FAIL="post")
        self.assertNotEqual(code, 0, "a post that failed reads as posted:\n" + out)
        self.assertIn("native-check-post: FAIL:", out)
        self.refused(self.post("--sha", self.head, FAKE_FAIL="repo"), "gh cannot name the repo")


if __name__ == "__main__":
    unittest.main()
