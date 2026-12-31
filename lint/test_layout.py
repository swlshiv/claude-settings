#!/usr/bin/env python3
"""Cases for lint/layout.json, lint/layout.py, its readers and lint/check_layout.py. Standard library only.

    python3 lint/test_layout.py

Readers: each one finds the records of a fixture repo laid out under docs/ (a rolled-out repo, with
an extras file), and of a repo still at its legacy root folders. Extras: a repo's extras file adds
its own kind. Constant check: a mutant that puts a record path literal back in one reader, or
moves the guard's literal, is red; a kind name, a docstring and a comment are not.
Waiting copy: a repo whose extras file names a waiting page must hold its `waiting/` folder on its record branch,
and an unreadable branch is unknown. Cases run the child-repo probe on git fixtures.
Identity: check_layout.py reads the readers of claude-settings itself, so it gives no verdict
elsewhere. A child repo's tree, an installed copy and a stray folder get one refusal line that points
to `compliance_probes.py layout <root>`; a worktree, a subfolder and a symlinked path of a checkout pass.
Record branch name: no tracked non-test Python file types the string "roadmap" outside lint/layout.py, except a listed
use or a copy-of marker that names that home.

LAYOUT_LINT_UNDER_TEST names the lint folder under test (default: the folder of this file), so the
same cases run against another checkout to show them red there.
"""
import ast
import builtins
import contextlib
import copy
import importlib.util
import inspect
import io
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
import warnings
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
LINT = os.path.abspath(os.environ.get("LAYOUT_LINT_UNDER_TEST") or HERE)
REPO = os.path.dirname(LINT)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: every temp path comes from this run's folder
import tracked_tree  # noqa: E402  copies what git lists, so no fixture lists files (testing/tracked_tree.py)
import capped_tree  # noqa: E402  one home of a fixture tree whose stdout cap is the fixture's (testing/capped_tree.py)
import silent_child as stand_in  # noqa: E402  a silent, idle child that a hang stop must end (testing/silent_child.py)
RUN_FOLDER = _test_temp.run_folder()  # test-temp-standard (one run folder per test run; its sweep is proved in test_find_copies.py)
LONG = "a" * 33 + ".md"  # a slug over 32 characters
EXTRAS = ".claude/layout-extras.json"
UNKNOWN_LINE = "caution: unknown, the level could not be read"  # the first line of `layout.py caution` when the level is unread
CAUTION_CAP = 1500  # the fixture stdout cap for `layout.py caution`: three facts fit, forty do not


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # a dataclass reads its module from sys.modules
    spec.loader.exec_module(module)
    return module


def tearDownModule():
    tracked_tree.rm_tree(RUN_FOLDER)  # test-temp-standard: teardown removes the run folder


