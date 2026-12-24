#!/usr/bin/env python3
"""Cases for lint/check_artifact_cites.py. Standard library only.

    python3 lint/test_check_artifact_cites.py

A decision, a debt or a roadmap step cites a claude.ai artifact as `artifact:<id>`, and the id must be
in the registry (the "artifacts" key of the extras file, read by lint/layout.py artifacts()). A bare
claude.ai/artifact or claude.ai/code/artifact link is red, even for a registered page, and even inside a
code fence: a fence does not make a link safe. Briefs, handoffs and other folders are not read.
A "hosted-origin" of the waiting page that is not https://<host> is red too.

Each case builds a temp repo: the record files on its working tree, and the record branch (roadmap by
default) as one commit that holds the steps. It runs the real script with --root and reads its exit code
and FAIL lines. ARTIFACT_CITES_UNDER_TEST overrides the script path.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.environ.get("ARTIFACT_CITES_UNDER_TEST") or os.path.join(HERE, "check_artifact_cites.py")
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  rm_tree also removes the read-only git objects of a fixture (testing/tracked_tree.py)

EXTRAS = ".claude/layout-extras.json"
REGISTERED = "page01"
UNREGISTERED = "ghost99"
URL = "https://claude.ai/artifact/" + REGISTERED
CODE_URL = "https://claude.ai/code/artifact/" + REGISTERED
HOSTED = "https://waiting.made-up.workers.dev"  # a made-up hosted origin
REGISTRY = {"kinds": {}, "rolled-out": True,
            "artifacts": [{"id": REGISTERED, "role": "waiting-page", "export": "waiting",
                           "links": [{"account": "work", "url": URL}]}]}
RUN_FOLDER = None  # made in setUpModule, so an import leaks no folder


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


def malformed_origins(hosted, addr):
    """[(why, value)]: values of "hosted-origin" that are not https://<host>, lowercase with no port. `hosted` is a good
    origin of the host waiting.made-up.workers.dev and `addr` a page address. lint/test_layout.py reads this list too."""
    return (("a trailing slash", hosted + "/"),
            ("no scheme", "waiting.made-up.workers.dev"),
            ("a number", 7),
            ("an empty string", ""),
            ("http", "http://waiting.made-up.workers.dev"),
            ("a path", hosted + "/state"),
            ("a query", hosted + "?addr=" + addr),
            ("a fragment", hosted + "#top"),
            ("userinfo", "https://user@waiting.made-up.workers.dev"),
            ("an uppercase host", "https://Waiting.made-up.workers.dev"),
            ("a port", hosted + ":8443"))


class CiteTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(os.path.isfile(SCRIPT), "script absent: lint/check_artifact_cites.py")
        self.root = tempfile.mkdtemp(prefix="cites_", dir=RUN_FOLDER)
        self.addCleanup(tracked_tree.rm_tree, self.root)
        self.git("init", "-q")
        self.put(EXTRAS, json.dumps(REGISTRY))

    def git(self, *args, env=None, stdin=None):
        """One git step of the fixture repo. Commit signing is off for the run (lint/_test_git.py). Bytes in and out, so
        Windows text mode does not write each LF as CRLF."""
        done = subprocess.run(["git", "-C", self.root, "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
                              capture_output=True, input=None if stdin is None else stdin.encode("utf-8"), env=env,
                              timeout=30, check=True)
        return done.stdout.decode("utf-8")

    def put(self, rel, text):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def decision(self, text):
        self.put("docs/decisions/x.md", text)

    def steps(self, files, local_only=False):
        """The record branch: one commit whose roadmap/data/steps holds each {name: text}. By default the commit lives on a
        bare origin only, the state a fetch leaves: no local ref, and origin's ref is the one the check reads. With
        local_only, the commit is a local branch alone, which the check must not read."""
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(self.root, ".git", "record-index"))
        self.git("read-tree", "--empty", env=env)
        for name, text in files.items():
            blob = self.git("hash-object", "-w", "--stdin", stdin=text, env=env).strip()
            self.git("update-index", "--add", "--cacheinfo", "100644,%s,roadmap/data/steps/%s" % (blob, name), env=env)
        tree = self.git("write-tree", env=env).strip()
        commit = self.git("commit-tree", tree, "-m", "record", env=env).strip()
        self.git("update-ref", "refs/heads/roadmap", commit)
        if local_only:
            return
        bare = tempfile.mkdtemp(prefix="origin-", dir=RUN_FOLDER)
        self.addCleanup(tracked_tree.rm_tree, bare)
        subprocess.run(["git", "init", "-q", "--bare", bare], check=True, capture_output=True)
        self.git("remote", "add", "origin", bare)
        self.git("push", "-q", "origin", "roadmap")
        self.git("update-ref", "-d", "refs/heads/roadmap")
        self.assertTrue(self.ref_exists("refs/remotes/origin/roadmap"), "the fixture lost origin's record ref")  # scope: the fixture
        self.assertFalse(self.ref_exists("refs/heads/roadmap"), "the fixture kept the local record ref")

    def ref_exists(self, ref):
        return subprocess.run(["git", "-C", self.root, "rev-parse", "--verify", "-q", ref], capture_output=True).returncode == 0

    def run_check(self):
        done = subprocess.run([sys.executable, SCRIPT, "--root", self.root], capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def flagged(self, out):
        return [line for line in out.splitlines() if line.startswith("check_artifact_cites: FAIL:")]

    def assertRed(self, path, why):
        code, out = self.run_check()
        self.assertEqual(code, 1, "%s. Output:\n%s" % (why, out))
        self.assertTrue(any(path in line for line in self.flagged(out)), "%s: no FAIL line names %s. Output:\n%s" % (why, path, out))

    def assertGreen(self, why):
        code, out = self.run_check()
        self.assertEqual(code, 0, "%s. Output:\n%s" % (why, out))
        self.assertEqual(self.flagged(out), [], why)

    def test_a_bare_link_is_red_even_when_the_artifact_is_registered(self):
        self.decision("# Record\n\nSee " + URL + ".\n")
        self.assertRed("docs/decisions/x.md", "a bare link in a decision was not refused")

    def test_a_bare_code_form_link_in_a_decision_is_red(self):
        self.decision("# Record\n\nSee " + CODE_URL + ".\n")
        self.assertRed("docs/decisions/x.md", "a bare /code/artifact/ link in a decision was not refused")

    def test_a_bare_link_in_a_debt_is_red(self):
        self.put("docs/debts/y.md", "# Debt\n\nSee " + URL + ".\n")
        self.assertRed("docs/debts/y.md", "a bare link in a debt was not refused")

    def test_a_registered_artifact_cite_is_green(self):
        self.decision("# Record\n\nSee artifact:" + REGISTERED + ".\n")
        self.assertGreen("an artifact:<id> cite with a registered id was refused")

    def test_an_artifact_cite_with_an_unregistered_id_is_red(self):
        self.decision("# Record\n\nSee artifact:" + UNREGISTERED + ".\n")
        self.assertRed("docs/decisions/x.md", "an artifact:<id> cite with no registry entry was not refused")

    def test_a_bare_link_inside_a_code_fence_is_still_red(self):
        self.decision("# Record\n\n```\n" + URL + "\n```\n")
        self.assertRed("docs/decisions/x.md", "a bare link inside a code fence was not refused: a fence does not make it safe")

    def test_a_bare_link_after_a_lone_quote_is_red(self):
        self.decision("# Record\n\nDon't cite the page by its link: " + URL + "\n")
        self.assertRed("docs/decisions/x.md", "a bare link after a lone quote was not refused")

    def test_a_bare_link_in_a_backtick_span_that_runs_over_a_line_is_red(self):
        self.decision("# Record\n\nA span `opens here\nand the link is " + URL + " before it closes`.\n")
        self.assertRed("docs/decisions/x.md", "a bare link inside a span that runs over a line was not refused")

    def test_a_bare_link_inside_an_html_comment_is_red(self):
        self.decision("# Record\n\n<!-- kept for later: " + URL + " -->\n")
        self.assertRed("docs/decisions/x.md", "a bare link inside an HTML comment was not refused")

    def test_a_bare_link_in_a_roadmap_step_is_red(self):
        self.steps({"c1.json": json.dumps({"title": "Step", "note": "See " + URL + "."})})
        self.assertRed("roadmap/data/steps/c1.json", "a bare link in a roadmap step was not refused")

    def test_a_bare_link_escaped_in_step_json_is_red(self):
        self.steps({"c1.json": '{"note": "\\u0068ttps://claude.ai/artifact/' + REGISTERED + '"}\n'})
        self.assertRed("roadmap/data/steps/c1.json", "a bare link escaped as \\u0068 in step JSON was not refused")

    def test_a_bare_link_between_comment_openers_in_a_step_is_red(self):
        self.steps({"c1.json": json.dumps({"title": "/* open", "note": URL, "more": "*/ // #"})})
        self.assertRed("roadmap/data/steps/c1.json", "a bare link between comment openers in a step was not refused")

    def test_a_bare_link_between_fence_markers_in_a_step_is_red(self):
        self.steps({"c1.json": json.dumps({"title": "```", "note": URL, "more": "```"})})
        self.assertRed("roadmap/data/steps/c1.json", "a bare link between fence markers in a step was not refused")

    def test_a_step_that_does_not_parse_is_scanned_as_raw_text(self):
        self.steps({"c1.json": '{"note": "' + URL + '"'})  # not closed, so no JSON object: its link is found as raw text
        self.assertRed("roadmap/data/steps/c1.json", "a bare link in a step that does not parse was not refused")

    def test_an_absent_step_folder_gives_no_finding(self):
        self.steps({})  # a record branch with no steps folder
        self.assertTrue(self.ref_exists("refs/remotes/origin/roadmap"), "scope: origin holds the record branch")  # scope: the fixture
        self.decision("# Record\n\nSee artifact:" + REGISTERED + ".\n")
        self.assertGreen("a record branch with no steps folder gave a finding")

    def test_a_git_that_cannot_start_exits_two_as_unknown(self):
        if os.name == "nt":
            self.skipTest("POSIX only: the child's PATH is a dict key here, which Windows reads case-insensitively")
        no_git = os.path.join(self.root, "no-git")
        os.makedirs(no_git)
        self.assertIsNone(shutil.which("git", path=no_git), "scope: git is on the PATH the child gets")
        env = dict(os.environ, PATH=no_git)
        done = subprocess.run([sys.executable, SCRIPT, "--root", self.root], capture_output=True, text=True, timeout=60, env=env)
        out = done.stdout + done.stderr
        self.assertEqual(done.returncode, 2, "git cannot start, and the check exited %d, not 2 (unknown): %s" % (done.returncode, out))
        self.assertIn("check_artifact_cites: unknown:", out)

    def test_a_root_that_is_no_git_repository_exits_two_as_unknown(self):
        """A --root with no git repository cannot be read: the check exits 2 as unknown, never 0 with no step scanned. The
        shared reader answers "absent" for no repository (its own case pins that answer), so this caller adds the check."""
        plain = tempfile.mkdtemp(prefix="plain_", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, plain, True)
        os.makedirs(os.path.join(plain, "docs", "decisions"))  # empty: no record read can find a link
        os.makedirs(os.path.join(plain, ".claude"))
        with open(os.path.join(plain, *EXTRAS.split("/")), "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(REGISTRY))
        self.assertNotEqual(subprocess.run(["git", "-C", plain, "rev-parse", "--git-dir"], capture_output=True).returncode, 0,
                            "scope: the folder is inside a git repository")  # scope: the fixture
        done = subprocess.run([sys.executable, SCRIPT, "--root", plain], capture_output=True, text=True, timeout=60)
        out = done.stdout + done.stderr
        self.assertEqual(done.returncode, 2, "a folder that is no git repository exited %d, not 2 (unknown): %s" % (done.returncode, out))
        self.assertIn("check_artifact_cites: unknown:", out)

    def test_a_layout_error_exits_two_as_unknown(self):
        registry = dict(REGISTRY)
        registry["record-branch"] = "roadmap fork"  # a space: the layout reads no branch name from it
        self.put(EXTRAS, json.dumps(registry))
        self.steps({})  # a record branch with no steps folder: only the name is wrong
        code, out = self.run_check()
        self.assertEqual(code, 2, "a record-branch name that is no branch name exited %d, not 2 (unknown): %s" % (code, out))
        self.assertIn("check_artifact_cites: unknown:", out)

    def test_a_local_only_record_branch_scans_nothing(self):
        self.steps({"c1.json": json.dumps({"note": URL})}, local_only=True)
        self.assertTrue(self.ref_exists("refs/heads/roadmap"), "scope: the local record branch exists")  # scope: the fixture
        self.assertFalse(self.ref_exists("refs/remotes/origin/roadmap"), "scope: origin holds no record branch")
        self.assertGreen("a local record branch that origin does not hold was read: the check reads origin's steps only")

    def test_a_bare_link_in_a_brief_a_handoff_or_another_folder_is_green(self):
        self.decision("# Record\n\nSee " + URL + ".\n")  # scope control: the decision is read, so the greens below are not a skip
        self.put("briefs/b.md", "# Brief\n\nSee " + URL + ".\n")
        self.put("handoffs/h.md", "# Handoff\n\nSee " + URL + ".\n")
        self.put("docs/design/page.md", "# Design\n\nSee " + URL + ".\n")
        code, out = self.run_check()
        flagged = self.flagged(out)
        self.assertTrue(any("docs/decisions/x.md" in line for line in flagged),
                        "the scope control was not read: the decision with a bare link was not refused. Output:\n" + out)
        for path in ("briefs/b.md", "handoffs/h.md", "docs/design/page.md"):
            self.assertFalse(any(path in line for line in flagged), "%s is a working file or outside the scope, and it was refused" % path)

    def test_text_with_comment_openers_and_quotes_but_no_link_is_green(self):
        self.decision("# Record\n\nDon't use /* or // or # here, and `a span\nthat closes`.\n")
        self.steps({"c1.json": json.dumps({"title": "/* open", "note": "Don't stop */ here", "ask": "artifact:" + REGISTERED})})
        self.assertGreen("text with no link was refused")

    def test_a_registry_that_cannot_be_read_is_red_never_green(self):
        self.put(EXTRAS, "{not json")
        self.decision("# Record\n\nNo link here.\n")
        code, out = self.run_check()
        self.assertEqual(code, 2, "an unreadable registry exited %d, not 2 (unknown). Output:\n%s" % (code, out))
        self.assertIn("check_artifact_cites: unknown:", out, "an unreadable registry printed no unknown line. Output:\n" + out)

    def registry_with(self, changes):
        """The fixture registry, its waiting-page entry holding `changes`."""
        self.put(EXTRAS, json.dumps(dict(REGISTRY, artifacts=[dict(REGISTRY["artifacts"][0], **changes)])))

    def test_a_malformed_hosted_origin_is_red_and_names_entry_value_and_form(self):
        """The lint fails on a malformed "hosted-origin" and names the entry, the key, the bad value and the form."""
        for why, value in malformed_origins(HOSTED, "repo/acme-widgets"):
            with self.subTest(origin=why):
                self.registry_with({"hosted-origin": value})
                code, out = self.run_check()
                self.assertEqual(code, 1, "the lint exited %d, not 1, on a hosted-origin with %s: %s" % (code, why, out))
                report = "\n".join(self.flagged(out))
                for part in (REGISTERED, "hosted-origin", "https://<host>"):
                    self.assertIn(part, report, "the FAIL line for %s does not hold %r: %s" % (why, part, out))
                if value == "":
                    shown = "''|\"\""
                elif isinstance(value, int):
                    shown = r"(?<![\w.-])%d(?![\w.-])" % value
                else:
                    shown = re.escape(value)
                self.assertRegex(report, shown, "the FAIL line for %s does not name the bad value" % why)

    def test_a_good_absent_or_null_hosted_origin_is_green(self):
        """Control: the good value, no key, and null, which counts as unset, are not reported."""
        for why, changes in (("the good value", {"hosted-origin": HOSTED}), ("no key", {}),
                             ("null", {"hosted-origin": None})):
            with self.subTest(origin=why):
                self.registry_with(changes)
                self.assertGreen("the lint failed %s" % why)


if __name__ == "__main__":
    unittest.main()