def run(cmd, cwd):
    env = dict(os.environ)
    env.pop("CI", None)
    env.pop("HOOK_CATALOG_ROOT", None)
    r = subprocess.run([sys.executable, *cmd], cwd=cwd, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def assert_refused(test, rc, out):
    """The one refusal: non-zero, one line, no crash text, the child-repo check named, and the line says
    why. The run folder sits under a `claude-settings-test-temp` root, so that path is cut before the
    name is looked for."""
    test.assertNotEqual(rc, 0, out)
    test.assertEqual(len(out.splitlines()), 1, out)
    test.assertIn("compliance_probes.py layout", out)
    for crash in ("Traceback", "FileNotFoundError"):
        test.assertNotIn(crash, out)
    said = out
    for root in (_test_temp.TEMP_ROOT, os.path.realpath(_test_temp.TEMP_ROOT)):
        said = said.replace(root, "")
    test.assertIn("claude-settings", said)


ACCOUNT_ENV = "CLAUDE_CODE_ACCOUNT_UUID"  # the session's account UUID, read from the environment by the waiting page
SESSION_UUID = "00000000-0000-4000-8000-000000000001"  # fake account UUIDs: this session's, and another account's
OTHER_UUID = "00000000-0000-4000-8000-000000000002"
HEX_UUID = "0000abcd-0000-4000-8000-00000000000c"  # a fake UUID with letters, so its case can be tried both ways
BARE_UUID = HEX_UUID.replace("-", "")  # the same UUID as 32 hex digits, no hyphens
MISPLACED_UUID = "0000abcd0000-4000-8000-00000000000c"  # the same 32 hex digits, hyphens at other places
# Spellings of one account UUID that the label rule (layout.py is_account_uuid) must refuse: each form uuid.UUID(...) parses,
# and the upper-case forms that Python does not parse (UUID:, URN:, URN:UUID:), which the rule refuses too. Each form is tried
# in lower and upper case. uuid.UUID passes the digits to int(), which also takes a 0x prefix, a sign, a space and an underscore
# between two digits. The last six forms hold 30 or 31 hex digits (hyphens aside) plus one of those, and uuid.UUID parses each.
# The two space forms are also refused by the whitespace check in layout.py _links, before the UUID rule runs.
UUID_FORMS = (
    HEX_UUID, "{%s}" % HEX_UUID, "{%s" % HEX_UUID, "%s}" % HEX_UUID, "{{%s}}" % HEX_UUID, "-%s-" % HEX_UUID,
    "uuid:" + HEX_UUID, "urn:" + HEX_UUID, "urn:uuid:" + HEX_UUID, "urn:uuid:{%s}" % HEX_UUID, "uuid:urn:" + HEX_UUID,
    BARE_UUID, "{%s}" % BARE_UUID, "urn:uuid:" + BARE_UUID,
    MISPLACED_UUID,
    "0x" + BARE_UUID[2:], "0x" + HEX_UUID[2:], "+" + BARE_UUID[1:], " " + BARE_UUID[1:], BARE_UUID[:31] + " ",
    BARE_UUID[:16] + "_" + BARE_UUID[16:31],
)
UUID_SPELLINGS = tuple(spelling for form in UUID_FORMS for spelling in (form, form.upper()))
# A label that holds an account UUID inside it is refused as well: the UUID would reach the tracked extras file in the label.
# The hyphenated spellings hold the 8-4-4-4-12 shape. The bare and the misplaced-hyphen ones do not, so the rule must refuse
# them by the 32 hex digits that are left once the hyphens go.
EMBEDDED_TEMPLATES = (
    ("work-%s", HEX_UUID), ("%s-x", HEX_UUID), ("(%s)", HEX_UUID), ("a_%s", HEX_UUID),
    ("work-%s", BARE_UUID), ("%s-x", BARE_UUID), ("work-{%s}", BARE_UUID), ("work-urn:uuid:%s", BARE_UUID),
    ("work-%s", MISPLACED_UUID),
)
UUID_INSIDE_LABELS = tuple(label % part for label, uuid_text in EMBEDDED_TEMPLATES for part in (uuid_text, uuid_text.upper()))
NOT_HEX_32 = "0123456789abcdef0123456789abcdeg"  # 32 characters, 31 hex digits and a g: not a UUID in any spelling
# Labels in use, and labels a fix must keep accepting: the hex-like ones, the short hyphenated ones, and the 32-character one.
PLAIN_LABELS = ("gmail", "dec7", "outlook", "work", "a1b2c3d4", "deadbeef", "dec-7", "work-2", "1234-5678", NOT_HEX_32)


class Tree(unittest.TestCase):
    def setUp(self):
        self.tree = tempfile.mkdtemp(prefix="layout_", dir=RUN_FOLDER)
        self.addCleanup(tracked_tree.rm_tree, self.tree)
        env = mock.patch.dict(os.environ)  # the caller's account is never read: each case sets its own, and it is restored after
        env.start()
        self.addCleanup(env.stop)
        for name in (ACCOUNT_ENV, "CLAUDE_CONFIG_DIR"):
            os.environ.pop(name, None)

    def set_session(self, uuid=SESSION_UUID, labels=None, raw=None):
        """This session's account, set for the case: `uuid` in the environment (None for no UUID), and a config folder of
        this run whose account-labels.json holds `labels` ({uuid: label}) as JSON, or `raw` as it is. Neither: no map."""
        config = tempfile.mkdtemp(prefix="config_", dir=RUN_FOLDER)
        self.addCleanup(tracked_tree.rm_tree, config)
        self.config_dir = config
        if labels is not None or raw is not None:
            with open(os.path.join(config, "account-labels.json"), "w", encoding="utf-8") as handle:
                handle.write(raw if raw is not None else json.dumps(labels))
        os.environ["CLAUDE_CONFIG_DIR"] = config
        if uuid is None:
            os.environ.pop(ACCOUNT_ENV, None)
        else:
            os.environ[ACCOUNT_ENV] = uuid

    def put(self, rel, text="# Record\n"):
        path = os.path.join(self.tree, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def roll_out(self, kinds=None):
        self.put(EXTRAS, json.dumps({"kinds": kinds or {}, "rolled-out": True}))


class LayoutFile(Tree):
    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def test_core_scorecard_and_screen_kinds_sit_where_the_layout_says(self):
        kinds = self.layout.kinds()
        want = {"claude-md": "CLAUDE.md", "agents-md": "AGENTS.md", "rules": ".claude/rules",
                "claude-agents": ".claude/agents", "claude-skills": ".claude/skills", "claude-output-styles": ".claude/output-styles",  # capability homes, never scored as missing
                "decisions": "docs/decisions", "debts": "docs/debts", "debt-notes": "docs/debts/notes.md",
                "notes": "docs/notes",
                "plans": "docs/plans", "specs": "docs/specs", "records-index": "docs/records.md",
                "todo": "docs/todo.md", "map": "docs/map", "scorecard": "docs/health/compliance.md", "design": "docs/design", "tokens": "tokens/tokens.json", "shots": "shots",
                "waiting-data": "waiting"}
        self.assertEqual({k: v["path"] for k, v in kinds.items()}, want)
        self.assertEqual(self.layout.layout()["extras"], EXTRAS)

    def test_waiting_data_is_a_waiting_kind_not_core(self):
        kinds = self.layout.kinds()
        self.assertIn("waiting-data", kinds, "no waiting-data kind in the layout")  # scope: the layout
        self.assertEqual(kinds["waiting-data"].get("set"), "waiting", "waiting-data is not set waiting")

    def test_notes_is_a_folder_kind_outside_the_record_dirs(self):
        # One file per note: each note is a file under this folder. No record reader reads the folder.
        kinds = self.layout.kinds()
        self.assertIn("notes", kinds, "the layout has no notes kind")  # scope: the layout
        self.assertEqual(kinds["notes"]["path"], "docs/notes")
        self.assertFalse(kinds["notes"]["path"].endswith(".md"), "notes is a file, not a folder")
        self.assertFalse(kinds["notes"].get("record"), "notes is a record kind")
        self.assertFalse(kinds["notes"].get("listed"), "notes is a listed kind")
        self.assertEqual(self.layout.path(self.tree, "notes"), "docs/notes")  # a repo that has not rolled out
        self.roll_out()
        records = self.layout.folders(self.tree, "record")
        self.assertNotIn("docs/notes", records)
        self.assertFalse(any("docs/notes".startswith(folder + "/") for folder in records), records)
        self.assertEqual(self.layout.path(self.tree, "debt-notes"), "docs/debts/notes.md")  # the frozen file keeps its place

    def test_rolled_out_repo_reads_docs(self):
        self.roll_out()
        self.put("decisions/x.md")  # a stray root folder is not read once the repo rolled out
        self.assertEqual(self.layout.path(self.tree, "decisions"), "docs/decisions")
        self.assertEqual(self.layout.folders(self.tree, "record"), ("docs/decisions", "docs/debts"))

    def test_repo_not_rolled_out_reads_the_legacy_folders(self):
        self.put("docs/decisions/x.md")  # a docs/ folder alone does not roll a repo out
        self.assertEqual(self.layout.path(self.tree, "decisions"), "decisions")
        self.assertEqual(self.layout.path(self.tree, "debt-notes"), "debts/notes.md")
        self.assertEqual(self.layout.candidates(self.tree, "decisions"), ("decisions", "docs/decisions"))

    def test_extras_file_adds_its_kind(self):
        self.roll_out({"records": {"path": "records", "listed": True, "record": True}})
        kinds = self.layout.kinds(self.tree)
        self.assertEqual(kinds["records"]["path"], "records")
        self.assertEqual(kinds["records"]["set"], "extra")
        self.assertIn("records", self.layout.folders(self.tree, "record"))

    def test_extras_file_may_not_replace_a_layout_kind(self):
        self.roll_out({"decisions": {"path": "elsewhere"}})
        with self.assertRaises(self.layout.LayoutError):
            self.layout.kinds(self.tree)

    def refusal_of_kinds(self, kinds):
        """The LayoutError text that kinds() raises for an extras file that holds `kinds`."""
        self.roll_out(kinds)
        with self.assertRaises(self.layout.LayoutError) as caught:
            self.layout.kinds(self.tree)
        return str(caught.exception)

    def test_extras_repeat_of_a_layout_kind_at_its_path_is_refused_with_the_remedy(self):
        self.origin("https://github.com/shivinate7/q_max")  # the repo whose extras file repeats map at docs/map
        for path in ("docs/map", "docs/map/"):
            with self.subTest(path=path):
                msg = self.refusal_of_kinds({"map": {"path": path}})
                self.assertIn("docs/map", msg)  # the layout path, so the lane knows where map lives
                self.assertIn("delete", msg.lower())  # the remedy: delete the repeat
                self.assertIn("layout-extras.json", msg)  # the file to edit

    def test_extras_repeat_of_a_layout_kind_at_another_path_names_both_paths(self):
        msg = self.refusal_of_kinds({"map": {"path": "notes/map"}})
        self.assertIn("docs/map", msg)  # the layout path
        self.assertIn("notes/map", msg)  # the extras path that differs from it

    def test_extras_repeat_that_legacy_repos_keeps_is_still_accepted(self):
        for url, path, want in (("https://github.com/swlshiv/home", "records", "docs/todo.md"),
                                ("https://github.com/compassdc/q_max", "specs/todo.md", "docs/todo.md")):
            with self.subTest(url=url):
                self.setUp()
                self.origin(url)
                self.roll_out({"todo": {"path": path}})
                self.assertEqual(self.layout.kinds(self.tree)["todo"]["path"], want)

    def test_extras_path_outside_the_repo_is_an_error(self):
        for bad in ("../x", "/etc", "a/../../b", "C:/x"):
            with self.subTest(path=bad):
                self.roll_out({"x": {"path": bad}})
                with self.assertRaises(self.layout.LayoutError):
                    self.layout.kinds(self.tree)

    def origin(self, url, worktree=False):
        """A repo whose origin is `url`, read from git's config file as git writes it."""
        common = os.path.join(self.tree, "main.git") if worktree else os.path.join(self.tree, ".git")
        self.put(os.path.relpath(os.path.join(common, "config"), self.tree).replace(os.sep, "/"),
                 '[core]\n\tbare = false\n[remote "origin"]\n\turl = %s\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n' % url)
        if worktree:  # a linked worktree: .git is a file naming its git dir, which names the common dir
            self.put("main.git/worktrees/lane/commondir", "../..\n")
            self.put(".git", "gitdir: %s\n" % os.path.join(self.tree, "main.git", "worktrees", "lane"))

    def test_todo_sits_at_docs_todo_in_a_repo_with_no_entry(self):
        self.origin("https://github.com/shivinate7/degen.git")
        self.assertEqual(self.layout.path(self.tree, "todo"), "docs/todo.md")
        self.roll_out()
        self.assertEqual(self.layout.path(self.tree, "todo"), "docs/todo.md")

    def test_a_repo_entry_keeps_its_todo_where_it_is(self):
        for url in ("https://github.com/compassdc/q_max", "git@github.com:compassdc/q_max.git"):
            with self.subTest(url=url):
                self.origin(url)
                self.assertEqual(self.layout.path(self.tree, "todo"), "specs/todo.md")
                self.assertEqual(self.layout.candidates(self.tree, "todo"), ("specs/todo.md", "docs/todo.md"))

    def test_a_repo_entry_holds_in_a_linked_worktree(self):
        self.origin("https://github.com/compassdc/q_max", worktree=True)
        self.assertEqual(self.layout.path(self.tree, "todo"), "specs/todo.md")

    def test_a_repo_entry_holds_after_roll_out_and_its_extras_may_repeat_it(self):
        self.origin("https://github.com/swlshiv/home")
        self.roll_out({"todo": {"path": "records"}})  # the extras file of home repeats its task home
        self.assertEqual(self.layout.path(self.tree, "todo"), "records")
        self.assertEqual(self.layout.path(self.tree, "decisions"), "docs/decisions")

    def test_an_extras_repeat_holds_when_the_origin_cannot_be_read(self):
        for url in (None, "http://local_proxy@127.0.0.1:41999/git/shivinate7/home", "file:///srv/home.git"):
            with self.subTest(url=url):
                self.setUp()
                if url:
                    self.origin(url)
                self.roll_out({"todo": {"path": "records"}})
                self.assertEqual(self.layout.path(self.tree, "todo"), "records")
                self.assertEqual(self.layout.path(self.tree, "decisions"), "docs/decisions")

    def test_origin_forms(self):
        for url, want in (("http://local_proxy@127.0.0.1:41999/git/shivinate7/Q_Max", "shivinate7/q_max"),
                          ("ssh://git@github.com/shivinate7/q_max.git/", "shivinate7/q_max"),
                          ("https://notgithub.com/shivinate7/q_max", None),
                          ("https://gitlab.com/shivinate7/q_max", None)):
            with self.subTest(url=url):
                self.setUp()
                self.origin(url)
                self.assertEqual(self.layout.repo_name(self.tree), want)

    def test_repo_name_reads_an_origin_with_a_port_after_the_host(self):
        """repo_name reads the owner and name of a GitHub origin with a port between the host and the path."""
        for url in ("ssh://git@github.com:22/shivinate7/q_max.git", "https://github.com:443/shivinate7/q_max.git"):
            with self.subTest(url=url):
                self.setUp()
                self.origin(url)
                self.assertEqual(self.layout.repo_name(self.tree), "shivinate7/q_max",
                                 "repo_name reads no owner/name from an origin with a port after the host")

    def test_repo_name_is_none_when_the_origin_path_runs_past_owner_and_name(self):
        """A GitHub origin names one owner and one name. A path past them, or a name under a folder, is no repo."""
        for url in ("https://github.com/o/n/pulls", "git@github.com:o/sub/n.git", "https://github.com/o/n.git/pulls"):
            with self.subTest(url=url):
                self.setUp()
                self.origin(url)
                self.assertIsNone(self.layout.repo_name(self.tree),
                                  "repo_name reads a name past the owner and name as the repo")

    def test_an_unreadable_git_file_is_no_origin_never_a_crash(self):
        with open(os.path.join(self.tree, ".git"), "wb") as f:
            f.write(b"gitdir: \xff\xfe\x00\n")
        self.assertIsNone(self.layout.repo_name(self.tree))
        self.assertEqual(self.layout.path(self.tree, "todo"), "docs/todo.md")

    def test_an_extras_todo_that_differs_from_the_repo_entry_is_an_error(self):
        for url in ("https://github.com/swlshiv/home", "https://github.com/shivinate7/degen"):
            with self.subTest(url=url):
                self.origin(url)
                self.roll_out({"todo": {"path": "elsewhere"}})
                with self.assertRaises(self.layout.LayoutError):
                    self.layout.kinds(self.tree)

    def test_each_repo_entry_names_a_layout_kind_inside_the_repo(self):
        for repo, entry in self.layout.layout()["legacy-repos"].items():
            for name, found in entry.items():
                with self.subTest(repo=repo, kind=name):
                    self.assertIn(name, self.layout.layout()["kinds"])
                    self.assertEqual(self.layout._safe(found, repo), found)

    def test_broken_extras_file_is_an_error_never_a_silent_default(self):
        self.put(EXTRAS, "{not json")
        with self.assertRaises(self.layout.LayoutError):
            self.layout.kinds(self.tree)


class WaitingPage(Tree):
    """The waiting page's URL is one key in a repo's extras file (skill waiting-page)."""
    URL = "https://claude.ai/artifact/abc123"

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def test_receipts_is_a_waiting_collection_and_the_export_keeps_one_no_longer_fetched(self):
        """The export's keep list is the registry's six, receipts included: a collection the registry adds and the export
        does not keep would lose its docs at the next run."""
        export_page = load("export_page_under_test", os.path.join(REPO, "skills", "waiting-page", "export_page.py"))
        self.assertIn("receipts", self.layout.WAITING_COLLECTIONS)
        self.assertEqual(tuple(export_page.KEEP_UNFETCHED), tuple(self.layout.WAITING_COLLECTIONS),
                         "export_page.KEEP_UNFETCHED is not WAITING_COLLECTIONS: an emptied collection could delete files")

    def test_key_set_returns_the_url(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page": self.URL}))
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL)

    def test_no_extras_file_is_unknown_not_an_error(self):
        self.assertEqual(self.layout.waiting_page(self.tree), "unknown")

    def test_extras_file_without_the_key_is_unknown(self):
        self.roll_out()
        self.assertEqual(self.layout.waiting_page(self.tree), "unknown")

    def test_a_key_that_is_not_a_claude_artifact_link_is_an_error(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page": "https://example.com/x"}))
        with self.assertRaises(self.layout.LayoutError):
            self.layout.waiting_page(self.tree)

    def test_command_prints_the_url_or_unknown(self):
        code, out = run([os.path.join(LINT, "layout.py"), "waiting-page", self.tree], self.tree)
        self.assertEqual((code, out.strip()), (0, "unknown"))
        self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page": self.URL}))
        code, out = run([os.path.join(LINT, "layout.py"), "waiting-page", self.tree], self.tree)
        self.assertEqual((code, out.strip()), (0, self.URL))


    def test_the_real_repo_prints_its_current_page(self):
        code, out = run([os.path.join(LINT, "layout.py"), "waiting-page", REPO], REPO)
        self.assertEqual((code, out.strip()), (0, "https://claude.ai/artifact/MVCD3K3cQUZFi4g5VBAbYS"))

    def set_page(self, value):
        self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page": value}))

    def test_artifact_id_is_the_id_in_either_form(self):
        self.assertEqual(self.layout.artifact_id(self.URL), "abc123")
        self.assertEqual(self.layout.artifact_id("https://claude.ai/code/artifact/abc123"), "abc123")

    def test_artifact_id_ignores_a_trailing_slash_a_query_and_a_fragment(self):
        for url in ("https://claude.ai/artifact/abc123/", "https://claude.ai/artifact/abc123?x=1",
                    "https://claude.ai/artifact/abc123#frag", "https://claude.ai/code/artifact/abc123/?x=1#frag"):
            with self.subTest(url=url):
                self.assertEqual(self.layout.artifact_id(url), "abc123")

    def test_artifact_id_of_a_non_string_or_an_empty_value_is_empty(self):
        for value in (None, 5, ["https://claude.ai/artifact/abc123"], b"https://claude.ai/artifact/abc123", ""):
            with self.subTest(value=value):
                self.assertEqual(self.layout.artifact_id(value), "")

    def test_the_uuid_and_base58_forms_of_one_page_are_the_same_artifact(self):
        uuid_form = "0f1e2d3c-4b5a-4978-8796-a5b4c3d2e1f0"  # made up
        short = "2sGyyzr9LaKa3Y3PGDWxA3"  # the same UUID in base58 (the Bitcoin alphabet), as a literal
        link = "https://claude.ai/artifact/"
        self.assertEqual(self.layout.artifact_id(link + uuid_form), self.layout.artifact_id(link + short))
        self.assertEqual(self.layout.artifact_id(uuid_form), self.layout.artifact_id(short))
        self.set_page(link + short)
        self.assertTrue(self.layout.is_waiting_page_url(self.tree, "https://claude.ai/code/artifact/" + uuid_form))
        # Control, true before the change too. A malformed id equals nothing: a letter outside the alphabet, a value over
        # 128 bits, a UUID cut short.
        wanted = self.layout.artifact_id(link + short)
        for bad in (short[:-1] + "0", short[:-1] + "l", "z" * 22, uuid_form[:-1], uuid_form.replace("-", "_")):
            with self.subTest(bad=bad):
                self.assertNotEqual(self.layout.artifact_id(link + bad), wanted)
                self.assertFalse(self.layout.is_waiting_page_url(self.tree, link + bad))

    def test_the_page_url_names_its_page(self):
        self.set_page(self.URL)
        self.assertTrue(self.layout.is_waiting_page_url(self.tree, self.URL))

    def test_the_code_form_of_the_page_names_it(self):
        self.set_page(self.URL)
        self.assertTrue(self.layout.is_waiting_page_url(self.tree, "https://claude.ai/code/artifact/abc123"))

    def test_a_stored_code_form_names_the_same_page_in_the_plain_form(self):
        self.set_page("https://claude.ai/code/artifact/abc123/")
        self.assertTrue(self.layout.is_waiting_page_url(self.tree, self.URL))

    def test_a_trailing_slash_query_or_fragment_does_not_change_the_page(self):
        self.set_page(self.URL)
        for url in ("https://claude.ai/artifact/abc123/", "https://claude.ai/code/artifact/abc123/",
                    "https://claude.ai/artifact/abc123?x=1", "https://claude.ai/artifact/abc123#frag"):
            with self.subTest(url=url):
                self.assertTrue(self.layout.is_waiting_page_url(self.tree, url))

    def test_another_artifact_is_not_the_page(self):
        self.set_page(self.URL)
        for url in ("https://claude.ai/artifact/zzz999", "https://claude.ai/code/artifact/zzz999/?x=1"):
            with self.subTest(url=url):
                self.assertFalse(self.layout.is_waiting_page_url(self.tree, url))

    def test_a_non_string_or_an_empty_url_is_not_the_page(self):
        self.set_page(self.URL)
        for url in (None, 5, [self.URL], b"https://claude.ai/artifact/abc123", ""):
            with self.subTest(url=url):
                self.assertFalse(self.layout.is_waiting_page_url(self.tree, url))

    def test_a_bare_prefix_is_not_the_page(self):
        self.set_page(self.URL)
        for url in ("https://claude.ai/artifact/", "https://claude.ai/code/artifact/"):
            with self.subTest(url=url):
                self.assertFalse(self.layout.is_waiting_page_url(self.tree, url))

    def test_a_repo_with_no_page_has_no_page_url(self):
        self.assertFalse(self.layout.is_waiting_page_url(self.tree, self.URL))
        self.roll_out()
        self.assertFalse(self.layout.is_waiting_page_url(self.tree, self.URL))

    LINK_A = "https://claude.ai/artifact/probe-page-a"  # the page's link in account acct-a
    LINK_B = "https://claude.ai/artifact/probe-page-b"  # the page's link in account acct-b
    NEW_B = "https://claude.ai/artifact/probe-page-c"  # a new link for account acct-b

    def two_links(self):
        return [{"account": "acct-a", "url": self.LINK_A}, {"account": "acct-b", "url": self.LINK_B}]

    def link_for(self, links, account):
        """layout.link_for_account(links, account). While the function is absent, the case fails on this assert, which
        names the absence, not on an AttributeError."""
        self.assertTrue(hasattr(self.layout, "link_for_account"),
                        "layout.link_for_account(links, account) is absent: no shared lookup of an account's link")
        return self.layout.link_for_account(links, account)

    def test_link_for_account_returns_the_url_of_the_matching_label(self):
        self.assertEqual(self.link_for(self.two_links(), "acct-b"), self.LINK_B)
        self.assertEqual(self.link_for(self.two_links(), "acct-a"), self.LINK_A)

    def test_link_for_account_has_no_fallback_to_the_first_link(self):
        """An account with no link gets None, never the first link: the caller decides what that means."""
        self.assertIsNone(self.link_for(self.two_links(), "acct-c"))

    def test_link_for_account_of_no_links_is_none(self):
        self.assertIsNone(self.link_for([], "acct-a"))

    def test_link_for_account_matches_the_label_exactly(self):
        """A label that is a prefix of a label, another case of it, padded with a space, or empty matches no link."""
        for account in ("acct", "acct-a2", "ACCT-A", "acct-a ", ""):
            with self.subTest(account=account):
                self.assertIsNone(self.link_for(self.two_links(), account))

    def test_readers_of_one_account_agree_on_its_link(self):
        """On one two-link registry, the three readers match acct-b the same way. waiting_page chooses acct-b's link,
        set_waiting_page replaces that link and leaves acct-a's, and export_page --all takes the page for
        acct-b, which is not skipped for want of a link."""
        entry = {"id": "page01", "role": "waiting-page", "export": "waiting", "collections": ["items"],
                 "links": self.two_links()}
        self.put(EXTRAS, json.dumps({"kinds": {}, "artifacts": [entry]}))
        self.assertEqual(self.layout.waiting_page(self.tree, account="acct-b"), self.LINK_B,
                         "waiting_page did not choose acct-b's link")
        self.assertTrue(self.layout.set_waiting_page(self.tree, self.NEW_B, "acct-b"),
                        "set_waiting_page did not change acct-b's link")
        self.assertEqual(self.layout.waiting_page(self.tree, account="acct-b"), self.NEW_B,
                         "waiting_page does not read back the link set_waiting_page wrote")
        with open(os.path.join(self.tree, *EXTRAS.split("/")), encoding="utf-8") as handle:
            links = json.load(handle)["artifacts"][0]["links"]
        self.assertEqual(links, [{"account": "acct-a", "url": self.LINK_A}, {"account": "acct-b", "url": self.NEW_B}],
                         "set_waiting_page did not replace acct-b's link in place and leave acct-a's")
        export_page = load("export_page_under_test", os.path.join(REPO, "skills", "waiting-page", "export_page.py"))
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            export_page.export_all(self.tree, os.path.join(self.tree, "fetched"), self.tree, False,
                                   account="acct-b", commit=False)
        self.assertIn("page01:", printed.getvalue(), "export --account acct-b printed no line for the page")
        self.assertNotIn("page01: skipped", printed.getvalue(),
                         "export --account acct-b skipped the page that holds acct-b's link")


# Each use of the string "roadmap" that is not the record branch's name, keyed by (file, the stripped source line), so an edit
# to the line makes its entry stale and the test names it. A copy that must stay carries `# copy-of: lint/layout.py: <reason>`
# on the line above instead, and needs no entry here.
RECORD_BRANCH_NAME_USES = {
    ("hooks/feedback_guard.py", 'REPEAT_SHARES = {"roadmap": 200, "backlog": 100, "inbox": 100}  # per source, so one cannot crowd out the rest'):
        "A dict key: the feedback source of roadmap items, a source name, not the branch.",
    ("hooks/feedback_guard.py", 'REF_KINDS = ("roadmap", "debt", "todo", "note", "inbox")  # the candidate ref prefixes'):
        "A ref prefix kind: the word that starts a roadmap ref, not the branch.",
    ("hooks/feedback_guard.py", 'sources = [("roadmap", lambda: roadmap_candidates(root)), ("backlog", lambda: backlog_candidates(root)),'):
        "A feedback source label: the roadmap items, not the branch.",
    ("hooks/git_reads.py", 'extras = json.load(handle).get("roadmap")'):
        "A JSON key: the roadmap entry the git read takes from the extras file, not the branch.",
    ("hooks/guard_frozen.py", 'os.path.normcase("roadmap"),'):
        "A skill folder name in a guard's list, not the branch.",
    ("lint/layout.py", 'DEFAULT_RECORD_BRANCH = "roadmap"'):
        "The home: the one place the branch name is typed, read through record_branch().",
    ("lint/report_guard.py", 'ANSWERED_TOP_DIRS = {"docs", "hooks", "lint", "bin", "skills", "agents", "roadmap"}'):
        "A top-level folder name in a guard's set, not the branch.",
    ("lint/report_guard.py", 'path = os.path.join(HERE, "..", "skills", "roadmap", "build.py")'):
        "A folder name: the path to the roadmap skill's build script, not the branch.",
    ("lint/search_claims.py", 'saved = index.get("roadmap")'):
        "An index key: the cached roadmap read, not the branch.",
    ("lint/search_claims.py", 'index["roadmap"] = {"ref": ref, "sha": sha, "lines": rows}'):
        "An index key: the roadmap read's cache entry, not the branch.",
    ("skills/roadmap/build.py", 'SCANNED = ("roadmap", "briefs", "plans", "handoffs")'):
        "A folder name the roadmap skill scans, not the branch.",
    ("skills/roadmap/build.py", 'found = json.loads(path.read_text(encoding="utf-8")).get("roadmap")'):
        "A JSON key: the roadmap entry the skill reads from the extras file, not the branch.",
}


class RecordBranch(Tree):
    """A fork worktree names its own record branch in its extras file (decision session-tiers).
    A repo with no key reads the main record branch, "roadmap"."""

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def test_no_extras_file_is_roadmap(self):
        self.assertEqual(self.layout.record_branch(self.tree), "roadmap")

    def test_extras_file_without_the_key_is_roadmap(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page": "https://claude.ai/artifact/abc123"}))
        self.assertEqual(self.layout.record_branch(self.tree), "roadmap")

    def test_key_set_returns_its_value(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "record-branch": "roadmap-fork"}))
        self.assertEqual(self.layout.record_branch(self.tree), "roadmap-fork")

    def test_a_slash_in_the_name_is_a_plain_branch_path(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "record-branch": "roadmap/fork-2"}))
        self.assertEqual(self.layout.record_branch(self.tree), "roadmap/fork-2")

    def test_a_value_that_is_not_a_plausible_branch_name_is_an_error(self):
        for bad in ("", "   ", "two words", "a..b", "-rm", 5, ["roadmap-fork"], None):
            with self.subTest(bad=bad):
                self.put(EXTRAS, json.dumps({"kinds": {}, "record-branch": bad}))
                with self.assertRaises(self.layout.LayoutError):
                    self.layout.record_branch(self.tree)

    def test_the_roadmap_name_is_typed_only_in_its_home(self):
        copied = load("copied_lists_under_test", os.path.join(LINT, "check_copied_lists.py"))  # is_test and MARKER: the one home of each
        if os.path.lexists(os.path.join(REPO, ".git")):
            listed = subprocess.run(["git", "-C", REPO, "ls-files", "--", "*.py"], capture_output=True, text=True, check=True).stdout
            names = listed.split("\n")
        else:  # an exported copy (bin/red-run) has no .git: the manifest its export wrote lists the commit's files
            with open(os.path.join(REPO, tracked_tree.tree_export.MANIFEST), encoding="utf-8") as handle:
                names = handle.read().split("\n")
        files = [rel for rel in names if rel.endswith(".py") and not copied.is_test(rel)]
        seen, unlisted = set(), []
        for rel in files:
            with open(os.path.join(REPO, *rel.split("/")), encoding="utf-8") as handle:
                text = handle.read()
            lines = text.split("\n")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # a file's own SyntaxWarning (an invalid escape) is not this test's output
                tree = ast.parse(text, rel)
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value == "roadmap"):
                    continue
                source = lines[node.lineno - 1].strip()
                seen.add((rel, source))
                above = copied.MARKER.match(lines[node.lineno - 2].strip()) if node.lineno > 1 else None
                names_home = above is not None and above.group(1) == "lint/layout.py"
                if (rel, source) not in RECORD_BRANCH_NAME_USES and not names_home:
                    unlisted.append('%s:%d: the record-branch name "roadmap" is typed here. Fix: read it from lint/layout.py '
                                    "(DEFAULT_RECORD_BRANCH, record_branch), or, for a use that is not the name, add an entry with "
                                    "its reason, or a `# copy-of: lint/layout.py: <reason>` marker above it." % (rel, node.lineno))
        stale = ['%s: no "roadmap" constant on this line, so the entry is stale: %s' % key
                 for key in sorted(set(RECORD_BRANCH_NAME_USES) - seen)]
        self.assertIn("lint/layout.py", files, "scope: the walk does not list the home's file")
        self.assertIn(("lint/layout.py", 'DEFAULT_RECORD_BRANCH = "roadmap"'), seen, "scope: the walk does not reach the home")
        with self.subTest(check="unlisted"):
            self.assertEqual(unlisted, [], "\n".join(unlisted))
        with self.subTest(check="stale"):
            self.assertEqual(stale, [], "\n".join(stale))


class GitTree(Tree):
    """The git steps of a fixture repo: one home for the cases that build one (WaitingCopy, DefaultBranchPage)."""

    def git(self, *args, input=None, env=None):
        """One git step of the fixture repo. Commit signing is off for the run (lint/_test_git.py). Bytes in and out, so
        Windows text mode does not write each LF as CRLF."""
        done = subprocess.run(["git", "-C", self.tree, "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
                              capture_output=True, input=None if input is None else input.encode("utf-8"), env=env,
                              timeout=30, check=True)
        return done.stdout.decode("utf-8")

    def record(self, branch, files):
        """A branch whose one commit holds `files` ({path: text}): refs/heads/<branch>, or the full ref when `branch`
        starts with refs/, such as refs/remotes/origin/main. Plumbing only: no checkout moves."""
        ref = branch if branch.startswith("refs/") else "refs/heads/" + branch
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(self.tree, ".git", "index-" + ref.replace("/", "_")))
        self.git("read-tree", "--empty", env=env)
        for rel, text in files.items():
            blob = self.git("hash-object", "-w", "--stdin", input=text, env=env).strip()
            self.git("update-index", "--add", "--cacheinfo", "100644," + blob + "," + rel, env=env)
        tree = self.git("write-tree", env=env).strip()
        commit = self.git("commit-tree", tree, "-m", "record", env=env).strip()
        self.git("update-ref", ref, commit)

    def ref_exists(self, ref):
        return subprocess.run(["git", "-C", self.tree, "rev-parse", "--verify", "-q", ref], capture_output=True).returncode == 0

    def origin_only(self, branch):
        """The branch on a bare origin, with no local ref: what a fetch leaves behind."""
        bare = tempfile.mkdtemp(prefix="origin-", dir=RUN_FOLDER)
        self.addCleanup(tracked_tree.rm_tree, bare)
        subprocess.run(["git", "init", "-q", "--bare", bare], check=True, capture_output=True)
        self.git("remote", "add", "origin", bare)
        self.git("push", "-q", "origin", branch)
        self.git("update-ref", "-d", "refs/heads/" + branch)
        self.assertTrue(self.ref_exists("refs/remotes/origin/" + branch), "the fixture lost origin's ref")  # scope: the fixture
        self.assertFalse(self.ref_exists("refs/heads/" + branch), "the fixture kept the local ref")


class WaitingCopy(GitTree):
    """The waiting page's copy lives in `waiting/` on the record branch (decision waiting-data-in-repo). A repo whose
    extras file names a waiting page must hold that folder there. The child-repo layout probe runs the check, and it
    reads the branch that record_branch() names, the local ref first, then origin's. A branch that cannot be read is
    unknown: exit 2, never a pass and never a fail (a shallow CI clone holds no record branch)."""
    URL = "https://claude.ai/artifact/abc123"
    COPY = {"waiting/items/a.json": '{"id": "a"}\n'}
    BRIEF = {"briefs/a.md": "# Brief\n"}

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        for name, kind in self.layout.layout()["kinds"].items():
            # The probe flags a missing core kind, so each one holds a file. The copy is not on main, so its kind is skipped.
            if kind.get("set") == "core" and name != "waiting-data":
                path = kind["path"]
                self.put(path if "." in os.path.basename(path) else path + "/a.md")
        self.git("add", "-A", "-f")
        self.git("commit", "-q", "-m", "base")

    def extras(self, keys):
        data = {"kinds": {}, "rolled-out": True}
        data.update(keys)
        self.put(EXTRAS, json.dumps(data))

    def probe(self):
        return run([os.path.join(LINT, "compliance_probes.py"), "layout", self.tree], self.tree)

    def test_a_waiting_page_with_no_copy_on_its_record_branch_is_flagged(self):
        self.extras({"waiting-page": self.URL})
        self.record("roadmap", self.BRIEF)
        code, out = self.probe()
        self.assertEqual(code, 1, out)
        self.assertNotIn("in shape", out)
        self.assertIn("waiting", out, "the finding does not name the waiting folder")

    def test_a_copy_on_the_record_branch_passes(self):
        self.extras({"waiting-page": self.URL})
        self.record("roadmap", dict(self.BRIEF, **self.COPY))
        code, out = self.probe()
        self.assertEqual((code, out.strip()), (0, "layout: in shape"), out)

    def test_a_repo_with_no_waiting_page_is_not_asked_for_a_copy(self):
        self.extras({})
        self.record("roadmap", self.BRIEF)
        code, out = self.probe()
        self.assertEqual((code, out.strip()), (0, "layout: in shape"), out)

    def test_the_record_branch_the_layout_names_is_the_one_read(self):
        self.extras({"waiting-page": self.URL, "record-branch": "roadmap-fork"})
        self.record("roadmap", self.COPY)
        self.record("roadmap-fork", self.BRIEF)
        code, out = self.probe()
        self.assertEqual(code, 1, out)
        self.assertNotIn("in shape", out)

    def test_a_copy_on_origin_only_is_read(self):
        self.extras({"waiting-page": self.URL})
        self.record("roadmap", self.COPY)
        self.origin_only("roadmap")
        code, out = self.probe()
        self.assertEqual((code, out.strip()), (0, "layout: in shape"), out)

    def test_origin_without_the_copy_is_flagged(self):
        self.extras({"waiting-page": self.URL})
        self.record("roadmap", self.BRIEF)
        self.origin_only("roadmap")
        code, out = self.probe()
        self.assertEqual(code, 1, out)
        self.assertNotIn("in shape", out)

    def test_a_record_branch_that_cannot_be_read_is_unknown_not_a_pass(self):
        self.extras({"waiting-page": self.URL})
        self.assertFalse(self.ref_exists("refs/heads/roadmap"), "the fixture has a local roadmap")  # scope: the fixture
        self.assertFalse(self.ref_exists("refs/remotes/origin/roadmap"), "the fixture has an origin roadmap")
        code, out = self.probe()
        self.assertEqual(code, 2, out)
        self.assertIn("unknown", out)
        self.assertNotIn("in shape", out)

    def test_a_waiting_page_not_rolled_out_with_no_copy_to_read_is_unknown(self):
        self.extras({"waiting-page": self.URL, "rolled-out": False})
        self.assertFalse(self.ref_exists("refs/heads/roadmap"), "the fixture has a local roadmap")  # scope: the fixture
        code, out = self.probe()
        self.assertEqual(code, 2, out)
        self.assertIn("unknown", out)
        self.assertNotIn("preview finding", out, "an unread copy reads as a clear preview")


class DefaultBranchPage(GitTree):
    """A checkout with no extras file reads the waiting page from the repo's default branch on origin: the branch
    origin/HEAD names, else origin/main (skill waiting-page). A worktree on the record branch can hold no extras file;
    without this read its page would read as unknown and its page checks would not run. The read is of the ref only: no
    checkout moves and no fetch runs."""
    URL_MAIN = "https://claude.ai/artifact/fromorigin"
    URL_LOCAL = "https://claude.ai/artifact/fromlocal"
    URL_TRUNK = "https://claude.ai/artifact/fromtrunk"
    REMOTE = "https://github.com/owner/fixture.git"
    BRIEF = {"briefs/a.md": "# Brief\n"}

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))
        self.git("init", "-q")
        self.record("roadmap", self.BRIEF)
        self.git("checkout", "-q", "roadmap")  # the checkout is on the record branch, which holds no extras file

    def registry(self, url):
        """The extras file as main holds it: the page is the registry entry whose role is waiting-page."""
        return json.dumps({"kinds": {}, "artifacts": [{"id": "queue", "role": "waiting-page", "export": "waiting", "links": [{"account": "current", "url": url}]}]})

    def old_key(self, url):
        return json.dumps({"kinds": {}, "waiting-page": url})

    def scope_checkout(self):
        self.assertFalse(os.path.isfile(os.path.join(self.tree, *EXTRAS.split("/"))), "scope: the checkout holds the extras file")

    def scope_origin(self, ref):
        """The ref holds the extras file, so an unknown page is the read's fault, not the fixture's."""
        found = subprocess.run(["git", "-C", self.tree, "cat-file", "-e", ref + ":" + EXTRAS], capture_output=True).returncode
        self.assertEqual(found, 0, "scope: the fixture's %s holds no extras file" % ref)

    def test_origin_main_registry_names_the_page_at_a_checkout_with_no_extras_file(self):
        self.record("refs/remotes/origin/main", {EXTRAS: self.registry(self.URL_MAIN)})
        self.scope_checkout()
        self.scope_origin("refs/remotes/origin/main")
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL_MAIN,
                         "the checkout has no extras file, so the page reads as unknown, though origin/main holds it")
        sys.path.append(os.path.join(LINT, "..", "hooks"))
        import _nowindow
        import limits
        import question_form  # the question hook makes this read
        with self.subTest(silent="show"):
            with mock.patch.object(stand_in, "SILENT_S", 3 * stand_in.WINDOW), \
                    stand_in.silent_child(_nowindow, lambda argv: "show" in argv, self.registry(self.URL_MAIN)) as reached:
                page = self.layout.waiting_page(self.tree)
            self.assertTrue(reached, "scope: no `git show` start was picked")
            self.assertEqual(page, "unknown", "a silent `git show` was waited out, not stopped on a hang")

        def command_line():
            argv = ["layout.py", "waiting-page", self.tree]
            with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(os.path.join(LINT, "layout.py"), run_name="__main__")

        # The two windows: the question hook's read, and a session's own `layout.py waiting-page`.
        for label, call, window in (
                ("question hook", lambda: question_form.has_waiting_page(self.tree),  # glossary-ok: a code name of question_form
                 limits.limit("hook-read-silence-seconds")),
                ("command line", command_line, _nowindow.hang_seconds_default())):
            with self.subTest(window=label):
                real, seen = _nowindow.run, []

                def run(argv, *args, **kwargs):
                    if "show" in argv:
                        seen.append((kwargs.get("hang"), kwargs.get("timeout")))
                    return real(argv, *args, **kwargs)

                with mock.patch.object(_nowindow, "run", run):
                    call()
                self.assertEqual(set(seen), {(window, None)}, "%s: (hang, total limit) of its `git show`" % label)

    def test_origin_main_old_key_names_the_page_at_a_checkout_with_no_extras_file(self):
        self.record("refs/remotes/origin/main", {EXTRAS: self.old_key(self.URL_MAIN)})
        self.scope_checkout()
        self.scope_origin("refs/remotes/origin/main")
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL_MAIN,
                         "the checkout has no extras file, so the page reads as unknown, though origin/main holds it")

    def test_is_waiting_page_url_names_the_origin_main_page_at_a_checkout_with_no_extras_file(self):
        self.record("refs/remotes/origin/main", {EXTRAS: self.registry(self.URL_MAIN)})
        self.scope_checkout()
        self.scope_origin("refs/remotes/origin/main")
        self.assertTrue(self.layout.is_waiting_page_url(self.tree, self.URL_MAIN),
                        "the checkout has no extras file, so its page url reads as unknown and does not name the page")

    def test_the_checkouts_own_extras_file_wins_over_origin(self):
        self.put(EXTRAS, self.old_key(self.URL_LOCAL))
        self.record("refs/remotes/origin/main", {EXTRAS: self.registry(self.URL_MAIN)})
        self.scope_origin("refs/remotes/origin/main")
        self.assertTrue(os.path.isfile(os.path.join(self.tree, *EXTRAS.split("/"))), "scope: the checkout holds no extras file")
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL_LOCAL,
                         "the page is read from origin, not from the checkout's own extras file")

    def test_origin_head_names_the_default_branch(self):
        self.record("refs/remotes/origin/trunk", {EXTRAS: self.registry(self.URL_TRUNK)})
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        self.scope_checkout()
        self.scope_origin("refs/remotes/origin/trunk")
        self.assertFalse(self.ref_exists("refs/remotes/origin/main"), "scope: the fixture has an origin/main")
        self.assertEqual(self.git("symbolic-ref", "refs/remotes/origin/HEAD").strip(), "refs/remotes/origin/trunk",
                         "scope: origin/HEAD does not name the trunk branch")
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL_TRUNK,
                         "the checkout has no extras file, so the page reads as unknown, though origin/HEAD names a branch that holds it")

    def test_no_origin_at_all_is_unknown_not_an_error(self):
        self.scope_checkout()
        self.assertEqual(self.git("remote").strip(), "", "scope: the fixture has a remote")
        self.assertFalse(self.ref_exists("refs/remotes/origin/main"), "scope: the fixture has an origin/main")
        self.assertEqual(self.layout.waiting_page(self.tree), "unknown", "a repo with no origin and no page reads as unknown")
        self.assertFalse(self.layout.is_waiting_page_url(self.tree, self.URL_MAIN))

    def test_origin_without_main_is_unknown_not_an_error(self):
        self.git("remote", "add", "origin", self.REMOTE)
        self.record("refs/remotes/origin/dev", self.BRIEF)
        self.scope_checkout()
        self.assertFalse(self.ref_exists("refs/remotes/origin/main"), "scope: the fixture has an origin/main")
        self.assertFalse(self.ref_exists("refs/remotes/origin/HEAD"), "scope: the fixture has an origin/HEAD")
        self.assertEqual(self.layout.waiting_page(self.tree), "unknown", "an origin with no default branch reads as unknown")

    def hooks_unimportable(self):
        """The hooks folder cannot be imported here: a None entry in sys.modules makes `import _nowindow` raise
        ImportError, as a copy of lint/ with no hooks/ beside it does. patch.dict restores the entry at cleanup."""
        patch = mock.patch.dict(sys.modules, {"_nowindow": None})
        patch.start()
        self.addCleanup(patch.stop)
        try:
            import _nowindow  # noqa: F401
        except ImportError:
            return
        self.fail("scope: _nowindow still imports with hooks/ made unimportable")

    def read_without_raising(self, read):
        """The read's value on this checkout. A raise fails the assert and names the raise: the read never raises."""
        try:
            return read(self.tree)
        except Exception as err:
            self.fail("%s raised %s when hooks/ is unimportable; the read must return None or unknown"
                      % (read.__name__, type(err).__name__))

    def test_default_branch_read_without_hooks_returns_none(self):
        self.record("refs/remotes/origin/main", {EXTRAS: self.registry(self.URL_MAIN)})
        self.scope_checkout()
        self.scope_origin("refs/remotes/origin/main")
        self.hooks_unimportable()
        self.assertIsNone(self.read_without_raising(self.layout._default_branch_extras),
                          "the read cannot start git without the no-window helper, so it returns None")

    def test_waiting_page_without_hooks_reads_unknown(self):
        self.record("refs/remotes/origin/main", {EXTRAS: self.registry(self.URL_MAIN)})
        self.scope_checkout()
        self.scope_origin("refs/remotes/origin/main")
        self.hooks_unimportable()
        self.assertEqual(self.read_without_raising(self.layout.waiting_page), "unknown",
                         "the read returns None without the no-window helper, so the page reads as unknown")


class HostedMark(GitTree):
    """A repo is on the hosted page when waiting/meta/page.json on origin's record branch holds `hosted: true`
    (docs/plans/one-step-page-setup.md, "Session address"). Its page is then the origin of lint/layout.json's
    "hosted-origin" key with "/" and addr repo/<owner>-<repo>, the form host/core.mjs reads."""
    URL = "https://claude.ai/artifact/abc123"
    MARK = "waiting/meta/page.json"

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def repo(self, mark=None, link=True, fetched=True, slug="widgets", extras=None):
        """Turns self.tree into a swlshiv repo. `mark` is the text of the mark file, None writes none; `link` gives the
        extras file a claude.ai page link (`extras` replaces that file); `fetched` False leaves no record ref at all."""
        self.tree = tempfile.mkdtemp(prefix="hosted_", dir=RUN_FOLDER)
        self.addCleanup(tracked_tree.rm_tree, self.tree)
        self.git("init", "-q")
        self.git("remote", "add", "origin", "https://github.com/swlshiv/%s.git" % slug)
        self.put(EXTRAS, extras or json.dumps(dict({"kinds": {}}, **({"waiting-page": self.URL} if link else {}))))
        if fetched:
            files = {"briefs/a.md": "# Brief\n"}
            if mark is not None:
                files[self.MARK] = mark
            self.record("refs/remotes/origin/roadmap", files)

    def assert_hosted_address(self, got, slug):
        origin = self.layout.layout().get("hosted-origin")
        parts = urllib.parse.urlsplit(got)
        self.assertEqual((parts.scheme, parts.path, urllib.parse.parse_qs(parts.query)),
                         ("https", "/", {"addr": ["repo/swlshiv-" + slug]}),
                         "the marked repo's page is not the hosted address: %r" % got)
        self.assertEqual("https://" + parts.netloc, origin, "the address is not at lint/layout.json's hosted-origin")

    def test_hosted_link_names_the_page_only_at_the_exact_origin_path_and_address(self):
        """A hosted link names a marked repo's page with https, lint/layout.json's "hosted-origin", path "/" and addr
        equal to repo/<owner>-<repo>; other query fields and a fragment are ignored. In an unmarked repo no hosted link
        names it. A registry entry's own "hosted-origin" key opens nothing."""
        hosted = self.layout.layout()["hosted-origin"]
        addr = "repo/swlshiv-widgets"
        page_origin, queue_origin = "https://waiting.made-up.workers.dev", "https://queue.made-up.workers.dev"
        extras = json.dumps({"kinds": {}, "artifacts": [
            {"id": "page01", "role": "waiting-page", "links": [{"account": "work", "url": self.URL}],
             "export": "waiting", "hosted-origin": page_origin},
            {"id": "queue1", "role": "queue", "links": [], "export": False, "hosted-origin": queue_origin}]})

        def names(url):
            return self.layout.is_waiting_page_url(self.tree, url)

        good = hosted + "/?addr=" + addr
        self.repo('{"hosted": true}', extras=extras)
        for url in (good, hosted + "/?addr=repo%2Fswlshiv-widgets", hosted + "/?tab=2&addr=" + addr + "&x=1#frag"):
            with self.subTest(url=url):
                self.assertTrue(names(url), "the hosted address of the page does not name it: %s" % url)
        self.assertTrue(names(self.URL), "a marked repo lost its claude.ai link")
        query = "/?addr=" + addr
        for why, url in (
                ("http", good.replace("https://", "http://")),
                ("another workers.dev name", "https://other.made-up.workers.dev" + query),
                ("an origin that only starts with the origin", hosted + ".evil.test" + query),
                ("the origin as userinfo", hosted + "@evil.test" + query),
                ("another port", hosted + ":8443" + query),
                ("another path", hosted + "/state" + query),
                ("no addr", hosted + "/"),
                ("another repo's addr", hosted + "/?addr=repo/swlshiv-gadgets"),
                ("an addr that only starts with the address", good + "2"),
                ("the address in the fragment", hosted + "/#addr=" + addr),
                ("the entry's own hosted-origin", page_origin + query),
                ("another entry's hosted-origin", queue_origin + query)):
            with self.subTest(why=why):
                self.assertFalse(names(url), "%s was read as the waiting page: %s" % (why, url))
        self.repo('{"hosted": false}', extras=extras)
        self.assertTrue(names(self.URL), "an unmarked repo lost its claude.ai link")
        self.assertFalse(names(good), "a hosted link was accepted by pattern, in a repo with no mark")

    def test_the_hosted_owner_is_the_workers_org(self):
        """layout.HOSTED_OWNER is a named copy of `const ORG` in the Worker, which Python cannot import."""
        with open(os.path.join(REPO, "skills", "waiting-page", "host", "core.mjs"), encoding="utf-8") as handle:
            found = re.findall(r'^const ORG = "([^"]*)";$', handle.read(), re.M)
        self.assertEqual(len(found), 1, "host/core.mjs holds no single `const ORG` line")
        self.assertEqual(self.layout.HOSTED_OWNER, found[0], "layout.HOSTED_OWNER differs from ORG in host/core.mjs")

    def test_a_malformed_hosted_origin_gives_no_hosted_address(self):
        """A lint/layout.json "hosted-origin" that is not https://<host> (lowercase, no port, path or slash) gives no
        hosted address, so the page stays the claude.ai link and no hosted link counts."""
        real = self.layout.layout()
        good, addr = "https://waiting.made-up.workers.dev", "repo/swlshiv-widgets"
        self.repo('{"hosted": true}')
        for why, value in (("a trailing slash", good + "/"),
                           ("no scheme", "waiting.made-up.workers.dev"),
                           ("a number", 7),
                           ("an empty string", ""),
                           ("http", "http://waiting.made-up.workers.dev"),
                           ("a path", good + "/state"),
                           ("a query", good + "?addr=" + addr),
                           ("a fragment", good + "#top"),
                           ("userinfo", "https://user@waiting.made-up.workers.dev"),
                           ("an uppercase host", "https://Waiting.made-up.workers.dev"),
                           ("a port", good + ":8443")):
            with self.subTest(origin=why), \
                    mock.patch.object(self.layout, "layout", return_value=dict(real, **{"hosted-origin": value})):
                try:
                    got = (self.layout.waiting_page(self.tree),
                           self.layout.is_waiting_page_url(self.tree, "%s/?addr=%s" % (value, addr)))
                except Exception as err:
                    got = "raised %s" % type(err).__name__
                self.assertEqual(got, (self.URL, False), "the layout's hosted-origin with %s gave a hosted address" % why)

    def test_a_marked_repo_gets_its_hosted_address(self):
        for label, link, slug in (("with a claude.ai link", True, "widgets"), ("with no link", False, "gadgets")):
            with self.subTest(label):
                self.repo('{"hosted": true}', link=link, slug=slug)
                self.assert_hosted_address(self.layout.waiting_page(self.tree), slug)

    def test_a_repo_not_marked_exactly_true_keeps_todays_answer(self):
        real = open(os.path.join(REPO, *EXTRAS.split("/")), encoding="utf-8").read()
        self.repo(extras=real, slug="claude-settings", mark='{"repo": "swlshiv/claude-settings"}')
        today = self.layout._page_links(self.tree)[0]["url"]
        self.assertTrue(today.startswith("https://claude.ai/"), "scope: this repo's extras name no claude.ai page")
        self.assertEqual(self.layout.waiting_page(self.tree), today, "claude-settings, unmarked, lost its page")
        for mark in (None, '{"hosted": false}', '{"hosted": "true"}', '{"hosted": 1}', "{}", "[true]", "{not json"):
            for link, want in ((True, self.URL), (False, "unknown")):
                with self.subTest(mark=mark, link=link):
                    self.repo(mark, link=link)
                    self.assertEqual(self.layout.waiting_page(self.tree), want)

    def test_an_unfetched_record_branch_drops_no_page_and_gives_no_hosted_address(self):
        for link, want in ((True, self.URL), (False, "unknown")):
            with self.subTest(link=link):
                self.repo(link=link, fetched=False)
                self.assertFalse(self.ref_exists("refs/remotes/origin/roadmap"), "scope: the branch is fetched")
                self.assertEqual(self.layout.waiting_page(self.tree), want)

    def files_now(self, *folders):
        return {os.path.join(top, name): os.stat(os.path.join(top, name)).st_mtime_ns
                for folder in folders for top, _dirs, names in os.walk(folder) for name in names}

    def test_the_mark_read_is_one_git_process_and_writes_no_file(self):
        """Two reads of one root in one process start git once."""
        for mark in ('{"hosted": true}', None):
            with self.subTest(mark=mark):
                self.repo(mark)
                config = tempfile.mkdtemp(prefix="cfg_", dir=RUN_FOLDER)
                self.addCleanup(tracked_tree.rm_tree, config)
                real, started = subprocess.Popen, []

                class Counted(real):
                    def __init__(self, args, *rest, **kwargs):
                        started.append(args)
                        super().__init__(args, *rest, **kwargs)

                before = self.files_now(self.tree, config)
                with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}), \
                        mock.patch.object(subprocess, "Popen", Counted):
                    first = self.layout.waiting_page(self.tree)
                    again = self.layout.waiting_page(self.tree)
                self.assertEqual(len(started), 1, "want one process for two reads of one root, got %r" % (started,))
                self.assertEqual(again, first, "the second read of one root answered otherwise")
                self.assertIn("git", os.path.basename(str(started[0][0])), "the one process is not git")
                self.assertEqual(self.files_now(self.tree, config), before, "the mark read wrote a file")


class SetWaitingPage(Tree):
    """Triage makes a repo's waiting page when the repo has none (decision session-tiers). It writes
    only the "waiting-page" key, never marks the repo rolled out, and never overwrites a key already set."""
    URL = "https://claude.ai/artifact/abc123"
    OTHER = "https://claude.ai/artifact/zzz999"

    # Ids are letters, digits, `_` and `-`. A page with no id, or an id with any other character, is no link.
    BAD_LINKS = ("https://example.com/x", "", "claude.ai/artifact/abc", "https://claude.ai/artifact/",
                 "https://claude.ai/code/artifact/", "https://claude.ai/artifact/ab c",
                 "https://claude.ai/artifact/abc!", "https://claude.ai/artifact/abc\n",
                 "https://claude.ai/artifact/abcé", "https://claude.ai/artifact/abc/items",
                 "https://claude.ai/artifact/abc?x=1")
    REAL_LINKS = ("https://claude.ai/artifact/RddcgXbB6SvTrFZHPmsvFx", "https://claude.ai/artifact/waitpage1",
                  "https://claude.ai/code/artifact/example-two",
                  "https://claude.ai/code/artifact/3f2a9c1e-7b4d-4e8a-9c2b-1d5e6f7a8b9c",
                  "https://claude.ai/artifact/a_b-9")

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))
        self.extras = os.path.join(self.tree, *EXTRAS.split("/"))
        self.sub = os.path.join(self.tree, "sub")  # a folder under the repo root, the CLI's working folder
        os.makedirs(self.sub)

    def read_bytes(self):
        with open(self.extras, "rb") as handle:
            return handle.read()

    def test_no_key_writes_it_and_returns_true(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "visibility": "public"}))
        self.assertTrue(self.layout.set_waiting_page(self.tree, self.URL, "current"))
        found = json.loads(self.read_bytes())
        self.assertEqual(found["waiting-page"], self.URL)
        self.assertEqual(found["visibility"], "public")
        self.assertEqual(found["kinds"], {})

    def test_missing_extras_file_is_created_with_the_key(self):
        self.assertFalse(os.path.exists(self.extras))
        self.assertTrue(self.layout.set_waiting_page(self.tree, self.URL, "current"))
        found = json.loads(self.read_bytes())
        self.assertLessEqual(set(found), {"kinds", "waiting-page"}, found)  # no other key is written
        self.assertEqual(found["waiting-page"], self.URL)
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL)  # the file reads back
        self.assertFalse(self.layout.rolled_out(self.tree))

    def test_second_call_writes_nothing(self):
        self.assertTrue(self.layout.set_waiting_page(self.tree, self.URL, "current"))
        before = self.read_bytes()
        self.assertFalse(self.layout.set_waiting_page(self.tree, self.OTHER, "current"))
        self.assertEqual(self.read_bytes(), before)
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL)

    def test_key_already_set_returns_false_and_file_is_byte_identical(self):
        self.put(EXTRAS, '{"kinds": {}, "waiting-page": "%s"}\n' % self.URL)  # hand-formatted, never re-dumped
        before = self.read_bytes()
        self.assertFalse(self.layout.set_waiting_page(self.tree, self.OTHER, "current"))
        self.assertEqual(self.read_bytes(), before)

    def test_rolled_out_mark_is_kept(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "rolled-out": True}))
        self.assertTrue(self.layout.set_waiting_page(self.tree, self.URL, "current"))
        self.assertIs(json.loads(self.read_bytes())["rolled-out"], True)
        self.assertTrue(self.layout.rolled_out(self.tree))

    def test_a_repo_with_no_mark_is_not_marked_rolled_out(self):
        self.put(EXTRAS, json.dumps({"kinds": {}}))
        self.assertTrue(self.layout.set_waiting_page(self.tree, self.URL, "current"))
        self.assertNotIn("rolled-out", json.loads(self.read_bytes()))
        self.assertFalse(self.layout.rolled_out(self.tree))

    def test_a_url_that_is_not_an_artifact_link_is_an_error_and_writes_nothing(self):
        for bad in self.BAD_LINKS:
            with self.subTest(bad=bad):
                if os.path.exists(self.extras):
                    os.remove(self.extras)
                with self.assertRaises(self.layout.LayoutError):
                    self.layout.set_waiting_page(self.tree, bad, "current")
                self.assertFalse(os.path.exists(self.extras))

    def test_a_real_artifact_link_in_either_form_is_accepted(self):
        for url in self.REAL_LINKS:
            with self.subTest(url=url):
                if os.path.exists(self.extras):
                    os.remove(self.extras)
                self.assertTrue(self.layout.set_waiting_page(self.tree, url, "current"))
                self.assertEqual(self.layout.waiting_page(self.tree), url)

    def test_a_null_key_counts_as_unset_and_is_written(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page": None, "visibility": "public"}))
        self.assertTrue(self.layout.set_waiting_page(self.tree, self.URL, "current"))
        found = json.loads(self.read_bytes())
        self.assertEqual(found["waiting-page"], self.URL)
        self.assertEqual(found["visibility"], "public")
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL)

    def cli(self, url=None, root=None, cwd=None, account="current"):
        """The CLI, `set-waiting-page <root> <url> <label>`, run from `cwd`. The default cwd is a subfolder of the
        tree, so a run that writes into its working folder shows up there as a stray file."""
        return run([os.path.join(LINT, "layout.py"), "set-waiting-page", root or self.tree, url or self.URL, account],
                   cwd or self.sub)

    def test_set_page_has_no_default_account_label(self):
        """The account label is a required argument: a call with no label is a TypeError, and writes nothing."""
        with self.assertRaises(TypeError, msg="set_waiting_page(root, url) took no account label: the call did not raise TypeError"):
            self.layout.set_waiting_page(self.tree, self.URL)
        self.assertFalse(os.path.exists(self.extras), "set_waiting_page wrote the extras file with no account label")

    def test_cli_with_no_label_exits_2_when_no_account_resolves(self):
        """`set-waiting-page <root> <url>` with no label, and no account this session resolves (no UUID, no map, a map
        that does not name the UUID, an empty, malformed or list map, a label that is not a plain one, an email, or a
        padded label): exit 2, a line that names the label, no traceback, and no file."""
        states = (
            ("no UUID in the environment", dict(uuid=None, labels={SESSION_UUID: "outlook"})),
            ("no map in the config folder", dict()),
            ("a map that does not name the UUID", dict(labels={OTHER_UUID: "outlook"})),
            ("an empty map", dict(labels={})),
            ("a malformed map", dict(raw="{not json")),
            ("a map that is a list", dict(raw="[]")),
            ("a label that is not a string", dict(labels={SESSION_UUID: 7})),
            ("a label that is an email", dict(labels={SESSION_UUID: "someone@example.com"})),
            ("an empty label", dict(labels={SESSION_UUID: ""})),
            ("a label with a space at its end", dict(labels={SESSION_UUID: "outlook "})),
        )
        for name, session in states:
            with self.subTest(state=name):
                self.set_session(**session)
                code, out = run([os.path.join(LINT, "layout.py"), "set-waiting-page", self.tree, self.URL], self.sub)
                self.assertEqual(code, 2, "%s: the CLI exited %d with no account label, not 2: %s" % (name, code, out))
                self.assertIn("label", out, "%s: the refusal does not name the label: %s" % (name, out))
                self.assertNotIn("Traceback", out, "%s: the refusal printed a traceback: %s" % (name, out))
                self.assertFalse(os.path.exists(self.extras), "%s: the CLI wrote the extras file with no account label" % name)

    def test_cli_writes_the_key_and_exits_0(self):
        code, out = self.cli()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL)

    def test_cli_from_a_subfolder_writes_the_root_extras_and_no_other(self):
        code, out = self.cli()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL)
        self.assertFalse(os.path.exists(os.path.join(self.sub, ".claude")), "the subfolder got a .claude folder")

    def test_the_old_form_with_no_root_is_refused_and_writes_nowhere(self):
        """The old form, `set-waiting-page <url> <label>`, is refused by its page check: the label is read as the page link.
        This session's account is resolved, so no missing account is the cause, and nothing is written in the working folder."""
        self.set_session(labels={SESSION_UUID: "work"})
        code, out = run([os.path.join(LINT, "layout.py"), "set-waiting-page", self.URL, "current"], self.sub)
        self.assertEqual(code, 2, out)
        self.assertIn("artifact link", out, "the old form was not refused by its page check: %s" % out)
        self.assertEqual(os.listdir(self.sub), [], "the old form wrote into the working folder")
        self.assertFalse(os.path.exists(self.extras))

    def test_cli_second_run_exits_1_prints_the_existing_url_and_writes_nothing(self):
        code, out = self.cli()
        self.assertEqual(code, 0, out)
        before = self.read_bytes()
        code, out = self.cli(self.OTHER)
        self.assertEqual(code, 1, out)
        self.assertIn(self.URL, out)
        self.assertEqual(self.read_bytes(), before)

    def test_cli_bad_url_exits_2_without_a_traceback(self):
        for bad in ("https://example.com/x", "https://claude.ai/artifact/", "https://claude.ai/artifact/ab c"):
            with self.subTest(bad=bad):
                code, out = self.cli(bad)
                self.assertEqual(code, 2, out)
                self.assertNotIn("Traceback", out)
                self.assertFalse(os.path.exists(self.extras))

    def test_cli_exits_2_with_a_message_when_a_directory_sits_at_the_extras_path(self):
        os.makedirs(self.extras)
        code, out = self.cli()
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)
        self.assertTrue(out.strip(), "the failure printed nothing")

    def test_cli_exits_2_with_a_message_when_dot_claude_is_a_file(self):
        # makedirs fails here, before any open(): a write fault in either step is the same exit 2.
        self.put(".claude", "not a folder\n")
        code, out = self.cli()
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)
        self.assertTrue(out.strip(), "the failure printed nothing")


class Registry(Tree):
    """The artifacts registry: each claude.ai artifact a repo holds is one entry under "artifacts" in its extras file.
    An entry's claude.ai links are a list, one {account, url} per account label; a session opens the link of its own
    account. Each entry has its git export path, required. The waiting page is the
    entry whose role is "waiting-page". The old "waiting-page" key stays a fallback after it."""
    PAGE = "https://claude.ai/artifact/page01"
    OLD = "https://claude.ai/artifact/old001"
    QUEUE = "https://claude.ai/code/artifact/queue02"
    OTHER = "https://claude.ai/artifact/outlook3"

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def registry(self, entries, key=None):
        data = {"kinds": {}, "artifacts": entries}
        if key is not None:
            data["waiting-page"] = key
        self.put(EXTRAS, json.dumps(data))

    def page_entry(self, **changes):
        return dict({"id": "page01", "role": "waiting-page", "export": "waiting",
                     "links": [{"account": "work", "url": self.PAGE}]}, **changes)

    def queue_entry(self, **changes):
        return dict({"id": "queue02", "role": "queue-page", "export": "artifacts/queue02",
                     "links": [{"account": "work", "url": self.QUEUE}], "collections": ["items"]}, **changes)

    def external_entry(self, entry_id="ext001", **changes):
        """An artifact the repo holds and does not export (`export` false): a page in an account this one cannot read."""
        return dict({"id": entry_id, "role": "page", "export": False,
                     "links": [{"account": "other-account", "url": "https://claude.ai/artifact/" + entry_id}]}, **changes)

    def read_registry(self, what):
        """layout.artifacts() of the fixture repo. A refusal fails the case with its cause, never as a crash."""
        return self.call(self.layout.artifacts, self.tree, what=what)

    def call(self, fn, *args, what=None, **kwargs):
        """fn(*args) of the layout. A refusal fails the case with its cause, never as a crash."""
        try:
            return fn(*args, **kwargs)
        except self.layout.LayoutError as err:
            self.fail("%s was refused: %s" % (what or fn.__name__, err))

    def waiting(self, **kwargs):
        """layout.waiting_page(root) of the fixture repo, with the keyword `account` when given."""
        return self.call(self.layout.waiting_page, self.tree, **kwargs)

    def stored(self, entry_id):
        """The entry `entry_id` as the extras file holds it, read back from disk."""
        with open(os.path.join(self.tree, *EXTRAS.split("/")), encoding="utf-8") as handle:
            data = json.load(handle)
        return next(e for e in data["artifacts"] if e["id"] == entry_id)

    def assertTakes(self, fn, name):
        """`fn` reads the keyword `name`. Without it the call is a TypeError, so the case states the absence as a failure."""
        self.assertIn(name, inspect.signature(fn).parameters, "%s takes no %s argument" % (fn.__name__, name))

    def assertLinkShapeReads(self):
        """Control, in a repo of its own: a valid entry with links reads and its links come back as written. A registry
        that reads only the old entry-level url fails here first, with that cause."""
        tree = tempfile.mkdtemp(prefix="links_", dir=RUN_FOLDER)
        self.addCleanup(tracked_tree.rm_tree, tree)
        path = os.path.join(tree, *EXTRAS.split("/"))
        os.makedirs(os.path.dirname(path))
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"kinds": {}, "artifacts": [self.page_entry()]}, handle)
        found = self.call(self.layout.artifacts, tree, what="a valid entry with links")
        self.assertEqual(found[0].get("links"), [{"account": "work", "url": self.PAGE}], "a valid entry's links were not read back")

    def artifacts(self):
        self.assertTrue(hasattr(self.layout, "artifacts"), "layout.artifacts(root) is absent: the artifacts registry is not read")
        return self.layout.artifacts(self.tree)

    def assertReported(self, entry_id, cause):
        """layout.artifacts() refuses the registry, and its message names the entry by id."""
        self.assertLinkShapeReads()
        with self.assertRaises(self.layout.LayoutError, msg="%s was not reported" % cause) as caught:
            self.artifacts()
        self.assertIn(entry_id, str(caught.exception), "the report for %s does not name entry %s" % (cause, entry_id))

    def assertLinksRefused(self, entry, cause):
        """`entry` alone in the registry is refused, and the message names its entry and the links remedy."""
        self.registry([entry])
        with self.assertRaises(self.layout.LayoutError, msg="%s was not refused" % cause) as caught:
            self.artifacts()
        message = str(caught.exception)
        self.assertIn(entry["id"], message, "the refusal of %s does not name entry %s" % (cause, entry["id"]))
        self.assertIn("links", message, "the refusal of %s does not name links, the remedy" % cause)

    def test_artifacts_reads_each_registry_entry_in_order(self):
        self.registry([self.page_entry(), self.queue_entry()])
        found = self.read_registry("two registry entries")
        self.assertEqual([e["id"] for e in found], ["page01", "queue02"], "the registry entries were not read in order")
        self.assertEqual([e["role"] for e in found], ["waiting-page", "queue-page"], "an entry's role was not read")
        self.assertEqual([e["links"] for e in found], [[{"account": "work", "url": self.PAGE}],
                                                      [{"account": "work", "url": self.QUEUE}]],
                         "an entry's links were not read")

    def test_a_repo_with_no_extras_file_has_no_artifacts(self):
        self.assertEqual(self.artifacts(), [], "a repo with no extras file was given registry entries")

    def test_set_waiting_page_writes_the_old_key_and_keeps_the_registry(self):
        self.registry([self.queue_entry()])
        self.assertTrue(self.call(self.layout.set_waiting_page, self.tree, self.OLD, "current"), "set_waiting_page did not write the key")
        with open(os.path.join(self.tree, *EXTRAS.split("/")), encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(data.get("waiting-page"), self.OLD, "set_waiting_page did not write the old key")
        self.assertEqual(data.get("artifacts"), [self.queue_entry()], "set_waiting_page dropped the registry")

    def test_each_entry_carries_its_links_and_no_entry_level_url_or_account(self):
        self.registry([self.page_entry()])
        found = self.read_registry("an entry with links")
        self.assertEqual(found[0]["links"], [{"account": "work", "url": self.PAGE}], "the entry's links were not read as a list")
        self.assertNotIn("url", found[0], "the result still carries a url, not links")
        self.assertNotIn("account", found[0], "the result still carries an account, not links")

    def test_an_entry_with_links_for_two_accounts_reads_both_in_order(self):
        """Two account labels, one link each; the second link is in the code form of the same artifact URL shape."""
        code = "https://claude.ai/code/artifact/outlook3"
        self.registry([self.page_entry(links=[{"account": "work", "url": self.PAGE},
                                              {"account": "outlook", "url": code}])])
        found = self.read_registry("an entry with two accounts' links")
        self.assertEqual(found[0]["links"], [{"account": "work", "url": self.PAGE}, {"account": "outlook", "url": code}],
                         "the two links were not read in order, in the code form too")

    def test_links_may_be_empty(self):
        self.registry([self.queue_entry(links=[])])
        found = self.read_registry("an entry with links []")
        self.assertEqual(found[0]["links"], [], "an entry with no links was not read with links []")

    def test_an_entry_level_url_is_refused_and_names_the_entry_and_the_links_remedy(self):
        self.registry([self.page_entry(url=self.PAGE)])
        with self.assertRaises(self.layout.LayoutError, msg="an entry-level url was not refused") as caught:
            self.artifacts()
        self.assertIn("page01", str(caught.exception), "the refusal of an entry-level url does not name its entry")
        self.assertIn("links", str(caught.exception), "the refusal of an entry-level url does not give the links remedy")

    def test_an_entry_level_account_is_refused_and_names_the_entry_and_the_links_remedy(self):
        self.registry([self.page_entry(account="work")])
        with self.assertRaises(self.layout.LayoutError, msg="an entry-level account was not refused") as caught:
            self.artifacts()
        self.assertIn("page01", str(caught.exception), "the refusal of an entry-level account does not name its entry")
        self.assertIn("links", str(caught.exception), "the refusal of an entry-level account does not give the links remedy")

    def test_links_that_are_not_a_list_of_objects_are_refused_and_named(self):
        for value in ({"account": "work", "url": self.PAGE}, "work"):
            with self.subTest(links=value):
                self.assertLinksRefused(self.page_entry(links=value), "links that is not a list of objects")

    def test_a_link_url_that_is_not_an_artifact_link_with_an_id_is_refused_and_named(self):
        for url in ("https://example.com/x", "https://claude.ai/artifact/", "claude.ai/artifact/page01", ""):
            with self.subTest(url=url):
                self.assertLinksRefused(self.page_entry(links=[{"account": "work", "url": url}]), "a link url %r" % url)

    def test_a_link_url_with_text_after_its_id_is_refused_and_named(self):
        """A link is the claude.ai artifact link of one id, the same rule as set_waiting_page's ARTIFACT_URL fullmatch: no
        path after the id, no space, no `@`. The control reads the /code/artifact/ form, which stays accepted."""
        self.registry([self.page_entry(links=[{"account": "work", "url": "https://claude.ai/code/artifact/abc123"}])])
        self.assertEqual([e["id"] for e in self.read_registry("the /code/artifact/ form of a link")], ["page01"],
                         "the /code/artifact/ form of a link was refused")
        for url in ("https://claude.ai/artifact/AbC123/extra", "https://claude.ai/artifact/abc def", "https://claude.ai/artifact/abc@x"):
            with self.subTest(url=url):
                self.assertLinksRefused(self.page_entry(links=[{"account": "work", "url": url}]),
                                        "a link url %r with text after its id" % url)

    def test_a_link_account_that_is_an_email_or_empty_is_refused_and_named(self):
        for account in ("someone@example.com", ""):
            with self.subTest(account=account):
                self.assertLinksRefused(self.page_entry(links=[{"account": account, "url": self.PAGE}]),
                                        "a link account %r" % account)

    def test_a_link_with_no_account_or_no_url_is_refused_and_named(self):
        for link in ({"url": self.PAGE}, {"account": "work"}):
            with self.subTest(link=link):
                self.assertLinksRefused(self.page_entry(links=[link]), "a link missing a key: %r" % link)

    def test_two_links_for_one_account_are_refused_and_named(self):
        self.assertLinksRefused(self.page_entry(links=[{"account": "work", "url": self.PAGE},
                                                       {"account": "work", "url": self.OTHER}]),
                                "two links for one account")

    def test_an_email_as_a_link_account_is_reported_by_its_entry(self):
        self.registry([self.page_entry(links=[{"account": "someone@example.com", "url": self.PAGE}])])
        self.assertReported("page01", "an email as a link account")

    def test_a_duplicate_id_is_reported_by_its_entry(self):
        self.registry([self.page_entry(), self.queue_entry(id="page01")])
        self.assertReported("page01", "a duplicate id")

    def test_an_id_over_32_characters_is_reported_by_its_entry(self):
        long_id = "a" * 33
        self.registry([self.page_entry(id=long_id, links=[{"account": "work", "url": "https://claude.ai/artifact/" + long_id}])])
        self.assertReported(long_id, "an id of 33 characters")

    def test_an_id_of_32_characters_is_accepted(self):
        long_id = "b" * 32
        self.registry([self.page_entry(id=long_id, links=[{"account": "work", "url": "https://claude.ai/artifact/" + long_id}])])
        self.assertEqual([e["id"] for e in self.read_registry("an id of 32 characters")], [long_id],
                         "an id of 32 characters was refused")

    def test_an_entry_with_no_export_key_is_refused_and_names_export(self):
        """The git export path of each entry is required, and `false` holds it. An entry with no export key is refused,
        and the refusal names the entry."""
        for entry in (self.queue_entry(), self.page_entry()):
            entry = dict(entry)
            del entry["export"]
            with self.subTest(entry=entry["id"]):
                self.assertLinkShapeReads()
                self.registry([entry])
                with self.assertRaises(self.layout.LayoutError, msg="an entry with no export key was not refused") as caught:
                    self.artifacts()
                self.assertIn(entry["id"], str(caught.exception), "the refusal does not name entry %s" % entry["id"])
                self.assertIn("export", str(caught.exception), "the refusal does not name the missing export")

    def test_an_export_outside_the_repo_is_refused_and_names_the_entry(self):
        self.registry([self.queue_entry(export="../outside")])
        self.assertReported("queue02", "an export path outside the repo")

    def test_a_full_registry_of_nine_reads_in_order_and_the_waiting_page_stays_readable(self):
        ids = ["ext%03d" % n for n in range(1, 9)]
        self.registry([self.page_entry()] + [self.external_entry(i) for i in ids])
        found = self.read_registry("a registry of nine entries, eight with export false")
        self.assertEqual([e["id"] for e in found], ["page01"] + ids, "the nine registry entries were not read in order")
        self.assertEqual(self.waiting(), self.PAGE, "the waiting page was not read beside the export false entries")

    def test_an_export_false_entry_is_read_with_no_export_path(self):
        self.registry([self.external_entry()])
        found = self.read_registry("an entry with export false")
        self.assertEqual([e["id"] for e in found], ["ext001"], "the export false entry was not read")
        self.assertFalse(found[0].get("export"), "the export false entry was given an export path")

    def test_an_export_false_entry_still_refuses_a_bad_link_and_an_email_as_account(self):
        """Control: export false skips only the collections and the export path. The link checks still refuse."""
        for label, links in (("a link url that is not an artifact link",
                              [{"account": "other-account", "url": "https://example.com/x"}]),
                             ("an email as a link account",
                              [{"account": "someone@example.com", "url": "https://claude.ai/artifact/ext001"}])):
            with self.subTest(check=label):
                self.assertLinksRefused(self.external_entry(links=links), label)

    def test_an_export_that_is_true_or_empty_is_still_refused_and_names_its_entry(self):
        """Control: export is false or a path. True and an empty value stay refused, and the refusal names the entry."""
        self.assertLinkShapeReads()
        for value in (True, ""):
            with self.subTest(export=value):
                self.registry([self.external_entry(export=value, collections=["items"])])
                with self.assertRaises(self.layout.LayoutError, msg="export %r was not refused" % (value,)) as caught:
                    self.artifacts()
                self.assertIn("export", str(caught.exception), "the refusal of export %r does not name export" % (value,))
                self.assertIn("ext001", str(caught.exception), "the refusal of export %r does not name its entry" % (value,))

    def test_an_entry_with_its_export_but_no_collections_still_needs_collections(self):
        """Control: an entry with a path and no collections is still refused for its collections. Its export path is given,
        since the path is required, so the collections are the refusal left."""
        self.assertLinkShapeReads()
        self.registry([{"id": "ext001", "role": "page", "export": "artifacts/ext001",
                        "links": [{"account": "other-account", "url": "https://claude.ai/artifact/ext001"}]}])
        with self.assertRaises(self.layout.LayoutError, msg="an entry with no collections was not refused") as caught:
            self.artifacts()
        self.assertIn("collections", str(caught.exception), "the refusal does not name the missing collections")
        self.assertIn("ext001", str(caught.exception), "the refusal does not name its entry")

    def test_a_page_only_entry_with_empty_collections_is_read(self):
        """A page-only artifact gives `collections` []: its page and files export, and it holds no database."""
        self.registry([self.queue_entry(collections=[])])
        found = self.read_registry("a page-only entry with collections []")
        self.assertEqual([e["id"] for e in found], ["queue02"], "the page-only entry was not read")
        self.assertEqual(found[0]["collections"], [], "the page-only entry was not read with no collections")

    def test_a_waiting_page_entry_with_empty_collections_is_still_refused_and_named(self):
        """Control: the waiting page exports its six collections, so an empty list on its role is refused, not read."""
        self.registry([self.page_entry(collections=[])])
        self.assertReported("page01", "a waiting-page entry with collections []")

    def test_an_export_path_entry_keeps_its_path(self):
        """Control: an entry with a path exports to that path, as it does today."""
        self.registry([self.queue_entry(export="artifacts/custom")])
        found = self.read_registry("an entry with an export path")
        self.assertEqual(len(found), 1, "the entry with a path was not read")
        self.assertEqual(found[0]["export"], "artifacts/custom", "an entry's export path was not kept")

    def test_a_waiting_page_entry_with_export_false_is_refused_and_named(self):
        """The waiting page is always exported to the waiting-data folder, so export false on its role is refused, not held."""
        self.assertLinkShapeReads()
        self.registry([self.page_entry(export=False)])
        with self.assertRaises(self.layout.LayoutError, msg="a waiting-page entry with export false was accepted") as caught:
            self.artifacts()
        self.assertIn("page01", str(caught.exception), "the refusal of a waiting-page entry with export false does not name its entry")

    def test_the_waiting_page_is_the_waiting_page_role_entry(self):
        self.registry([self.queue_entry(), self.page_entry()])
        self.assertEqual(self.waiting(), self.PAGE, "the waiting-page role entry was not read as the page")

    def test_the_waiting_page_role_entry_beats_the_old_key(self):
        self.registry([self.page_entry()], key=self.OLD)
        self.assertEqual(self.waiting(), self.PAGE, "the old key won over the waiting-page role entry")

    def test_the_old_key_is_the_fallback_when_no_role_entry_is_set(self):
        self.registry([self.queue_entry()], key=self.OLD)
        self.assertEqual(self.waiting(), self.OLD, "the old key was not read as the fallback page")

    def test_a_queue_page_entry_is_not_the_waiting_page(self):
        self.registry([self.queue_entry()])
        self.assertEqual(self.waiting(), "unknown", "a queue-page entry was read as the waiting page")

    def test_a_page_link_that_is_not_an_artifact_link_is_an_error(self):
        self.assertLinkShapeReads()
        self.registry([self.page_entry(links=[{"account": "work", "url": "https://example.com/x"}])])
        with self.assertRaises(self.layout.LayoutError, msg="a waiting-page link that is not an artifact link was not an error"):
            self.layout.waiting_page(self.tree)

    def test_page_reads_the_link_of_the_account_asked_for(self):
        self.registry([self.page_entry(links=[{"account": "work", "url": self.PAGE},
                                              {"account": "outlook", "url": self.OTHER}])])
        self.assertTakes(self.layout.waiting_page, "account")
        self.assertEqual(self.waiting(account="outlook"), self.OTHER, "the link of the account asked for was not read")

    def test_page_without_an_account_reads_the_session_accounts_link_else_the_first(self):
        """With no account asked for, the page reads this session's own link: the one of the account its UUID maps to
        in account-labels.json. With no UUID, no map, or a map that is not usable, the first link, and no raise."""
        self.registry([self.page_entry(links=[{"account": "work", "url": self.PAGE},
                                              {"account": "outlook", "url": self.OTHER}])])
        states = (
            ("no UUID in the environment", dict(uuid=None, labels={SESSION_UUID: "outlook"}), self.PAGE),
            ("no map in the config folder", dict(), self.PAGE),
            ("a map that does not name the UUID", dict(labels={OTHER_UUID: "outlook"}), self.PAGE),
            ("a malformed map", dict(raw="{not json"), self.PAGE),
            ("a map that is a list", dict(raw="[]"), self.PAGE),
            ("the UUID mapped to the second account", dict(labels={SESSION_UUID: "outlook"}), self.OTHER),
        )
        for name, session, want in states:
            with self.subTest(state=name):
                self.set_session(**session)
                try:
                    got = self.layout.waiting_page(self.tree)
                except Exception as err:  # a raise is a failure with its cause, never an error
                    self.fail("%s: waiting_page raised %r" % (name, err))
                self.assertEqual(got, want, "%s: the page did not read the link it should" % name)

    def test_cli_with_no_label_writes_the_session_accounts_link_and_exits_0(self):
        """`set-waiting-page <root> <url>` with no label writes the link of the account this session's UUID maps to,
        and exits 0: the same write as the CLI with that label."""
        self.registry([self.page_entry(links=[])])
        self.set_session(labels={SESSION_UUID: "outlook"})
        code, out = run([os.path.join(LINT, "layout.py"), "set-waiting-page", self.tree, self.OTHER], self.tree)
        self.assertEqual(code, 0, "the CLI with no label and a mapped session did not exit 0: %s" % out)
        self.assertEqual(self.stored("page01")["links"], [{"account": "outlook", "url": self.OTHER}],
                         "the link was not written as the session's account")

    def test_cli_never_writes_a_uuid_shaped_label_into_the_extras_file(self):
        """A UUID-shaped account label never reaches the tracked extras file: not in any spelling of UUID_SPELLINGS, and
        not a label that holds a UUID (UUID_INSIDE_LABELS). set-waiting-page refuses it with exit 2 and leaves the file as
        it was: when the map names this session by one, when account-label recorded one first, and when it is given as
        the label."""
        extras = os.path.join(self.tree, *EXTRAS.split("/"))

        def page_cli(*label):
            return [os.path.join(LINT, "layout.py"), "set-waiting-page", self.tree, self.OTHER, *label]

        for label in UUID_SPELLINGS + UUID_INSIDE_LABELS:
            account_label = [os.path.join(LINT, "layout.py"), "account-label", label]
            states = (
                ("a map that names this session by a UUID-shaped label", dict(labels={SESSION_UUID: label}), None, page_cli()),
                ("account-label recorded a UUID, then set-waiting-page with no label", dict(), account_label, page_cli()),
                ("a UUID-shaped label given to set-waiting-page", dict(), None, page_cli(label)),
            )
            for name, session, prepare, command in states:
                with self.subTest(label=label, state=name):
                    self.registry([self.page_entry(links=[])])
                    self.set_session(**session)
                    if prepare is not None:
                        run(prepare, self.tree)
                    with open(extras, "rb") as handle:
                        before = handle.read()
                    code, out = run(command, self.tree)
                    self.assertEqual(code, 2, "label %r, %s: exit %d, not 2: %s" % (label, name, code, out))
                    with open(extras, "rb") as handle:
                        self.assertEqual(handle.read(), before, "label %r, %s: the tracked extras file changed" % (label, name))

    def test_page_for_an_account_with_no_link_reads_the_first_link(self):
        self.registry([self.page_entry(links=[{"account": "work", "url": self.PAGE},
                                              {"account": "outlook", "url": self.OTHER}])])
        self.assertTakes(self.layout.waiting_page, "account")
        self.assertEqual(self.waiting(account="gmail"), self.PAGE, "an account with no link did not read the first link")

    def test_page_with_no_link_at_all_is_unknown(self):
        self.registry([self.page_entry(links=[])])
        self.assertEqual(self.waiting(), "unknown", "a waiting-page entry with no link was read as a page")

    def test_is_page_url_is_true_for_any_link_of_the_waiting_entry(self):
        self.registry([self.page_entry(links=[{"account": "work", "url": self.PAGE},
                                              {"account": "outlook", "url": self.OTHER}])])
        for url in (self.PAGE, self.OTHER, self.OTHER.replace("/artifact/", "/code/artifact/")):
            with self.subTest(url=url):
                self.assertTrue(self.call(self.layout.is_waiting_page_url, self.tree, url),
                                "a link of the waiting entry is not the waiting page: %s" % url)

    def test_is_page_url_is_false_for_a_link_of_another_entry(self):
        self.registry([self.page_entry(), self.queue_entry()])
        self.assertFalse(self.call(self.layout.is_waiting_page_url, self.tree, self.QUEUE),
                         "a link of the queue entry was read as the waiting page")

    def test_set_page_adds_the_named_accounts_link_and_keeps_the_others(self):
        self.registry([self.page_entry()])
        self.assertTakes(self.layout.set_waiting_page, "account")
        self.assertTrue(self.call(self.layout.set_waiting_page, self.tree, self.OTHER, account="outlook"),
                        "a new account link on the waiting page was not written")
        stored = self.stored("page01")
        self.assertEqual(stored["links"], [{"account": "outlook", "url": self.OTHER}, {"account": "work", "url": self.PAGE}],
                         "the new account's link was not put first, ahead of the others")
        self.assertNotIn("url", stored, "set_waiting_page wrote an entry-level url")
        self.assertNotIn("account", stored, "set_waiting_page wrote an entry-level account")

    def test_the_link_set_last_is_the_page_read_with_no_account(self):
        self.registry([self.page_entry()])
        self.assertTakes(self.layout.set_waiting_page, "account")
        self.assertTrue(self.call(self.layout.set_waiting_page, self.tree, self.OTHER, account="outlook"),
                        "a new account link on the waiting page was not written")
        self.assertEqual(sorted(self.stored("page01")["links"], key=lambda link: link["account"]),
                         [{"account": "outlook", "url": self.OTHER}, {"account": "work", "url": self.PAGE}],
                         "the second account's link was not stored beside the first")
        self.assertEqual(self.waiting(), self.OTHER,
                         "with no account the page did not read the account's link that was set last")

    def test_set_page_with_the_current_label_writes_the_current_account(self):
        self.registry([self.page_entry(links=[])])
        self.assertTrue(self.call(self.layout.set_waiting_page, self.tree, self.OTHER, "current"), "the link was not written")
        self.assertEqual(self.stored("page01")["links"], [{"account": "current", "url": self.OTHER}],
                         "with no account the link was not written as the current account")

    def test_set_page_updates_only_the_named_accounts_link(self):
        self.registry([self.page_entry(links=[{"account": "work", "url": self.PAGE},
                                              {"account": "outlook", "url": self.OLD}])])
        self.assertTakes(self.layout.set_waiting_page, "account")
        self.assertTrue(self.call(self.layout.set_waiting_page, self.tree, self.OTHER, account="outlook"),
                        "the outlook link was not changed to the new artifact")
        self.assertEqual(self.stored("page01")["links"], [{"account": "work", "url": self.PAGE},
                                                          {"account": "outlook", "url": self.OTHER}],
                         "the other account's link changed, or the named one did not")

    def test_set_page_for_the_same_artifact_on_that_account_is_false_and_writes_nothing(self):
        self.registry([self.page_entry()])
        self.assertTakes(self.layout.set_waiting_page, "account")
        extras = os.path.join(self.tree, *EXTRAS.split("/"))
        with open(extras, "rb") as handle:
            before = handle.read()
        code_form = self.PAGE.replace("/artifact/", "/code/artifact/")
        self.assertFalse(self.call(self.layout.set_waiting_page, self.tree, code_form, account="work"),
                         "the same artifact on the same account was counted as a change")
        with open(extras, "rb") as handle:
            self.assertEqual(handle.read(), before, "the same artifact on the same account rewrote the extras file")

    def test_set_page_refuses_an_email_as_account_and_writes_nothing(self):
        self.registry([self.page_entry()])
        self.assertTakes(self.layout.set_waiting_page, "account")
        extras = os.path.join(self.tree, *EXTRAS.split("/"))
        with open(extras, "rb") as handle:
            before = handle.read()
        with self.assertRaises(self.layout.LayoutError, msg="an email as the account of a waiting-page link was accepted"):
            self.layout.set_waiting_page(self.tree, self.OTHER, account="someone@example.com")
        with open(extras, "rb") as handle:
            self.assertEqual(handle.read(), before, "a refused account still rewrote the extras file")


class AccountLabel(Tree):
    """`layout.py account-label <label>` records this session's account: its UUID (CLAUDE_CODE_ACCOUNT_UUID) maps to the
    label in account-labels.json under CLAUDE_CONFIG_DIR. Other entries stay; a label for the same UUID is replaced. The
    map is never written in the working folder."""

    def map_path(self):
        return os.path.join(self.config_dir, "account-labels.json")

    def snapshot(self):
        """The map's bytes, "a folder" when the map's path is a folder, or None when there is no map."""
        if os.path.isdir(self.map_path()):
            return "a folder"
        if not os.path.exists(self.map_path()):
            return None
        with open(self.map_path(), "rb") as handle:
            return handle.read()

    def read_map(self):
        with open(self.map_path(), encoding="utf-8") as handle:
            return json.load(handle)

    def verb(self, label):
        """The CLI, `account-label <label>`, run from this case's working folder."""
        return run([os.path.join(LINT, "layout.py"), "account-label", label], self.tree)

    def test_account_label_writes_this_sessions_uuid_under_its_label_and_exits_0(self):
        """Each label in PLAIN_LABELS is written under this session's UUID and exits 0. The hex-like ones are what a fix that
        refuses any hex run would wrongly refuse, the hyphenated ones what a fix that refuses any hyphen would, and
        NOT_HEX_32 what a fix that refuses any 32-character label would."""
        for label in PLAIN_LABELS:
            with self.subTest(label=label):
                self.set_session()
                code, out = self.verb(label)
                self.assertEqual(code, 0, "label %r: the CLI with a session UUID did not exit 0: %s" % (label, out))
                self.assertEqual(self.read_map(), {SESSION_UUID: label}, "label %r: the UUID was not written under its label" % label)
                self.assertFalse(os.path.exists(os.path.join(self.tree, "account-labels.json")),
                                 "label %r: the map was written in the working folder" % label)

    def test_account_label_keeps_the_other_accounts_entries(self):
        self.set_session(labels={OTHER_UUID: "outlook"})
        code, out = self.verb("work")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read_map(), {OTHER_UUID: "outlook", SESSION_UUID: "work"},
                         "the other account's entry was lost, or this session's UUID was not added beside it")

    def test_account_label_replaces_a_changed_label_for_the_same_uuid(self):
        self.set_session(labels={SESSION_UUID: "outlook"})
        code, out = self.verb("work")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read_map(), {SESSION_UUID: "work"}, "the label for this session's UUID was not replaced")

    def test_account_label_with_no_env_value_exits_2_and_writes_no_file(self):
        for name, labels in (("no map", None), ("a map that holds another account", {OTHER_UUID: "outlook"})):
            with self.subTest(state=name):
                self.set_session(uuid=None, labels=labels)
                before = self.snapshot()
                code, out = self.verb("work")
                self.assertEqual(code, 2, "%s: exit %d with no CLAUDE_CODE_ACCOUNT_UUID, not 2: %s" % (name, code, out))
                self.assertNotIn("Traceback", out, "%s: the refusal printed a traceback: %s" % (name, out))
                self.assertEqual(self.snapshot(), before, "%s: the map changed with no account UUID" % name)

    def test_account_label_refuses_an_email_or_an_invalid_label_and_writes_nothing(self):
        for label in ("someone@example.com", "", " work", "work "):
            for name, labels in (("no map", None), ("a map that holds another account", {OTHER_UUID: "outlook"})):
                with self.subTest(label=label, state=name):
                    self.set_session(labels=labels)
                    before = self.snapshot()
                    code, out = self.verb(label)
                    self.assertEqual(code, 2, "label %r, %s: exit %d, not 2: %s" % (label, name, code, out))
                    self.assertNotIn("Traceback", out, "label %r, %s: the refusal printed a traceback: %s" % (label, name, out))
                    self.assertEqual(self.snapshot(), before, "label %r, %s: the map changed" % (label, name))

    def test_account_label_refuses_a_uuid_shaped_label_and_writes_nothing(self):
        """A label that is an account UUID, in any spelling of UUID_SPELLINGS, or that holds one (UUID_INSIDE_LABELS), is
        refused. The map names an account by its label, and a UUID there would reach the tracked extras file through
        set-waiting-page with no label."""
        for label in UUID_SPELLINGS + UUID_INSIDE_LABELS:
            for name, labels in (("no map", None), ("a map that holds another account", {OTHER_UUID: "outlook"})):
                with self.subTest(label=label, state=name):
                    self.set_session(labels=labels)
                    before = self.snapshot()
                    code, out = self.verb(label)
                    self.assertEqual(code, 2, "label %r, %s: exit %d, not 2: %s" % (label, name, code, out))
                    self.assertNotIn("Traceback", out, "label %r, %s: the refusal printed a traceback: %s" % (label, name, out))
                    self.assertEqual(self.snapshot(), before, "label %r, %s: the map changed" % (label, name))

    def test_account_label_refuses_an_unusable_map_and_leaves_the_config_folder_as_it_was(self):
        """A map that is no JSON object (bad JSON, a list, or a folder where the map should be) is refused: exit 2, no
        traceback, and the config folder is left as it was, so no other account's entry and no temporary file is lost."""
        states = (
            ("a malformed map", dict(raw="{not json"), False),
            ("a map that is a list", dict(raw="[]"), False),
            ("a folder where the map should be", dict(), True),
        )
        for name, session, folder in states:
            with self.subTest(state=name):
                self.set_session(**session)
                if folder:
                    os.makedirs(self.map_path())
                before = (self.snapshot(), sorted(os.listdir(self.config_dir)))
                code, out = self.verb("work")
                self.assertEqual(code, 2, "%s: exit %d, not 2: %s" % (name, code, out))
                self.assertNotIn("Traceback", out, "%s: the refusal printed a traceback: %s" % (name, out))
                self.assertEqual((self.snapshot(), sorted(os.listdir(self.config_dir))), before,
                                 "%s: the config folder changed" % name)


class WaitingPageBranding(Tree):
    """A repo states its waiting page's colour and icon in its own extras file (roadmap step c132)."""

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def keys(self, **keys):
        self.put(EXTRAS, json.dumps(dict({"kinds": {}}, **keys)))

    def test_no_extras_file_or_no_key_is_none(self):
        self.assertIsNone(self.layout.waiting_page_colour(self.tree))
        self.assertIsNone(self.layout.waiting_page_icon(self.tree))
        self.keys()
        self.assertIsNone(self.layout.waiting_page_colour(self.tree))
        self.assertIsNone(self.layout.waiting_page_icon(self.tree))

    def test_colour_reads_lowercased(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, self.layout.WAITING_PAGE_COLOUR: "#A82830"}))
        self.assertEqual(self.layout.waiting_page_colour(self.tree), "#a82830")

    def test_a_colour_that_is_not_rrggbb_is_an_error(self):
        for bad in ("red", "#abc", "#12345g", "a82830", 5, ["#a82830"], "#a82830 "):
            with self.subTest(bad=bad):
                self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page-colour": bad}))
                with self.assertRaises(self.layout.LayoutError):
                    self.layout.waiting_page_colour(self.tree)

    def test_icon_reads_its_path(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, self.layout.WAITING_PAGE_ICON: "assets/icon.svg"}))
        self.assertEqual(self.layout.waiting_page_icon(self.tree), "assets/icon.svg")

    def test_an_icon_outside_the_repo_or_not_a_path_is_an_error(self):
        for bad in ("../icon.svg", "/etc/icon.svg", "a/../../icon.png", "C:/icon.png", "", 3, " icon.svg"):
            with self.subTest(bad=bad):
                self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page-icon": bad}))
                with self.assertRaises(self.layout.LayoutError):
                    self.layout.waiting_page_icon(self.tree)


class PageWriterKey(Tree):
    """A repo's extras file names the session id of its waiting page's writer ("page-writer"). The Stop
    check reads it when the transcript holds no meta/page read (report_guard.py question_problem)."""
    SESSION = "session_013NEJL1nAsHBKJTpeHV1sJN"

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def test_the_key_reads_its_session_id(self):
        # Catches: the "page-writer" key not read, or read as another value.
        self.put(EXTRAS, json.dumps({"kinds": {}, "page-writer": self.SESSION}))
        self.assertTrue(os.path.isfile(os.path.join(self.tree, *EXTRAS.split("/"))), "scope: the checkout holds the extras file")
        self.assertEqual(self.layout.page_writer_key(self.tree), self.SESSION)

    def test_no_extras_file_or_no_key_is_none(self):
        # Catches: a repo with no writer key read as having a writer, with or without an extras file.
        self.assertIsNone(self.layout.page_writer_key(self.tree), "a repo with no extras file has a writer")
        self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page": "https://claude.ai/artifact/abc123"}))
        self.assertTrue(os.path.isfile(os.path.join(self.tree, *EXTRAS.split("/"))), "scope: the checkout holds the extras file")
        self.assertIsNone(self.layout.page_writer_key(self.tree), "a repo with no writer key has a writer")

    def test_null_empty_or_not_a_string_is_none(self):
        # Catches: a key holding no session id read as a writer id, so a send to any id would pass the Stop check.
        for bad in (None, "", 5, ["session_013NEJL1nAsHBKJTpeHV1sJN"], {"id": "session_013NEJL1nAsHBKJTpeHV1sJN"},
                    "null", "NULL"):
            with self.subTest(bad=bad):
                self.put(EXTRAS, json.dumps({"kinds": {}, "page-writer": bad}))
                self.assertIsNone(self.layout.page_writer_key(self.tree), "a key that holds no session id has a writer")

    def test_whitespace_only_key_is_none(self):
        # Catches: a key of spaces, tabs or newlines read as a writer id, so a send that names no session passes the Stop check.
        for blank in ("   ", "\t", " \n "):
            with self.subTest(blank=blank):
                self.put(EXTRAS, json.dumps({"kinds": {}, "page-writer": blank}))
                self.assertTrue(os.path.isfile(os.path.join(self.tree, *EXTRAS.split("/"))), "scope: the checkout holds the extras file")
                self.assertIsNone(self.layout.page_writer_key(self.tree), "a whitespace-only key has a writer")

    def test_padded_key_is_none(self):
        # Catches: a session id with spaces or a newline around it read untrimmed, so no send to the real id matches it.
        for padded in (" " + self.SESSION + " ", self.SESSION + "\n", "\t" + self.SESSION):
            with self.subTest(padded=padded):
                self.put(EXTRAS, json.dumps({"kinds": {}, "page-writer": padded}))
                self.assertTrue(os.path.isfile(os.path.join(self.tree, *EXTRAS.split("/"))), "scope: the checkout holds the extras file")
                self.assertIsNone(self.layout.page_writer_key(self.tree), "a padded key has a writer")

    def test_send_alias_key_is_none(self):
        # Catches: "parent" and "@parent", the send aliases, read as a session id, so a send to the alias names a writer.
        for alias in ("parent", "@parent"):
            with self.subTest(alias=alias):
                self.put(EXTRAS, json.dumps({"kinds": {}, "page-writer": alias}))
                self.assertTrue(os.path.isfile(os.path.join(self.tree, *EXTRAS.split("/"))), "scope: the checkout holds the extras file")
                self.assertIsNone(self.layout.page_writer_key(self.tree), "a send alias has a writer")

    def test_a_normal_session_id_still_reads(self):
        # Catches: the blank, padded and alias rules refusing a normal session id, so a real writer is lost.
        for sid in ("session_01ABC", self.SESSION):
            with self.subTest(sid=sid):
                self.put(EXTRAS, json.dumps({"kinds": {}, "page-writer": sid}))
                self.assertEqual(self.layout.page_writer_key(self.tree), sid)

    def test_na_strings_are_none(self):
        # Catches: the page writer set to N/A read as a session id, so the Stop check names a session "none" that
        # does not exist.
        for na in ("none", "None", "N/A", "n/a"):
            with self.subTest(na=na):
                self.put(EXTRAS, json.dumps({"kinds": {}, "page-writer": na}))
                self.assertTrue(os.path.isfile(os.path.join(self.tree, *EXTRAS.split("/"))), "scope: the checkout holds the extras file")
                self.assertIsNone(self.layout.page_writer_key(self.tree), "the page writer %r is N/A, not a session id" % na)

    def test_a_session_id_with_none_in_it_still_reads(self):
        # Catches: a substring match on "none" that drops a real session id containing those letters.
        for sid in ("session_none1ABC", "session_013NoneXYZ"):
            with self.subTest(sid=sid):
                self.put(EXTRAS, json.dumps({"kinds": {}, "page-writer": sid}))
                self.assertEqual(self.layout.page_writer_key(self.tree), sid)


class RolledOutMark(Tree):
    """An extras file alone is not the mark: "rolled-out": true is (waiting page item 29 (a), the rolled-out mark is its own key).
    Keys that are not about folder placement read whenever the file exists."""
    URL = "https://claude.ai/artifact/abc123"

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def test_extras_file_with_a_key_and_no_mark_is_not_rolled_out(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "waiting-page": self.URL}))
        self.assertFalse(self.layout.rolled_out(self.tree))
        self.assertEqual(self.layout.path(self.tree, "decisions"), "decisions")
        self.assertEqual(self.layout.waiting_page(self.tree), self.URL)

    def test_no_mark_extra_kinds_are_not_read(self):
        self.put(EXTRAS, json.dumps({"kinds": {"records": {"path": "records"}}}))
        self.assertNotIn("records", self.layout.kinds(self.tree))

    def test_mark_true_is_rolled_out(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "rolled-out": True}))
        self.assertTrue(self.layout.rolled_out(self.tree))
        self.assertEqual(self.layout.path(self.tree, "decisions"), "docs/decisions")

    def test_mark_false_or_not_true_is_not_rolled_out(self):
        for mark in (False, "true", 1):
            self.put(EXTRAS, json.dumps({"kinds": {}, "rolled-out": mark}))
            self.assertFalse(self.layout.rolled_out(self.tree), mark)

    def test_other_keys_read_without_the_mark(self):
        self.put(EXTRAS, json.dumps({"kinds": {}, "kind": "ios", "visibility": "private"}))
        self.assertIsNotNone(self.layout.devices(self.tree))
        self.assertEqual(self.layout.caution(self.tree)["level"], "private-solo")

    def test_the_layout_repo_itself_is_marked(self):
        self.assertTrue(self.layout.rolled_out(REPO))


class RepoKindAndCaution(Tree):
    """A repo names its app kind and its caution level in its extras file. Devices come from the kind,
    caution from the level, and the level defaults by visibility (steps c113 and c115)."""
    BYPASS = ("ignore", "bypass", "skip", "disregard", "override", "waive", "turn off", "disable", "no need to")
    UNREAD = ("unread", "not read", "could not be read", "unknown")  # a fact that says visibility was not read

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def extras(self, **keys):
        self.put(EXTRAS, json.dumps(dict({"kinds": {}}, **keys)))

    def cmd(self, verb):
        return run([os.path.join(LINT, "layout.py"), verb, self.tree], self.tree)

    def caution_for(self, **keys):
        self.extras(**keys)
        return self.layout.caution(self.tree)

    def test_a_repo_with_no_extras_file_is_unknown_not_an_error(self):
        self.assertEqual(self.layout.caution(self.tree)["level"], "unknown")
        self.assertIsNone(self.layout.devices(self.tree))
        rc, out = self.cmd("caution")
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.splitlines()[0], UNKNOWN_LINE)
        self.assertEqual(self.cmd("devices"), (0, "unknown\n"))

    def test_unset_or_unreadable_visibility_resolves_to_unknown_never_public(self):
        for keys in ({}, {"visibility": None}, {"visibility": 3}, {"visibility": ["private"]},
                     {"visibility": "default"}, {"visibility": "secret-ish"}):
            with self.subTest(keys=keys):
                self.assertEqual(self.caution_for(**keys)["level"], "unknown")

    def test_public_visibility_resolves_to_public(self):
        self.assertEqual(self.caution_for(visibility="public")["level"], "public")

    def test_the_command_for_unknown_prints_its_line_then_only_fact_and_act_lines(self):
        self.extras()
        rc, out = self.cmd("caution")
        self.assertEqual(rc, 0, out)
        lines = out.splitlines()
        self.assertEqual(lines[0], UNKNOWN_LINE)
        rest = lines[1:]
        for line in rest:
            self.assertTrue(line.startswith(("fact: ", "act: ")), line)
        self.assertTrue(any(line.startswith("fact: ") for line in rest), out)
        self.assertTrue(any(line.startswith("act: ") for line in rest), out)

    def test_the_unknown_level_keeps_every_act_of_the_public_level(self):
        unknown = self.caution_for()
        self.assertEqual(unknown["level"], "unknown")
        public = self.caution_for(visibility="public")
        self.assertEqual(public["level"], "public")
        for act in public["acts"]:
            with self.subTest(act=act):
                self.assertIn(act, unknown["acts"])

    def test_the_unknown_level_has_a_fact_that_visibility_is_unread(self):
        unknown = self.caution_for()
        self.assertEqual(unknown["level"], "unknown")
        said = [f for f in unknown["facts"] if "visibility" in f.lower()]
        self.assertTrue(said, unknown["facts"])
        self.assertTrue(any(word in said[0].lower() for word in self.UNREAD), said)

    def test_private_visibility_resolves_to_private_solo(self):
        self.extras(visibility="private")
        self.assertEqual(self.layout.caution(self.tree)["level"], "private-solo")
        self.assertIn("private-solo", self.cmd("caution")[1])

    def test_a_named_caution_beats_visibility_and_a_bad_name_is_an_error(self):
        self.extras(visibility="private", caution="public")
        self.assertEqual(self.layout.caution(self.tree)["level"], "public")
        self.extras(caution="reckless")
        with self.assertRaises(self.layout.LayoutError):
            self.layout.caution(self.tree)

    def test_each_kind_has_its_default_device_order(self):
        self.extras(kind="ios")
        got = [d["id"] for d in self.layout.devices(self.tree)]
        self.assertEqual(got, ["iphone-duo-folded", "iphone-duo-unfolded", "iphone-regular"])
        self.extras(kind="web")
        got = [d["id"] for d in self.layout.devices(self.tree)]
        self.assertEqual(got, ["phone-width", "desktop-width"])
        self.assertEqual(self.cmd("devices")[1].splitlines()[0].split(":")[0], "phone-width")
        self.extras(kind="excel")
        self.assertIn("excel", self.layout.layout()["app-kinds"], "no excel kind in the layout")  # scope: the layout
        got = [d["id"] for d in self.layout.devices(self.tree)]
        self.assertEqual(got, ["screen-2560x1440", "screen-1920x1080"])
        rc, out = self.cmd("devices")
        self.assertEqual(rc, 0, out)
        lines = out.splitlines()
        self.assertEqual(len(lines), 2, out)
        for line, device, size in zip(lines, ("screen-2560x1440", "screen-1920x1080"), ("2560x1440", "1920x1080")):
            self.assertTrue(line.startswith(device + ":"), line)
            self.assertIn("size %s (" % size, line, line)  # the size field, not the id or name that also hold the digits
            self.assertIn("excel-on-windows", line, line)

    def test_a_repo_lists_devices_only_where_it_differs(self):
        self.extras(kind="ios", devices=["iphone-regular"])
        self.assertEqual([d["id"] for d in self.layout.devices(self.tree)], ["iphone-regular"])
        self.extras(kind="ios", devices=["no-such-device"])
        with self.assertRaises(self.layout.LayoutError):
            self.layout.devices(self.tree)
        self.extras(kind="toaster")
        with self.assertRaises(self.layout.LayoutError):
            self.layout.devices(self.tree)

    def test_no_device_carries_a_size_without_a_written_source(self):
        for name, device in self.layout.layout()["devices"].items():
            with self.subTest(device=name):
                size = device.get("size")
                self.assertTrue(size is None or (isinstance(size, dict) and size.get("source")), device)

    def test_every_level_holds_facts_and_acts_and_no_bypass_phrase(self):
        for keys, level in (({"caution": "public"}, "public"), ({"caution": "private-solo"}, "private-solo"),
                            ({}, "unknown")):
            with self.subTest(keys=keys):
                found = self.caution_for(**keys)
                self.assertEqual(found["level"], level)
                self.assertTrue(found["facts"] and found["acts"])
                text = " ".join(found["facts"] + found["acts"]).lower()
                for phrase in self.BYPASS:
                    self.assertNotIn(phrase, text)

    def test_private_solo_states_the_owners_own_logins_and_the_real_limits(self):
        self.extras(caution="private-solo")
        found = self.layout.caution(self.tree)
        text = " ".join(found["acts"] + found["facts"]).lower()
        self.assertIn("log in", text)
        self.assertIn("tool", text)
        self.assertIn("secret", text)
        self.assertIn("leaves the machine", text)

    def test_every_level_carries_the_one_privacy_stance_line(self):
        """Decision public-paths-no-scrub: each level prints the stance, from its one home, and no slot is left unread."""
        line = self.layout.privacy_stance()
        for word in ("tokens", "keys", "passwords", "certificates", "private repo names", "paths", "lessons"):
            self.assertIn(word, line)
        for keys in ({"caution": "public"}, {"caution": "private-solo"}, {}):
            with self.subTest(keys=keys):
                acts = self.caution_for(**keys)["acts"]
                self.assertEqual(acts.count(line), 1, acts)
                self.assertNotIn("{", " ".join(acts))

    def test_no_level_tells_a_session_to_keep_all_personal_data_out(self):
        """The incident of Dec 24, 2026: the public level said to keep "personal data" out and named only two exceptions."""
        for keys in ({"caution": "public"}, {}):
            for act in self.caution_for(**keys)["acts"]:
                self.assertNotRegex(act.lower(), r"keep [^.]*personal data")

    def test_the_layout_repo_names_its_own_caution(self):
        found = self.layout.caution(REPO)
        self.assertIn(found["level"], ("public", "private-solo"))


class CautionCap(Tree):
    """`layout.py caution` fits its level's facts and acts to the stdout cap (hooks/hook_text.py fit), under the cap of
    the fixture tree's limits file (testing/capped_tree.py). The fixture tree holds sibling copies of lint/ and hooks/, so
    layout's route to hooks/ is the repo's own. Control: a level of three facts prints whole under the same cap."""

    def setUp(self):
        super().setUp()
        self.fixture = capped_tree.make_tree(RUN_FOLDER, [capped_tree.stdout_row(CAUTION_CAP)], self.addCleanup)
        capped_tree.install(self.fixture, self.addCleanup)
        with open(os.path.join(self.fixture, "lint", "layout.json"), encoding="utf-8") as handle:
            self.layout_data = json.load(handle)
        self.put(EXTRAS, json.dumps({"kinds": {}, "visibility": "private"}))  # the private visibility names the private-solo level
        self.loads = 0

    def acts(self):
        """The private-solo acts as they print: the stance slot reads as the stance line."""
        return [self.layout_data["privacy-stance"] if act == "{privacy-stance}" else act
                for act in self.layout_data["cautions"]["private-solo"]["acts"]]

    def describe(self, facts):
        """The text `layout.py caution` prints for this tree's repo, with the private-solo level holding `facts`."""
        data = copy.deepcopy(self.layout_data)
        data["cautions"]["private-solo"]["facts"] = facts
        with open(os.path.join(self.fixture, "lint", "layout.json"), "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        self.loads += 1  # a fresh module each time, so no read is memoised from the last layout file
        module = capped_tree.load(self.fixture, "lint/layout.py", "layout_capped_%d" % self.loads)
        return module.describe_caution(self.tree)

    def test_many_facts_are_cut_to_the_cap_and_the_text_ends_with_the_more_line(self):
        facts = ["fixture fact %03d: %s" % (number, "y" * 110) for number in range(40)]
        self.assertGreater(sum(len(fact) for fact in facts), CAUTION_CAP,
                           "scope: the fixture facts alone are under the cap, so no cut is due")
        out = self.describe(facts)
        lines = out.splitlines()
        total = len(facts) + len(self.acts())
        self.assertLessEqual(len(out), CAUTION_CAP,
                             "layout.py caution prints %d characters, over the stdout cap of %d" % (len(out), CAUTION_CAP))
        self.assertEqual(lines[0], "caution: private-solo", "the level's head line is not first")
        kept = [line[len("fact: "):] for line in lines if line.startswith("fact: ")]
        self.assertTrue(kept, "layout.py caution prints no fact at all")
        self.assertEqual(kept, facts[:len(kept)], "the kept facts are not the first facts, in order")
        self.assertLess(len(kept), len(facts), "the cap left out no fact")
        # The cut list ends with its total: "showing K of N" says how many facts and acts show, and of how many.
        found = re.search(r"^showing (\d+) of (\d+)", lines[-1])
        self.assertIsNotNone(found, "the text does not end with the showing line: %r" % lines[-1])
        kept_items = sum(1 for line in lines if line.startswith(("fact: ", "act: ")))
        self.assertEqual(kept_items, int(found.group(1)), "the showing line does not count the facts and acts kept")
        self.assertEqual(int(found.group(2)), total, "the showing line does not give the total of facts and acts")

    def test_three_facts_print_whole_under_the_same_cap(self):
        facts = ["short fact %d" % number for number in range(3)]
        whole = "\n".join(["caution: private-solo"] + ["fact: " + fact for fact in facts]
                          + ["act: " + act for act in self.acts()])
        self.assertLess(len(whole), CAUTION_CAP, "scope: three fixture facts with the level's acts are not under the cap")
        self.assertEqual(self.describe(facts), whole,
                         "control: a three-fact caution level does not print whole under the cap")


class Readers(Tree):
    """Each reader finds the records of a fixture repo under docs/, and of one at the legacy root."""

    def slug_tree(self):
        """A copy of the slug check with the layout, run from its own tree as in CI."""
        tracked_tree.copy_tracked(self.tree, "lint", "hooks")  # the check's imports, whatever they become
        for name in ("check_record_slugs.py", "layout.py", "layout.json"):  # the files under test, from LINT
            shutil.copyfile(os.path.join(LINT, name), os.path.join(self.tree, "lint", name))
        return [os.path.join(self.tree, "lint", "check_record_slugs.py")]

    def test_record_slugs_judges_docs_records_in_a_rolled_out_repo(self):
        cmd = self.slug_tree()
        self.roll_out()
        rc, out = run(cmd + ["docs/decisions/" + LONG, "docs/debts/" + LONG, "decisions/" + LONG], self.tree)
        self.assertEqual(rc, 1, out)
        self.assertIn("docs/decisions/" + LONG, out)
        self.assertIn("docs/debts/" + LONG, out)
        self.assertNotIn(" decisions/" + LONG, out)

    def test_record_slugs_judges_an_extra_record_kind(self):
        cmd = self.slug_tree()
        self.roll_out({"records": {"path": "records", "record": True}})
        rc, out = run(cmd + ["records/" + LONG], self.tree)
        self.assertEqual(rc, 1, out)
        self.assertIn("records/" + LONG, out)

    def test_record_slugs_keeps_the_root_folders_before_roll_out(self):
        cmd = self.slug_tree()
        rc, out = run(cmd + ["decisions/" + LONG, "docs/decisions/" + LONG], self.tree)
        self.assertEqual(rc, 1, out)
        self.assertIn(" decisions/" + LONG, out)
        self.assertNotIn("docs/decisions/" + LONG, out)

    def test_ruling_kind_judges_docs_decisions_by_default(self):
        self.roll_out()
        self.put("docs/decisions/no-kind.md", "A ruling with no kind line.\n")
        rc, out = run([os.path.join(LINT, "check_ruling_kind.py"), "--root", self.tree, "docs/decisions/no-kind.md"], self.tree)
        self.assertEqual(rc, 1, out)
        self.assertIn("docs/decisions/no-kind.md", out)

    def test_records_page_lists_docs_records_and_an_extra_kind(self):
        self.roll_out({"records": {"path": "records", "listed": True}})
        self.put("CLAUDE.md", "# Rules\n\nCite by id.<!-- rule:cite-by-id -->\n")
        self.put("docs/decisions/one-ruling.md", "# One ruling\n\nKind: process\nHome: CLAUDE.md\n\n## The ruling\n\nRecords live under docs.\n")
        self.put("docs/debts/one-debt.md", "# One debt\n\n**What.** A gap.\n")
        self.put("docs/debts/notes.md", "- a note, never a row\n")
        self.put("records/ops-log.md", "# The ops log\n")
        self.put("decisions/stray.md", "# Stray\n")
        rc, out = run([os.path.join(LINT, "hook_catalog.py"), "--root", self.tree, "--records-only"], self.tree)
        self.assertEqual(rc, 0, out)
        with open(os.path.join(self.tree, "docs", "records.md"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("[`docs/decisions/one-ruling.md`](../docs/decisions/one-ruling.md)", page)
        self.assertIn("[`docs/debts/one-debt.md`]", page)
        self.assertIn("## Records", page)
        self.assertIn("[`records/ops-log.md`]", page)
        self.assertNotIn("notes.md", page)
        self.assertNotIn("stray", page)
        self.assertIn("`docs/decisions/`, `docs/debts/`, `docs/plans/` and `records/`", page)

    def test_records_page_keeps_the_root_folders_before_roll_out(self):
        self.put("docs/decisions/D001-heading.md", "## D1 Not this page's shape\n")
        self.put("decisions/one-ruling.md", "# One ruling\n\nKind: process\nHome: x\n\n## The ruling\n\nRoot records.\n")
        rc, out = run([os.path.join(LINT, "hook_catalog.py"), "--root", self.tree, "--records-only"], self.tree)
        self.assertEqual(rc, 0, out)
        with open(os.path.join(self.tree, "docs", "records.md"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("[`decisions/one-ruling.md`]", page)
        self.assertNotIn("D001", page)

    def ste_dir(self):
        ste = load("ste_lint_under_test", os.path.join(LINT, "ste_lint.py"))
        old = os.getcwd()
        os.chdir(self.tree)
        try:
            return ste.find_decisions_dir(dict(ste.DEFAULT_CONFIG))
        finally:
            os.chdir(old)

    def test_ste_lint_finds_docs_decisions(self):
        self.put("docs/decisions/x.md")
        self.assertEqual(self.ste_dir(), "docs/decisions")

    def test_ste_lint_finds_root_decisions_before_roll_out(self):
        # The incident: a default of docs/decisions missed this repo's own decisions/ folder.
        self.put("decisions/x.md")
        self.assertEqual(self.ste_dir(), "decisions")

    def test_ste_lint_and_records_page_are_red_on_a_broken_extras_file(self):
        self.put(EXTRAS, "{not json")
        self.put("a.md", "# A\n")
        rc, out = run([os.path.join(LINT, "ste_lint.py"), "a.md"], self.tree)
        self.assertEqual(rc, 2, out)
        self.assertIn("cannot read the layout", out)
        self.assertNotIn("Traceback", out)
        rc, out = run([os.path.join(LINT, "hook_catalog.py"), "--root", self.tree, "--records-only"], self.tree)
        self.assertEqual(rc, 2, out)
        self.assertNotIn("Traceback", out)

    def test_guard_reads_record_folders_from_the_layout_text(self):
        guard = load("guard_under_test", os.path.join(REPO, "hooks", "guard.py"))
        with open(os.path.join(LINT, "layout.json"), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(guard.record_folders(json.dumps(data)), ["docs/decisions", "decisions", "docs/debts", "debts"])
        data.pop("legacy")
        self.assertEqual(guard.record_folders(json.dumps(data)), ["docs/decisions", "docs/debts"])
        with self.assertRaises(ValueError):
            guard.record_folders("not a layout")


class ConstantCheck(Tree):
    """lint/check_layout.py over a copy of the repo's readers, with one mutant at a time."""

    def setUp(self):
        super().setUp()
        tracked_tree.copy_tracked(self.tree, "lint", "actions")  # the lint readers, the actions and the stamp examples
        os.makedirs(os.path.join(self.tree, "hooks"))  # the check parses hooks/ text and imports none of it
        shutil.copyfile(os.path.join(REPO, "hooks", "guard.py"), os.path.join(self.tree, "hooks", "guard.py"))
        shutil.copyfile(os.path.join(REPO, "hooks", "guard_cite.py"), os.path.join(self.tree, "hooks", "guard_cite.py"))  # RECORD_LAYOUT_FILE
        shutil.copyfile(os.path.join(REPO, "hooks", "git_reads.py"), os.path.join(self.tree, "hooks", "git_reads.py"))
        shutil.copyfile(os.path.join(REPO, "hooks", "utf8_streams.py"), os.path.join(self.tree, "hooks", "utf8_streams.py"))  # check_layout.py switches its streams through it
        for name in ("layout.py", "layout.json", "check_layout.py"):  # the files under test, from LINT
            shutil.copyfile(os.path.join(LINT, name), os.path.join(self.tree, "lint", name))

    def check(self):
        return run([os.path.join(LINT, "check_layout.py"), "--root", self.tree], self.tree)

    def edit(self, rel, old, new):
        path = os.path.join(self.tree, *rel.split("/"))
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(text.count(old), 1, "%s: %r" % (rel, old))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(old, new))

    def append(self, rel, line):
        with open(os.path.join(self.tree, *rel.split("/")), "a", encoding="utf-8", newline="\n") as f:
            f.write("\n" + line + "\n")

    def assert_red(self, needle):
        rc, out = self.check()
        self.assertEqual(rc, 1, out)
        self.assertIn(needle, out)

    def test_the_repo_agrees(self):
        rc, out = self.check()
        self.assertEqual((rc, out), (0, ""))

    def bare(self, cwd, script=None):
        """The tree's own check_layout.py with no --root: its root is the tree it sits in."""
        return run([script or os.path.join(self.tree, "lint", "check_layout.py")], cwd)

    def elsewhere(self, name):
        """A new folder in the run folder, beside the tree and outside it."""
        folder = os.path.join(RUN_FOLDER, name)
        os.makedirs(folder)
        self.addCleanup(tracked_tree.rm_tree, folder)
        return folder

    def test_a_sibling_folder_that_shares_the_checkouts_name_is_outside_it(self):
        sibling = self.elsewhere(os.path.basename(self.tree) + "-old")  # a prefix match would take it for the checkout
        self.assertEqual(self.bare(self.tree), (0, ""))  # the tree is a claude-settings one, so the sibling alone is refused
        assert_refused(self, *self.bare(sibling))

    def test_a_subfolder_of_the_checkout_is_inside_it(self):
        self.assertEqual(self.bare(os.path.join(self.tree, "lint")), (0, ""))

    def test_root_given_runs_from_any_folder(self):
        self.assertEqual(run([os.path.join(LINT, "check_layout.py"), "--root", self.tree], self.elsewhere("any-folder")), (0, ""))

    def test_a_checkout_run_through_a_symlink_is_inside_itself(self):
        link = os.path.join(self.elsewhere("link-holder"), "checkout")
        try:
            os.symlink(self.tree, link, target_is_directory=True)
        except (OSError, NotImplementedError) as err:
            self.skipTest("no symlinks here: %s" % err)
        # the script path keeps the link, the folder the process runs in is the resolved one
        self.assertEqual(self.bare(link, os.path.join(link, "lint", "check_layout.py")), (0, ""))

    def test_a_record_path_literal_in_any_reader_is_red(self):
        for rel in ("lint/check_record_slugs.py", "lint/check_ruling_kind.py", "lint/check_skill_model_rows.py",
                    "lint/hook_catalog.py", "lint/ste_lint.py", "hooks/guard.py"):
            for literal in ('"decisions/"', '"docs/decisions"', '"./debts/x.md"', '"debts/notes.md"', '"plans/"',
                            'os.path.join(ROOT, "decisions", "x.md")', 'ROOT + "/decisions/x.md"',
                            '"x/decisions/a.md"', 'pathlib.Path(ROOT) / "decisions"'):
                with self.subTest(reader=rel, literal=literal):
                    self.setUp()
                    self.append(rel, "MUTANT = %s" % literal)
                    self.assert_red("%s:" % rel)

    def test_a_new_reader_in_any_scanned_folder_is_red(self):
        for folder in ("lint", "hooks", "merge", "janitor"):
            with self.subTest(folder=folder):
                self.setUp()
                self.put(folder + "/new_reader.py", 'FOLDER = "decisions/"\n')
                self.assert_red(folder + "/new_reader.py:")

    def test_a_test_file_is_not_a_reader(self):
        self.put("lint/test_new.py", 'FIXTURE = "decisions/x.md"\n')
        rc, out = self.check()
        self.assertEqual((rc, out), (0, ""))

    def test_a_word_in_a_shell_message_stays_green(self):
        self.append("actions/ruling-kind/check.sh", 'echo "ruling-kind: no decisions here"')
        rc, out = self.check()
        self.assertEqual((rc, out), (0, ""))

    def test_a_kind_name_a_docstring_and_a_comment_stay_green(self):
        self.append("lint/hook_catalog.py", 'KIND_NAME = "decisions"  # decisions/ in a comment')
        self.append("lint/hook_catalog.py", 'def f():\n    """Reads decisions/x.md."""')
        rc, out = self.check()
        self.assertEqual((rc, out), (0, ""))

    def test_guard_literal_that_drifts_is_red(self):
        self.edit("hooks/guard_cite.py", 'RECORD_LAYOUT_FILE = os.path.join("lint", "layout.json")',
                  'RECORD_LAYOUT_FILE = os.path.join("lint", "check_record_slugs.py")')
        self.assert_red("RECORD_LAYOUT_FILE")

    def test_extras_literal_that_drifts_from_the_layout_is_red(self):
        # hooks/git_reads.py repeats the layout's "extras" path so a lane reads one file; the check pins it like RECORD_LAYOUT_FILE.
        self.edit("hooks/git_reads.py", 'LAYOUT_EXTRAS = (".claude", "layout-extras.json")',
                  'LAYOUT_EXTRAS = (".claude", "extras.json")')
        self.assert_red("LAYOUT_EXTRAS")

    def test_action_default_that_names_a_folder_is_red(self):
        self.edit("actions/ruling-kind/action.yml", 'default: ""', "default: decisions")
        self.assert_red("records-dir")
        self.setUp()
        self.edit("actions/ste-lint/action.yml", '    default: ""\nruns:', '    default: "docs/decisions"\nruns:')
        self.assert_red("decisions-dir")

    def test_action_script_that_names_a_folder_is_red(self):
        self.edit("actions/ruling-kind/check.sh", '"${RECORDS_DIR-}"', '"${RECORDS_DIR-decisions}"')
        self.assert_red("check.sh")

    def test_a_todo_path_literal_in_a_reader_is_red(self):
        for literal in ('"docs/todo.md"', '"specs/todo.md"'):
            with self.subTest(literal=literal):
                self.setUp()
                self.append("lint/hook_catalog.py", "MUTANT = %s" % literal)
                self.assert_red("lint/hook_catalog.py:")

    def test_a_repo_entry_for_an_unknown_kind_or_outside_the_repo_is_red(self):
        for entry in ({"no-such-kind": "x.md"}, {"todo": "../x.md"}, {"todo": 7}):
            with self.subTest(entry=entry):
                self.setUp()
                path = os.path.join(self.tree, "lint", "layout.json")
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                data["legacy-repos"]["shivinate7/x"] = entry
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(data, f)
                self.assert_red("legacy-repos")

    def test_stamp_example_outside_docs_is_red(self):
        self.edit("actions/stamp/examples/frontmatter-prefixed-cite.stamp.json",
                  '"folder": "docs/questions"', '"folder": "questions"')
        self.assert_red("outside docs/")


def drop_worktree(path):
    subprocess.run(["git", "-C", REPO, "worktree", "remove", "--force", path], capture_output=True)
    tracked_tree.rm_tree(path)
    subprocess.run(["git", "-C", REPO, "worktree", "prune"], capture_output=True)


class Identity(Tree):
    """check_layout.py checks claude-settings itself. Outside one it gives no verdict, never a crash and never a pass
    (incident: the installed copy died on actions/, and a checkout's copy run in a child repo printed nothing and exited 0)."""

    def copy(self, source, rel):
        target = os.path.join(self.tree, *rel.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(source, target)

    def not_claude_settings(self, installed=False):
        """A tree with the layout, the guard and the layout reader, and no actions/: a child repo, or ~/.claude with `installed`."""
        for name in ("layout.py", "layout.json"):
            self.copy(os.path.join(LINT, name), "lint/" + name)
        self.copy(os.path.join(REPO, "hooks", "guard_cite.py"), "hooks/guard_cite.py")
        self.copy(os.path.join(REPO, "hooks", "utf8_streams.py"), "hooks/utf8_streams.py")  # check_layout.py switches its streams through it
        if installed:
            self.copy(os.path.join(LINT, "check_layout.py"), "lint/check_layout.py")

    def test_a_child_repo_given_as_root_is_refused(self):
        self.not_claude_settings()
        assert_refused(self, *run([os.path.join(LINT, "check_layout.py"), "--root", self.tree], self.tree))

    def test_an_installed_copy_is_refused(self):
        self.not_claude_settings(installed=True)
        assert_refused(self, *run([os.path.join(self.tree, "lint", "check_layout.py")], self.tree))

    def test_no_root_in_a_repo_outside_the_checkout_is_refused(self):
        child = os.path.join(self.tree, "child")
        os.makedirs(child)
        subprocess.run(["git", "init", "-q", child], check=True, capture_output=True)
        real = os.path.realpath
        self.assertNotEqual(os.path.commonpath([real(child), real(REPO)]), real(REPO), "the temp folder is inside the checkout")
        assert_refused(self, *run([os.path.join(LINT, "check_layout.py")], child))

    def test_a_worktree_of_claude_settings_is_one(self):
        worktree = os.path.join(self.tree, "worktree")
        subprocess.run(["git", "-C", REPO, "worktree", "add", "-q", "--detach", worktree, "HEAD"], check=True, capture_output=True)
        self.addCleanup(drop_worktree, worktree)
        for name in ("check_layout.py", "layout.py", "layout.json"):  # the files under test, from LINT, over the committed ones
            shutil.copyfile(os.path.join(LINT, name), os.path.join(worktree, "lint", name))
        script = os.path.join(worktree, "lint", "check_layout.py")
        self.assertEqual(run([script], worktree), (0, ""))
        self.assertEqual(run([script], os.path.join(worktree, "lint")), (0, ""))


# The mockup homes of a repo (rule building-allow-list-is-the-constant). The repo is "fixture", from its origin, so
# its machine home is <home>/Developer/fixture-imports: the name segment of owner/name, never the owner.
MACHINE = "fixture-imports"
ORIGIN = "git@github.com:owner/fixture.git"
WIN_HOME = "C:\\Users\\x"  # a Windows owner's home, given as the judge's home
APP_SUPPORT = "~/Library/Application Support/Claude-Work/side-session-notes/abc123/a.html"
SHOT_URL = "https://claude.ai/artifact/0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d/asset/shot.png"


class MockupHomes(Tree):
    """The one mockup home of a repo is its design folder: a mockup is a repo path under it, and git holds it. The
    machine-home form ~/Developer/<repo name>-imports is refused. Two readers:
    mockup_homes(root) names the folders, and mockup_home_problem(root, file, home=None) gives None for a
    file in the design folder and a sentence for any other file. The home is passed in, so no case reads or writes
    the real home. A missing name fails by name (not built yet)."""

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))
        self.put(".git/config", '[remote "origin"]\n\turl = %s\n' % ORIGIN)
        self.home = os.path.join(self.tree, "home")
        os.makedirs(self.home)

    def fn(self, name):
        found = getattr(self.layout, name, None)
        if found is None:
            self.fail("lint/layout.py has no %s yet" % name)
        return found

    def judge(self, file, home=None):
        return self.fn("mockup_home_problem")(self.tree, file, home=self.home if home is None else home)

    def passes(self, file, home=None):
        problem = self.judge(file, home)
        self.assertIsNone(problem, "the judge refused %r: %s" % (file, problem))

    def refuses(self, file, home=None):
        problem = self.judge(file, home)
        self.assertIsInstance(problem, str, "the judge passed %r, want a refusal" % (file,))
        self.assertTrue(problem.strip(), "the judge refused %r with no sentence" % (file,))

    def test_the_only_home_is_the_design_folder(self):
        homes = [str(h) for h in self.fn("mockup_homes")(self.tree) if h]
        design = os.path.join(self.tree, *self.layout.path(self.tree, "design").split("/"))
        self.assertEqual(homes, [design], "mockup_homes names a home other than the design folder")

    def test_item_file_under_the_machine_home_is_refused(self):
        self.refuses(os.path.join(self.home, "Developer", MACHINE, "item48", "a.html"))

    def test_tilde_machine_home_form_is_refused(self):
        self.refuses("~/Developer/%s/item48/a.html" % MACHINE)

    def test_windows_owner_machine_home_file_is_refused(self):
        self.refuses("C:\\Users\\x\\Developer\\%s\\item48\\a.html" % MACHINE, home=WIN_HOME)

    def test_design_folder_file_passes_when_repo_relative(self):
        self.passes("docs/design/item48/a.html")

    def test_design_folder_file_passes_when_absolute_in_the_checkout(self):
        self.passes(os.path.join(self.tree, "docs", "design", "item48", "a.html"))

    def test_application_support_path_with_spaces_fails(self):
        self.refuses(APP_SUPPORT)

    def test_windows_appdata_mockup_fails(self):
        self.refuses("C:\\Users\\x\\AppData\\Roaming\\Claude-Work\\side-session-notes\\abc123\\a.html", home=WIN_HOME)

    def test_dotdot_escape_out_of_the_design_folder_fails(self):
        self.refuses("docs/design/../../escape/a.html")

    def test_http_url_fails(self):
        self.refuses("https://example.com/shot.png")

    def test_claude_artifact_asset_url_fails(self):
        self.refuses(SHOT_URL)

    def test_missing_file_fails(self):
        self.refuses(None)

    def test_empty_file_fails(self):
        self.refuses("")

    def test_file_directly_in_the_imports_folder_fails(self):
        self.refuses("~/Developer/%s/a.html" % MACHINE)

    def test_checkout_file_outside_the_design_folder_fails(self):
        self.refuses(os.path.join(self.tree, "scratch", "a.html"))

    def test_relative_file_outside_the_design_folder_fails(self):
        self.refuses("scratch/a.html")

    def test_the_refusal_names_the_design_folder_and_not_the_machine_home(self):
        problem = self.judge(APP_SUPPORT)
        self.assertIn(self.layout.path(self.tree, "design"), problem, "the refusal does not name the design folder")
        self.assertNotIn(MACHINE, problem, "the refusal names the machine home, which no longer holds a mockup")

    def test_a_folder_path_with_a_trailing_slash_is_refused(self):
        self.refuses("docs/design/item48/")

    def test_a_folder_path_with_a_trailing_backslash_is_refused(self):
        self.refuses("docs\\design\\item48\\")

    def test_the_design_folder_itself_is_refused(self):
        self.refuses("docs/design")


class ProtectedPaths(Tree):
    """The "protected-paths" key of a repo's extras file: a list of {path, why}. A trailing slash names a folder, and any
    other path names one file. protected_paths(root) reads the list, [] when the file or the key is absent, and raises
    LayoutError, naming the key and the entry, for a shape it cannot read. A missing accessor fails by name."""

    def setUp(self):
        super().setUp()
        self.layout = load("layout_under_test", os.path.join(LINT, "layout.py"))

    def fn(self):
        found = getattr(self.layout, "protected_paths", None)
        if found is None:
            self.fail("lint/layout.py has no protected_paths yet")
        return found

    def keyed(self, value):
        self.put(EXTRAS, json.dumps({"kinds": {}, "protected-paths": value}))

    def refused(self, names=None):
        """protected_paths() refuses the extras file. Its message names the key, and `names` when given."""
        with self.assertRaises(self.layout.LayoutError, msg="protected_paths did not refuse the extras file") as caught:
            self.fn()(self.tree)
        message = str(caught.exception)
        self.assertIn("protected-paths", message, "the refusal does not name the key: %s" % message)
        if names is not None:
            self.assertIn(names, message, "the refusal does not name the entry %r: %s" % (names, message))

    def test_a_repo_with_no_extras_file_has_no_protected_paths(self):
        self.assertEqual(self.fn()(self.tree), [], "a repo with no extras file has protected paths")

    def test_a_repo_with_no_key_has_no_protected_paths(self):
        self.put(EXTRAS, json.dumps({"kinds": {}}))
        self.assertEqual(self.fn()(self.tree), [], "a repo with no protected-paths key has protected paths")

    def test_an_empty_list_has_no_protected_paths(self):
        self.keyed([])
        self.assertEqual(self.fn()(self.tree), [], "an empty protected-paths list has protected paths")

    def test_entries_are_read_in_order_with_their_path_and_why(self):
        self.keyed([{"path": "fixtures/", "why": "generated"}, {"path": "docs/CHANGELOG.md", "why": "released"}])
        found = self.fn()(self.tree)
        self.assertEqual([(e["path"], e["why"]) for e in found], [("fixtures/", "generated"), ("docs/CHANGELOG.md", "released")],
                         "the entries were not read in order, with their path and why")

    def test_a_file_path_without_a_trailing_slash_is_read_as_given(self):
        self.keyed([{"path": "docs/CHANGELOG.md", "why": "released"}])
        self.assertEqual([e["path"] for e in self.fn()(self.tree)], ["docs/CHANGELOG.md"],
                         "a file path without a trailing slash was not read as given")

    def test_a_non_list_is_refused_naming_the_key(self):
        self.keyed("fixtures/")
        self.refused()

    def test_a_non_object_entry_is_refused_naming_the_entry(self):
        self.keyed(["fixtures/"])
        self.refused("fixtures/")

    def test_an_entry_with_no_path_is_refused(self):
        self.keyed([{"why": "generated"}])
        self.refused()

    def test_an_entry_with_no_why_is_refused_naming_its_path(self):
        self.keyed([{"path": "fixtures/"}])
        self.refused("fixtures/")

    def test_an_entry_with_an_empty_why_is_refused_naming_its_path(self):
        self.keyed([{"path": "fixtures/", "why": ""}])
        self.refused("fixtures/")

    def test_a_leading_slash_path_is_refused(self):
        self.keyed([{"path": "/fixtures/", "why": "generated"}])
        self.refused("/fixtures/")

    def test_a_dotdot_path_is_refused(self):
        self.keyed([{"path": "../fixtures/", "why": "generated"}])
        self.refused("../fixtures/")

    def test_a_dotdot_segment_inside_the_path_is_refused(self):
        self.keyed([{"path": "fixtures/../src/", "why": "generated"}])
        self.refused("fixtures/../src/")

    def keyed_alone(self, value):
        """An extras file that holds the protected-paths key and no "kinds" beside it."""
        self.put(EXTRAS, json.dumps({"protected-paths": value}))

    def test_a_file_holding_only_the_protected_list_is_read(self):
        self.keyed_alone([{"path": "fixtures/", "why": "generated"}])
        try:
            found = self.fn()(self.tree)
        except self.layout.LayoutError as err:
            self.fail("protected_paths refused an extras file that holds only the protected-paths key: %s" % err)
        self.assertEqual([(e["path"], e["why"]) for e in found], [("fixtures/", "generated")],
                         "a file holding only the protected-paths key did not read its entry")

    def test_a_file_holding_only_an_empty_protected_list_has_no_protected_paths(self):
        self.keyed_alone([])
        try:
            found = self.fn()(self.tree)
        except self.layout.LayoutError as err:
            self.fail("protected_paths refused an extras file that holds only an empty protected-paths list: %s" % err)
        self.assertEqual(found, [], "a file holding only an empty protected-paths list has protected paths")


class LayoutReadCost(Tree):
    """The reads of layout.json: one process reads the file once and answers from its memo, and a change to the file is
    seen. Each case reads a copy of layout.py and layout.json in its own folder, so the repo's file is never written.
    The change and copy cases guard the memo: a memo must still see an edited file and must not share its dict."""

    def setUp(self):
        super().setUp()
        self.lint = os.path.join(self.tree, "lint")
        os.makedirs(self.lint)
        for name in ("layout.py", "layout.json"):
            shutil.copy(os.path.join(LINT, name), os.path.join(self.lint, name))
        self.path = os.path.join(self.lint, "layout.json")
        self.mtime = os.stat(self.path).st_mtime_ns
        self.mod = load("layout_read_cost", os.path.join(self.lint, "layout.py"))

    @contextlib.contextmanager
    def counting(self):
        """Yields a list with one entry per open of this copy's layout.json made through the module's `open`."""
        real, seen = builtins.open, []
        want = os.path.normcase(os.path.realpath(self.path))  # the module's LAYOUT_PATH is a realpath, so compare realpaths

        def opener(file, *args, **kwargs):
            if isinstance(file, (str, os.PathLike)) and os.path.normcase(os.path.realpath(os.fsdecode(file))) == want:
                seen.append(file)
            return real(file, *args, **kwargs)

        with mock.patch.object(self.mod, "open", opener, create=True):
            yield seen

    def stored(self):
        with builtins.open(self.path, "rb") as handle:
            return handle.read()

    def rewrite(self, data, mtime_ns):
        """Writes the bytes `data` to this copy's layout.json, then sets its mtime to `mtime_ns`."""
        with builtins.open(self.path, "wb") as handle:
            handle.write(data)
        os.utime(self.path, ns=(mtime_ns, mtime_ns))

    def test_a_thousand_reads_open_the_layout_file_at_most_once(self):
        with self.counting() as direct:
            self.mod.open(self.path).close()
        self.assertEqual(len(direct), 1, "scope: the counter did not see a direct open of this copy's layout.json")
        with self.counting() as seen:
            for _ in range(1000):
                self.mod.layout()
        self.assertGreaterEqual(len(seen), 1, "scope: the counter saw no read by layout(), so the count below proves nothing")
        self.assertLessEqual(len(seen), 1, "1000 layout() calls opened layout.json %d times, want at most 1" % len(seen))

    def test_an_edit_at_the_same_size_with_a_new_mtime_is_seen(self):
        self.assertEqual(self.mod.layout()["extras"], EXTRAS, "scope: the copy does not hold the repo's extras path")
        other = EXTRAS.replace("extras", "EXTRAS")  # the same length, so only the mtime tells the two reads apart
        data = self.stored().replace(('"%s"' % EXTRAS).encode(), ('"%s"' % other).encode())
        self.assertEqual(len(data), len(self.stored()), "scope: the edit changed the size")
        self.rewrite(data, self.mtime + 2 * 10 ** 9)
        self.assertEqual(self.mod.layout()["extras"], other, "an edit at the same size with a new mtime was not seen")

    def test_an_edit_at_a_new_size_with_the_old_mtime_is_seen(self):
        self.assertEqual(self.mod.layout()["extras"], EXTRAS, "scope: the copy does not hold the repo's extras path")
        moved = ".claude/extras-moved.json"
        data = self.stored().replace(('"%s"' % EXTRAS).encode(), ('"%s"' % moved).encode())
        self.assertNotEqual(len(data), len(self.stored()), "scope: the edit did not change the size")
        self.rewrite(data, self.mtime)
        self.assertEqual(os.stat(self.path).st_mtime_ns, self.mtime, "scope: the rewrite did not keep the old mtime")
        self.assertEqual(self.mod.layout()["extras"], moved, "an edit at a new size with the old mtime was not seen")

    def test_reset_makes_the_next_read_open_the_file_again(self):
        reset = getattr(self.mod, "_reset", None)
        self.assertTrue(callable(reset), "layout._reset is not defined, so nothing clears the read memo")
        self.mod.layout()
        reset()
        with self.counting() as seen:
            self.mod.layout()
        self.assertEqual(len(seen), 1, "after _reset the next layout() opened layout.json %d times, want 1" % len(seen))

    def test_an_edit_to_the_dict_layout_returns_leaves_the_next_read_unchanged(self):
        snapshot = copy.deepcopy(self.mod.layout())
        self.assertEqual(snapshot["kinds"]["decisions"]["path"], "docs/decisions", "scope: the nested key is not in the file")
        got = self.mod.layout()
        got["extras"] = "mutated"
        got["kinds"]["decisions"]["path"] = "mutated"
        self.assertEqual(self.mod.layout(), snapshot, "an edit to the dict layout() returned changed the next read")


if __name__ == "__main__":
    unittest.main()
