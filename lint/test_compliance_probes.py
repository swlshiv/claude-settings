#!/usr/bin/env python3
"""Cases for lint/compliance_probes.py, on fixture git repos. Standard library only.

    python3 lint/test_compliance_probes.py

Each group goes red on the gap it guards, and stays quiet on a repo that is fine: a tool's own
folder, a vendored screenshot script, a generated token file, a cited cap and an owner-named cap.
PROBES_UNDER_TEST names the script under test (default: the one beside this file).
"""
import ast
import contextlib
import glob
import http.server
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

try:
    import resource  # POSIX only: the kernel's CPU limit for a child process (capped_run)
except ImportError:  # Windows has no resource module: capped_run then keeps only its backstop
    resource = None

HERE = os.path.dirname(os.path.abspath(__file__))
PROBES = os.path.abspath(os.environ.get("PROBES_UNDER_TEST") or os.path.join(HERE, "compliance_probes.py"))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "skills", "ci-hygiene", "tests"))
import _test_install  # noqa: E402  the installed copy and its pointer clone
import _test_temp  # noqa: E402  test-temp-standard: every temp path comes from this run's folder
import check_copied_lists  # noqa: E402  the program names a list-of-facts case reads
import check_glossary  # noqa: E402  the glossary the words group reads; a case patches it in this process
import check_retired_names  # noqa: E402  the retired-names table a case checks its own names against
import layout  # noqa: E402
sys.path.append(os.path.join(HERE, "..", "hooks"))  # appended, so hooks/ never shadows a lint module
import _nowindow  # noqa: E402  the hang stop's one number (decision hang-stop)
import rule_audit  # noqa: E402  the live anchors the supersede group reads; a case patches it in this process
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
from shards import shard_loader  # noqa: E402  the one shard helper: COMPLIANCE_SHARD=<i>/<n> (testing/shards.py)

RUN_FOLDER = _test_temp.run_folder()  # test-temp-standard (one run folder per test run)
EXTRAS = layout.layout()["extras"]


def git_bash_path():
    """Git Bash from hooks/git_bash.py, the one home of that lookup, loaded by path so hooks/ never shadows a lint module."""
    spec = importlib.util.spec_from_file_location("git_bash_under_test", os.path.join(os.path.dirname(HERE), "hooks", "git_bash.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.find_git_bash() or "bash"


def load_probes():
    """The probes module under test, loaded here so a case can patch check_glossary in this process."""
    spec = importlib.util.spec_from_file_location("probes_under_test", PROBES)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def kind_path(name):
    return layout.layout()["kinds"][name]["path"]


class Repo:
    def __init__(self, test, origin=False, parent=None):
        """`origin`: a child clone of a bare origin, on main. `publish()` then makes origin/main, the base
        a child's `git diff origin/main...HEAD` reads.
        `parent`: the folder of the run folder that holds the repo, for a case that puts a file above the root."""
        self.root = tempfile.mkdtemp(prefix="probes-", dir=parent or RUN_FOLDER)
        test.addCleanup(shutil.rmtree, self.root, True)
        subprocess.run(["git", "init", "-q", self.root], check=True)
        # No background gc or maintenance: a commit here can start one, and its lock file then shows in a case's listing.
        self.git("config", "gc.auto", "0").git("config", "maintenance.auto", "false")
        if origin:
            bare = tempfile.mkdtemp(prefix="origin-", dir=RUN_FOLDER)
            test.addCleanup(shutil.rmtree, bare, True)
            subprocess.run(["git", "init", "-q", "--bare", bare], check=True)
            self.git("symbolic-ref", "HEAD", "refs/heads/main")
            self.git("remote", "add", "origin", bare)

    def git(self, *args):
        subprocess.run(["git", "-C", self.root, "-c", "user.name=test", "-c", "user.email=test@example.com",
                        *args], check=True, capture_output=True)
        return self

    def publish(self):
        """Commit what is staged as main and push it, so origin/main exists."""
        return self.git("commit", "-q", "-m", "base").git("push", "-q", "origin", "main")

    def branch(self, name):
        return self.git("checkout", "-q", "-b", name)

    def commit(self, message="change"):
        return self.git("commit", "-q", "-m", message)

    def write(self, rel, text="x\n", stage=True):
        """`stage=False` leaves the change out of the index."""
        full = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(text if isinstance(text, bytes) else text.replace("\n", os.linesep).encode("utf-8"))
        if stage:
            subprocess.run(["git", "-C", self.root, "add", "-f", rel], check=True)
        return self

    def core(self):
        """Every core kind of the layout, at its layout path."""
        for name, kind in layout.layout()["kinds"].items():
            if kind["set"] != "core":
                continue
            path = kind["path"]
            self.write(path + "/a.md" if "." not in os.path.basename(path) else path)
        return self

    def probe(self, group, env=None):
        """(exit code, stdout, stderr) of the probes' `group` on this repo. `env` is the whole environment of the run."""
        done = subprocess.run([sys.executable, PROBES, group, self.root], capture_output=True, text=True, env=env)
        return done.returncode, done.stdout, done.stderr

    def run(self, group):
        code, out, _ = self.probe(group)
        return code, out

    def config(self, key):
        """The value of `key` in this repo's own config (not a global one), "" when it is unset."""
        done = subprocess.run(["git", "-C", self.root, "config", "--local", "--get", key], capture_output=True, text=True)
        return done.stdout.strip()


class FixtureRepo(unittest.TestCase):
    """Every fixture repo turns off background gc and maintenance. A commit can start them, and their lock file then shows
    in a case's listing of the repo: the load-caused false red of AlignedHead."""

    def test_a_fixture_repo_turns_off_auto_gc_and_auto_maintenance(self):
        repo = Repo(self)
        self.assertEqual(repo.config("gc.auto"), "0", "the fixture repo's gc.auto is not 0: a commit can start a background gc")
        self.assertEqual(repo.config("maintenance.auto"), "false",
                         "the fixture repo's maintenance.auto is not false: a commit can start background maintenance")


class Layout(unittest.TestCase):
    def test_not_rolled_out_previews_and_passes(self):
        repo = Repo(self).write("src/a.py")
        many = layout.folders(repo.root, "record")[0] + "/many.md"  # this child's own record folder
        code, out = repo.write(many, "# One\n\n# Two\n").run("layout")
        self.assertEqual(code, 0, out)
        self.assertIn("not rolled out", out)
        self.assertIn("preview folder src/", out)
        self.assertIn("  preview %s: holds many records" % many, out.splitlines(), "no preview line for the file: " + out)

    def test_stray_folder_and_missing_core_kind_are_red(self):
        repo = Repo(self).write(EXTRAS, '{"kinds": {}, "rolled-out": true}').write("src/a.py").write("CLAUDE.md")
        code, out = repo.run("layout")
        self.assertEqual(code, 1, out)
        self.assertIn("folder src/: neither", out)
        self.assertIn("missing core kind decisions: " + kind_path("decisions"), out)
        self.assertNotIn("missing core kind claude-md", out)

    def test_stray_folder_inside_a_kind_parent_is_red(self):
        parent = kind_path("decisions").rsplit("/", 1)[0]
        repo = Repo(self).core().write(EXTRAS, '{"kinds": {}, "rolled-out": true}').write(parent + "/odd/a.md")
        code, out = repo.run("layout")
        self.assertEqual(code, 1, out)
        self.assertIn("folder %s/odd/" % parent, out)

    def test_extras_tool_folders_and_kind_subfolders_pass(self):
        repo = Repo(self).core().write(EXTRAS, '{"kinds": {"src": {"path": "src"}}, "rolled-out": true}')
        repo.write("src/deep/a.py").write(".github/workflows/a.yml").write(".claude/skills/s/SKILL.md")
        repo.write(kind_path("decisions") + "/sub/a.md")
        code, out = repo.run("layout")
        self.assertEqual((code, out.strip()), (0, "layout: in shape"))

    def test_scorecard_file_is_a_layout_kind(self):
        repo = Repo(self).core().write(EXTRAS, '{"kinds": {}, "rolled-out": true}').write("docs/health/compliance.md")
        code, out = repo.run("layout")
        self.assertEqual((code, out.strip()), (0, "layout: in shape"))

    def test_legacy_folder_names_its_move(self):
        legacy = layout.legacy("decisions")
        if legacy == kind_path("decisions"):
            self.skipTest("the layout has no legacy decisions path")
        code, out = Repo(self).write(legacy + "/a.md").run("layout")
        self.assertIn("legacy home of decisions, moves to " + kind_path("decisions"), out)

    def test_a_todo_kept_by_legacy_repos_is_not_missing(self):
        repo = Repo(self).core().write(EXTRAS, '{"kinds": {"todo": {"path": "records"}}, "rolled-out": true}').write("records/backlog.md")
        subprocess.run(["git", "-C", repo.root, "rm", "-q", "--cached", kind_path("todo")], check=True)
        code, out = repo.run("layout")
        self.assertEqual((code, out.strip()), (0, "layout: in shape"))
        # The old notes file takes deletes only, so a rolled-out repo that dropped it, or never had it, is in shape.
        notes = kind_path("debt-notes")
        for held in (False, True):
            with self.subTest(holds_the_old_file=held):
                repo = Repo(self).core().write(EXTRAS, '{"kinds": {}, "rolled-out": true}')
                repo.git("rm", "-q", "--cached", "--ignore-unmatch", notes)
                if held:
                    repo.write(notes)
                code, out = repo.run("layout")
                self.assertEqual((code, out.strip()), (0, "layout: in shape"))

    def test_untracked_core_kind_is_missing(self):
        rules = kind_path("rules")
        repo = Repo(self).write(EXTRAS, '{"kinds": {}, "rolled-out": true}')
        os.makedirs(os.path.join(repo.root, *rules.split("/")))
        code, out = repo.run("layout")
        self.assertIn("missing core kind rules: " + rules, out)

    def test_this_repo_is_in_shape(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        done = subprocess.run([sys.executable, PROBES, "layout", root], capture_output=True, text=True)
        out = done.stdout.strip()
        if done.returncode == 2 and out.startswith("layout: unknown - waiting copy:"):
            # Unknown is accepted only where the record branch is absent, as in a shallow clone (decision waiting-data-in-repo).
            branch = layout.record_branch(root)
            here = any(subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", ref + "^{commit}"],
                                      capture_output=True).returncode == 0
                       for ref in ("refs/heads/" + branch, "refs/remotes/origin/" + branch))
            self.assertFalse(here, "the record branch is here, so the copy must be read: " + out)
            return
        self.assertEqual((done.returncode, out), (0, "layout: in shape"))

    def this_extras(self):
        """This checkout's extras file, as text."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, *EXTRAS.split("/")), encoding="utf-8") as handle:
            return handle.read()

    def this_repo(self, text):
        """A rolled-out fixture that holds `text` as its extras file, every core kind, and the waiting copy on its
        record branch, so the probe reads the folders that extras file names."""
        repo = Repo(self).core().write(EXTRAS, text)
        # The waiting copy lives on the record branch, so the fixture holds it there (decision waiting-data-in-repo).
        repo.commit("base").branch(layout.record_branch(repo.root)).write("waiting/items/a.json", '{"id": "a"}\n')
        return repo.commit("waiting copy").git("checkout", "-q", "-")

    def test_this_repos_extras_name_real_folders_and_no_wildcard(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        text = self.this_extras()
        kinds = json.loads(text)["kinds"]
        files = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True, check=True).stdout.split("\n")
        for name, kind in kinds.items():
            where = kind["path"].strip("/")
            self.assertNotIn("*", where, name)
            self.assertTrue(any(f.startswith(where + "/") for f in files), "%s: no tracked file under %s" % (name, where))
        repo = self.this_repo(text)
        for kind in kinds.values():
            repo.write(kind["path"].strip("/") + "/a.x")
        self.assertEqual(repo.run("layout")[1].strip(), "layout: in shape")
        code, out = repo.write("undeclared/a.x").run("layout")
        self.assertEqual(code, 1, out)
        self.assertIn("folder undeclared/: neither", out)

    def test_tests_guard_folder_is_accepted_as_an_extra_of_this_repo(self):
        code, out = self.this_repo(self.this_extras()).write("tests/guard/a.py").run("layout")
        self.assertEqual((code, out.strip()), (0, "layout: in shape"),
                         "tests/guard is not an extra of this repo\n" + out)

    def test_other_tests_folder_is_still_flagged(self):
        code, out = self.this_repo(self.this_extras()).write("tests/other/a.py").run("layout")
        self.assertEqual(code, 1, out)
        self.assertIn("folder tests/", out)

    def test_not_a_git_repo_is_unknown(self):
        root = tempfile.mkdtemp(prefix="probes-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, root, True)
        done = subprocess.run([sys.executable, PROBES, "layout", root], capture_output=True, text=True)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("layout: unknown", done.stdout)


SHOOT = '{"baseUrl": "http://localhost:5173", "routes": ["/", "/b"]}'


def shoot_json(route=None, **config):
    """A one-route shoot config. `route` adds keys to the route object, `config` to the top level."""
    return json.dumps({"baseUrl": "http://localhost:5173", "routes": [dict({"path": "/"}, **(route or {}))], **config})


# Each malformed value of the reach keys, as (label, route keys, config keys, a pattern the gap line must match).
# bin/shoot refuses the same list (lint/test_shoot.mjs, REFUSED). It is a copy because that suite is
# Node and this one is Python, and a shared data file would sit outside the CI scope map.
SHOOT_STEPS = "step|state|click|wait"
SHOOT_REACH_BAD = (
    [("steps is %s" % label, {"steps": value}, {}, SHOOT_STEPS) for label, value in (
        ("an object", {"click": "#a"}), ("a string", "click #a"), ("a number", 5), ("an empty list", []),
        ("null", None), ("an empty string", ""), ("the number 0", 0),
        ("a click selector that is empty", [{"click": ""}]),
        ("a click selector that is blank", [{"click": " "}]),
        ("a state that is null", [{"wait": "#a", "state": None}]),
        ("a step with neither click nor wait", [{}]),
        ("a step with both click and wait", [{"click": "#a", "wait": "#b"}]),
        ("a step with only a state", [{"state": "hidden"}]),
        ("a click step with a state", [{"click": "#a", "state": "visible"}]),
        ("a step with another key", [{"tap": "#a"}]),
        ("a step that is a string", ["#a"]), ("a step that is null", [None]), ("a step that is a number", [5]),
        ("a step that is a list", [["click", "#a"]]),
        ("a good step, then a bad one", [{"click": "#a"}, {}]),
        ("a click selector that is a number", [{"click": 5}]),
        ("a click selector that is null", [{"click": None}]),
        ("a click selector that is true", [{"click": True}]),
        ("a wait selector that is a list", [{"wait": ["#a"]}]),
        ("a wait selector that is an object", [{"wait": {"css": "#a"}}]),
        ("a state of attached", [{"wait": "#a", "state": "attached"}]),
        ("a state of detached", [{"wait": "#a", "state": "detached"}]),
        ("a state that is true", [{"wait": "#a", "state": True}]),
    )]
    + [("localStorage: %s" % label, {"localStorage": value}, {}, "localStorage") for label, value in (
        ("a string", "k=v"), ("a number", 5), ("true", True), ("a list", ["k", "v"]),
        ("a value that is a number", {"k": 1}), ("a value that is null", {"k": None}),
        ("a value that is true", {"k": True}), ("a value that is an object", {"k": {"a": "b"}}),
        ("a value that is a list", {"k": ["v"]}), ("a good value, then a bad one", {"a": "x", "b": 2}),
    )]
    + [("ignoreHTTPSErrors: %s" % label, {}, {"ignoreHTTPSErrors": value}, "ignoreHTTPSErrors") for label, value in (
        ("a string", "yes"), ("the string true", "true"), ("the number 1", 1), ("the number 0", 0),
        ("a list", []), ("an object", {}),
    )]
)


class Design(unittest.TestCase):
    def test_no_screens_is_na(self):
        code, out = Repo(self).write("a.py").run("design")
        self.assertEqual((code, out.strip()), (0, "design: n/a - no screen files"))
        code, out = Repo(self).write("server.js", 'console.log("In order to start, wait.");\n').run("design")
        self.assertEqual((code, out.strip()), (0, "design: n/a - no screen files"), "a script turns no screen rows on")

    def test_ready_repo_is_in_shape(self):
        repo = Repo(self).write("src/App.tsx").write(".claude/shoot.json", SHOOT).write("src/tokens.css")
        repo.write("ios/Tokens.swift", "// Generated from src/tokens.css. Do not edit.\n")
        code, out = repo.run("design")
        self.assertEqual(code, 0, out)
        self.assertIn("screens named: pass - 2 route(s)", out)
        self.assertIn("sizes named: pass - shoot's default", out)
        self.assertIn("token file: pass - src/tokens.css, plus 1 generated", out)
        self.assertTrue(out.startswith("design: in shape"), out)

    def test_each_gap_is_its_own_line(self):
        repo = Repo(self).write("src/App.tsx").write("Makefile", "screenshot:\n\tnode s.mjs\n")
        repo.write(".claude/skills/x/scripts/modern-screenshot.umd.js")
        code, out = repo.run("design")
        self.assertEqual(code, 1, out)
        self.assertIn("screens named: gap - no .claude/shoot.json", out)
        self.assertIn("screenshot command: partial - own command, not the shared shoot: Makefile target screenshot\n", out)
        self.assertIn("token file: gap - no tokens file", out)
        self.assertIn("ui copy: pass", out)
        self.assertTrue(out.startswith("design: out"), out)

    def assert_gap(self, bad, key=None):
        """A config shoot refuses reads as a gap. `key`, when given, is a pattern the gap line must match."""
        code, out = Repo(self).write("a.tsx").write(".claude/shoot.json", bad).write("tokens.css").run("design")
        self.assertEqual(code, 1, bad)
        self.assertIn("screens named: gap", out)
        self.assertIn("screenshot command: gap", out)
        self.assertNotIn(": pass - the shared shoot", out)
        if key:
            line = next(line for line in out.splitlines() if line.startswith("  screens named: gap"))
            self.assertRegex(line, "(?i)" + key, "the gap line does not name the bad key")

    def test_a_config_shoot_refuses_is_a_gap(self):
        for bad in ('{"routes": ["/"]}', '{"baseUrl": "http://h", "routes": ["/"], "sizes": "x"}',
                    '{"baseUrl": "http://h", "routes": ["/"], "themes": ["sepia"]}', '{"baseUrl": "http://h", "routes": []}'):
            self.assert_gap(bad)

    def test_a_malformed_steps_localstorage_or_https_flag_is_a_gap(self):
        for label, route, config, key in SHOOT_REACH_BAD:
            with self.subTest(label):
                self.assert_gap(shoot_json(route, **config), key)

    def test_a_config_using_the_new_keys_correctly_is_in_shape(self):
        steps = [{"click": "#menu"}, {"wait": "#ready"}, {"wait": "#spinner", "state": "hidden"}, {"wait": "#view", "state": "visible"}]
        for flag in (True, False):
            good = json.dumps({"baseUrl": "http://localhost:5173", "ignoreHTTPSErrors": flag, "futureKey": 1, "routes": [
                "/", {"path": "/b", "steps": steps, "futureRouteKey": {"a": 1}},
                {"name": "c", "path": "/c", "localStorage": {"token": "abc", "theme": "dark"}},
                {"path": "/d", "steps": [{"click": "#x"}], "localStorage": {"k": "v"}}]})
            with self.subTest(ignoreHTTPSErrors=flag):
                repo = Repo(self).write("src/App.tsx").write(".claude/shoot.json", good).write("src/tokens.css")
                repo.write("ios/Tokens.swift", "// Generated from src/tokens.css. Do not edit.\n")
                code, out = repo.run("design")
                self.assertEqual(code, 0, out)
                self.assertIn("screens named: pass - 4 route(s)", out)
                self.assertIn("screenshot command: pass - the shared shoot reads", out)
                self.assertTrue(out.startswith("design: in shape"), out)

    def test_token_paths_tests_and_generated(self):
        repo = Repo(self).write("a.tsx").write(".claude/shoot.json", SHOOT)
        repo.write("latest/tokens.css", "/* not generated: the source */\n").write("tests/tokens.json")
        repo.write("app/tokens.test.ts").write("lint/test_shoot.mjs")
        code, out = repo.run("design")
        self.assertIn("token file: pass - latest/tokens.css\n", out)
        self.assertEqual(code, 0, out)
        # A source says what is generated FROM it: it stays the source. A header that calls its own file generated is an output.
        source = json.dumps({"$about": "Every token value lives here. src/tokens.css is generated from this file: run `npm run tokens`."})
        for header in ("/* GENERATED from tokens/tokens.json by `npm run tokens`. Do not edit this file. */\n",
                       "/* This file is generated from tokens/tokens.json. */\n"):
            with self.subTest(header=header):
                repo = Repo(self).write("a.tsx").write(".claude/shoot.json", SHOOT)
                repo.write("tokens/tokens.json", source).write("src/tokens.css", header)
                code, out = repo.run("design")
                self.assertIn("token file: pass - tokens/tokens.json, plus 1 generated\n", out)

    def test_layout_token_path_counts(self):
        home = layout.layout()["kinds"]["tokens"]["path"]
        code, out = Repo(self).write("a.tsx").write(".claude/shoot.json", SHOOT).write(home, "{}").run("design")
        self.assertIn("token file: pass - " + home, out)  # TOKEN_FILE must keep matching the layout's name

    def test_two_token_sources_are_partial(self):
        repo = Repo(self).write("App.swift").write(".claude/shoot.json", SHOOT)
        repo.write("web/tokens.css").write("ios/Tokens.swift").write("web/B.astro")
        code, out = repo.run("design")
        self.assertEqual(code, 1, out)
        self.assertIn("token file: partial - 2 token sources", out)

    @staticmethod
    def screens_ios(*names):
        """A .claude/screens-ios.json with one screen for each name."""
        return json.dumps({"build": "make", "app": "build/App.app", "bundle": "dev.example.app",
                           "screens": [{"name": name} for name in names]})

    def test_a_good_iphone_screen_list_passes_with_its_count(self):
        repo = Repo(self).write("App.swift").write(".claude/shoot.json", SHOOT).write("src/tokens.css")
        without = repo.run("design")[1]
        code, out = repo.write(".claude/screens-ios.json", self.screens_ios("a", "b", "c")).run("design")
        added = [line for line in out.splitlines() if line not in without.splitlines()]
        self.assertEqual(len(added), 1, "a good iPhone screen list adds no item of its own:\n" + out)
        self.assertRegex(added[0], r": pass - .*\b3\b", "the item is not a pass with the number of screens")
        self.assertEqual((code, out.startswith("design: in shape")), (0, True), out)

    def test_an_iphone_screen_list_the_tool_refuses_is_a_gap_read_only_at_the_root(self):
        above = tempfile.mkdtemp(prefix="above-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, above, True)
        os.mkdir(os.path.join(above, ".claude"))
        with open(os.path.join(above, ".claude", "screens-ios.json"), "w", encoding="utf-8") as handle:
            handle.write(self.screens_ios("a", "a"))
        repo = Repo(self, parent=above).write("App.swift").write(".claude/shoot.json", SHOOT).write("src/tokens.css")
        code, out = repo.run("design")
        self.assertEqual((code, ": gap - " in out), (0, False), "a list above the root was read, or no list is a miss:\n" + out)
        code, out = repo.write(".claude/screens-ios.json", self.screens_ios("a", "a")).run("design")
        self.assertRegex(out, r"(?m): gap - .*each screen has its own `name`",
                         "the refused list is not a gap with screen-check's reason")
        self.assertEqual((code, out.startswith("design: out")), (1, True), out)

    BAD_SWIFT = 'Text("In order to save, press it.")\n'
    CLEAN_SWIFT = 'Text("Press the key to save.")\n'
    BAD_PAGE = "<p>In order to save, press it.</p>\n"

    def screen_repo(self):
        """A child with every other design item in shape, so the group score follows the ui copy grade."""
        return Repo(self).write(".claude/shoot.json", SHOOT).write("src/tokens.css")

    @staticmethod
    def copy_line(out):
        return next((line for line in out.splitlines() if line.startswith("  ui copy: ")), out)

    def test_ui_copy_errors_are_a_gap_naming_file_and_line(self):
        for rel, text, line in (("ios/App.swift", "// view\n" + self.BAD_SWIFT, 2),
                                ("web/B.astro", "---\n---\n" + self.BAD_PAGE, 3)):
            with self.subTest(rel):
                code, out = self.screen_repo().write(rel, text).run("design")
                self.assertRegex(self.copy_line(out), r"ui copy: gap - .*%s\D{1,8}%d\b" % (re.escape(rel), line))
                self.assertTrue(out.startswith("design: out"), out)
                self.assertEqual(code, 1, out)

    def test_clean_ui_copy_passes_and_names_what_no_reader_covers(self):
        code, out = self.screen_repo().write("ios/App.swift", self.CLEAN_SWIFT).run("design")
        copy = self.copy_line(out)
        self.assertIn("ui copy: pass - ", copy)
        for unread in (r"\.js\b", r"\.ts\b", r"(?i)brace"):
            self.assertRegex(copy, unread)
        self.assertTrue(out.startswith("design: in shape"), out)
        self.assertEqual(code, 0, out)

    def test_ui_copy_that_cannot_be_read_is_unknown(self):
        for rel, content in (("web/A.svelte", b"<p>Save.</p>\n"), ("ios/Bad.swift", b'Text("Save.")\n\xff\xfe\n')):
            with self.subTest(rel):
                repo = self.screen_repo().write("ios/App.swift", self.CLEAN_SWIFT).write(rel)
                with open(os.path.join(repo.root, *rel.split("/")), "wb") as handle:
                    handle.write(content)
                code, out = repo.run("design")
                self.assertRegex(self.copy_line(out), r"ui copy: unknown - .*%s" % re.escape(os.path.splitext(rel)[1]))
                self.assertTrue(out.startswith("design: unknown"), out)
                self.assertNotEqual(code, 0, out)

    # A line of the group output that says a kind of text is not read.
    UNREAD = r"(?i)not read|unread|no reader|reads no"

    def test_ui_copy_names_each_kind_of_text_it_does_not_read(self):
        for name, rel, text, kind in (
                ("text in a .tsx variable", "web/A.tsx",
                 'const label = "In order to save.";\nexport const A = () => <p>{label}</p>;\n', r"(?i)variable"),
                ("a Vue script", "web/A.vue",
                 '<script>\nconst label = "In order to save."\n</script>\n<template><p>{{ label }}</p></template>\n', r"(?i)vue\b.*script|<script>"),
                ("a one-word Swift string", "ios/B.swift", 'Text("Utilize")\n', r"(?i)(one|single)[- ]word"),
                ("a storyboard", "ios/Main.storyboard", '<label text="In order to save."/>\n', r"(?i)storyboard")):
            with self.subTest(name):
                repo = self.screen_repo().write("ios/App.swift", self.CLEAN_SWIFT).write(rel, text)
                out = repo.run("design")[1]
                said = [line for line in out.splitlines() if re.search(self.UNREAD, line)]
                self.assertTrue([line for line in said if re.search(kind, line)], "no row names %s as unread:\n%s" % (name, out))

    def test_ui_copy_reads_or_names_plist_usage_strings_and_key_only_catalog_entries(self):
        for name, rel, text, told in (
                ("an Info.plist usage string", "ios/Info.plist",
                 '<?xml version="1.0"?>\n<plist version="1.0"><dict><key>NSCameraUsageDescription</key>\n'
                 '<string>In order to scan, allow the camera.</string></dict></plist>\n', r"\.plist|(?i:usage (description|string))"),
                ("a key-only .xcstrings entry", "ios/Localizable.xcstrings",
                 '{"sourceLanguage": "en", "strings": {"In order to save, press it.": {}}}\n',
                 r"ui copy: gap - .*\.xcstrings|(?i:\bkeys?\b)")):
            with self.subTest(name):
                repo = self.screen_repo().write("ios/App.swift", self.CLEAN_SWIFT).write(rel, text)
                out = repo.run("design")[1]
                self.assertRegex(out, told)

    def test_ui_copy_reads_app_screen_files_only(self):
        for rel in ("docs/mock.html", ".mockups/a.html", "ios/AppTests/Fake.swift", "web/App.test.tsx", "gen/Skip.swift"):
            text = {".swift": self.BAD_SWIFT, ".html": self.BAD_PAGE,
                    ".tsx": "const x = " + self.BAD_PAGE}[os.path.splitext(rel)[1]]
            for app, grade in (("ios/App.swift", "pass"), (None, "n/a")):
                with self.subTest(rel=rel, app=app):
                    repo = self.screen_repo().write(".ste-lint-exclude", "gen/Skip.swift\n").write(rel, text)
                    if app:
                        repo.write(app, self.CLEAN_SWIFT)
                    out = repo.run("design")[1]
                    self.assertIn("ui copy: %s - " % grade, self.copy_line(out))

    def test_shoot_config_matches_bin_shoot(self):
        with open(os.path.join(os.path.dirname(HERE), "bin", "shoot"), encoding="utf-8") as handle:
            found = re.search(r"config\s*[:=][^;\n]*?path\.join\(([^)]*)\)", handle.read())
        parts = re.findall(r'"([^"]+)"', found.group(1))
        code, out = Repo(self).write("a.tsx").write("/".join(parts), SHOOT).run("design")
        self.assertIn("screens named: pass", out)


SINK_BAD = "In order to save, press it."  # one STE011 error


class ChildScreenSteps:
    """A child whose other design items are in shape, with one clean screen file. EXCLUDE, the caller's own extra
    exclude list, is stripped."""

    APP = "ios/App.swift"

    def setUp(self):
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("EXCLUDE", None)

    def child(self, *files, app=True):
        repo = Repo(self).write(".claude/shoot.json", SHOOT).write("src/tokens.css")
        if app:
            repo.write(self.APP, Design.CLEAN_SWIFT)
        for rel, text in files:
            repo.write(rel, text)
        return repo

    @staticmethod
    def rows(out, item):
        return [line for line in out.splitlines() if line.startswith("  %s: " % item)]


class ChildScreenCopy(ChildScreenSteps, unittest.TestCase):
    """`design` ui copy: what hides an app screen file from the lint, and the screen text that .js and .ts set
    (step child-screen-rows)."""

    def test_an_exclude_entry_that_hides_a_screen_file_is_a_gap(self):
        for name, entry, files, hidden, app in (
                ("the only screen file", "web/**", (("web/A.tsx", "<p>Save.</p>\n"),), ["web/A.tsx"], False),
                ("one of two, clean", "web/**", (("web/A.tsx", "<p>Save.</p>\n"),), ["web/A.tsx"], True),
                ("an exact path", "web/B.html", (("web/B.html", Design.BAD_PAGE),), ["web/B.html"], True),
                ("two files under one entry", "web/**",
                 (("web/A.tsx", "<p>Save.</p>\n"), ("web/B.html", "<p>Save.</p>\n")), ["web/A.tsx", "web/B.html"], True),
                ("a script by its path", "web/app.js",
                 (("web/app.js", 'el.title = "%s";\n' % SINK_BAD),), ["web/app.js"], True),
                ("scripts under a folder entry", "web/**",
                 (("web/a.ts", 'el.title = "%s";\n' % SINK_BAD),), ["web/a.ts"], True)):
            with self.subTest(name):
                repo = self.child((".ste-lint-exclude", entry + "\n"), *files, app=app)
                code, out = repo.run("design")
                for rel in hidden:
                    self.assertIn("  ui copy: gap - %s hides screen file %s\n" % (entry, rel), out,
                                  "%s is hidden and no row says so" % rel)
                self.assertEqual((code, head(out).startswith("design: out")), (1, True), out)

    def test_a_ste_setting_that_hides_a_screen_file_is_a_gap(self):
        for name, config, settings, entry in (
                ("exclude", ".ste.json", json.dumps({"exclude": ["web/**"]}), r"(\.ste\.json|web/\*\*)"),
                ("disable", ".ste.json", json.dumps({"disable": ["STE011"]}), r"(\.ste\.json|STE011)"),
                ("a toml exclude", ".ste.toml", '[ste]\nexclude = ["web/**"]\n', r"web/\*\* \(\.ste\.toml\)"),
                ("a toml disable", ".ste.toml", 'disable = ["STE011"]\n', r"STE011 \(\.ste\.toml\)")):
            with self.subTest(name):
                if config.endswith(".toml") and sys.version_info < (3, 11):
                    self.skipTest("ste_lint reads .ste.toml from Python 3.11")
                repo = self.child((config, settings), ("web/A.html", Design.BAD_PAGE))
                out = repo.run("design")[1]
                self.assertRegex(out, r"(?m)^  ui copy: gap - .*%s.* hides screen file web/A\.html$" % entry)

    def test_a_ste_disable_mark_that_hides_a_screen_line_is_a_gap(self):
        for name, rel, text in (
                ("same line", "ios/B.swift", 'Text("%s") // ste-disable-line STE011: short\n' % SINK_BAD),
                ("next line", "web/A.html", "<!-- ste-disable-next-line STE011: short -->\n" + Design.BAD_PAGE),
                ("in a script", "web/a.js", 'el.title = "%s"; // ste-disable-line STE011: short\n' % SINK_BAD)):
            with self.subTest(name):
                code, out = self.child((rel, text)).run("design")
                self.assertRegex(out, r"(?m)^  ui copy: gap - .*ste-disable.* hides screen file %s$" % re.escape(rel))
                self.assertEqual(code, 1, out)

    def test_an_entry_or_mark_that_hides_no_screen_file_is_no_gap(self):
        hidden = (".ste-lint-exclude", "docs/**\ntransfer/\nnotes/*.md\ntests/**\ngone/**\n")
        for name, files in (
                ("excluded documents and tests", (hidden, ("docs/mock.html", Design.BAD_PAGE),
                                                  ("transfer/a.md", SINK_BAD + "\n"), ("notes/a.md", SINK_BAD + "\n"),
                                                  ("tests/a.html", Design.BAD_PAGE))),
                ("a .ste.json exclude of documents", ((".ste.json", json.dumps({"exclude": ["docs/**", "*.md"]})),
                                                      ("README.md", SINK_BAD + "\n"))),
                ("a .ste.json that hides nothing", ((".ste.json", json.dumps({"allow_words": ["tally"]})),)),
                ("a mark in a document", (("README.md", "<!-- ste-disable-file -->\n" + SINK_BAD + "\n"),)),
                ("an excluded script with no error on screen",
                 ((".ste-lint-exclude", "lib/**\n"),
                  ("lib/a.js", 'console.log("%s");\nel.title = "Press the key to save.";\n' % SINK_BAD)))):
            with self.subTest(name):
                code, out = self.child(*files).run("design")
                self.assertRegex(Design.copy_line(out), r"ui copy: pass - ", name)
                self.assertNotIn("hides screen file", out)
                self.assertEqual(code, 0, out)

    def test_a_setting_file_that_cannot_be_read_is_unknown(self):
        for name, text in ((".ste.json", "{\n"), (".ste.toml", "disable = [\n")):
            with self.subTest(name):
                if name.endswith(".toml") and sys.version_info < (3, 11):
                    self.skipTest("ste_lint reads .ste.toml from Python 3.11")
                code, out = self.child((name, text)).run("design")
                self.assertRegex(Design.copy_line(out), r"ui copy: unknown - .*%s" % re.escape(name))
                self.assertEqual((code != 0, head(out).startswith("design: unknown")), (True, True), out)
        with self.subTest("a hidden script"):
            repo = self.child((".ste-lint-exclude", "lib/**\n"), ("lib/a.js", 'el.title = "%s";\n' % SINK_BAD),
                              ("lib/bad.js", "x\n"))
            with open(os.path.join(repo.root, "lib", "bad.js"), "wb") as handle:
                handle.write(b'el.title = "Save.";\n\xff\xfe\n')
            out = repo.run("design")[1]
            self.assertIn("  ui copy: unknown - what hides screen text cannot be read: lib/bad.js\n", out,
                          "the unread script is not named")
            self.assertIn("  ui copy: gap - lib/** hides screen file lib/a.js\n", out, "the other hidden line is lost")

    def script(self, rel, text):
        return self.child(("web/index.html", "<p>Save.</p>\n"), (rel, text)).run("design")

    def test_screen_text_set_by_a_text_sink_is_read(self):
        sinks = [(name, "el.%s = \"%s\";" % (name, SINK_BAD)) for name in ("textContent", "innerText", "placeholder", "title")]
        sinks += [("setAttribute %s" % name, "el.setAttribute(\"%s\", \"%s\");" % (name, SINK_BAD))
                  for name in ("aria-label", "placeholder", "title")]
        sinks += [("single quotes", "el.title = '%s';" % SINK_BAD),
                  ("a template literal", "el.title = `%s`;" % SINK_BAD),
                  ("a comment opener inside a string", 'const u = "http://x/*"; el.title = "%s";' % SINK_BAD),
                  ("after a lone quote in a comment", "// don't\nel.title = \"%s\";" % SINK_BAD)]
        for rel in ("web/a.js", "web/a.ts"):
            for name, code_text in sinks:
                with self.subTest(rel=rel, sink=name):
                    text = "const el = document.body;\n%s\n" % code_text
                    line = text[:text.index(SINK_BAD)].count("\n") + 1
                    code, out = self.script(rel, text)
                    self.assertRegex(Design.copy_line(out), r"ui copy: gap - .*%s:%d\b" % (re.escape(rel), line))
                    self.assertEqual(code, 1, out)

    def test_a_multi_line_template_literal_given_to_a_sink_is_read(self):
        code, out = self.script("web/a.js", "el.textContent = `\n  %s\n`;\n" % SINK_BAD)
        self.assertRegex(Design.copy_line(out), r"ui copy: gap - .*web/a\.js:[12]\b")
        self.assertEqual(code, 1, out)

    def test_a_script_is_read_when_no_screen_file_is_the_apps_own(self):
        for name, text, row, want in (
                ("a sink with an error", 'el.title = "%s";\n' % SINK_BAD, r"ui copy: gap - .*web/a\.js:1\b", 1),
                ("a log line", 'console.log("%s");\n' % SINK_BAD, r"ui copy: n/a - no app screen file", 0)):
            with self.subTest(name):
                code, out = self.child(("docs/mock.html", "<p>Save.</p>\n"), ("web/a.js", text), app=False).run("design")
                self.assertRegex(Design.copy_line(out), row, name)
                self.assertEqual(code, want, out)

    def test_a_script_string_that_no_sink_takes_passes(self):
        for name, rel, text in (
                ("a log line", "web/a.js", 'console.log("%s");\n' % SINK_BAD),
                ("a plain variable", "web/a.ts", 'const why = "%s";\n' % SINK_BAD),
                ("a sink in a comment", "web/a.js", '// el.title = "%s";\n/* el.innerText = "%s" */\n' % (SINK_BAD, SINK_BAD)),
                ("a sink inside a string", "web/a.js", "console.log('el.title = \"%s\"');\n" % SINK_BAD),
                ("a sink inside a template literal", "web/a.js", "log(`\nel.title = \"%s\";\n`);\n" % SINK_BAD),
                ("another attribute", "web/a.js", 'el.setAttribute("data-why", "%s");\n' % SINK_BAD),
                ("a clean sink", "web/a.js", 'el.title = "Press the key to save.";\n'),
                ("a test file", "web/a.test.js", 'el.title = "%s";\n' % SINK_BAD),
                ("a minified file", "web/a.min.js", 'el.title = "%s";\n' % SINK_BAD),
                ("a type file", "web/a.d.ts", 'el.title = "%s";\n' % SINK_BAD),
                ("a build output", "dist/a.js", 'el.title = "%s";\n' % SINK_BAD),
                ("a generated file", "web/a.js",
                 '// Code generated by a tool. DO NOT EDIT.\nel.title = "%s";\n' % SINK_BAD)):
            with self.subTest(name):
                code, out = self.script(rel, text)
                self.assertRegex(Design.copy_line(out), r"ui copy: pass - ", name)
                self.assertEqual(code, 0, out)


class ChildOwnShoot(ChildScreenSteps, unittest.TestCase):
    """`design` screenshot command: an own command that takes the picture itself, beside .claude/shoot.json
    (step child-screen-rows)."""

    ROW = "  screenshot command: partial - own command beside .claude/shoot.json: %s\n"

    def test_an_own_command_that_takes_the_picture_beside_the_config_is_partial(self):
        for name, files, listed in (
                ("page.screenshot", (("scripts/screenshot.mjs", "await page.screenshot({ path: 'a.png' });\n"),),
                 "scripts/screenshot.mjs"),
                ("a browser flag", (("scripts/shoot-pages.sh", "#!/bin/sh\nchrome --headless --screenshot http://x\n"),),
                 "scripts/shoot-pages.sh"),
                ("a Makefile recipe", (("Makefile", "screenshot:\n\tscreencapture -x a.png\n"),),
                 "Makefile target screenshot"),
                ("a package.json script", (("package.json", json.dumps({"scripts": {"screenshot": "screencapture a.png"}})),),
                 "package.json script screenshot"),
                ("playwright's command", (("scripts/screenshot.sh", "#!/bin/sh\nnpx playwright screenshot http://x a.png\n"),),
                 "scripts/screenshot.sh"),
                ("a simulator picture", (("Makefile", "screenshot:\n\txcrun simctl io booted screenshot a.png\n"),),
                 "Makefile target screenshot")):
            with self.subTest(name):
                code, out = self.child(*files).run("design")
                self.assertIn(self.ROW % listed, out, "an own command takes the picture and the row passes it")
                self.assertEqual((code, head(out).startswith("design: partial")), (1, True), out)

    def test_an_own_picture_in_a_workflow_or_behind_an_npm_script_is_partial(self):
        flow = ("on: push\njobs:\n  shots:\n    runs-on: ubuntu-latest\n    steps:\n"
                "      - run: npx playwright screenshot http://x a.png\n")
        for name, files, listed in (
                ("a workflow run line", ((".github/workflows/shots.yml", flow),), r"\.github/workflows/shots\.yml"),
                ("an npm script that starts an own file",
                 (("package.json", json.dumps({"scripts": {"screenshot": "node tools/snap.mjs"}})),
                  ("tools/snap.mjs", "await page.screenshot();\n")),
                 r"(package\.json script screenshot|tools/snap\.mjs)")):
            with self.subTest(name):
                code, out = self.child(*files).run("design")
                self.assertRegex(out, r"(?m)^  screenshot command: partial - own command beside "
                                      r"\.claude/shoot\.json: .*%s" % listed)
                self.assertEqual(code, 1, out)

    def test_a_wrapper_or_a_server_of_the_shared_shoot_passes(self):
        for name, files in (
                ("a make wrapper", (("Makefile", "shoot:\n\t~/.claude/bin/shoot\n"),)),
                ("a script wrapper", (("scripts/screenshot.sh", '#!/bin/sh\nexec "$HOME/.claude/bin/shoot" "$@"\n'),)),
                ("a package.json wrapper", (("package.json", json.dumps({"scripts": {"shoot": "~/.claude/bin/shoot"}})),)),
                ("a server that shoot uses", (("tools/shoot-server.mjs", "createServer(serve).listen(5173);\n"),)),
                ("a test that takes a picture", (("tests/screenshot.mjs", "await page.screenshot();\n"),))):
            with self.subTest(name):
                code, out = self.child(*files).run("design")
                self.assertIn("  screenshot command: pass - the shared shoot reads .claude/shoot.json\n", out, name)
                self.assertEqual(code, 0, out)

    def test_a_package_json_that_cannot_be_read_is_unknown(self):
        repo = self.child(("package.json", "{}\n"))
        with open(os.path.join(repo.root, "package.json"), "wb") as handle:
            handle.write(b'{"scripts": {}}\n\xff\xfe\n')
        code, out = repo.run("design")
        self.assertRegex(out, r"(?m)^  screenshot command: unknown - .*package\.json")
        self.assertEqual((code != 0, head(out).startswith("design: unknown")), (True, True), out)


class ChildOwnTool(ChildScreenSteps, unittest.TestCase):
    """`design` own shared tool: a tracked script outside tests with the base name of a tool that bin/ holds
    (step child-screen-rows)."""

    BIN = os.path.join(os.path.dirname(HERE), "bin")

    def shared(self):
        names = sorted({os.path.splitext(name)[0] for name in os.listdir(self.BIN)
                        if os.path.isfile(os.path.join(self.BIN, name))})
        self.assertLessEqual({"screen-check", "duo-fold", "ios-ship", "shoot", "sim-test"}, set(names), "scope: bin/")
        return names

    def assert_own(self, rel, text="#!/bin/sh\necho own\n"):
        code, out = self.child((rel, text)).run("design")
        self.assertIn("  own shared tool: gap - %s\n" % rel, out, "%s is an own copy and no row names it" % rel)
        self.assertEqual((code, head(out).startswith("design: out")), (1, True), out)

    def test_a_script_named_as_a_shared_tool_is_a_gap(self):
        for rel in ("tools/screen-check.sh", "scripts/screen-check.sh", "tools/duo-fold.py", "scripts/ios-ship.mjs",
                    "tools/duo-fold"):
            with self.subTest(rel):
                self.assert_own(rel)

    def test_only_the_tools_a_child_would_copy_count(self):
        # Each name bin/ holds gets an own script, so a list that drifts from bin/ or counts an everyday name shows.
        copied = ("duo-fold", "ios-ship", "screen-check", "shoot")
        names = self.shared()
        self.assertLessEqual(set(copied), set(names), "scope: bin/ lost a tool that a child would copy")
        out = self.child(*[("tools/%s.sh" % name, "#!/bin/sh\necho own\n") for name in names]).run("design")[1]
        self.assertEqual(sorted(self.rows(out, "own shared tool")),
                         ["  own shared tool: gap - tools/%s.sh" % name for name in copied], out)

    def test_two_copies_are_two_rows(self):
        out = self.child(("tools/screen-check.sh", "#!/bin/sh\n"), ("scripts/duo-fold.sh", "#!/bin/sh\n")).run("design")[1]
        self.assertEqual(sorted(self.rows(out, "own shared tool")),
                         ["  own shared tool: gap - scripts/duo-fold.sh", "  own shared tool: gap - tools/screen-check.sh"], out)

    def test_a_renamed_copy_passes_the_stated_limit(self):
        with open(os.path.join(self.BIN, "screen-check"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertTrue(text.startswith("#!"), "scope: bin/screen-check is no script")
        code, out = self.child(("tools/check-pages.sh", text)).run("design")
        self.assertIn("  own shared tool: pass - ", out, "the names are what mark a copy, and this one is renamed")
        self.assertEqual(code, 0, out)

    def test_a_test_a_config_a_document_or_another_name_is_no_copy(self):
        for rel in ("tests/screen-check.sh", "test/fixtures/duo-fold.py", "tools/ios-ship.json", "docs/screen-check.md",
                    "tools/screen-check-notes.sh", "tools/shoot-server.mjs", "scripts/my-duo-fold.sh",
                    "node_modules/x/screen-check.sh", ".claude/skills/x/screen-check.sh"):
            with self.subTest(rel):
                code, out = self.child((rel, "x\n")).run("design")
                self.assertEqual([row for row in self.rows(out, "own shared tool") if ": pass - " not in row], [], out)
                self.assertEqual(code, 0, out)


STARTER = os.path.join(os.path.dirname(HERE), "skills", "ios-apps", "scripts", "new_app.py")


def write_starter(repo):
    """`repo` with the tree the ios-apps starter writes."""
    dest = os.path.join(repo.root, "app")
    subprocess.run([sys.executable, STARTER, dest, "--name", "Tally", "--bundle-id", "dev.example.tally",
                    "--repo-url", "https://github.com/example/tally.git"], check=True, capture_output=True)
    for base, _, files in os.walk(dest):
        for name in files:
            rel = os.path.relpath(os.path.join(base, name), dest).replace(os.sep, "/")
            with open(os.path.join(base, name), encoding="utf-8") as handle:
                repo.write(rel, handle.read())
    shutil.rmtree(dest)
    return repo


UI_PUSH = "  push:\n    branches: [main]\n"
UI_PULL = "  pull_request:\n"
UI_HAND = "  workflow_dispatch:\n"
UI_CRON = "  schedule:\n    - cron: '0 6 * * 1'\n"
UI_QUEUE = "  merge_group:\n"
UI_LABELED = "  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review, labeled]\n"
UI_LABEL = "contains(github.event.pull_request.labels.*.name, 'ui-tests')"


def ui_job(name="ui", condition=None, run="make ui-test", runner="macos-26", needs=""):
    """One job of a workflow. `condition`: its `if:` expression. `needs`: the text after `needs: `."""
    if_line = "    if: ${{ %s }}\n" % condition if condition else ""
    if_line = ("    needs: %s\n" % needs if needs else "") + if_line
    return "  %s:\n%s    runs-on: %s\n    steps:\n      - run: %s\n" % (name, if_line, runner, run)


def ui_flow(on, *jobs, env="", env_last=False):
    """A workflow with the triggers `on` (the lines under `on:`) and `jobs`. `env`: a workflow-level UI command, which
    `env_last` writes below `jobs:`."""
    head = "env:\n  UI_RUN: %s\n" % env if env else ""
    body = "jobs:\n%s" % ("".join(jobs) or ui_job())
    return "name: ui\non:\n%s%s" % (on, body + head if env_last else head + body)


class Ios(unittest.TestCase):
    """The starter's tree is the gold standard. Each case adds one drift and reads its line."""

    def gold(self):
        return write_starter(Repo(self))

    def text(self, repo, rel):
        with open(os.path.join(repo.root, *rel.split("/")), encoding="utf-8") as handle:
            return handle.read()

    def edit(self, repo, rel, old, new):
        text = self.text(repo, rel)
        self.assertIn(old, text)
        return repo.write(rel, text.replace(old, new))

    def red(self, repo, line):
        code, out = repo.run("ios")
        self.assertEqual(code, 1, out)
        self.assertIn(line, out)
        return out

    # The `test diagnostics` item: every xcodebuild test run carries `-collect-test-diagnostics never`.
    # A failed UI test otherwise starts a simctl diagnose of up to 10 minutes. One pass line, one gap line per file list.
    DIAG_PASS = "  test diagnostics: pass - every xcodebuild test run sets -collect-test-diagnostics never\n"

    @staticmethod
    def diag_gap(*files):
        return "  test diagnostics: gap - %s runs xcodebuild test without -collect-test-diagnostics never\n" % ", ".join(files)

    def make_run(self, recipe):
        """The gold plus a Makefile target `ui-run` that holds `recipe`, one tab-led recipe line per line of it."""
        body = "".join("\t%s\n" % line for line in recipe.split("\n"))
        return self.edit(self.gold(), "Makefile", "phone:\n", "ui-run:\n" + body + "\nphone:\n")

    def flagged(self, definitions, recipe="xcodebuild test -scheme X $(FLAGS)"):
        """The gold with `recipe` as the ui-run recipe, and `definitions` (Makefile lines) above the phone target."""
        return self.edit(self.make_run(recipe), "Makefile", "phone:\n", definitions + "\nphone:\n")

    def diag_pass(self, repo):
        code, out = repo.run("ios")
        self.assertEqual(code, 0, out)
        self.assertIn(self.DIAG_PASS, out)

    def test_the_starter_tree_is_in_shape(self):
        code, out = self.gold().run("ios")
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith("ios: in shape"), out)
        self.assertEqual(out.count(": pass"), 12, out)
        self.assertIn("  github route: pass - %s: job iphone" % self.IPHONE, out)
        self.assertIn("  ui wait: pass - native/TallyUITests/UIWait.swift equals", out)
        self.assertIn(self.DIAG_PASS, out)  # the gold runs its UI tests through sim-test, which adds the flag

    def test_no_ios_app_is_na(self):
        code, out = Repo(self).write("Package.swift", "// swift-tools-version: 6.2\n").write("Makefile").run("ios")
        self.assertEqual(code, 0, out)
        self.assertIn("ios: n/a", out)

    def test_floating_ci_runner_is_red(self):
        repo = self.edit(self.gold(), ".github/workflows/ios.yml", "runs-on: macos-26", "runs-on: macos-latest")
        self.red(repo, "ci runner: gap - .github/workflows/ios.yml: macos-latest")
        # `xcode-latest` floats too, and a pinned job in another workflow does not hide it.
        with self.subTest("xcode-latest beside a pinned job"):
            repo = self.gold().write(self.SECOND, self.SHIP_JOB.replace("xcode-27", "xcode-latest"))
            self.red(repo, "ci runner: gap - %s: xcode-latest" % self.SECOND)

    FLOW_GAP = "ci runner: gap - .github/workflows/ios.yml: "
    SECOND = ".github/workflows/testflight-extra.yml"
    RECORD = "docs/decisions/ios-runner.md"
    SHIP_JOB = "on: workflow_dispatch\njobs:\n  ship:\n    runs-on: xcode-27\n    steps:\n      - run: make testflight\n"

    IPHONE = ".github/workflows/iphone.yml"

    def ios_flow_only(self):
        """The starter without its on-demand iphone.yml, which runs on xcode-27 and states the SDK. A case about the one
        runner of ios.yml needs no second macOS workflow beside it."""
        repo = self.gold()
        self.assertIn("runs-on: xcode-27", self.text(repo, self.IPHONE))  # scope: the file held a macOS job
        return repo.git("rm", "-q", "-f", self.IPHONE)

    def on_runner(self, runner, comment=""):
        """The starter with its one macOS job, in ios.yml, on `runner`, and `comment` (whole lines) at the top of it."""
        repo = self.edit(self.ios_flow_only(), self.FLOW, "runs-on: macos-26", "runs-on: " + runner)
        return repo.write(self.FLOW, comment + self.text(repo, self.FLOW)) if comment else repo

    def record(self, repo, text):
        """`repo` rolled out, with one decision record that holds `text`."""
        return repo.write(EXTRAS, '{"kinds": {}, "rolled-out": true}').write(self.RECORD, "# Runner\n\n" + text)

    def stated_pass(self, repo, where):
        """`ci runner` passes, and its line names the label and the file of the statement."""
        line = self.line(repo, "ci runner")
        self.assertTrue(line.startswith("ci runner: pass - "), "a stated xcode-27 does not pass: " + line)
        self.assertIn("xcode-27", line)
        self.assertIn(where, line, "the pass line does not name the statement's file: " + line)

    def unstated_gap(self, repo):
        """`ci runner` is a gap on xcode-27, and its text says what to write: the label beside the word SDK."""
        line = self.line(repo, "ci runner")
        self.assertTrue(line.startswith(self.FLOW_GAP + "xcode-27"), line)
        self.assertIn("SDK", line, "the gap does not say what to write: " + line)

    def test_a_preview_xcode_label_passes_only_when_the_repo_states_its_sdk(self):
        # GitHub's preview Mac images are labelled `xcode-N`. With no statement of the SDK, such a label is a gap.
        for runner in ("xcode-27", '"xcode-27"', "[self-hosted, xcode-27]"):
            with self.subTest(runner=runner):
                self.unstated_gap(self.on_runner(runner))
        for runner in ("my-xcode-tools", "xcode-tools", "ubuntu-latest  # not xcode-27"):
            with self.subTest(not_macos=runner):
                line = self.line(self.cannot_build(runner), "ci runner")
                self.assertTrue(line.startswith("ci runner: gap - no workflow runs on macOS"), line)
        # A workflow comment block that states the SDK passes the newer label.
        block = "# The app needs the iOS 27.1 SDK.\n#   xcode-27 holds it; macos-26 does not.\n"
        with self.subTest("one adjacent comment block"):
            self.stated_pass(self.on_runner("xcode-27", block), self.FLOW)
        with self.subTest("a mixed runs-on expression"):
            mixed = "${{ needs.scope.outputs.ios == 'true' && 'xcode-27' || 'ubuntu-latest' }}"
            self.stated_pass(self.on_runner(mixed, block), self.FLOW)
        with self.subTest("a comment after a lone quote in text"):
            repo = self.edit(self.on_runner("xcode-27"), self.FLOW, "run: make app-build",
                             "name: Don't skip the build\n        # xcode-27 for the iOS 27.1 SDK\n        run: make app-build")
            self.stated_pass(repo, self.FLOW)
        with self.subTest("one statement in another workflow serves every workflow"):
            repo = self.on_runner("xcode-27").write(self.SECOND, block + self.SHIP_JOB)
            self.stated_pass(repo, self.SECOND)
        # So does a paragraph of a decision record.
        paragraph = "The CI job runs on `xcode-27`, because the app\nneeds the iOS 27.1 SDK.\n"
        with self.subTest("one paragraph of a decision record"):
            self.stated_pass(self.record(self.on_runner("xcode-27"), paragraph), self.RECORD)
        # A label and `SDK` that are no one statement keep the gap.
        comments = {
            "two comment blocks": "# This job runs on xcode-27.\n\n# It needs the iOS 27.1 SDK.\n",
            "another label": "# xcode-28 holds the iOS 28 SDK.\n",
            "a longer label": "# xcode-270 holds the iOS 27.1 SDK.\n",
        }
        for name, comment in comments.items():
            with self.subTest(comment=name):
                self.unstated_gap(self.on_runner("xcode-27", comment))
        with self.subTest("a `#` inside a quoted string is no comment"):
            repo = self.edit(self.on_runner("xcode-27"), self.FLOW, "run: make app-build",
                             'run: echo "# xcode-27 for the iOS 27.1 SDK"\n      - run: make app-build')
            self.unstated_gap(repo)
        with self.subTest("two paragraphs of a record"):
            paragraphs = "The job runs on xcode-27.\n\nIt needs the iOS 27.1 SDK.\n"
            self.unstated_gap(self.record(self.on_runner("xcode-27"), paragraphs))
        # A statement passes only its own newer label.
        stated = "# xcode-27 holds the iOS 27.1 SDK.\n# Not xcode-26 or xcode-16, which hold an older SDK.\n"
        with self.subTest("the stated newer label"):
            self.stated_pass(self.on_runner("xcode-27", stated), self.FLOW)
        for runner in ("xcode-16", "xcode-26", "xcode-latest", "macos-latest"):
            with self.subTest(stays_a_gap=runner):
                line = self.line(self.on_runner(runner, stated), "ci runner")
                self.assertTrue(line.startswith("ci runner: gap - "), line)
        with self.subTest("macos-latest beside a stated xcode-27"):
            line = self.line(self.on_runner("macos-latest", stated).write(self.SECOND, self.SHIP_JOB), "ci runner")
            self.assertTrue(line.startswith(self.FLOW_GAP + "macos-latest"), line)
            self.assertNotIn(self.SECOND + ": xcode-27", line, "a stated label is still listed: " + line)
        # Each macOS label of one line is graded on its own, so a stated xcode-27 hides none beside it.
        expression = "${{ matrix.ios && 'xcode-27' || '%s' }}"
        matrix = "${{ matrix.os }}\n    strategy:\n      matrix:\n        os: [xcode-27, %s]"
        for form, runner in (("an expression", expression), ("a matrix flow list", matrix)):
            for other in ("macos-latest", "xcode-16"):
                with self.subTest(one_line=form, beside=other):
                    line = self.line(self.on_runner(runner % other, stated), "ci runner")
                    self.assertTrue(line.startswith(self.FLOW_GAP + other), "the second label is not graded: " + line)
            for other in ("ubuntu-latest", "macos-26"):
                with self.subTest(one_line=form, good_beside=other):
                    self.stated_pass(self.on_runner(runner % other, stated), self.FLOW)
        with self.subTest("a label in a comment on that line"):
            self.stated_pass(self.on_runner("xcode-27  # not macos-latest or xcode-16", stated), self.FLOW)

    # The CI exemption form (skills/ios-apps): one JSON object at tools/ios-ci-exemption.json, with non-empty string `sdk` and
    # `reason`. A valid form waives the app compile only: `ci checks` passes as `exempt: <sdk>` on a tree whose macOS job cannot
    # compile the app. It never waives the macOS runner. A broken form grades both gap, and names the problem. A floating macOS
    # image stays a gap.
    EXEMPT_FORM = load_probes().IOS_CI_EXEMPTION  # the probe's one home of the path
    VALID_FORM = {"sdk": "iOS 27.1", "reason": "Degen builds with the iOS 27 SDK"}
    BROKEN_FORMS = (  # (the form's text, the keys its detail must name)
        ('{"sdk": "iOS 27.1"}', ("reason",)),
        ('{"reason": "Degen builds with the iOS 27 SDK"}', ("sdk",)),
        ('{"sdk": "", "reason": "Degen builds with the iOS 27 SDK"}', ("sdk",)),
        ('{"sdk": "iOS 27.1", "reason": ""}', ("reason",)),
        ('{"sdk": 27.1, "reason": "Degen builds with the iOS 27 SDK"}', ("sdk",)),
        ("{}", ("sdk", "reason")),
        ('{"sdk": "iOS 27.1", "reason": "Degen builds with the iOS 27 SDK"', ()),  # cut short: invalid JSON
        ('["iOS 27.1"]', ()),  # JSON, but no object
        ("", ()),  # a 0-byte file
    )

    def put_form(self, repo, data, staged=True):
        """`data` (bytes) at the form path. Staged: the author added it. Not staged: on disk only, so the form is untracked."""
        full = os.path.join(repo.root, *self.EXEMPT_FORM.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(data)
        return repo.git("add", "-f", self.EXEMPT_FORM) if staged else repo

    def with_form(self, repo, text, staged=True):
        return self.put_form(repo, text.encode("utf-8"), staged)

    def cannot_build(self, runner="ubuntu-latest"):
        """The starter with its one macOS job on `runner` and no compile step: a tree that cannot build the app on macos-26."""
        repo = self.edit(self.ios_flow_only(), self.FLOW, "runs-on: macos-26", "runs-on: " + runner)
        return self.edit(repo, self.FLOW, "run: make app-build", "run: echo no compile")

    def line(self, repo, item):
        """The whole line of one item of the ios group, `<item>: <grade> - <detail>`. Scope first: the run must judge an iOS app."""
        code, out = repo.run("ios")
        self.assertFalse(out.startswith("ios: n/a"), out)
        found = [raw.strip() for raw in out.splitlines() if raw.startswith("  %s:" % item)]
        self.assertEqual(len(found), 1, "no single '%s' line in:\n%s" % (item, out))
        return found[0]

    def test_a_valid_exemption_form_waives_only_the_app_compile_on_a_tree_that_cannot_build(self):
        bare = self.cannot_build()  # green control: without the form, both items are gaps
        for item in ("ci runner", "ci checks"):
            line = self.line(bare, item)
            self.assertTrue(line.startswith(item + ": gap - "), line)
        for sdk, reason in (("iOS 27.1", "Degen builds with the iOS 27 SDK"),
                            ("iOS 27.0", "Needs the SDK, see https://example.com/issue #12"),  # `#` after a space, inside a JSON string
                            ("iOS 27.1", "Degen builds with the iOS 27 SDK. " * 40)):  # a full-size reason
            with self.subTest(sdk=sdk, reason_chars=len(reason)):
                repo = self.with_form(self.cannot_build(), json.dumps({"sdk": sdk, "reason": reason}))
                # The form waives the app compile: ci checks passes as exempt, its package tests and pull_request workflow still counted.
                line = self.line(repo, "ci checks")
                self.assertTrue(line.startswith("ci checks: pass - exempt: %s" % sdk), line)
                # The form does not waive the macOS runner: this tree has no macOS workflow, so ci runner stays a gap.
                line = self.line(repo, "ci runner")
                self.assertTrue(line.startswith("ci runner: gap - no workflow runs on macOS"), line)

    def test_a_valid_form_does_not_pass_a_tree_with_no_macos_workflow(self):
        # The form waives the app compile, not the macOS runner. A macOS job on ubuntu-latest, or no workflow at all, is a gap.
        removed = self.ios_flow_only()
        removed.git("rm", "-q", "-f", self.FLOW)
        self.assertFalse(os.path.exists(os.path.join(removed.root, *self.FLOW.split("/"))))  # scope: no workflow file is left
        for label, repo in (("the macOS job on ubuntu-latest", self.cannot_build()), ("no workflow file", removed)):
            with self.subTest(tree=label):
                line = self.line(self.with_form(repo, json.dumps(self.VALID_FORM)), "ci runner")
                self.assertTrue(line.startswith("ci runner: gap - no workflow runs on macOS"), line)

    def test_a_valid_form_does_not_waive_the_package_tests(self):
        # The form waives the app compile and nothing else: a Kit package with no package-test step stays a gap.
        repo = self.edit(self.gold(), self.FLOW, "run: make kit-test", "run: echo skipped")
        line = self.line(self.with_form(repo, json.dumps(self.VALID_FORM)), "ci checks")
        self.assertTrue(line.startswith("ci checks: gap - "), line)
        self.assertIn("no workflow runs the package tests", line, line)

    def test_a_valid_form_does_not_waive_the_pull_request_workflow(self):
        # The form waives the app compile and nothing else: a tree with no pull_request workflow stays a gap.
        repo = self.edit(self.gold(), self.FLOW, "  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review]\n", "")
        self.assertNotIn("  pull_request:", self.text(repo, self.FLOW))  # scope: the workflow no longer runs on pull requests
        line = self.line(self.with_form(repo, json.dumps(self.VALID_FORM)), "ci checks")
        self.assertTrue(line.startswith("ci checks: gap - "), line)
        self.assertIn("no pull_request workflow", line, line)

    def test_a_valid_form_waives_the_compile_on_a_pinned_tree_with_package_tests(self):
        # Green control: a pinned macOS job that runs the package tests and skips the compile. The form passes ci checks as
        # exempt, and ci runner stays on its pin.
        repo = self.with_form(self.cannot_build("macos-26"), json.dumps(self.VALID_FORM))
        self.assertEqual(self.grade(repo, "ci runner"), "pass", self.line(repo, "ci runner"))
        line = self.line(repo, "ci checks")
        self.assertTrue(line.startswith("ci checks: pass - exempt: iOS 27.1"), line)

    def test_a_broken_exemption_form_grades_both_items_gap_and_names_the_problem(self):
        for text, keys in self.BROKEN_FORMS:
            repo = self.with_form(self.cannot_build(), text)
            for item in ("ci runner", "ci checks"):
                with self.subTest(form=text, item=item):
                    line = self.line(repo, item)
                    self.assertTrue(line.startswith(item + ": gap - "), line)
                    detail = line.split(" - ", 1)[1]
                    self.assertIn(self.EXEMPT_FORM, detail, line)
                    for key in keys:
                        self.assertIn(key, detail, line)

    def test_a_broken_exemption_form_is_a_gap_on_a_tree_that_builds(self):
        # A broken form grades both items gap with no condition on the tree: the plain reading of the form rule, which a builder may narrow.
        repo = self.with_form(self.gold(), '{"sdk": "iOS 27.1"}')
        for item in ("ci runner", "ci checks"):
            with self.subTest(item=item):
                line = self.line(repo, item)
                self.assertTrue(line.startswith(item + ": gap - "), line)
                self.assertIn(self.EXEMPT_FORM, line, line)

    def test_a_valid_form_does_not_excuse_a_floating_macos_runner(self):
        # Green control: a floating image is a gap on main too. A builder that returns `exempt` before this check turns it red.
        repo = self.with_form(self.cannot_build("macos-latest"), json.dumps(self.VALID_FORM))
        line = self.line(repo, "ci runner")
        self.assertTrue(line.startswith("ci runner: gap - .github/workflows/ios.yml: macos-latest"), line)
        self.assertNotIn("exempt", line, line)

    def test_a_valid_form_on_a_tree_that_builds_leaves_it_in_shape(self):
        # Green control: the form changes nothing on a tree that passes, so the starter tree still exits 0.
        repo = self.with_form(self.gold(), json.dumps(self.VALID_FORM))
        code, out = repo.run("ios")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.grade(repo, "ci runner"), "pass", out)

    def test_an_untracked_exemption_form_is_no_form(self):
        repo = self.with_form(self.cannot_build(), json.dumps(self.VALID_FORM), staged=False)
        # Scope first: the form is on disk, and the index does not hold it.
        self.assertTrue(os.path.isfile(os.path.join(repo.root, *self.EXEMPT_FORM.split("/"))))
        indexed = subprocess.run(["git", "-C", repo.root, "ls-files"], capture_output=True, text=True, check=True).stdout.split("\n")
        self.assertNotIn(self.EXEMPT_FORM, indexed)
        for item in ("ci runner", "ci checks"):
            with self.subTest(item=item):
                line = self.line(repo, item)
                self.assertTrue(line.startswith(item + ": gap - "), line)
                self.assertIn(self.EXEMPT_FORM, line, "the gap does not name the form: " + line)
                self.assertIn("untracked", line, "the gap does not say the form is untracked: " + line)

    def test_a_form_path_that_is_a_directory_or_not_utf8_is_a_gap_naming_it(self):
        directory = self.gold().write(self.EXEMPT_FORM + "/README.md", "not a form\n")
        utf16 = self.put_form(self.gold(), json.dumps(self.VALID_FORM).encode("utf-16"))
        # Scope first: the path is a directory, and the UTF-16 bytes do not decode as UTF-8.
        self.assertTrue(os.path.isdir(os.path.join(directory.root, *self.EXEMPT_FORM.split("/"))))
        with open(os.path.join(utf16.root, *self.EXEMPT_FORM.split("/")), "rb") as handle:
            raw = handle.read()
        with self.assertRaises(UnicodeDecodeError):
            raw.decode("utf-8")
        for label, repo in (("a directory", directory), ("UTF-16 text", utf16)):
            for item in ("ci runner", "ci checks"):
                with self.subTest(form=label, item=item):
                    line = self.line(repo, item)
                    self.assertTrue(line.startswith(item + ": gap - "), line)
                    self.assertIn(self.EXEMPT_FORM, line, "the gap does not name the form: " + line)

    def test_a_utf8_bom_before_a_valid_form_is_accepted(self):
        bom = b"\xef\xbb\xbf"
        forms = (json.dumps(self.VALID_FORM), json.dumps({"sdk": "iOS 27.1", "reason": "Degen builds with the iOS 27 SDK. " * 40}))
        for form in forms:
            with self.subTest(form_chars=len(form)):
                repo = self.put_form(self.cannot_build("macos-26"), bom + form.encode("utf-8"))
                # Scope first: the file opens with the BOM, and the rest is a JSON object.
                with open(os.path.join(repo.root, *self.EXEMPT_FORM.split("/")), "rb") as handle:
                    raw = handle.read()
                self.assertTrue(raw.startswith(bom), "the fixture has no BOM")
                self.assertIsInstance(json.loads(raw[len(bom):].decode("utf-8")), dict)
                line = self.line(repo, "ci checks")
                self.assertTrue(line.startswith("ci checks: pass - exempt: iOS 27.1"), line)

    def test_ios_apps_skill_names_the_exemption_form_and_the_ios_26_5_sdk(self):
        with open(os.path.join(os.path.dirname(HERE), "skills", "ios-apps", "SKILL.md"), encoding="utf-8") as handle:
            rows = [row for row in handle.read().splitlines() if row.startswith("|") and self.EXEMPT_FORM in row]
        self.assertTrue(rows, "no SKILL.md table row names the one CI exemption form")
        for row in rows:
            self.assertIn("26.5", row, "the SKILL.md row that names the form does not say the iOS 26.5 SDK")

    def test_a_missing_or_changed_ui_wait_copy_is_a_warning_and_never_a_miss(self):
        helper, launch = "native/TallyUITests/UIWait.swift", "native/TallyUITests/LaunchTests.swift"
        template = os.path.join(os.path.dirname(HERE), "skills", "ios-apps", "templates", "native",
                                "__APP__UITests", "UIWait.swift.tmpl")

        def warned(repo):
            code, out = repo.run("ios")
            self.assertEqual(code, 0, out)
            self.assertTrue(out.startswith("ios: in shape"), out)
            return [line for line in out.splitlines() if "UIWait" in line and "warning" in line]

        def without(repo, *rels):
            for rel in rels:
                if os.path.exists(os.path.join(repo.root, *rel.split("/"))):
                    repo.git("rm", "-qf", rel)
            return repo

        repo = without(self.gold(), helper)
        self.assertTrue(warned(repo), "UI tests with no UIWait.swift get no warning")
        self.assertTrue(os.path.exists(template), "the starter has no UIWait.swift.tmpl to compare with")
        with open(template, encoding="utf-8") as handle:
            shared = handle.read()
        self.assertTrue(warned(repo.write(helper, shared + "\n")), "a copy that differs by one byte gets no warning")
        self.assertEqual(warned(repo.write(helper, shared)), [], "an equal copy is warned about")

        def checked_out_crlf(text):
            # Bytes, so no platform changes the line ends again.
            data = text.replace("\n", "\r\n").encode("utf-8")
            self.assertTrue(b"\r\n" in data and b"\r\r" not in data, "the fixture is not a CRLF copy")
            with open(os.path.join(repo.root, *helper.split("/")), "wb") as handle:
                handle.write(data)
            return warned(repo)

        self.assertNotIn("\r", shared)
        self.assertEqual(checked_out_crlf(shared), [], "an equal copy with CRLF line ends is warned about")
        self.assertTrue(checked_out_crlf(shared + "\n"), "a changed copy with CRLF line ends gets no warning")
        bare = without(self.gold(), helper, launch)
        self.assertFalse(os.path.exists(os.path.join(bare.root, "native", "TallyUITests", "LaunchTests.swift")))
        self.assertEqual(warned(bare), [], "an app with no UI tests is named")

    def test_ui_tests_are_found_in_swift_code_and_not_in_its_comments(self):
        repo = self.gold()
        for name in ("LaunchTests.swift", "UIWait.swift"):
            path = "native/TallyUITests/" + name
            if os.path.exists(os.path.join(repo.root, *path.split("/"))):
                repo.git("rm", "-qf", path)
        extra = "native/TallyUITests/Extra.swift"

        def waits(source):
            _, out = repo.write(extra, source).run("ios")
            return [line for line in out.splitlines() if line.startswith("  ui wait:")]

        self.assertEqual(waits("// XCUIApplication\n/* XCUIApplication\n   XCUIApplication */\n"), [],
                         "a comment alone counts as a UI test")
        for name, source in (("plain string", 'let a = "XCUIApplication"\n'),
                             ("multi-line string", 'let a = """\nXCUIApplication\n"""\n'),
                             ("raw string", 'let a = #"a "XCUIApplication" b"#\n')):
            with self.subTest(only_in=name):
                self.assertEqual(waits(source), [], "XCUIApplication in a %s alone counts as a UI test" % name)
        for name, before in (("line comment opener in a string", 'let a = "//"; '),
                             ("block comment opener in a string", 'let a = "/*"\n'),
                             ("multi-line string", 'let a = """\n/* it\'s\n"""\n'),
                             ("lone quote in a string", 'let a = "\'"\n')):
            with self.subTest(name):
                found = waits(before + "let app = XCUIApplication()\n")
                self.assertEqual([line[:19] for line in found], ["  ui wait: warning "],
                                 "the UI test after a %s is not found" % name)

    # The `github route` item (decision iphone-runs-in-two-places): one job, started by the label `iphone-ci` or by hand,
    # runs the slow tests or the pictures on a GitHub Mac through actions/sim-boot. A warning, never counted.
    STARTED = "    if: github.event_name == 'workflow_dispatch' || github.event.label.name == 'iphone-ci'\n"
    BY_LABEL = "  pull_request:\n    types: [labeled]\n"
    BOOT = "        uses: swlshiv/claude-settings/actions/sim-boot@stable\n"
    SLOW_RUN = "        run: make native-check\n"

    def route(self, *swaps):
        """The starter with each (old, new) swap made in its iphone.yml."""
        repo = self.gold()
        for old, new in swaps:
            self.edit(repo, self.IPHONE, old, new)
        return repo

    # A repo's own targets that run its UI tests or take its pictures, in the shapes of degen, mailaudit and home.
    OWN_TARGETS = {
        "native-ui": "SIM_TEST ?= $(HOME)/.claude/bin/sim-test\nPY ?= python3\nUI_BASE ?= origin/main\n"
                     "native-ui: native-ui-run\nnative-ui-run:\n\tscripts/native_ui_run.sh $(UI_BASE) $(SIM_TEST) $(PY)\n",
        "ui-a": "UI_TEST ?= sim-test\nui-a: project\n"
                "\tcd $(NATIVE) && $(UI_TEST) -project $(APP).xcodeproj -scheme $(APP)\n",
        "screen-check": "SCREEN_CHECK ?= $(HOME)/.claude/bin/screen-check\nscreen-check:\n\t$(SCREEN_CHECK) --theme light\n",
        "native-echo": "native-echo:\n\techo \"next: sim-test\"\n",
    }
    UI_SCRIPT = ('#!/bin/sh\nsim_test=$2\n'
                 'hold() {\n  (cd native && "$sim_test" --device duo --hold -- "$@")\n}\n'
                 'hold -project Tally.xcodeproj -scheme Tally\n')

    def own_target(self, name, script=UI_SCRIPT):
        """The starter whose iphone.yml runs `make <name>`, with that target of OWN_TARGETS in its Makefile."""
        repo = self.route((self.SLOW_RUN, "        run: make %s\n" % name))
        repo.write("scripts/native_ui_run.sh", script)
        return self.edit(repo, "Makefile", "phone:\n", self.OWN_TARGETS[name] + "\nphone:\n")

    def route_line(self, repo):
        """The `github route` line. It changes neither the group's verdict nor the exit code."""
        line = self.line(repo, "github route")
        code, out = repo.run("ios")
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith("ios: in shape"), out)
        return line

    def test_a_label_or_hand_job_on_a_github_mac_through_sim_boot_is_the_github_route(self):
        cases = (
            ("by hand only", (("  pull_request:\n    types: [labeled]\n", ""), (self.STARTED, ""))),
            ("by label only", (("  workflow_dispatch:\n", ""),
                               (self.STARTED, "    if: github.event.label.name == 'iphone-ci'\n"))),
            ("by the label list", (("  workflow_dispatch:\n", ""), (self.STARTED,
                "    if: contains(github.event.pull_request.labels.*.name, 'iphone-ci')\n"))),
            ("the pinned image", (("runs-on: xcode-27", "runs-on: macos-26"), ("{devices: duo}", "{devices: pro}"))),
            ("sim-boot at a commit", (("actions/sim-boot@stable", "actions/sim-boot@" + PIN),)),
            ("the UI target", ((self.SLOW_RUN, "        run: make ui-test\n"),)),
            ("sim-test itself", ((self.SLOW_RUN, "        run: cd native && sim-test -scheme Tally\n"),)),
            ("pictures", ((self.SLOW_RUN, "        run: |\n          mkdir -p \"$RUNNER_TEMP/shots\"\n"
                                          "          TMPDIR=\"$RUNNER_TEMP/shots\" screen-check\n"),)),
            ("a comment opener in a string before the run", (
                (self.SLOW_RUN, "        run: |\n          echo \"/* # //\"\n          make native-check\n"),)),
            ("a lone quote in a step name", (("      - name: Every check, UI tests included\n",
                                              "      - name: Don't skip a check\n"),)),
            ("make screen-check", ((self.SLOW_RUN, "        run: make screen-check\n"),)),
            ("a needed job that runs on each start", (("jobs:\n", "jobs:\n  gate:\n    runs-on: ubuntu-latest\n"
                "    steps:\n      - run: echo go\n"), (self.STARTED, self.STARTED + "    needs: gate\n"))),
        )
        passes = "github route: pass - %s: job iphone" % self.IPHONE
        for case, swaps in cases:
            with self.subTest(case=case):
                self.assertEqual(self.route_line(self.route(*swaps)), passes)
        for name in ("native-ui", "ui-a", "screen-check"):
            with self.subTest(case="the repo's own target " + name):
                self.assertEqual(self.route_line(self.own_target(name)), passes)

    def test_a_job_that_is_not_the_github_route_is_an_uncounted_warning(self):
        other_label = (self.STARTED, "    if: github.event.label.name == 'ui-tests'\n")
        cases = (
            ("starts on a push only", (("  pull_request:\n    types: [labeled]\n  workflow_dispatch:\n", UI_PUSH),
                                       (self.STARTED, ""))),
            ("starts on each pull request", (("  pull_request:\n    types: [labeled]\n  workflow_dispatch:\n",
                                              UI_PULL), (self.STARTED, ""))),
            ("another label, no hand start", (("  workflow_dispatch:\n", ""), other_label)),
            ("the label named in a comment only", (("  workflow_dispatch:\n", ""), (self.STARTED,
                "    # iphone-ci\n    if: github.event.label.name == 'ui-tests'\n"))),
            ("the if asks for a hand run that `on:` lacks", (
                (self.BY_LABEL + "  workflow_dispatch:\n", self.BY_LABEL),
                (self.STARTED, "    if: github.event_name == 'workflow_dispatch'\n"))),
            ("a job that never runs", ((self.STARTED, "    if: false\n"),)),
            ("a step that never runs", ((self.SLOW_RUN, "        if: false\n" + self.SLOW_RUN),)),
            ("a Linux runner", (("runs-on: xcode-27", "runs-on: ubuntu-latest"),)),
            ("a simulator of the repo's own", ((self.BOOT + "        with: {devices: duo}\n",
                                                "        run: scripts/boot.sh\n"),)),
            ("sim-boot in a comment only", ((self.BOOT + "        with: {devices: duo}\n",
                "        run: echo boot  # uses: swlshiv/claude-settings/actions/sim-boot@stable\n"),)),
            ("sim-boot and the tests in two jobs", (
                ("      - name: Every check, UI tests included\n",
                 "  tests:\n" + self.STARTED + "    runs-on: xcode-27\n    steps:\n      - name: Every check\n"),)),
            ("no slow test and no picture", ((self.SLOW_RUN, "        run: make kit-test app-build\n"),)),
            ("the target in a comment only", ((self.SLOW_RUN, "        run: make kit-test  # make native-check\n"),)),
            ("the target in printed text", ((self.SLOW_RUN, "        run: echo \"next: make native-check\"\n"),)),
            ("the target in a step name only", ((self.SLOW_RUN, "        run: make kit-test\n"),
                ("name: Every check, UI tests included", "name: make native-check"))),
            ("a tool only looked up", ((self.SLOW_RUN, "        run: command -v sim-test\n"),)),
            ("a tool only asked for help", ((self.SLOW_RUN, "        run: sim-test --help\n"),)),
            ("a needed job that no label or hand start runs", (
                ("jobs:\n", "jobs:\n  gate:\n    if: github.event_name == 'push'\n    runs-on: ubuntu-latest\n"
                             "    steps:\n      - run: echo go\n  middle:\n    needs: gate\n    runs-on: ubuntu-latest\n"
                             "    steps:\n      - run: echo go\n"),
                (self.STARTED, self.STARTED + "    needs: middle\n"))),
        )
        # These trees also hold a `slow tests` gap, so only their route line is read.
        slow_too = ("starts on a push only", "starts on each pull request")
        for case, swaps in cases:
            with self.subTest(case=case):
                repo = self.route(*swaps)
                line = self.line(repo, "github route") if case in slow_too else self.route_line(repo)
                self.assertTrue(line.startswith("github route: warning - "), line)
        with self.subTest(case="a target of the repo that only names a tool"):
            line = self.route_line(self.own_target("native-echo"))
            self.assertTrue(line.startswith("github route: warning - "), line)
        with self.subTest(case="a script that only echoes the tool it was given"):
            echoed = self.UI_SCRIPT.replace('"$sim_test"', 'echo "$sim_test"')
            line = self.route_line(self.own_target("native-ui", echoed))
            self.assertTrue(line.startswith("github route: warning - "), line)
        with self.subTest(case="no such workflow"):
            line = self.route_line(self.ios_flow_only())
            self.assertTrue(line.startswith("github route: warning - "), line)
            self.assertIn("iphone-ci", line, "the warning does not name the label to add")
        with self.subTest(case="a workflow that cannot be read"):
            repo = self.gold().write(self.IPHONE, b"\xff\xfe\x00bad")
            found = [out.strip() for out in repo.run("ios")[1].splitlines() if out.startswith("  github route:")]
            self.assertEqual(len(found), 1, found)
            self.assertTrue(found[0].startswith("github route: warning - "), found[0])
            self.assertIn(self.IPHONE, found[0], "the warning does not name the unread file")

    def test_swift_5_mode_is_red(self):
        repo = self.edit(self.gold(), "native/project.yml", 'SWIFT_VERSION: "6.0"', "SWIFT_VERSION: 5.0")
        self.red(repo, "swift 6: gap - native/project.yml: SWIFT_VERSION 5.0")
        repo = self.edit(self.gold(), "native/TallyKit/Package.swift", "swift-tools-version: 6.2", "swift-tools-version: 5.9")
        self.red(repo, "swift 6: gap - native/TallyKit/Package.swift: swift-tools-version 5.9")
        repo = self.edit(self.gold(), "native/TallyKit/Package.swift", "    ]\n)", "    ],\n    swiftLanguageModes: [.v5]\n)")
        self.red(repo, "swift 6: gap - native/TallyKit/Package.swift: language mode 5")

    def test_missing_make_target_is_red(self):
        repo = self.edit(self.gold(), "Makefile", "native-check:", "batch-check:")
        self.red(repo, "make targets: gap - Makefile lacks native-check")
        code, out = Repo(self).write("ios/project.yml", "options:\n  deploymentTarget:\n    iOS: \"26.0\"\n").run("ios")
        self.assertIn("make targets: gap - no Makefile", out)

    def test_ship_wrapper_is_red(self):
        repo = self.edit(self.gold(), "Makefile", "\tios-ship testflight", "\ttools/testflight")
        self.red(repo, "ship path: gap - Makefile target does not call ios-ship: testflight")
        # A variable counts by its value. Only an unset SHIP or IOS_SHIP may stand unread.
        for definitions, name in (("", "$(SHIP)"), ("", "$(IOS_SHIP)"), ("IOS_SHIP ?= $(HOME)/.claude/bin/ios-ship\n", "$(IOS_SHIP)"),
                                  ("SHIP = ios-ship # not tools/ship.sh\n", "${SHIP}"), ("SHIP := ios-ship\nTOOL = $(SHIP)\n", "$(TOOL)")):
            with self.subTest(passes=name, definitions=definitions):
                repo = self.edit(self.gold(), "Makefile", "phone:\n\tios-ship install\n", definitions + "phone:\n\t%s install\n" % name)
                self.assertEqual(self.grade(repo, "ship path"), "pass")
        for definitions, name in (("SHIP := tools/ship.sh\n", "$(SHIP)"), ("IOS_SHIP ?= tools/ship.sh\n", "$(IOS_SHIP)"),
                                  ("SIMCTL := xcrun simctl\n", "$(SIMCTL)"), ("", "$(PIP)")):
            with self.subTest(gap=name, definitions=definitions):
                repo = self.edit(self.gold(), "Makefile", "phone:\n\tios-ship install\n", definitions + "phone:\n\t%s install\n" % name)
                self.red(repo, "ship path: gap - Makefile target does not call ios-ship: phone")
        # A tool the reader cannot resolve is unknown: a `$(shell ...)` value, or a variable an included file may set.
        for case, definitions, name in (
                ("a shell value", "SHIP ?= $(shell command -v ios-ship || echo ios-ship)\n", "$(SHIP)"),
                ("set in an included file", "include ship.mk\n", "$(SHIP_TOOL)")):
            with self.subTest(unknown=case):
                repo = self.edit(self.gold(), "Makefile", "phone:\n\tios-ship install\n", definitions + "phone:\n\t%s install\n" % name)
                repo.write("ship.mk", "SHIP_TOOL := ios-ship\n")
                self.assertEqual(self.grade(repo, "ship path"), "unknown")
        for definitions, name in (("include ship.mk\nSHIP_TOOL := tools/ship.sh\n", "$(SHIP_TOOL)"),
                                  ("include ship.mk\n", "tools/ship.sh")):
            with self.subTest(gap_beside_an_include=name):
                repo = self.edit(self.gold(), "Makefile", "phone:\n\tios-ship install\n", definitions + "phone:\n\t%s install\n" % name)
                self.red(repo.write("ship.mk", "OTHER := 1\n"), "ship path: gap - Makefile target does not call ios-ship: phone")

    def test_hand_kept_project_file_is_partial(self):
        repo = self.gold().write("native/Tally.xcodeproj/project.pbxproj", "SWIFT_VERSION = 6.0;\n")
        self.red(repo, "project file: partial - native/Tally.xcodeproj/project.pbxproj is tracked")

    def test_no_kit_package_is_partial(self):
        repo = self.gold()
        subprocess.run(["git", "-C", repo.root, "rm", "-q", "--cached", "native/TallyKit/Package.swift"], check=True)
        out = self.red(repo, "kit package: partial - no tracked Package.swift")
        self.assertIn("ci checks: pass - an app compile on each pull request", out)  # no package, so no package tests to want

    def test_ci_without_package_tests_or_app_compile_is_red(self):
        repo = self.edit(self.gold(), ".github/workflows/ios.yml", "run: make kit-test", "run: echo skipped")
        self.red(repo, "ci checks: gap - no workflow runs the package tests")
        repo = self.edit(self.gold(), ".github/workflows/ios.yml", "run: make app-build", "run: echo skipped")
        self.red(repo, "ci checks: gap - no workflow compiles the app")
        # A step name or an echo runs nothing, and `test-without-building` compiles nothing.
        with self.subTest("words in a step name and an echo"):
            repo = self.edit(self.gold(), self.FLOW, "- name: Kit package tests\n        run: make kit-test",
                             "- name: swift test and make kit-test\n        run: echo 'TODO swift test, make kit-test'")
            repo = self.edit(repo, self.FLOW, "- name: Compile the app\n        run: make app-build",
                             "- name: make app-build\n        run: echo 'TODO make app-build'")
            line = self.line(repo, "ci checks")
            self.assertIn("ci checks: gap - no workflow runs the package tests; no workflow compiles the app", line)
        with self.subTest("test-without-building"):
            repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: xcodebuild test-without-building "
                             "-scheme Tally -only-testing:TallyTests -collect-test-diagnostics never")
            self.assertIn("ci checks: gap - no workflow compiles the app", self.line(repo, "ci checks"))

        def matrix(values, command="${{ matrix.cmd }}"):
            repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: " + command)
            return self.edit(repo, self.FLOW, "    runs-on: macos-26\n",
                             "    runs-on: macos-26\n    strategy:\n      matrix:\n        cmd: %s\n" % values)

        with self.subTest("a matrix command whose list holds the compile is no gap"):
            self.assertIn(self.grade(matrix("[make app-build]"), "ci checks"), ("pass", "unknown"))
        with self.subTest("a matrix command that cannot be read is unknown"):
            self.assertEqual(self.grade(matrix("${{ fromJSON(vars.COMMANDS) }}"), "ci checks"), "unknown")
        with self.subTest(control="a matrix value as an argument is no command"):
            repo = matrix("${{ fromJSON(vars.COMMANDS) }}", "echo ${{ matrix.cmd }}")
            self.assertIn("ci checks: gap - no workflow compiles the app", self.line(repo, "ci checks"))
        with self.subTest(control="an unread command beside a compile"):
            repo = matrix("${{ fromJSON(vars.COMMANDS) }}", "${{ matrix.cmd }}\n      - run: make app-build")
            self.assertEqual(self.grade(repo, "ci checks"), "pass")

    def test_a_compile_that_no_unlabeled_ready_pull_request_starts_is_no_ci_check(self):
        # The `if:` of the template's macos job, read by job and key, so a new condition needs no edit here.
        found = re.search(r"^  macos:\n(?:    .*\n)*?(    if: \$\{\{ .+ \}\}\n)", self.text(self.gold(), self.FLOW), re.M)
        self.assertIsNotNone(found, "the template's macos job has no one-line if: ${{ }}")
        job_if = found.group(1)
        types = "    types: [opened, synchronize, reopened, ready_for_review]\n"
        label = "    if: ${{ contains(github.event.pull_request.labels.*.name, 'ios') }}\n"
        ready = job_if.replace(" }}\n", " && !github.event.pull_request.draft }}\n")
        with self.subTest(control="a ready pull request starts it"):
            self.assertEqual(self.grade(self.edit(self.gold(), self.FLOW, job_if, ready), "ci checks"), "pass")
        for case, edits in (("if: false", ((job_if, "    if: false\n"),)),
                            ("behind a label", ((job_if, label),)),
                            ("only a labeled event", ((job_if, label), (types, "    types: [labeled]\n")))):
            with self.subTest(case=case):
                repo = self.gold()
                for old, new in edits:
                    repo = self.edit(repo, self.FLOW, old, new)
                self.assertIn("ci checks: gap - no workflow runs the package tests; no workflow compiles the app",
                              self.line(repo, "ci checks"))
        lacks = "ci checks: gap - no workflow runs the package tests; no workflow compiles the app"
        main = "github.ref == 'refs/heads/main'"
        merged = "github.event.pull_request.merged == true"
        for expr in (main, "github.event_name == 'push' && " + main, merged):  # read, and false on a ready pull request
            with self.subTest(false_on_a_ready_pull_request=expr):
                repo = self.edit(self.gold(), self.FLOW, job_if, "    if: %s\n" % expr)
                self.assertIn(lacks, self.line(repo, "ci checks"))
        for expr in ("github.ref != 'refs/heads/main'", "github.event.pull_request.merged != true"):
            with self.subTest(true_on_a_ready_pull_request=expr):
                repo = self.edit(self.gold(), self.FLOW, job_if, "    if: %s\n" % expr)
                self.assertEqual(self.grade(repo, "ci checks"), "pass")
        for case, new in (("a >- block", "    if: >-\n      github.event_name == 'push'\n"),  # a gap when the block is read
                          ("a label through join", "    if: ${{ contains(join(github.event.pull_request.labels.*.name, ','), 'ios') }}\n")):
            with self.subTest(never_a_pass=case):
                repo = self.edit(self.gold(), self.FLOW, job_if, new)
                self.assertIn(self.grade(repo, "ci checks"), ("gap", "unknown"))
        unread = "    if: ${{ startsWith(vars.RUN_MAC, 'y') }}\n"
        with self.subTest(unread="a job"):
            repo = self.edit(self.gold(), self.FLOW, job_if, unread)
            self.assertRegex(self.line(repo, "ci checks"), r"^ci checks: unknown - .*\bmacos\b")
        with self.subTest(unread="a step"):
            repo = self.edit(self.gold(), self.FLOW, "- name: Compile the app\n",
                             "- name: Compile the app\n        if: ${{ startsWith(vars.RUN_MAC, 'y') }}\n")
            self.assertRegex(self.line(repo, "ci checks"), r"^ci checks: unknown - .*\bmacos\b")
        with self.subTest(control="an unread job beside a job that runs both"):
            repo = self.edit(self.gold(), self.FLOW, job_if, unread)
            repo = self.edit(repo, self.FLOW, "  all-jobs-passed:\n",
                             "  plain:\n    runs-on: macos-26\n    steps:\n      - run: make kit-test\n"
                             "      - run: make app-build\n  all-jobs-passed:\n")
            self.assertEqual(self.grade(repo, "ci checks"), "pass")

    def test_no_pull_request_workflow_waits_only_for_a_private_repo_with_no_required_check(self):
        on = "  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review]\n"

        def private(repo, visibility="private", required="none"):
            extras = {"kinds": {}}
            if os.path.isfile(os.path.join(repo.root, ".claude", "layout-extras.json")):
                extras = json.loads(self.text(repo, ".claude/layout-extras.json"))
            repo.write(".claude/layout-extras.json", json.dumps(dict(extras, visibility=visibility)))
            return repo.write(".github/stamp.json", json.dumps({"merge": {"requiredChecks": required}}))

        repo = private(self.edit(self.gold(), self.FLOW, on, ""))
        # Scope: the starter's iphone.yml stays, and its one pull_request trigger is the added label.
        self.assertIn("  pull_request:\n    types: [labeled]\n", self.text(repo, self.IPHONE))
        self.assertEqual(self.line(repo, "ci checks"),
                         "ci checks: known gap - waits for compliance: private repo, no required check")
        code, out = repo.run("ios")
        self.assertEqual(code, 0, out)
        for case, state in (("public", {"visibility": "public"}), ("a required check", {"required": "first-proof"})):
            with self.subTest(case=case):
                repo = private(self.edit(self.gold(), self.FLOW, on, ""), **state)
                self.red(repo, "ci checks: gap - no pull_request workflow")
        labeled = "  pull_request:\n    types: [labeled]\n"
        with self.subTest(case="private, a labeled-only workflow behind a test of the label list"):
            repo = private(self.edit(self.gold(), self.FLOW, on, ""))
            repo.write(self.IPHONE, ui_flow(labeled, ui_job(condition=UI_LABEL)))
            self.assertEqual(self.line(repo, "ci checks"),
                             "ci checks: known gap - waits for compliance: private repo, no required check")
        # A labeled-only workflow still counts when its job has no label test, and so does one that also runs on a push to the head.
        for case, triggers, condition in (
                ("labeled only, no label test", labeled, None),
                ("labeled beside synchronize", "  pull_request:\n    types: [synchronize, labeled]\n", UI_LABEL)):
            with self.subTest(case="private, " + case):
                repo = private(self.edit(self.gold(), self.FLOW, on, ""))
                repo.write(self.IPHONE, ui_flow(triggers, ui_job(condition=condition, run="make lint")))
                self.red(repo, "ci checks: gap - no workflow runs the package tests")
        with self.subTest(case="private, its only pull_request trigger in another workflow"):
            repo = private(self.edit(self.gold(), self.FLOW, on, ""))
            repo.write(".github/workflows/notes.yml", "on:\n  pull_request:\njobs:\n  note:\n    runs-on: ubuntu-latest\n"
                       "    steps:\n      - run: echo note\n")
            self.red(repo, "ci checks: gap")
        with self.subTest(case="private, with a pull_request workflow that compiles nothing"):
            repo = private(self.edit(self.gold(), self.FLOW, "run: make app-build", "run: echo skipped"))
            self.red(repo, "ci checks: gap - no workflow compiles the app")

    def test_a_macos_label_is_read_from_a_list_or_a_mapping_over_several_lines(self):
        def matrix(body):
            return self.edit(self.gold(), self.FLOW, "runs-on: macos-26\n",
                             "runs-on: ${{ matrix.os }}\n    strategy:\n      matrix:\n" + body)

        for case, make in (
                ("a flow list over several lines",
                 lambda: matrix("        os: [\n          macos-latest,\n        ]\n")),
                ("a block list under os:",
                 lambda: matrix('        os:\n          # the runner\n          - "macos-latest"\n')),
                ("a block list under labels:",
                 lambda: self.edit(self.gold(), self.FLOW, "runs-on: macos-26\n",
                                   "runs-on:\n      group: big\n      labels:\n        - macos-latest\n")),
                ("a flow mapping in a list", lambda: matrix("        include:\n          - {os: macos-latest}\n"))):
            with self.subTest(case=case):
                self.red(make(), "ci runner: gap - %s: macos-latest" % self.FLOW)
        with self.subTest(control="a list under another key"):
            repo = matrix("        os:\n          - ubuntu-latest\n        title:\n          - macos-latest\n")
            self.assertNotIn("macos-latest", self.line(repo, "ci runner"))

    def test_ui_tests_on_each_pull_request_are_red(self):
        repo = self.edit(self.gold(), ".github/workflows/ios.yml", "run: make app-build",
                         "run: xcodebuild test -project native/Tally.xcodeproj -scheme Tally")
        self.red(repo, "slow tests: gap - .github/workflows/ios.yml runs UI tests")

    # Slow tests are judged job by job: a UI job is a gap when a push, a queue run or a pull request with no named label
    # can start it. A run by hand, on a schedule or behind a label passes (session picks; a milestone run is one of these).
    UI = ".github/workflows/ui.yml"
    ENV_UI = "xcodebuild test -project native/Tally.xcodeproj -scheme Tally -collect-test-diagnostics never"

    def ui(self, on, *jobs, env=""):
        """The gold plus a second workflow that `ui_flow` writes."""
        return self.gold().write(self.UI, ui_flow(on, *jobs, env=env))

    def test_a_ui_job_on_a_milestone_hand_schedule_or_label_run_passes(self):
        mac_by_hand = ui_job("mac", "github.event_name == 'workflow_dispatch'", "echo $UI_RUN")
        for case, on, jobs, env in (
                ("by hand", UI_HAND, (ui_job(),), ""),
                ("on a schedule", UI_CRON, (ui_job(),), ""),
                ("behind a named label", UI_LABELED, (ui_job(condition=UI_LABEL),), ""),
                ("behind a named label, beside push", UI_LABELED + UI_PUSH, (ui_job(condition=UI_LABEL),), ""),
                ("behind the label just added, or by hand", UI_LABELED + UI_HAND, (ui_job(
                    condition="github.event_name == 'workflow_dispatch' || github.event.label.name == 'ui-tests'"),), ""),
                ("a UI job by hand beside a plain job on push", UI_PUSH + UI_HAND,
                 (ui_job(condition="github.event_name == 'workflow_dispatch'"), ui_job("lint", run="make lint")), ""),
                ("a workflow env command, by hand", UI_HAND, (ui_job(run="echo $UI_RUN"),), self.ENV_UI),
                ("a workflow env command, its mac job by hand, an ubuntu job on push", UI_PUSH + UI_HAND,
                 (mac_by_hand, ui_job("notes", run="echo notes", runner="ubuntu-latest")), self.ENV_UI),
                ("a needs list with a comment", UI_HAND, (ui_job(needs="[a, b]  # x"),), "")):
            with self.subTest(case=case):
                self.assertEqual(self.grade(self.ui(on, *jobs, env=env), "slow tests"), "pass")
        with self.subTest(case="a workflow env command below jobs, an ubuntu job last"):
            jobs = (mac_by_hand, ui_job("notes", run="echo notes", runner="ubuntu-latest"))
            repo = self.gold().write(self.UI, ui_flow(UI_PUSH + UI_HAND, *jobs, env=self.ENV_UI, env_last=True))
            self.assertEqual(self.grade(repo, "slow tests"), "pass")

    def test_a_ui_job_that_a_push_queue_or_plain_pull_request_starts_is_red(self):
        for case, on, jobs, env in (
                ("push", UI_PUSH, (ui_job(),), ""),
                ("merge queue", UI_QUEUE, (ui_job(),), ""),
                ("plain pull request", UI_PULL, (ui_job(),), ""),
                ("an if that names the queue", UI_QUEUE + UI_HAND,
                 (ui_job(condition="github.event_name == 'merge_group'"),), ""),
                ("an if that a ready pull request with no label meets", UI_LABELED,
                 (ui_job(condition="!github.event.pull_request.draft || " + UI_LABEL),), ""),
                ("an if that a draft with no label meets", UI_LABELED,
                 (ui_job(condition="github.event.pull_request.draft || " + UI_LABEL),), ""),
                ("an if on one listed type", UI_LABELED,
                 (ui_job(condition="github.event.action == 'ready_for_review' || " + UI_LABEL),), ""),
                ("each label but one", UI_LABELED, (ui_job(condition="github.event.label.name != 'ui-tests'"),), ""),
                ("another event", "  issue_comment:\n", (ui_job(),), ""),
                ("a gated job beside a plain one", UI_PUSH + UI_HAND,
                 (ui_job("by-hand", "github.event_name == 'workflow_dispatch'"), ui_job("each-push")), ""),
                ("a workflow env command on a mac job on push", UI_PUSH, (ui_job(run="echo $UI_RUN"),), self.ENV_UI)):
            with self.subTest(case=case):
                self.red(self.ui(on, *jobs, env=env), "slow tests: gap - " + self.UI)

    def test_xcodebuild_test_without_the_flag_in_the_makefile_is_a_gap(self):
        for run in ("xcodebuild test -scheme X",
                    "xcodebuild test-without-building -scheme X",
                    "xcodebuild -project A.xcodeproj -scheme X test",  # the action may follow the flags
                    "xcodebuild test -scheme X -collect-test-diagnostics on-failure",  # only `never` stops the diagnose
                    "xcodebuild test -scheme X -collect-test-diagnostics never\nxcodebuild test -scheme Y",  # each run needs it
                    "xcodebuild test -scheme X && xcodebuild build -scheme Y -collect-test-diagnostics never"):  # another command's flag
            with self.subTest(run=run):
                self.red(self.make_run(run), self.diag_gap("Makefile"))

    def test_xcodebuild_test_with_the_flag_in_the_makefile_passes(self):
        for run in ("xcodebuild test -scheme X -collect-test-diagnostics never",
                    "xcodebuild test-without-building -scheme X -collect-test-diagnostics never",
                    "xcodebuild -collect-test-diagnostics never -scheme X test",  # the flag before the action
                    "xcodebuild test -scheme X \\\n-collect-test-diagnostics never",  # on a backslash continuation line
                    "sim-test -scheme X",  # sim-test adds the flag itself
                    "xcodebuild build-for-testing -scheme X",  # compiles, runs no test
                    "# xcodebuild test -scheme X"):  # a comment is no run
            with self.subTest(run=run):
                self.diag_pass(self.make_run(run))

    def test_a_flag_in_a_comment_does_not_count(self):
        for run in ("xcodebuild test -scheme X # -collect-test-diagnostics never",
                    "@echo it's slow; xcodebuild test -scheme X # -collect-test-diagnostics never"):  # a lone quote opens no string
            with self.subTest(run=run):
                self.red(self.make_run(run), self.diag_gap("Makefile"))

    def test_a_recipe_prefix_does_not_hide_an_xcodebuild_test_run(self):
        # `@` silences a recipe line and `-` ignores its exit code. Neither hides the run from the probe.
        self.assertEqual(self.grade(self.make_run("xcodebuild test -scheme X"), "test diagnostics"), "gap", "scope: the run is read")
        for run in ("@xcodebuild test -scheme X", "-xcodebuild test -scheme X"):
            with self.subTest(run=run):
                self.assertEqual(self.grade(self.make_run(run), "test diagnostics"), "gap",
                                 "a recipe prefix hides the run, so its missing flag is not read")

    def test_a_hash_inside_quotes_does_not_cut_the_flag(self):
        for run in ('xcodebuild test -scheme "a #b" -collect-test-diagnostics never',
                    "xcodebuild test -scheme 'a #b' -collect-test-diagnostics never",
                    'xcodebuild test -scheme "a#b" -collect-test-diagnostics never'):
            with self.subTest(run=run):
                self.diag_pass(self.make_run(run))

    def test_a_tracked_shell_script_is_read(self):
        script = "tools/run-tests.sh"
        self.red(self.gold().write(script, "#!/bin/sh\nset -e\nxcodebuild test -scheme Tally\n"), self.diag_gap(script))
        self.diag_pass(self.gold().write(script, "#!/bin/sh\nxcodebuild test -scheme Tally -collect-test-diagnostics never\n"))
        repo = self.make_run("xcodebuild test -scheme X").write(script, "#!/bin/sh\nxcodebuild test -scheme Tally\n")
        self.red(repo, self.diag_gap("Makefile", script))  # one line, the files in tracked order
        self.diag_pass(self.gold().write("docs/testing.md", "Run `xcodebuild test -scheme Tally` by hand.\n"))  # prose is no run

    def test_a_flag_in_a_make_variable_is_no_gap(self):
        # The recipe passes the flag through `$(FLAGS)`, and the Makefile sets FLAGS to it: the run does carry the flag.
        self.diag_pass(self.flagged("FLAGS = -collect-test-diagnostics never\n"))

    # Each case below reads the run's grade. The first line is the scope: with the variable unset, the run is read and
    # carries no flag, so the grade is gap. Without it, a run that is not read would grade pass and the case would pass for nothing.
    def test_a_later_equals_replaces_the_make_variable(self):
        first = "FLAGS = -collect-test-diagnostics never\n"
        self.assertEqual(self.grade(self.flagged(""), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged(first), "test diagnostics"), "pass", "control: the first value holds the flag")
        self.assertEqual(self.grade(self.flagged(first + "FLAGS = -quiet\n"), "test diagnostics"), "gap",
                         "a later = replaces the value, so the run gets -quiet and no diagnostics flag")

    def test_a_question_equals_applies_only_when_the_variable_is_unset(self):
        self.assertEqual(self.grade(self.flagged(""), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("FLAGS ?= -collect-test-diagnostics never\n"), "test diagnostics"), "pass",
                         "control: FLAGS is unset, so ?= sets it")
        self.assertEqual(self.grade(self.flagged("FLAGS = -quiet\nFLAGS ?= -collect-test-diagnostics never\n"), "test diagnostics"),
                         "gap", "?= does nothing once FLAGS is set to -quiet")

    def test_a_plus_equals_appends_to_the_make_variable(self):
        self.assertEqual(self.grade(self.flagged(""), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("FLAGS = -quiet\nFLAGS += -collect-test-diagnostics never\n"), "test diagnostics"),
                         "pass", "+= appends the flag after -quiet")

    def test_a_backslash_continued_make_value_is_read_whole(self):
        self.assertEqual(self.grade(self.flagged(""), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("FLAGS = -quiet \\\n\t-collect-test-diagnostics never\n"), "test diagnostics"),
                         "pass", "the continuation line is part of FLAGS, so the run carries the flag")

    def test_a_three_level_make_chain_resolves(self):
        recipe = "xcodebuild test -scheme X $(DIAG_A)"
        self.assertEqual(self.grade(self.flagged("", recipe), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("DIAG_A = -collect-test-diagnostics never\n", recipe), "test diagnostics"),
                         "pass", "control: one level")
        self.assertEqual(self.grade(self.flagged("DIAG_A = $(DIAG_B)\nDIAG_B = $(DIAG_C)\nDIAG_C = -collect-test-diagnostics never\n",
                                                 recipe), "test diagnostics"), "pass",
                         "A = $(B), B = $(C), C = the flag: the run carries the flag through three levels")

    def test_an_export_make_assignment_is_read(self):
        self.assertEqual(self.grade(self.flagged(""), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("export FLAGS = -collect-test-diagnostics never\n"), "test diagnostics"), "pass",
                         "export FLAGS = is an assignment, so the run carries the flag")

    def test_an_override_make_assignment_is_read(self):
        self.assertEqual(self.grade(self.flagged(""), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("override FLAGS = -collect-test-diagnostics never\n"), "test diagnostics"), "pass",
                         "override FLAGS = is an assignment, so the run carries the flag")

    def test_a_double_colon_make_assignment_is_read(self):
        self.assertEqual(self.grade(self.flagged(""), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("FLAGS ::= -collect-test-diagnostics never\n"), "test diagnostics"), "pass",
                         "FLAGS ::= is an assignment, so the run carries the flag")

    def test_a_colon_equals_expands_the_make_variable_at_assignment(self):
        # `:=` expands $(FLAGS) when it is read, so FLAGS keeps the flag and -quiet joins it. The run carries the flag.
        recipe = "xcodebuild test $(FLAGS)"
        self.assertEqual(self.grade(self.flagged("", recipe), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("FLAGS = -collect-test-diagnostics never\n", recipe), "test diagnostics"), "pass",
                         "control: one level")
        self.assertEqual(self.grade(self.flagged("FLAGS = -collect-test-diagnostics never\nFLAGS := $(FLAGS) -quiet\n", recipe),
                                    "test diagnostics"), "pass",
                         "the := value holds the flag, so the -quiet append keeps it")

    def test_a_lone_quote_in_a_make_comment_is_no_gap(self):
        # The apostrophe is text in a comment: it opens no string, so the flag before the comment still counts.
        self.assertEqual(self.grade(self.flagged(""), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("FLAGS = -collect-test-diagnostics never # the team's flag\n"), "test diagnostics"),
                         "pass", "the flag before a comment that holds a lone quote still counts")

    def test_a_make_comment_is_cut_from_a_variable_value(self):
        # Make cuts `# x` from F's value, so F is `-quiet` and the run's own flag after $(F) is not in the comment.
        recipe = "xcodebuild test $(F) -collect-test-diagnostics never"
        self.assertEqual(self.grade(self.flagged("F = -quiet # x\n", "xcodebuild test $(F)"), "test diagnostics"), "gap",
                         "scope: the run is read, and no diagnostics flag is in it")
        self.assertEqual(self.grade(self.flagged("F = -quiet\n", recipe), "test diagnostics"), "pass",
                         "control: no comment, so $(F) expands and the run keeps its flag")
        self.assertEqual(self.grade(self.flagged("F = -quiet # x\n", recipe), "test diagnostics"), "pass",
                         "the comment ends at F's value, so the run keeps its own diagnostics flag")

    def test_a_quoted_hash_in_a_recipe_beside_a_make_variable_is_no_gap(self):
        recipe = 'xcodebuild test -scheme "a #b" $(FLAGS)'
        self.assertEqual(self.grade(self.flagged("", recipe), "test diagnostics"), "gap", "scope: the run is read")
        self.assertEqual(self.grade(self.flagged("FLAGS = -collect-test-diagnostics never\n", recipe), "test diagnostics"), "pass",
                         "a # inside quotes in the recipe is text, so the variable's flag still counts")

    def test_a_quoted_never_is_no_gap(self):
        # The shell reads `"never"` and `'never'` as `never`, so the run does carry the flag.
        for run in ('xcodebuild test -scheme X -collect-test-diagnostics "never"',
                    "xcodebuild test -scheme X -collect-test-diagnostics 'never'"):
            with self.subTest(run=run):
                self.diag_pass(self.make_run(run))

    def test_a_step_name_naming_xcodebuild_test_is_no_test_run(self):
        # A step's name is text: no xcodebuild test runs in this step, so neither item may read it as one.
        repo = self.edit(self.gold(), self.FLOW, "run: make app-build",
                         "run: make app-build\n      - name: xcodebuild test (slow tests)\n        run: echo done")
        self.diag_pass(repo)
        self.assertEqual(self.grade(repo, "slow tests"), "pass")

    def test_an_echo_naming_xcodebuild_test_is_no_test_run(self):
        # An echo prints text: `xcodebuild test` inside its quotes runs nothing, so neither item may read it as a run.
        repo = self.edit(self.gold(), self.FLOW, "run: make app-build",
                         'run: make app-build\n      - run: echo "xcodebuild test -scheme Tally"')
        self.diag_pass(repo)
        self.assertEqual(self.grade(repo, "slow tests"), "pass")

    def test_workflow_runs_are_read(self):
        flow = ".github/workflows/ios.yml"
        run = "xcodebuild test -project native/Tally.xcodeproj -scheme Tally"
        self.red(self.edit(self.gold(), flow, "run: make app-build", "run: " + run), self.diag_gap(flow))
        for step in ("run: %s -collect-test-diagnostics never" % run,
                     "run: >\n          %s\n          -collect-test-diagnostics never" % run,  # a folded scalar is one command
                     "run: |\n          %s \\\n            -collect-test-diagnostics never" % run):  # a literal block with a continuation
            with self.subTest(step=step):
                _, out = self.edit(self.gold(), flow, "run: make app-build", step).run("ios")  # slow tests is a gap here, by design
                self.assertIn(self.DIAG_PASS, out)
                self.assertNotIn("test diagnostics: gap", out)

    # A command substitution in a quoted argument, `$(...)` or a backtick, is a command the shell runs in place. The shell
    # reads the argument on past it, so the flag after it is in the run. Each scope line reads the same run with no flag.
    SUBSTITUTIONS = ("$(cat id)", "`cat id`")

    def substituted(self, sub, flag=" -collect-test-diagnostics never"):
        return 'xcodebuild test -destination "id=%s"%s' % (sub, flag)

    def test_a_substitution_in_a_makefile_recipe_keeps_the_flag(self):
        self.diag_pass(self.make_run('xcodebuild test -destination "id=abc" -collect-test-diagnostics never'))  # control: no substitution
        for sub in self.SUBSTITUTIONS:
            with self.subTest(sub=sub):
                self.assertEqual(self.grade(self.make_run(self.substituted(sub, "")), "test diagnostics"), "gap",
                                 "scope: with no flag the run is read, and it gaps")
                self.assertEqual(self.grade(self.make_run(self.substituted(sub)), "test diagnostics"), "pass",
                                 "the flag after the substitution is in the run")

    def test_an_unset_make_variable_in_a_recipe_keeps_the_flag(self):
        # Make expands an unset `$(NAME)` to nothing, so the shell never sees a `$(`: the flag after it is in the run.
        self.assertEqual(self.grade(self.flagged("", "xcodebuild test $(XCX_EXTRA)"), "test diagnostics"), "gap",
                         "scope: with no flag the run is read, and it gaps")
        self.assertEqual(self.grade(self.flagged("XCX_EXTRA = -collect-test-diagnostics never\n", "xcodebuild test $(XCX_EXTRA)"),
                                    "test diagnostics"), "pass", "control: a variable that holds the flag passes")
        self.assertEqual(self.grade(self.flagged("", "xcodebuild test $(XCX_EXTRA) -collect-test-diagnostics never"), "test diagnostics"),
                         "pass", "the flag after an unset variable is in the run")

    def test_a_substitution_in_a_shell_script_keeps_the_flag(self):
        script = "tools/run-tests.sh"
        self.diag_pass(self.gold().write(script, "#!/bin/sh\n%s\n" % self.substituted("abc")))  # control: no substitution
        for sub in self.SUBSTITUTIONS:
            with self.subTest(sub=sub):
                repo = self.gold().write(script, "#!/bin/sh\n%s\n" % self.substituted(sub, ""))
                self.assertEqual(self.grade(repo, "test diagnostics"), "gap", "scope: with no flag the run is read, and it gaps")
                repo = self.gold().write(script, "#!/bin/sh\n%s\n" % self.substituted(sub))
                self.assertEqual(self.grade(repo, "test diagnostics"), "pass", "the flag after the substitution is in the run")

    def test_a_substitution_in_a_workflow_step_keeps_the_flag(self):
        # control: no substitution. The step's UI-test run gaps its own item, so only this item is read.
        self.assertEqual(self.grade(self.step(self.gold(), self.substituted("abc")), "test diagnostics"), "pass", "control: no substitution")
        for sub in self.SUBSTITUTIONS:
            with self.subTest(sub=sub):
                self.assertEqual(self.grade(self.step(self.gold(), self.substituted(sub, "")), "test diagnostics"), "gap",
                                 "scope: with no flag the run is read, and it gaps")
                self.assertEqual(self.grade(self.step(self.gold(), self.substituted(sub)), "test diagnostics"), "pass",
                                 "the flag after the substitution is in the run")

    def test_a_lone_apostrophe_before_a_substitution_run_keeps_the_flag(self):
        # `echo it's` opens no string, so the run after it is read whole.
        for sub in self.SUBSTITUTIONS:
            with self.subTest(sub=sub):
                self.assertEqual(self.grade(self.step(self.gold(), "echo it's; " + self.substituted(sub, "")), "test diagnostics"), "gap",
                                 "scope: with no flag the run is read, and it gaps")
                self.assertEqual(self.grade(self.step(self.gold(), "echo it's; " + self.substituted(sub)), "test diagnostics"), "pass",
                                 "the flag after the substitution is in the run")

    def test_a_comment_opener_and_a_continuation_keep_the_flag_in_a_workflow_step(self):
        # A `#` inside the quotes is text. A `\` continuation joins the flag's line to the run, so the flag still counts.
        pairs = (
            ('xcodebuild test -destination "name=iPhone #1,id=$(cat id)" -scheme X',
             'xcodebuild test -destination "name=iPhone #1,id=$(cat id)" -collect-test-diagnostics never'),
            ('|\n          xcodebuild test -destination "id=$(cat id)" \\\n            -scheme X',
             '|\n          xcodebuild test -destination "id=$(cat id)" \\\n            -collect-test-diagnostics never'))
        for scope, subject in pairs:
            with self.subTest(command=subject):
                self.assertEqual(self.grade(self.step(self.gold(), scope), "test diagnostics"), "gap",
                                 "scope: with no flag the run is read, and it gaps")
                self.assertEqual(self.grade(self.step(self.gold(), subject), "test diagnostics"), "pass",
                                 "the flag after the substitution is in the run")

    # `${XCB:-xcodebuild}` is xcodebuild when XCB is unset, so `test` is its action and the run needs the flag.
    def test_a_parameter_default_naming_xcodebuild_gaps_in_a_shell_script(self):
        script = "tools/run-tests.sh"
        self.assertEqual(self.grade(self.gold().write(script, "#!/bin/sh\nxcodebuild test -scheme X\n"), "test diagnostics"), "gap",
                         "scope: a plain xcodebuild test gaps, so the run is read")
        self.assertEqual(self.grade(self.gold().write(script, "#!/bin/sh\n${XCB:-xcodebuild} test -scheme X\n"), "test diagnostics"), "gap",
                         "the default names xcodebuild, so its test run with no flag gaps")

    def test_a_parameter_default_naming_xcodebuild_gaps_in_a_workflow_step(self):
        self.assertEqual(self.grade(self.step(self.gold(), "xcodebuild test -scheme X"), "test diagnostics"), "gap",
                         "scope: a plain xcodebuild test gaps, so the run is read")
        self.assertEqual(self.grade(self.step(self.gold(), "${XCB:-xcodebuild} test -scheme X"), "test diagnostics"), "gap",
                         "the default names xcodebuild, so its test run with no flag gaps")
        self.assertEqual(self.grade(self.step(self.gold(), "${XCB:-xcodebuild} test -scheme X -collect-test-diagnostics never"),
                                    "test diagnostics"), "pass", "with the flag, the same run passes")

    def test_a_parameter_default_naming_xcodebuild_gaps_in_a_makefile_recipe(self):
        # Make reads `${...}` itself, so a recipe writes `$${...}` to hand the shell `${XCB:-xcodebuild}`.
        self.assertEqual(self.grade(self.make_run("xcodebuild test -scheme X"), "test diagnostics"), "gap",
                         "scope: a plain xcodebuild test gaps, so the run is read")
        self.assertEqual(self.grade(self.make_run("$${XCB:-xcodebuild} test -scheme X"), "test diagnostics"), "gap",
                         "the default names xcodebuild, so its test run with no flag gaps")

    def test_a_recipe_prefix_on_a_parameter_default_naming_xcodebuild_gaps_in_a_makefile_recipe(self):
        # Make strips a recipe line's `@`, `-` or `+` before the shell reads it, so a prefix is no part of the command's name.
        for prefix in ("@", "-", "+"):
            with self.subTest(prefix=prefix):
                self.assertEqual(self.grade(self.make_run(prefix + "xcodebuild test -scheme X"), "test diagnostics"), "gap",
                                 "scope: a prefixed plain xcodebuild test gaps, so the run is read")
                self.assertEqual(self.grade(self.make_run(prefix + "$${XCB:-xcodebuild} test -scheme X"), "test diagnostics"), "gap",
                                 "the default names xcodebuild behind the prefix, so its test run with no flag gaps")

    def test_account_ids_in_the_repo_are_red(self):
        repo = self.edit(self.gold(), "tools/ios-ship.json", '"repo_url"', '"team_id": "FAKE000000",\n  "repo_url"')
        self.red(repo, "account ids: partial - tools/ios-ship.json overrides team_id")
        repo = self.edit(self.gold(), "native/project.yml", "CODE_SIGN_STYLE: Automatic", "CODE_SIGN_STYLE: Automatic\n    DEVELOPMENT_TEAM: FAKE000000")
        self.red(repo, "account ids: gap - native/project.yml sets DEVELOPMENT_TEAM")

    def test_review_round_1_bypasses_are_red(self):
        flow = ".github/workflows/ios.yml"
        for new in ("run: xcodebuild test-without-building -scheme Tally", "run: make native-check", "run: make ui-test",
                    "run: cd native && sim-test -scheme Tally"):
            repo = self.edit(self.gold(), flow, "run: make app-build", "run: make app-build\n      - " + new)
            self.red(repo, "slow tests: gap - " + flow)
        repo = self.edit(self.gold(), "native/project.yml", '    SWIFT_VERSION: "6.0"\n', "")
        self.red(repo, "swift 6: gap - native/project.yml: no SWIFT_VERSION")
        repo = self.edit(self.gold(), "native/TallyKit/Package.swift", '.target(name: "TallyKit")',
                         '.target(name: "TallyKit", swiftSettings: [.swiftLanguageMode(.v5)])')
        self.red(repo, "swift 6: gap - native/TallyKit/Package.swift: language mode 5")
        repo = self.edit(self.gold(), flow, "  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review]\n", "")
        self.red(repo, "ci checks: gap - no pull_request workflow")
        repo = self.edit(self.gold(), "Makefile", "\tios-ship install", "\tios-ship testflight")
        self.red(repo, "ship path: gap - Makefile target does not call ios-ship: phone")
        repo = self.edit(self.gold(), "Makefile", "app-build: project", "app-build: project\n\tDEVELOPMENT_TEAM=FAKE000000 true")
        self.red(repo, "account ids: gap - Makefile sets DEVELOPMENT_TEAM")
        repo = self.edit(self.gold(), flow, "runs-on: macos-26", "runs-on: ${{ matrix.os }}\n    strategy:\n      matrix:\n        os: [macos-latest]")
        self.red(repo, "ci runner: gap - .github/workflows/ios.yml: macos-latest")

    def test_review_round_1_false_reds_pass(self):
        flow = ".github/workflows/ios.yml"
        repo = self.edit(self.gold(), flow, "run: make app-build", "run: make app-build | tee test.log")
        repo = self.edit(repo, flow, "runs-on: macos-26", "runs-on: macos-26-xlarge")
        repo = self.edit(repo, "Makefile", "phone:\n\tios-ship install\n", "SHIP := ios-ship\nphone: ; $(SHIP) install\n")
        repo = self.edit(repo, flow, "  macos:\n", "  macos:\n    name: macos-sim-build\n")
        code, out = repo.run("ios")
        self.assertEqual(code, 0, out)

    FLOW = ".github/workflows/ios.yml"
    PROJ = "native/project.yml"
    UNIT = ("  TallyTests:\n    type: bundle.unit-test\n    platform: iOS\n    sources: [TallyTests]\n"
            "    dependencies:\n      - target: Tally\n")  # a hosted unit-test bundle, as XcodeGen writes one

    def grade(self, repo, item):
        """The grade of one item line of the ios group: pass, gap or partial."""
        return self.line(repo, item).split(": ", 1)[1].split(" - ", 1)[0]

    def step(self, repo, command):
        """`repo` with `command` as one more step of the macOS job."""
        return self.edit(repo, self.FLOW, "run: make app-build", "run: make app-build\n      - run: " + command)

    def unit_only(self):
        """The starter with its UI bundle swapped for a unit-test bundle: what a hosted-unit-test repo holds."""
        repo = self.edit(self.gold(), self.PROJ, "TallyUITests", "TallyTests")
        return self.edit(repo, self.PROJ, "bundle.ui-testing", "bundle.unit-test")

    def both(self, scheme=True):
        """The starter plus a unit bundle beside its UI bundle. `scheme`: the scheme's test action runs both."""
        repo = self.edit(self.gold(), self.PROJ, "schemes:\n", self.UNIT + "schemes:\n")
        if scheme:
            repo = self.edit(repo, self.PROJ, "targets: [TallyUITests]", "targets: [TallyTests, TallyUITests]")
        return repo

    # An `xcodebuild ... test` on a pull request is a slow test only when it covers a UI bundle (project.yml
    # `type: bundle.ui-testing`), by its scheme's test targets or by `-only-testing:`. A run that cannot be resolved stays a gap.
    TEST = "xcodebuild test -project native/Tally.xcodeproj -scheme Tally"

    def test_a_unit_bundle_only_run_is_not_a_slow_test(self):
        for command in (self.TEST, "cd native && xcodebuild test -scheme Tally",
                        "xcodebuild test-without-building -project native/Tally.xcodeproj -scheme Tally"):
            with self.subTest(command=command):
                self.assertEqual(self.grade(self.step(self.unit_only(), command), "slow tests"), "pass")

    def test_a_unit_filter_beside_a_ui_bundle_is_not_a_slow_test(self):
        for flag in ("-only-testing:TallyTests", "-only-testing:TallyTests/GreetingTests/testHello"):
            with self.subTest(flag=flag):
                self.assertEqual(self.grade(self.step(self.both(), self.TEST + " " + flag), "slow tests"), "pass")

    def test_a_ui_bundle_in_the_scheme_or_a_ui_filter_is_a_slow_test(self):
        for repo, flag in ((self.both(), ""), (self.gold(), ""),  # the scheme's test action holds the UI bundle
                           (self.both(), "-only-testing:TallyUITests"), (self.both(), "-only-testing:TallyUITests/LaunchTests/testLaunch"),
                           (self.both(), "-only-testing:TallyTests -only-testing:TallyUITests"),
                           (self.both(scheme=False), "-only-testing:TallyUITests")):  # the filter names a UI bundle the scheme lacks
            with self.subTest(flag=flag):
                self.red(self.step(repo, self.TEST + " " + flag), "slow tests: gap - " + self.FLOW)

    def test_a_target_scheme_is_read_by_its_bundle_type(self):
        # XcodeGen makes a scheme named for each target, so `-scheme <bundle>` runs that bundle alone. My reading of the
        # coordinator's "the run covers": the unit bundle passes, the UI bundle is a gap.
        self.assertEqual(self.grade(self.step(self.both(scheme=False), "xcodebuild test -scheme TallyTests"), "slow tests"), "pass")
        self.red(self.step(self.both(scheme=False), "xcodebuild test -scheme TallyUITests"), "slow tests: gap - " + self.FLOW)

    def test_ui_runners_stay_flagged_in_a_unit_only_project(self):
        for command in ("make ui-test", "make native-check", "sim-test -scheme Tally", "cd native && sim-test -scheme Tally"):
            with self.subTest(command=command):
                self.red(self.step(self.unit_only(), command), "slow tests: gap - " + self.FLOW)
        both_runs = self.step(self.step(self.unit_only(), self.TEST), "make ui-test")  # one pass step does not clear a gap step
        self.red(both_runs, "slow tests: gap - " + self.FLOW)

    def hand_kept(self, bundle, scheme=True, name="TallyTests"):
        """The starter with a tracked .xcodeproj and no project.yml, in the shape of a hand-kept child: the scheme `Tally`
        tests the one target `name`, of product type `bundle` (`unit-test` or `ui-testing`). `scheme`: False writes no
        scheme, bytes are written as the scheme file. A macOS step runs `xcodebuild test` on the scheme."""
        repo = self.step(self.gold(), self.TEST + " -collect-test-diagnostics never")
        repo.git("rm", "-q", "-f", self.PROJ)
        target = ('\t\tAA000000000000000000000%d /* %s */ = {\n\t\t\tisa = PBXNativeTarget;\n\t\t\tname = %s;\n'
                  '\t\t\tproductType = "com.apple.product-type.%s";\n\t\t};\n')
        quoted = '"%s"' % name if " " in name else name
        repo.write("native/Tally.xcodeproj/project.pbxproj", "// !$*UTF8*$!\n/* Begin PBXNativeTarget section */\n"
                   + target % (1, "Tally", "Tally", "application") + target % (2, name, quoted, "bundle." + bundle)
                   + "/* End PBXNativeTarget section */\nSWIFT_VERSION = 6.0;\n")
        rel = "native/Tally.xcodeproj/xcshareddata/xcschemes/Tally.xcscheme"
        ref = ('<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="AA0000000000000000000002" '
               'BuildableName="%s.xctest" BlueprintName="%s" ReferencedContainer="container:Tally.xcodeproj">'
               '</BuildableReference>' % (name, name))
        text = ('<?xml version="1.0" encoding="UTF-8"?>\n<Scheme version="1.7">\n   <TestAction buildConfiguration="Debug">\n'
                '      <Testables>\n         <!-- <TestableReference skipped="NO"><BuildableReference BlueprintName="OldUITests">'
                '</BuildableReference></TestableReference> -->\n         <TestableReference skipped="NO">\n            %s\n'
                '         </TestableReference>\n      </Testables>\n   </TestAction>\n</Scheme>\n' % ref)
        if scheme:
            repo.write(rel, text)
        return self.spoil(repo, rel, scheme) if isinstance(scheme, bytes) else repo

    def spoil(self, repo, rel, data=None):
        """`rel` as a tracked file that cannot be read: `data` bytes that are not UTF-8, or None for tracked but gone."""
        full = os.path.join(repo.root, *rel.split("/"))
        if not os.path.exists(full):
            repo.write(rel)
        if data is None:
            os.remove(full)
            return repo
        with open(full, "wb") as handle:
            handle.write(data)
        return repo.git("add", "-f", rel)

    def test_a_tracked_xcodeproj_scheme_is_read_by_its_product_types(self):
        for case, repo in (("a UI bundle", self.hand_kept("ui-testing", name="TallyUITests")),
                           ("no scheme file", self.hand_kept("unit-test", scheme=False)),
                           ("a scheme that is not UTF-8", self.hand_kept("unit-test", scheme=b"<Scheme>\xff</Scheme>\n"))):
            with self.subTest(gap=case):
                self.assertEqual(self.grade(repo, "slow tests"), "gap")
        for name in ("TallyTests", "Tally Tests"):
            with self.subTest(unit_bundle=name):
                self.assertEqual(self.grade(self.hand_kept("unit-test", name=name), "slow tests"), "pass")

    def test_a_needed_file_that_cannot_be_read_is_unknown_and_named(self):
        latin = b"# caf\xe9\n"
        night = ".github/workflows/nightly ui.yml"
        with self.subTest(control="a file the group does not read"):
            code, out = self.spoil(self.gold(), "docs/old note.md", latin).run("ios")
            self.assertEqual((code, head(out).startswith("ios: in shape")), (0, True), out)
        for rel, data in ((night, latin), (night, None), ("native/project.yml", latin), ("Makefile", latin),
                          ("tools/old ui.sh", latin)):
            with self.subTest(rel=rel, gone=data is None):
                code, out = self.spoil(self.gold(), rel, data).run("ios")
                self.assertTrue(head(out).startswith("ios: unknown"), out)
                self.assertEqual(code, 2, out)
                self.assertIn(rel, out)
                self.assertNotIn("make targets: gap", out)
        with self.subTest("a gap already found stays a gap"):
            repo = self.edit(self.gold(), self.FLOW, "runs-on: macos-26", "runs-on: macos-latest")
            code, out = self.spoil(repo, night, latin).run("ios")
            self.assertEqual((code, head(out).startswith("ios: out")), (1, True), out)
            self.assertIn("ci runner: gap", out)
            self.assertIn(night, out)

    def test_a_run_that_cannot_be_resolved_keeps_the_gap(self):
        # No false pass: an unknown scheme or target, or no project.yml, could hold a UI bundle. Today each is a gap.
        repo = self.step(self.unit_only(), "xcodebuild test -project native/Tally.xcodeproj -scheme Ghost")
        self.red(repo, "slow tests: gap - " + self.FLOW)
        repo = self.step(self.unit_only(), self.TEST + " -only-testing:Ghost")
        self.red(repo, "slow tests: gap - " + self.FLOW)
        repo = self.step(self.gold(), self.TEST + " -only-testing:TallyTests")  # no such target: a name ending in Tests is no proof
        self.red(repo, "slow tests: gap - " + self.FLOW)
        repo = self.step(self.unit_only(), self.TEST + " -only-testing:TallyTests")  # project.yml gone, a hand-kept project file left
        subprocess.run(["git", "-C", repo.root, "rm", "-q", "--cached", self.PROJ], check=True)
        repo.write("native/Tally.xcodeproj/project.pbxproj", "SWIFT_VERSION = 6.0;\n")
        self.red(repo, "slow tests: gap - " + self.FLOW)

    def test_a_filter_in_a_comment_does_not_narrow_the_run(self):
        repo = self.step(self.both(), self.TEST + "  # -only-testing:TallyTests")
        self.red(repo, "slow tests: gap - " + self.FLOW)

    def test_the_run_line_is_scanned_past_strings_and_lone_quotes(self):
        # Each command sits in a `run: |` block, where YAML reads no comment and the shell reads the quotes.
        block = "|\n          %s"
        quoted = block % (self.TEST + ' -destination "platform=iOS Simulator,name=iPhone #1" -only-testing:TallyTests')  # `#` in a string
        lone = block % ("echo don't stop\n          " + self.TEST + " -only-testing:TallyTests")  # a lone quote in text
        opener = block % ('echo "# not a comment"; ' + self.TEST + " -only-testing:TallyTests")
        for command in (quoted, lone, opener):
            with self.subTest(command=command):
                self.assertEqual(self.grade(self.step(self.both(), command), "slow tests"), "pass")

    def test_a_quoted_command_is_read_inside_its_quotes(self):
        # A YAML-quoted `run:` value and a `bash -c "..."` argument hold a command: it is read as if it were unquoted.
        quoted = ('"xcodebuild test -scheme TallyUITests"', "'xcodebuild test -scheme TallyUITests'",
                  'bash -c "xcodebuild test -scheme TallyUITests"', "sh -c 'xcodebuild test -scheme TallyUITests'",
                  'bash -c "cd native && xcodebuild test -scheme TallyUITests"',
                  '''bash -c "xcodebuild test -scheme TallyUITests -destination 'platform=iOS Simulator,name=iPhone 17'"''')
        for command in quoted:
            with self.subTest(command=command):
                self.red(self.step(self.gold(), command), "slow tests: gap - " + self.FLOW)
        for command in ('"xcodebuild test -scheme Tally -only-testing:TallyTests"', 'bash -c "xcodebuild test -scheme Tally -only-testing:TallyTests"'):
            with self.subTest(command=command):  # the quotes narrow nothing and widen nothing: a unit-only run stays a pass
                self.assertEqual(self.grade(self.step(self.both(), command), "slow tests"), "pass")

    def test_a_lone_apostrophe_in_text_swallows_no_command(self):
        for command in ("echo it's; xcodebuild test -scheme TallyUITests; echo 'ok'", "|\n          echo it's\n          xcodebuild test -scheme TallyUITests"):
            with self.subTest(command=command):
                self.red(self.step(self.gold(), command), "slow tests: gap - " + self.FLOW)

    def test_a_quoted_compile_is_an_app_compile_and_a_quoted_info_call_is_not(self):
        for command in ('"xcodebuild build -scheme Tally"', "'xcodebuild build -scheme Tally'", 'bash -c "xcodebuild build -scheme Tally"',
                        "sh -c 'xcodebuild build -project native/Tally.xcodeproj -scheme Tally'",
                        "echo it's; xcodebuild build -scheme Tally; echo 'ok'"):
            with self.subTest(command=command):
                repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: " + command)
                self.assertEqual(self.grade(repo, "ci checks"), "pass")
        for command in ('"xcodebuild -showsdks"', 'bash -c "xcodebuild -showsdks"', "echo it's; xcodebuild -list; echo 'ok'"):
            with self.subTest(command=command):
                repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: " + command)
                self.red(repo, "ci checks: gap - no workflow compiles the app")

    SUBSHELL = ("x=$(%s)", "(%s)", "x=`%s`", 'echo "$(%s)"', "x=$( %s )")  # `$(`, `(` and a backtick open a command

    def test_a_command_in_a_subshell_or_backticks_is_read(self):
        for form in self.SUBSHELL:
            command = form % "xcodebuild test -scheme TallyUITests"
            with self.subTest(command=command):
                self.red(self.step(self.gold(), command), "slow tests: gap - " + self.FLOW)
        for form in self.SUBSHELL:  # the open and close marks narrow nothing: a unit-only run stays a pass
            command = form % "xcodebuild test -scheme Tally -only-testing:TallyTests"
            with self.subTest(command=command):
                self.assertEqual(self.grade(self.step(self.both(), command), "slow tests"), "pass")

    def test_a_compile_in_a_subshell_or_backticks_counts_and_an_info_call_there_does_not(self):
        for form in self.SUBSHELL:
            command = form % "xcodebuild build -scheme Tally"
            with self.subTest(command=command):
                repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: " + command)
                self.assertEqual(self.grade(repo, "ci checks"), "pass")
        for form in self.SUBSHELL:
            command = form % "xcodebuild -showsdks"
            with self.subTest(command=command):
                repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: " + command)
                self.red(repo, "ci checks: gap - no workflow compiles the app")

    @staticmethod
    def paren_destination(quote):
        """A simulator name with parentheses, as Xcode lists an iPad: the marks of a subshell are text in it."""
        return "%splatform=iOS Simulator,name=iPad Pro (12.9-inch) (6th generation)%s" % (quote, quote)

    def test_a_parenthesis_in_an_argument_ends_no_command(self):
        for quote in ("'", '"'):
            dest = self.paren_destination(quote)
            line = "xcodebuild -scheme TallyUITests -destination %s test" % dest  # the action comes after the parentheses
            for command in (line, "|\n          " + line,
                            "|\n          xcodebuild -scheme TallyUITests \\\n            -destination %s \\\n            test" % dest):
                with self.subTest(command=command):
                    self.red(self.step(self.gold(), command), "slow tests: gap - " + self.FLOW)
            command = "xcodebuild test -scheme Tally -destination %s -only-testing:TallyTests" % dest  # a unit filter after them
            with self.subTest(command=command):
                self.assertEqual(self.grade(self.step(self.both(), command), "slow tests"), "pass")

    def test_a_compile_with_a_parenthesis_in_an_argument_counts_and_an_info_call_does_not(self):
        for quote in ("'", '"'):
            dest = self.paren_destination(quote)
            for build in ("xcodebuild -scheme Tally -destination %s build" % dest, "|\n          xcodebuild -scheme Tally -destination %s build" % dest):
                with self.subTest(command=build):
                    repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: " + build)
                    self.assertEqual(self.grade(repo, "ci checks"), "pass")
            info = "xcodebuild -destination %s -showsdks" % dest  # the info flag comes after the parentheses
            with self.subTest(command=info):
                repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: " + info)
                self.red(repo, "ci checks: gap - no workflow compiles the app")

    def nested_type(self, repo, target):
        """`repo` with the sources of `target` written as a path entry that carries its own `type: folder`."""
        return self.edit(repo, self.PROJ, "sources: [%s]" % target, "sources:\n      - path: %s\n        type: folder" % target)

    def test_a_type_nested_under_a_target_is_not_the_targets_type(self):
        # The UI target's own `type: bundle.ui-testing` stands, whatever `type:` its sources hold below it.
        for command in ("xcodebuild test -scheme TallyUITests", "xcodebuild test -scheme Tally -only-testing:TallyUITests",
                        "xcodebuild test -scheme Tally"):  # the scheme `Tally` lists TallyUITests
            with self.subTest(command=command):
                self.red(self.step(self.nested_type(self.gold(), "TallyUITests"), command), "slow tests: gap - " + self.FLOW)
        # An app target's own type is `application`, so its scheme is no bundle's: with no scheme written, `-scheme Tally` stays unresolved.
        bare = self.step(self.gold(), "xcodebuild test -scheme Tally")
        bare = bare.write(self.PROJ, self.text(bare, self.PROJ).split("schemes:")[0])
        self.red(bare, "slow tests: gap - " + self.FLOW)
        nested = self.nested_type(bare, "Tally")
        self.red(nested, "slow tests: gap - " + self.FLOW)

    def test_an_info_only_xcodebuild_is_not_an_app_compile(self):
        for flags in ("-showsdks", "-list -project native/Tally.xcodeproj", "-showBuildSettings -scheme Tally", "-help", "-version"):
            with self.subTest(flags=flags):
                repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: xcodebuild " + flags)
                self.red(repo, "ci checks: gap - no workflow compiles the app")
        repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: xcodebuild -showsdks  # xcodebuild build -scheme Tally")
        self.red(repo, "ci checks: gap - no workflow compiles the app")  # a comment is no compile

    def test_a_real_compile_beside_an_info_step_is_an_app_compile(self):
        for command in ("xcodebuild build -project native/Tally.xcodeproj -scheme Tally", "xcodebuild -scheme Tally build", "xcodebuild build",
                        "xcodebuild build-for-testing -scheme Tally", "xcodebuild clean build -scheme Tally",
                        "xcodebuild -showsdks && xcodebuild -scheme Tally build"):
            with self.subTest(command=command):
                repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: " + command)
                self.assertEqual(self.grade(repo, "ci checks"), "pass")
        repo = self.edit(self.gold(), self.FLOW, "run: make app-build", "run: xcodebuild -showsdks\n      - run: make app-build")
        self.assertEqual(self.grade(repo, "ci checks"), "pass")  # the info step comes first; the compile after it counts

    def test_repo_config_override_is_partial(self):
        repo = self.edit(self.gold(), "tools/ios-ship.json", '"repo_url"', '"team_id": "FAKE000000",\n  "repo_url"')
        self.red(repo, "account ids: partial - tools/ios-ship.json overrides team_id")

    def test_comments_do_not_count(self):
        repo = self.gold()
        self.edit(repo, ".github/workflows/ios.yml", "    steps:\n      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1\n        with: {persist-credentials: false}",
                  "    # was runs-on: macos-latest, and xcodebuild test ran here\n    steps:\n      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1\n        with: {persist-credentials: false}")
        self.edit(repo, "native/project.yml", "name: Tally", "name: Tally  # not SWIFT_VERSION: 5.0, and no DEVELOPMENT_TEAM: X")
        code, out = repo.run("ios")
        self.assertEqual(code, 0, out)

    def test_account_keys_match_ios_ship(self):
        with open(os.path.join(os.path.dirname(HERE), "bin", "ios-ship"), encoding="utf-8") as handle:
            keys = set(re.findall(r"\bresolve [A-Z_]+ ([a-z_]+)", handle.read()))
        sys.path.insert(0, HERE)
        import compliance_probes
        self.assertEqual(set(compliance_probes.ACCOUNT_KEYS), keys)


class ChildScreenIos(unittest.TestCase):
    """`ios` test diagnostics also reads action.yml files and files whose first line is a shell shebang (step
    child-screen-rows). A Python script stays out: a docstring that shows the command is no run."""

    BARE = "xcodebuild test -scheme Tally"
    DIAG_PASS = Ios.DIAG_PASS

    def action(self, run):
        return ("name: ui\nruns:\n  using: composite\n  steps:\n    - shell: bash\n      run: |\n        %s\n" % run)

    def red(self, rel, text):
        code, out = write_starter(Repo(self)).write(rel, text).run("ios")
        self.assertIn(Ios.diag_gap(rel), out, "%s runs tests with no diagnostics flag and the row does not name it" % rel)
        self.assertEqual(code, 1, out)

    def test_an_included_mk_file_that_runs_tests_is_a_gap(self):
        repo = write_starter(Repo(self))
        with open(os.path.join(repo.root, "Makefile"), encoding="utf-8") as handle:
            makefile = handle.read()
        repo.write("Makefile", makefile + "\ninclude tools/test.mk\n")
        code, out = repo.write("tools/test.mk", "ui-run:\n\t%s\n" % self.BARE).run("ios")
        self.assertIn(Ios.diag_gap("tools/test.mk"), out, "an included file runs tests and no row names it")
        self.assertEqual(code, 1, out)

    def test_an_action_file_that_runs_tests_is_a_gap(self):
        for rel in (".github/actions/ui/action.yml", "action.yaml"):
            with self.subTest(rel):
                self.red(rel, self.action(self.BARE))

    def test_a_shell_shebang_file_that_runs_tests_is_a_gap(self):
        for rel, shebang in (("bin/uitest", "#!/bin/sh"), ("bin/uitest", "#!/bin/bash"),
                             ("tools/uitest", "#!/usr/bin/env bash"), ("tools/uitest", "#!/usr/bin/env zsh")):
            with self.subTest(rel=rel, shebang=shebang):
                self.red(rel, "%s\n%s\n" % (shebang, self.BARE))

    def test_what_is_no_run_or_has_the_flag_passes(self):
        flag = self.BARE + " -collect-test-diagnostics never"
        for name, rel, text in (
                ("an action with the flag", ".github/actions/ui/action.yml", self.action(flag)),
                ("a shell file with the flag", "bin/uitest", "#!/bin/sh\n%s\n" % flag),
                ("a Python docstring", "bin/uitest-py", '#!/usr/bin/env python3\n"""Shows the run:\n\n    %s\n"""\n' % self.BARE),
                ("a .py docstring", "tools/x.py", '"""\n%s\n"""\n' % self.BARE),
                ("a node shebang", "bin/uitest-js", "#!/usr/bin/env node\nconst shown = `\n%s\n`\n" % self.BARE),
                ("a file with no shebang", "NOTES", "%s\n" % self.BARE),
                ("a shebang below line 1", "NOTES", "Start a script with\n#!/bin/sh\n%s\n" % self.BARE),
                ("a comment in a shell file", "bin/uitest", "#!/bin/sh\n# %s\necho ok\n" % self.BARE)):
            with self.subTest(name):
                code, out = write_starter(Repo(self)).write(rel, text).run("ios")
                self.assertIn(self.DIAG_PASS, out, name)
                self.assertEqual(code, 0, out)

    def test_an_action_or_shell_file_that_cannot_be_read_is_unknown(self):
        for rel, content in (("bin/uitest", b"#!/bin/sh\n\xff\xfe\n"),
                             (".github/actions/ui/action.yml", b"name: ui\n\xff\xfe\n")):
            with self.subTest(rel):
                repo = write_starter(Repo(self)).write(rel)
                with open(os.path.join(repo.root, *rel.split("/")), "wb") as handle:
                    handle.write(content)
                code, out = repo.run("ios")
                self.assertIn("  test diagnostics: unknown - %s cannot be read\n" % rel, out,
                              "an unread %s is not reported as unknown" % rel)
                self.assertEqual(code, 2, out)


class Excel(unittest.TestCase):
    """The excel group: a repo with an Excel or VBA file grades its kind and two shared actions, hidden-starts and excel-checks.
    Each case reads its own group or item line. Scope comes first: a probe with no excel group prints usage, not a line, so a
    case that checked only the exit code would pass on that old code's 2."""

    BOOK = "finance/budget.xlsx"
    KIND = ".claude/layout-extras.json"
    REF = "c5c1778d89c5c1778d89c5c1778d89c5c1778d89"
    PLAIN = "on: pull_request\njobs:\n  check:\n    runs-on: ubuntu-latest\n    steps:\n"
    WORKBOOKS = (".xlsx", ".xlsm", ".xlsb", ".xlam", ".xltx", ".xltm", ".xls", ".xla", ".xlt")  # in scope by name alone
    VBA = (".bas", ".frm", ".cls")  # in scope only when the text opens like a VBA export
    VBA_MODULE = 'Attribute VB_Name = "Module1"\n'

    def uses(self, action):
        """A workflow whose one step uses the shared `action`, pinned, with a trailing comment after the pin."""
        return self.PLAIN + "      - uses: %s/actions/%s@%s  # v1\n" % (load_probes().SETTINGS_REPO, action, self.REF)

    def used(self):
        """Two workflows, each with one step that uses a shared action."""
        return {".github/workflows/hidden.yml": self.uses("hidden-starts"), ".github/workflows/checks.yml": self.uses("excel-checks")}

    MACRO_BOOK = "finance/macros.xlsm"

    def excel_repo(self, kind="excel", workflows=None, macro=False):
        """A repo with one tracked workbook (`macro`: and one that can hold macros), the extras file naming `kind` (None: no file), and `workflows` ({path: text})."""
        repo = Repo(self).write(self.BOOK)
        if macro:
            repo.write(self.MACRO_BOOK)
        if kind is not None:
            repo.write(self.KIND, json.dumps({"kind": kind}) + "\n")
        for rel, text in (workflows or {}).items():
            repo.write(rel, text)
        return repo

    def shipped(self):
        """Every item passes: kind excel, and one workflow that uses each shared action."""
        return self.excel_repo(workflows=self.used())

    def put_bytes(self, repo, rel, data):
        """`data` (bytes) staged at `rel`: the bytes a text write cannot hold, such as invalid UTF-8."""
        full = os.path.join(repo.root, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(data)
        return repo.git("add", "-f", rel)

    def actions(self, *names):
        """A shared-actions folder holding one folder per name, each with an action.yml."""
        root = tempfile.mkdtemp(prefix="actions-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, root, True)
        for name in names:
            os.makedirs(os.path.join(root, name))
            with open(os.path.join(root, name, "action.yml"), "w", encoding="utf-8") as handle:
                handle.write("name: %s\n" % name)
        return root

    def both(self):
        return self.actions("hidden-starts", "excel-checks")

    def run_excel(self, root, actions):
        """(exit code, stdout) of the excel group on `root`, with ACTIONS_DIR set to `actions` on a fresh probes module."""
        probes = load_probes()
        probes.ACTIONS_DIR = actions  # a fresh module per call: the patch reaches no other case
        return in_process(root, "excel", probes)

    def verdict(self, code, out, word, exit_code):
        """The group line starts `excel: <word>`, and the exit code is `exit_code`."""
        self.assertTrue(head(out).startswith("excel: "), "the probes print no excel group line:\n" + out)
        self.assertTrue(head(out).startswith("excel: " + word), out)
        self.assertEqual(code, exit_code, out)

    def item(self, out, name):
        """(grade, line) of item `name`. Scope first: the group judged an Excel repo and printed one line for the item."""
        self.assertTrue(head(out).startswith("excel: ") and not head(out).startswith("excel: n/a"),
                        "the group did not judge an Excel repo:\n" + out)
        found = [raw for raw in out.splitlines() if raw.startswith("  %s:" % name)]
        self.assertEqual(len(found), 1, "no single '%s' line in:\n%s" % (name, out))
        match = re.match(r"^  %s: (\S+) - " % re.escape(name), found[0])
        self.assertIsNotNone(match, found[0])
        return match.group(1), found[0]

    # Trigger: a tracked workbook or VBA file puts the repo in scope. Anything else is n/a, exit 0.

    def assert_in_scope(self, repo):
        """The group judges the repo: a group line, and not n/a. Scope first, so an absent group line fails here."""
        code, out = self.run_excel(repo.root, self.actions())
        self.assertTrue(head(out).startswith("excel: "), "no excel group line:\n" + out)
        self.assertFalse(head(out).startswith("excel: n/a"), out)

    def test_each_workbook_extension_puts_the_repo_in_scope_by_name(self):
        for ext in self.WORKBOOKS:
            with self.subTest(ext=ext):
                self.assert_in_scope(Repo(self).write("src/file" + ext, ""))  # an empty workbook still counts by its name

    def test_each_vba_extension_with_a_vba_marker_puts_the_repo_in_scope(self):
        for ext, text in [(ext, self.VBA_MODULE) for ext in self.VBA] + [(".cls", "VERSION 1.0 CLASS\n")]:
            with self.subTest(ext=ext, text=text):
                self.assert_in_scope(Repo(self).write("src/file" + ext, text))

    def test_a_vba_extension_without_a_vba_marker_is_na(self):
        # .bas, .frm and .cls also name Basic and LaTeX files: a LaTeX class, or an empty module, is no Excel repo.
        for rel, text in (("thesis/main.cls", "\\NeedsTeXFormat{LaTeX2e}\n"), ("vba/empty.bas", "")):
            with self.subTest(rel=rel):
                repo = Repo(self).write(rel, text)
                code, out = self.run_excel(repo.root, self.actions())
                self.verdict(code, out, "n/a", 0)

    def test_a_repo_with_no_excel_file_is_na_and_exits_0(self):
        repo = Repo(self).write("src/app.py")
        code, out = self.run_excel(repo.root, self.actions())
        self.verdict(code, out, "n/a", 0)

    # Excel writes the system ANSI code page and may start a VBA export with a UTF-8 BOM, so the header is read as bytes.

    def test_a_utf8_bom_before_the_vba_header_is_in_scope(self):
        self.assert_in_scope(self.put_bytes(Repo(self), "src/bom.bas", b'\xef\xbb\xbfAttribute VB_Name = "M"\r\n'))

    def test_a_cp1252_byte_in_a_bas_comment_is_in_scope(self):
        self.assert_in_scope(self.put_bytes(Repo(self), "src/ansi.bas", b'Attribute VB_Name = "M"\r\n\' Caf\xe9\r\n'))

    def test_a_cp1252_caption_in_a_frm_export_is_in_scope(self):
        data = b'VERSION 5.00\r\nBegin VB.Form Form1\r\n   Caption = "Caf\xe9"\r\nEnd\r\n'
        self.assert_in_scope(self.put_bytes(Repo(self), "src/form.frm", data))

    def test_a_legacy_xla_or_xlt_is_in_scope_by_name(self):
        for ext in (".xla", ".xlt"):
            with self.subTest(ext=ext):
                self.assert_in_scope(Repo(self).write("src/file" + ext, ""))

    def test_a_deleted_tracked_bas_keeps_the_repo_in_scope_as_unknown(self):
        # Tracked in git, then deleted from the work tree: it may be a VBA export, so the group is unknown, never n/a.
        with self.subTest("the workbook, kind and actions all pass"):
            repo = self.put_bytes(self.shipped(), "src/M.bas", b'Attribute VB_Name = "M"\r\n')
            os.remove(os.path.join(repo.root, "src", "M.bas"))
            code, out = self.run_excel(repo.root, self.both())
            self.assertFalse(head(out).startswith("excel: n/a"), out)
            self.assertEqual(self.item(out, "vba files")[0], "unknown", out)
            self.assertEqual(self.item(out, "kind")[0], "pass", out)
            self.verdict(code, out, "unknown", 2)
        with self.subTest("no workbook and no extras"):
            bare = self.put_bytes(Repo(self), "src/M.bas", b'Attribute VB_Name = "M"\r\n')
            os.remove(os.path.join(bare.root, "src", "M.bas"))
            code, out = self.run_excel(bare.root, self.actions())
            self.assertFalse(head(out).startswith("excel: n/a"), out)
            self.assertEqual(self.item(out, "vba files")[0], "unknown", out)

    def test_an_untracked_workbook_is_not_in_scope(self):
        repo = Repo(self).write("src/app.py")
        path = os.path.join(repo.root, "finance", "budget.xlsx")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(b"PK\x03\x04 a workbook git has not seen")
        code, out = self.run_excel(repo.root, self.actions())
        self.verdict(code, out, "n/a", 0)

    def test_the_real_checkout_is_na(self):
        code, out = self.run_excel(os.path.dirname(HERE), self.actions())
        self.verdict(code, out, "n/a", 0)

    # The kind item: the extras file's top-level "kind". Read as JSON here, not through layout, which rejects a kind it does not know.

    def test_kind_excel_passes(self):
        code, out = self.run_excel(self.shipped().root, self.both())
        self.assertEqual(self.item(out, "kind")[0], "pass", out)

    def test_no_extras_file_or_another_kind_is_a_kind_gap(self):
        for kind in (None, "ios"):
            with self.subTest(kind=kind):
                repo = self.excel_repo(kind=kind, workflows=self.used(), macro=True)
                code, out = self.run_excel(repo.root, self.both())
                self.assertEqual(self.item(out, "kind")[0], "gap", out)
                self.verdict(code, out, "out", 1)
        # A web app that holds .xlsx data files is no Excel repo. Anything that can hold macros keeps the group.
        def of_kind(kind, rel, text="x\n"):
            return self.excel_repo(kind=kind).write(rel, text) if rel != self.BOOK else self.excel_repo(kind=kind)

        for kind, rel in (("web", "data/hand book.xlsx"), ("ios", "fixtures/round3.xltx")):
            with self.subTest(na=kind):
                code, out = self.run_excel(of_kind(kind, rel).root, self.both())
                self.verdict(code, out, "n/a", 0)
        for ext in (".xls", ".xlt", ".xlsm", ".xlsb", ".xlam", ".xltm", ".xla", ".XLSM"):
            with self.subTest(macro_workbook=ext):
                code, out = self.run_excel(of_kind("web", "tools/run" + ext).root, self.both())
                self.assertEqual(self.item(out, "kind")[0], "gap", out)
        with self.subTest("a VBA export"):
            code, out = self.run_excel(of_kind("web", "src/M.bas", self.VBA_MODULE).root, self.both())
            self.assertEqual(self.item(out, "kind")[0], "gap", out)
        with self.subTest("an unreadable .cls stays in scope as unknown"):
            repo = of_kind("web", "src/C.cls")
            os.remove(os.path.join(repo.root, "src", "C.cls"))
            code, out = self.run_excel(repo.root, self.both())
            self.assertEqual(self.item(out, "vba files")[0], "unknown", out)
        with self.subTest("an extras file that names no kind"):
            repo = self.excel_repo(kind=None).write(self.KIND, "{}\n")
            code, out = self.run_excel(repo.root, self.both())
            self.assertEqual(self.item(out, "kind")[0], "gap", out)

    def test_an_untracked_extras_file_naming_excel_is_a_kind_gap(self):
        repo = self.excel_repo(kind=None, workflows=self.used())
        full = os.path.join(repo.root, *self.KIND.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:  # on disk, never git-added
            handle.write(json.dumps({"kind": "excel"}) + "\n")
        code, out = self.run_excel(repo.root, self.both())
        grade, line = self.item(out, "kind")
        self.assertEqual(grade, "gap", line)
        self.assertIn("untracked", line)
        self.verdict(code, out, "out", 1)

    def test_extras_that_do_not_parse_are_unknown_never_pass(self):
        for label, data in (("invalid JSON", b'{"kind": "excel"'), ("invalid UTF-8", b'{"kind": "exc\xffl"}')):
            with self.subTest(label):
                repo = self.put_bytes(self.shipped(), self.KIND, data)
                code, out = self.run_excel(repo.root, self.both())
                self.assertEqual(self.item(out, "kind")[0], "unknown", out)
                self.verdict(code, out, "unknown", 2)

    # The shared-action items: a workflow's uncommented text holds `/actions/<name>@`, and the action is in ACTIONS_DIR.

    def test_an_absent_action_is_unknown_even_when_a_workflow_uses_it(self):
        code, out = self.run_excel(self.shipped().root, self.actions("excel-checks"))
        grade, line = self.item(out, "hidden-starts")
        self.assertEqual(grade, "unknown", line)
        self.assertIn("does not exist", line)
        self.assertIn("hidden-starts", line)
        self.verdict(code, out, "unknown", 2)

    def test_each_action_is_graded_on_its_own_use(self):
        repo = self.excel_repo(workflows={".github/workflows/hidden.yml": self.uses("hidden-starts")})
        code, out = self.run_excel(repo.root, self.both())
        self.assertEqual(self.item(out, "hidden-starts")[0], "pass", out)
        self.assertEqual(self.item(out, "excel-checks")[0], "gap", out)
        self.verdict(code, out, "out", 1)

    def test_a_mention_only_in_a_yaml_comment_is_a_gap(self):
        text = self.PLAIN + ("      # - uses: swlshiv/claude-settings/actions/hidden-starts@%s\n"
                             "      - run: make ci  # uses: swlshiv/claude-settings/actions/excel-checks@%s\n") % (self.REF, self.REF)
        code, out = self.run_excel(self.excel_repo(workflows={".github/workflows/ci.yml": text}).root, self.both())
        self.assertEqual(self.item(out, "hidden-starts")[0], "gap", out)
        self.assertEqual(self.item(out, "excel-checks")[0], "gap", out)
        self.verdict(code, out, "out", 1)

    def test_comment_openers_inside_strings_do_not_hide_a_use(self):
        text = self.PLAIN + ("      - name: Don't skip the check\n"
                             "      - run: |\n          echo \"step #3\"\n"
                             "      - {name: \"step #4\", uses: swlshiv/claude-settings/actions/hidden-starts@%s}\n"
                             "      - uses: swlshiv/claude-settings/actions/excel-checks@%s  # v1\n") % (self.REF, self.REF)
        code, out = self.run_excel(self.excel_repo(workflows={".github/workflows/ci.yml": text}).root, self.both())
        self.assertEqual(self.item(out, "hidden-starts")[0], "pass", out)
        self.assertEqual(self.item(out, "excel-checks")[0], "pass", out)
        self.verdict(code, out, "in shape", 0)

    def test_an_action_path_quoted_in_a_run_line_is_a_gap(self):
        text = self.PLAIN + ('      - run: echo "swlshiv/claude-settings/actions/hidden-starts@v1"\n'
                             '      - run: echo "swlshiv/claude-settings/actions/excel-checks@v1"\n')
        code, out = self.run_excel(self.excel_repo(workflows={".github/workflows/ci.yml": text}).root, self.both())
        self.assertEqual(self.item(out, "hidden-starts")[0], "gap", out)
        self.assertEqual(self.item(out, "excel-checks")[0], "gap", out)
        self.verdict(code, out, "out", 1)

    def test_a_yaml_workflow_that_uses_both_actions_is_in_shape(self):
        text = self.PLAIN + ("      - uses: swlshiv/claude-settings/actions/hidden-starts@%s  # v1\n"
                             "      - uses: swlshiv/claude-settings/actions/excel-checks@%s  # v1\n") % (self.REF, self.REF)
        code, out = self.run_excel(self.excel_repo(workflows={".github/workflows/ci.yaml": text}).root, self.both())
        for name in ("kind", "hidden-starts", "excel-checks"):
            self.assertEqual(self.item(out, name)[0], "pass", out)
        self.verdict(code, out, "in shape", 0)

    def test_a_use_in_a_later_workflow_among_many_passes(self):
        files = {".github/workflows/%d.yml" % n: self.PLAIN + "      - run: make ci\n" for n in range(1, 5)}
        files[".github/workflows/5.yml"] = self.uses("hidden-starts")
        files[".github/workflows/6.yml"] = self.uses("excel-checks")
        code, out = self.run_excel(self.excel_repo(workflows=files).root, self.both())
        self.assertEqual(self.item(out, "hidden-starts")[0], "pass", out)
        self.assertEqual(self.item(out, "excel-checks")[0], "pass", out)
        self.verdict(code, out, "in shape", 0)

    def test_no_workflow_is_a_gap_for_each_action(self):
        code, out = self.run_excel(self.excel_repo().root, self.both())
        self.assertEqual(self.item(out, "hidden-starts")[0], "gap", out)
        self.assertEqual(self.item(out, "excel-checks")[0], "gap", out)
        self.verdict(code, out, "out", 1)

    def test_an_unreadable_workflow_is_unknown_never_pass(self):
        repo = self.put_bytes(self.excel_repo(), ".github/workflows/ci.yml",
                              b"on: pull_request\njobs:\n  check:\n    steps:\n      - name: \xff\xfe\n")
        code, out = self.run_excel(repo.root, self.both())
        self.assertEqual(self.item(out, "hidden-starts")[0], "unknown", out)
        self.assertEqual(self.item(out, "excel-checks")[0], "unknown", out)
        self.verdict(code, out, "unknown", 2)

    # The group score: any gap is out (1); else any unknown is unknown (2); only all-pass is in shape (0).

    def test_every_item_passing_is_in_shape_exit_0(self):
        code, out = self.run_excel(self.shipped().root, self.both())
        for name in ("kind", "hidden-starts", "excel-checks"):
            self.assertEqual(self.item(out, name)[0], "pass", out)
        self.verdict(code, out, "in shape", 0)
        # An action of the same name from any other repo is not the shared one.
        other = {rel: text.replace(load_probes().SETTINGS_REPO, "other/x") for rel, text in self.used().items()}
        code, out = self.run_excel(self.excel_repo(workflows=other).root, self.both())
        for name in ("hidden-starts", "excel-checks"):
            self.assertEqual(self.item(out, name)[0], "gap", out)
        self.verdict(code, out, "out", 1)

    def test_an_unknown_without_a_gap_is_unknown_exit_2_never_in_shape(self):
        code, out = self.run_excel(self.shipped().root, self.actions("hidden-starts"))
        self.assertEqual(self.item(out, "excel-checks")[0], "unknown", out)
        self.verdict(code, out, "unknown", 2)
        self.assertNotIn("in shape", out)

    def test_a_gap_makes_the_group_out_exit_1(self):
        code, out = self.run_excel(self.excel_repo(kind="ios", workflows=self.used(), macro=True).root, self.both())
        self.assertEqual(self.item(out, "kind")[0], "gap", out)
        self.verdict(code, out, "out", 1)

    def test_a_gap_beats_an_unknown(self):
        code, out = self.run_excel(self.excel_repo(kind="ios", workflows=self.used(), macro=True).root, self.actions("hidden-starts"))
        self.assertEqual(self.item(out, "kind")[0], "gap", out)
        self.assertEqual(self.item(out, "excel-checks")[0], "unknown", out)
        self.verdict(code, out, "out", 1)

    # Registration: the group is in GROUPS, and the usage line that main prints for a bad call lists it.

    def test_excel_is_registered_in_groups(self):
        self.assertIn("excel", load_probes().GROUPS)

    def test_main_usage_line_lists_excel(self):
        done = subprocess.run([sys.executable, PROBES], capture_output=True, text=True)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertRegex(done.stderr, r"usage: .*\{[^}]*\bexcel\b[^}]*\}", done.stderr)


class LaneCap(unittest.TestCase):
    def test_guessed_cap_in_a_brief_is_red(self):
        repo = Repo(self).write("briefs/b.md", "Run lanes one or two at a time.\n")
        repo.write(kind_path("plans") + "/p.md", "Keep at most 3 lanes open.\n")
        code, out = repo.run("lanecap")
        self.assertEqual(code, 1, out)
        self.assertIn("briefs/b.md:1", out)
        self.assertIn("p.md:1", out)

    def test_more_cap_forms_are_red(self):
        text = "Keep 3 lanes max.\nRun three lanes in parallel.\nLimit to 2 lanes.\nThe owner left it open; at most 3 lanes.\nWe said \"fine\" and run at most 3 lanes.\nHe wrote \"at most 3 lanes for now\" here.\n"
        code, out = Repo(self).write("docs/brief-x.md", text).run("lanecap")
        self.assertEqual(code, 1, out)
        for line in range(1, 7):
            self.assertIn("guessed cap? docs/brief-x.md:%d:" % line, out)

    def test_owner_named_cited_and_other_files_pass(self):
        repo = Repo(self).write("briefs/b.md", 'Two lanes at a time (owner, 2026-10-12).\nWe dropped "one or two at a time".\n')
        repo.write("specs/todo.md", "One global lane at a time.\n")
        code, out = repo.run("lanecap")
        self.assertEqual(code, 0, out)
        self.assertIn("owner-named, passes: briefs/b.md:1", out)
        self.assertNotIn("b.md:2", out)
        self.assertNotIn("todo.md", out)


    def test_a_brief_that_cannot_be_read_is_unknown_and_named(self):
        for data in (b"Run at most 3 lanes. \xe9\n", None):  # not UTF-8, then tracked but gone
            with self.subTest(gone=data is None):
                repo = Repo(self).write("briefs/my brief.md").write("src/a.py")
                path = os.path.join(repo.root, "briefs", "my brief.md")
                if data is None:
                    os.remove(path)
                else:
                    with open(path, "wb") as handle:
                        handle.write(data)
                    repo.git("add", "briefs/my brief.md")
                code, out = repo.run("lanecap")
                self.assertTrue(head(out).startswith("lanecap: unknown"), out)
                self.assertEqual(code, 2, out)
                self.assertIn("briefs/my brief.md", out)
                repo.write("briefs/b.md", "Keep at most 3 lanes open.\n")  # a gap already found stays a gap
                code, out = repo.run("lanecap")
                self.assertEqual((code, head(out).startswith("lanecap: out")), (1, True), out)
                self.assertIn("briefs/my brief.md", out)


PROBES_MD = os.path.join(os.path.dirname(HERE), "skills", "compliance-check", "probes.md")
SKILL_MD = os.path.join(os.path.dirname(HERE), "skills", "compliance-check", "SKILL.md")


class HookPaths(unittest.TestCase):
    """A hook command whose program is a repo script by a relative path fails from any other current folder."""

    SETTINGS = ".claude/settings.json"
    SCRIPTS = ("scripts/x.py", "scripts/x.sh", "scripts/guard-shell.py", "scripts/silent-write-guard.py")

    def repo(self, *commands, settings=None):
        """A child with the scripts tracked, and a tracked settings file: one PreToolUse hook per command, or `settings`."""
        repo = Repo(self)
        for rel in self.SCRIPTS:
            repo.write(rel)
        if settings is None:
            settings = self.settings({"PreToolUse": commands})
        return repo.write(self.SETTINGS, settings)

    @staticmethod
    def settings(events):
        return json.dumps({"hooks": {event: [{"matcher": "Bash", "hooks": [{"type": "command", "command": c}]}
                                             for c in commands] for event, commands in events.items()}})

    def items(self, out):
        return [line for line in out.splitlines()[1:] if line.startswith("  ") and ": " in line]

    def check(self, repo, want_code, want_head):
        code, out = repo.run("hookpaths")
        self.assertEqual(code, want_code, out)
        self.assertTrue(head(out).startswith(want_head), out)
        return out

    def test_a_relative_script_program_is_red(self):
        for command, script in (
                ("scripts/guard-shell.py --hook", "scripts/guard-shell.py"),
                ("BANCHI_SILENT_WRITE_ONLY=file,bash-c scripts/silent-write-guard.py --hook",
                 "scripts/silent-write-guard.py"),
                ("./scripts/x.sh", "scripts/x.sh"),
                ("python3 scripts/x.py", "scripts/x.py"),
                ("python3 -u scripts/x.py --hook", "scripts/x.py"),
                ("bash scripts/x.sh", "scripts/x.sh"),
                ('A="a b" python3 scripts/x.py', "scripts/x.py"),
                ("true && scripts/x.py", "scripts/x.py"),
                ("echo ok; scripts/x.py", "scripts/x.py"),
                ('scripts/x.py "$CLAUDE_PROJECT_DIR"', "scripts/x.py"),
                ('ROOT="$CLAUDE_PROJECT_DIR" scripts/x.py', "scripts/x.py")):
            with self.subTest(command=command):
                out = self.check(self.repo(command), 1, "hookpaths: out - ")
                self.assertEqual(len(self.items(out)), 1, out)
                self.assertIn(script, self.items(out)[0], out)
                # "$CLAUDE_PROJECT_DIR" alone runs the launch tree's script in a worktree, so the line names the runner.
                for part in ("run-hook.sh", '"$CLAUDE_PROJECT_DIR"', "compliance-check"):
                    self.assertIn(part, self.items(out)[0], out)

    def test_each_bad_hook_of_each_event_is_an_item(self):
        settings = self.settings({"PreToolUse": ["git status", "scripts/guard-shell.py --hook"],
                                  "Stop": ["scripts/x.sh"]})
        out = self.check(self.repo(settings=settings), 1, "hookpaths: out - ")
        items = self.items(out)
        self.assertEqual(len(items), 2, out)
        for script in ("scripts/guard-shell.py", "scripts/x.sh"):
            self.assertTrue(any(script in item for item in items), out)

    def test_an_anchored_or_path_command_is_in_shape(self):
        for command in (
                '"$CLAUDE_PROJECT_DIR"/scripts/x.py --hook',
                '"$CLAUDE_PROJECT_DIR/scripts/x.py"',
                "$CLAUDE_PROJECT_DIR/scripts/x.py",
                '"${CLAUDE_PROJECT_DIR}/scripts/x.py"',
                'python3 "$CLAUDE_PROJECT_DIR/scripts/x.py"',
                'A=file,bash-c "$CLAUDE_PROJECT_DIR"/scripts/x.py',
                "/opt/hooks/x.py --hook",
                "git status",
                "python3 -m json.tool scripts/x.json",
                'cd "$CLAUDE_PROJECT_DIR" && scripts/x.py',
                '"$CLAUDE_PROJECT_DIR"/scripts/run-hook.sh x.sh',
                '"${CLAUDE_PROJECT_DIR:-.}/scripts/run-hook.sh" x.sh --hook',
                "jq . scripts/x.json",
                "CFG=scripts/x.json mytool",
                'echo "run a; scripts/x.py"',
                'echo "# not a comment" scripts/x.py',
                "true # && scripts/x.py"):
            with self.subTest(command=command):
                self.check(self.repo(command), 0, "hookpaths: in shape")

    def test_no_tracked_hook_is_in_shape(self):
        none = Repo(self).write("src/a.py")
        empty = self.repo(settings="{}")
        untracked = Repo(self).write("scripts/x.py")
        os.makedirs(os.path.join(untracked.root, ".claude"))
        with open(os.path.join(untracked.root, ".claude", "settings.json"), "w", encoding="utf-8") as handle:
            handle.write(self.settings({"PreToolUse": ["scripts/x.py"]}))
        for case, repo in (("no file", none), ("no hooks key", empty), ("untracked file", untracked)):
            with self.subTest(case=case):
                self.check(repo, 0, "hookpaths: in shape")

    def test_an_unreadable_settings_file_is_unknown(self):
        repos = [(text, self.repo(settings=text)) for text in ("{not json", "[]", '{"hooks": []}')]
        latin = self.repo(settings="{}")
        with open(os.path.join(latin.root, ".claude", "settings.json"), "wb") as handle:
            handle.write(b'{"note": "\xff"}')
        gone = self.repo(settings="{}")
        os.remove(os.path.join(gone.root, ".claude", "settings.json"))
        for case, repo in repos + [("not UTF-8", latin), ("tracked file gone", gone)]:
            with self.subTest(case=case):
                self.check(repo, 2, "hookpaths: unknown - ")

    def test_the_shared_run_hook_runs_the_script_of_the_checkout_it_stands_in(self):
        shipped = os.path.join(os.path.dirname(HERE), "skills", "compliance-check", "run-hook.sh")
        self.assertTrue(os.path.isfile(shipped), "skill compliance-check ships no run-hook.sh")
        with open(shipped, encoding="utf-8") as handle:
            runner = handle.read()
        base = tempfile.mkdtemp(prefix="run-hook-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, base, True)
        launch, tree, inner, other, plain, nested, outside = (os.path.join(base, *parts) for parts in (
            ("launch",), ("work tree",), ("launch", ".claude", "worktrees", "lane"), ("other",), ("plain",),
            ("launch", "vendor"), ("outside",)))
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}

        def git(folder, *args):
            subprocess.run(["git", "-C", folder, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                           env=env, check=True, capture_output=True)

        def who(folder, mark):
            script = os.path.join(folder, "scripts", "who.sh")
            _test_install.write(script, '#!/bin/sh\necho "%s $*"\nexit 3\n' % mark)
            os.chmod(script, 0o755)
            os.makedirs(os.path.join(folder, "sub", "deeper"), exist_ok=True)

        for folder in (launch, other, nested):
            os.makedirs(folder, exist_ok=True)
            git(folder, "init", "-q")
        git(launch, "commit", "-q", "--allow-empty", "-m", "base")
        for folder in (tree, inner):
            git(launch, "worktree", "add", "-q", "--detach", folder)
        for folder, mark in ((launch, "launch"), (tree, "worktree"), (inner, "inner"), (other, "other"),
                             (plain, "plain"), (nested, "nested")):
            who(folder, mark)
        os.makedirs(outside)
        for folder in (launch, tree):
            _test_install.write(os.path.join(folder, "scripts", "run-hook.sh"), runner)
        for case, home, cwd, mark in (
                ("a subfolder", launch, os.path.join(launch, "sub", "deeper"), "launch"),
                ("a worktree", launch, os.path.join(tree, "sub"), "worktree"),
                ("a worktree inside the launch folder", launch, os.path.join(inner, "sub"), "inner"),
                ("the main checkout, launched in a worktree", tree, os.path.join(launch, "sub"), "launch"),
                ("outside any checkout", launch, outside, "launch"),
                ("another repo's subfolder", launch, os.path.join(other, "sub", "deeper"), "launch"),
                ("another repo's root", launch, other, "launch"),
                ("a folder that is no repo", launch, os.path.join(plain, "sub"), "launch"),
                ("another repo inside the launch folder", launch, os.path.join(nested, "sub"), "launch")):
            with self.subTest(case=case):
                named = os.path.join(home, "scripts", "run-hook.sh").replace(os.sep, "/")
                done = subprocess.run([load_probes().find_git_bash(), named, "who.sh", "a b", "--hook"], cwd=cwd,
                                      capture_output=True, text=True, env=dict(env, PWD=cwd))
                self.assertEqual((done.returncode, done.stdout), (3, "%s a b --hook\n" % mark), done.stderr)
        with open(PROBES_MD, encoding="utf-8") as handle:
            self.assertIn("run-hook.sh", handle.read(), "probes.md does not tell a child where the runner is")

    def test_probes_md_has_a_row_that_runs_the_hookpaths_group(self):
        with open(PROBES_MD, encoding="utf-8") as handle:
            rows = [line for line in handle.read().splitlines()
                    if line.startswith("|") and "compliance_probes.py hookpaths" in line]
        self.assertTrue(rows, "probes.md has no table row that runs `compliance_probes.py hookpaths`")


class StartHooks(unittest.TestCase):
    """The start-hooks group: a tracked SessionStart hook of the child that sets up beside `session-setup` needs a
    decision record that names its script (decision worktree-setup-is-per-repo). A warning group."""

    SHARED = 'if [ -f ~/.claude/bin/session-setup ]; then ~/.claude/bin/session-setup start; fi'
    RUN = 'bash "$CLAUDE_PROJECT_DIR/tools/start.sh"'
    PY = 'python3 "$CLAUDE_PROJECT_DIR/tools/start.py"'

    def run_on(self, *commands, files=None, event="SessionStart"):
        repo = Repo(self)
        for path, text in (files or {}).items():
            repo.write(path, text)
        repo.write(".claude/settings.json", HookPaths.settings({event: commands}))
        return repo.run("start-hooks")

    def check(self, want_code, want_head, *commands, **kwargs):
        code, out = self.run_on(*commands, **kwargs)
        self.assertEqual(code, want_code, out)
        self.assertTrue(head(out).startswith("start-hooks: " + want_head), out)
        return out

    def test_a_setup_hook_with_no_record_is_red(self):
        for command, files in (
                ("npm ci", None),
                (self.SHARED + "; pip install -r requirements.txt", None),
                (self.RUN, {"tools/start.sh": "#!/bin/sh\nnpm ci\n"}),
                (self.RUN, {"tools/start.sh": "#!/bin/sh\necho port > .launch\n"}),
                (self.PY, {"tools/start.py": "import subprocess\nsubprocess.run(['npm', 'ci'])\n"}),
                ('"$CLAUDE_PROJECT_DIR/tools/run-hook.sh" guard.sh',
                 {"tools/run-hook.sh": "#!/bin/sh\necho\n", "tools/guard.sh": "#!/bin/sh\ngit config core.hooksPath h\n"})):
            with self.subTest(command=command, files=files):
                out = self.check(1, "out - 1 ", command, files=files)
                self.assertIn(": gap - ", out)

    def test_a_record_that_names_the_script_passes(self):
        files = {"tools/start.sh": "#!/bin/sh\nnpm ci\n",
                 "docs/decisions/start.md": "`tools/start.sh` installs what the two shared files cannot.\n"}
        self.check(0, "in shape", self.RUN, files=files)

    def test_a_note_is_no_record(self):
        files = {"tools/start.sh": "#!/bin/sh\nnpm ci\n", "docs/notes/start.md": "start.sh\n"}
        self.check(1, "out - ", self.RUN, files=files)

    def test_a_notice_and_the_shared_command_pass(self):
        for command, files in (
                (self.SHARED, None),
                ("echo 'run make -> setup'", None),
                ("[ -d node_modules ] || echo 'no packages; run npm ci'", None),
                ("git status --short >&2", None),
                (self.RUN, {"tools/start.sh": "#!/bin/sh\n# npm ci is not run here\ncat <<'END'\nRun npm ci.\nEND\n"
                                              "if [ -z \"${X:-}\" ]; then echo unset >&2; fi\nexit 0\n"}),
                (self.PY, {"tools/start.py": '"""Runs no npm ci."""\nimport sys\nprint("run npm ci")\n'
                                             "sys.exit(0)\n"})):
            with self.subTest(command=command, files=files):
                self.check(0, "in shape", command, files=files)

    def test_another_event_is_not_read(self):
        self.check(0, "in shape", "npm ci", event="Stop")

    def test_a_script_it_cannot_judge_is_unknown(self):
        self.check(2, "unknown - ", 'node "$CLAUDE_PROJECT_DIR/tools/start.mjs"', files={"tools/start.mjs": "x()\n"})
        self.check(2, "unknown - ", 'bash "$CLAUDE_PROJECT_DIR/tools/gone.sh"')

    def test_a_setup_call_behind_a_helper_or_a_path_open_is_red(self):
        for text in ('import subprocess\n\n\ndef run(*a):\n    subprocess.run(a, check=True)\n\n\nrun("npm", "ci")\n',
                     'from pathlib import Path\nwith Path(".launch").open("w") as f:\n    print(3000, file=f)\n'):
            with self.subTest(text=text):
                self.check(1, "out - ", self.PY, files={"tools/start.py": text})

    def test_more_plain_notices_pass(self):
        for text in ('case "$1" in\n  startup|resume) echo hi ;;\n  *) echo no ;;\nesac\n',
                     'input=$(cat)\necho "$input" | jq -r .source\n',
                     "ls\nsed -n 1p notes.txt\n",
                     "n=2\n(( n > 1 )) && echo many\n[[ b > a ]] && echo after\n",
                     "git -C sub status\n"):
            with self.subTest(text=text):
                self.check(0, "in shape", self.RUN, files={"tools/start.sh": text})
        read = 'import subprocess\nprint(subprocess.run(["git", "status"], capture_output=True, text=True).stdout)\n'
        self.check(0, "in shape", self.PY, files={"tools/start.py": read})

    def test_a_write_beside_those_shapes_is_red(self):
        for text in ('case "$1" in startup) npm ci ;; esac\n', "sed -i s/a/b/ f\n", "git -C sub config a b\n",
                     "(( 1 > 0 )) && echo x > f\n"):
            with self.subTest(text=text):
                self.check(1, "out - ", self.RUN, files={"tools/start.sh": text})

    def test_setup_hidden_in_a_test_a_flag_a_subshell_or_an_open_is_red(self):
        for text in ('[[ -n $(npm ci) ]] && echo ok\n', 'if [[ "$(npm install 2>&1)" == *ERR* ]]; then echo bad; fi\n',
                     "sed -Ei s/a/b/ f\n", "sed -ni p f\n", 'case "$1" in a) echo a ;; esac\n(make)\n'):
            with self.subTest(text=text):
                self.check(1, "out - ", self.RUN, files={"tools/start.sh": text})
        for text in ('import codecs\ncodecs.open("notes", "w")\n', 'import gzip\ngzip.open("log.gz", "wt")\n'):
            with self.subTest(text=text):
                self.check(1, "out - ", self.PY, files={"tools/start.py": text})

    def test_a_two_part_test_and_a_read_open_pass(self):
        self.check(0, "in shape", self.RUN, files={"tools/start.sh": "[[ -d a || -d b ]] && echo found\n"})
        self.check(0, "in shape", self.PY, files={"tools/start.py": 'from pathlib import Path\n'
                                                  'print(open("a.txt").read(), Path("b").open("r").read())\n'})

    def test_it_is_a_warning_group(self):
        self.assertIn("start-hooks", load_probes().WARNING_GROUPS)


class ReportOnly(unittest.TestCase):
    """`<group> <root> --report-only` prints the group's lines, turns a gap or an unknown into one warning, and exits 0."""

    @staticmethod
    def report(probe, probes=None):
        """(exit code, stdout) of the flag run in this process, with `probe` standing in for the hookpaths group."""
        probes = probes or load_probes()
        out = io.StringIO()
        with mock.patch.dict(probes.GROUPS, {"hookpaths": probe}), contextlib.redirect_stdout(out):
            code = probes.main(["hookpaths", RUN_FOLDER, "--report-only"])
        return code, out.getvalue()

    @staticmethod
    def warnings(out):
        return [line for line in out.split("\n") if line.startswith("::warning")]

    def test_a_gap_prints_the_probes_lines_and_one_warning_and_exits_zero(self):
        repo = Repo(self)
        repo.write("scripts/x.py").write(HookPaths.SETTINGS, HookPaths.settings({"PreToolUse": ["python3 scripts/x.py"]}))
        code, plain = repo.run("hookpaths")
        self.assertEqual(code, 1, plain)  # without the flag, a gap still fails
        done = subprocess.run([sys.executable, PROBES, "hookpaths", repo.root, "--report-only"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertTrue(done.stdout.startswith(plain), done.stdout)
        added = done.stdout[len(plain):].splitlines()
        self.assertEqual(len(added), 1, done.stdout)
        self.assertEqual(self.warnings(done.stdout), added, done.stdout)
        self.assertIn("scripts/x.py", added[0])

    def test_an_unknown_says_unknown_in_the_warning_and_exits_zero(self):
        probes = load_probes()
        for name, error in (("cannot run", probes.CannotRun), ("crash", ValueError)):
            with self.subTest(name):
                code, out = self.report(mock.Mock(side_effect=error("boom-reason")), probes)
                self.assertEqual(code, 0, out)
                found = self.warnings(out)
                self.assertEqual(len(found), 1, out)
                self.assertIn("hookpaths: unknown - ", found[0])
                self.assertIn("boom-reason", found[0])

    def test_a_clean_probe_prints_no_warning(self):
        def clean(root):
            print("hookpaths: in shape")
            return 0

        self.assertEqual(self.report(clean), (0, "hookpaths: in shape\n"))

    def test_the_warning_escapes_percent_carriage_return_and_newline(self):
        def gap(root):
            sys.stdout.write("50% %0A one\rtwo\nthree\n")
            return 1

        code, out = self.report(gap)
        self.assertEqual(code, 0, out)
        found = self.warnings(out)
        self.assertEqual(len(found), 1, out)
        self.assertEqual(found[0].split("::", 2)[2], "50%25 %250A one%0Dtwo%0Athree")


def hang_line(path="/_actions/swlshiv/claude-settings/stable/bin/hang-shell", var="RUNNER_WORKSPACE", shell=""):
    """A short `shell:` value that runs bin/hang-shell, at the child's fixed path unless a case changes it."""
    base = "os.path.dirname(os.environ['%s'])" if var == "RUNNER_WORKSPACE" else "os.environ['%s']"
    from test_workflow_steps import line  # the one home of the line's shape
    return line("import os,runpy; p=%s+'%s'; runpy.run_path(p,run_name='__main__')" % (base % var, path), shell or None)


class MergeCheck(unittest.TestCase):
    """`<group> <root> --merge-check` is the child CI run (card 1493, 01:29 CST Dec 31): it refuses a long name the change
    adds and a relative hook path. An old long name, a late old-notes line and an unknown only warn."""

    def merged(self, repo, group):
        done = subprocess.run([sys.executable, PROBES, group, repo.root, "--merge-check"], capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    @staticmethod
    def lines(out, kind):
        return [line for line in out.split("\n") if line.startswith("::" + kind)]

    def child(self, old=("b" * 33,)):
        repo = Repo(self, origin=True)
        folder = layout.folders(repo.root, "record")[0]
        for slug in old:
            repo.write("%s/%s.md" % (folder, slug), "# Record\n\nOne.\nTwo.\nThree.\n")
        repo.write("%s/short.md" % folder, "# Short\n\nAlpha.\nBeta.\nGamma.\n")
        return repo.publish().branch("work"), folder

    def test_an_added_long_name_is_refused(self):
        repo, folder = self.child()
        new = "%s/%s.md" % (folder, "f" * 33)
        note = "%s/%s.md" % (layout.path(repo.root, "notes"), "n" * 33)
        repo.write(new).write(note).commit()
        code, out = self.merged(repo, "slugs")
        self.assertEqual(code, 1, out)
        errors = "\n".join(self.lines(out, "error"))
        self.assertIn(new, errors, out)
        self.assertIn(note, errors, out)
        self.assertNotIn("b" * 33, errors, "an old long name is refused")

    def test_a_rename_to_a_long_name_is_refused(self):
        repo, folder = self.child()
        new = "%s/%s.md" % (folder, "r" * 33)
        repo.git("mv", "%s/short.md" % folder, new)
        repo.commit()
        code, out = self.merged(repo, "slugs")
        self.assertEqual(code, 1, out)
        self.assertIn(new, "\n".join(self.lines(out, "error")), out)

    def test_old_long_names_only_warn(self):
        repo, folder = self.child()
        repo.write("src/a.py").commit()
        code, out = self.merged(repo, "slugs")
        self.assertEqual((code, self.lines(out, "error")), (0, []), out)
        self.assertEqual(len(self.lines(out, "warning")), 1, out)

    def test_a_touched_old_long_name_warns_to_shorten_it(self):
        repo, folder = self.child()
        old = "%s/%s.md" % (folder, "b" * 33)
        repo.write(old, "# Record\n\nOne.\nTwo.\nThree.\nFour.\n").commit()
        code, out = self.merged(repo, "slugs")
        self.assertEqual((code, self.lines(out, "error")), (0, []), out)
        self.assertTrue([line for line in self.lines(out, "warning") if "shorten" in line and old in line], out)

    def test_a_long_name_moved_to_another_folder_is_not_added(self):
        repo, folder = self.child()
        os.makedirs(os.path.join(repo.root, folder, "sub"))
        repo.git("mv", "%s/%s.md" % (folder, "b" * 33), "%s/sub/%s.md" % (folder, "b" * 33))
        repo.commit()
        code, out = self.merged(repo, "slugs")
        self.assertEqual((code, self.lines(out, "error")), (0, []), out)

    def test_an_unknown_only_warns(self):
        repo = Repo(self)  # no origin/main: the added files are not known
        repo.write("%s/%s.md" % (layout.folders(repo.root, "record")[0], "b" * 33)).commit("base")
        code, out = self.merged(repo, "slugs")
        self.assertEqual((code, self.lines(out, "error")), (0, []), out)
        self.assertIn("slugs: unknown", "\n".join(self.lines(out, "warning")), out)

    def test_a_relative_hook_path_is_refused(self):
        repo = Repo(self)
        repo.write("scripts/x.py").write(HookPaths.SETTINGS, HookPaths.settings({"PreToolUse": ["python3 scripts/x.py"]}))
        code, out = self.merged(repo, "hookpaths")
        self.assertEqual(code, 1, out)
        self.assertIn("scripts/x.py", "\n".join(self.lines(out, "error")), out)

    def test_a_hook_file_that_cannot_be_read_as_hooks_only_warns(self):
        repo = Repo(self)
        repo.write(HookPaths.SETTINGS, "not json")
        code, out = self.merged(repo, "hookpaths")
        self.assertEqual((code, self.lines(out, "error")), (0, []), out)
        self.assertIn("hookpaths: unknown", "\n".join(self.lines(out, "warning")), out)

    def test_a_long_name_moved_in_from_a_folder_of_no_records_is_refused(self):
        repo, folder = self.child()
        name = "m" * 33 + ".md"
        repo.write("src/" + name).publish().branch("work2")
        repo.git("mv", "src/" + name, "%s/%s" % (folder, name))
        repo.commit()
        code, out = self.merged(repo, "slugs")
        self.assertEqual(code, 1, out)

    def test_a_module_run_with_an_anchored_pythonpath_is_not_refused(self):
        repo = Repo(self)
        command = 'PYTHONPATH="$CLAUDE_PROJECT_DIR" python3 -m tools.x'
        repo.write("tools/x.py").write(HookPaths.SETTINGS, HookPaths.settings({"PreToolUse": [command]}))
        code, out = self.merged(repo, "hookpaths")
        self.assertEqual((code, self.lines(out, "error")), (0, []), out)

    def test_the_compliance_check_shortens_old_long_names(self):
        with open(SKILL_MD, encoding="utf-8") as handle:
            text = handle.read()
        self.assertRegex(text, r"(?i)shorten[^\n]*long name|long name[^\n]*shorten")
        self.assertIn("re-point", text)


HANG_DEFAULTS = "defaults:\n  run:\n    shell: %s\n" % hang_line()
# git's silence stop for a checkout fetch, as a workflow's top-level variables (decision hang-stop): 1 byte, the hang stop's number.
HANG_GIT = 'env:\n  GIT_HTTP_LOW_SPEED_LIMIT: "1"\n  GIT_HTTP_LOW_SPEED_TIME: "%d"\n' % _nowindow.HANG_SECONDS_DEFAULT
# A job step that makes GitHub download claude-settings, so the hang-shell path is there. A light action on every run.
HANG_DOWNLOAD = "      - uses: swlshiv/claude-settings/actions/push-skip@stable\n"
SNIPPETS = os.path.join(os.path.dirname(HERE), "skills", "ci-hygiene", "snippets.md")
# A full commit SHA, and a checkout that the audit items on pins and credentials accept.
PIN = "0123456789abcdef0123456789abcdef01234567"
CHECKOUT_REF = "actions/checkout@" + PIN
NO_TOKEN = "        with: {persist-credentials: false}\n"
CI_CHECKOUT = "      - uses: %s\n%s" % (CHECKOUT_REF, NO_TOKEN)
# zizmor's ignore comment: a same-repo `./` call that the pin item lets stand.
LOCAL_OK = "  # zizmor: ignore[self-repository]"


def snippet_blocks(heading):
    """The yaml blocks of skills/ci-hygiene/snippets.md from the `heading` line to the next heading of level 2."""
    with open(SNIPPETS, encoding="utf-8") as handle:
        text = handle.read()
    section = re.split(r"^## ", text.split("\n%s\n" % heading, 1)[1], maxsplit=1, flags=re.M)[0]
    return re.findall(r"^```yaml\n(.*?)^```$", section, re.M | re.S)


class ChildCiSteps:
    """The child workflow fixture of the `ci` group, and the run of the group."""

    WORKFLOW = ".github/workflows/checks.yml"
    ON = "on:\n  pull_request:\n  push:\n"
    ON_GOOD = ("on:\n  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review]\n  merge_group:\n")
    GROUP = "  group: ${{ github.workflow }}-${{ github.ref }}-${{ github.event.pull_request.draft }}\n"
    GUARD = "    if: ${{ !github.event.pull_request.draft }}\n"
    ROLLUP = ("    if: ${{ always() && (github.event_name == 'merge_group' || "
              "(github.event_name == 'pull_request' && !github.event.pull_request.draft)) }}\n")
    UNREADABLE = "    if: ${{ always() && contains(needs.*.result, 'failure') }}\n"
    PRIVATE = '{"visibility": "private"}'
    NONE = '{"merge": {"requiredChecks": "none"}}'
    HEAVY = "npm ci && npm test && npm run build"
    CHEAP_DETECT = 'echo "full=true" >> "$GITHUB_OUTPUT"'
    OUTPUTS = "    outputs:\n      full: ${{ steps.d.outputs.full }}\n"
    # The shared actions that are lints, neither a test run nor a build, and the setup steps a lint job needs for them.
    LINT_ACTIONS = tuple("swlshiv/claude-settings/actions/%s@stable" % name for name in (
        "code-check", "zizmor", "ste-lint", "claude-md-cites", "silent-undo", "readme-links", "ruling-kind", "stamp"))
    SETUP_ACTIONS = ("actions/setup-python@" + PIN, "actions/setup-node@" + PIN)
    # The shared checks that a repo with Markdown, a workflow and code calls at @stable.
    SHARED_CHECKS = tuple("swlshiv/claude-settings/actions/%s@stable" % name for name in (
        "ste-lint", "claude-md-cites", "zizmor", "code-check"))

    # The one input that a whole code-check call needs: the base of its comment check and its scope check.
    BASE_WITH = ("        with:\n          base: ${{ github.event.pull_request.base.sha || "
                 "github.event.merge_group.base_sha }}\n")

    @classmethod
    def uses(cls, *actions):
        """One `uses:` step per action; code-check gets its `base`, a checkout keeps no token."""
        return "".join("      - uses: %s\n%s" % (action, cls.BASE_WITH if "/code-check@" in action
                                                else NO_TOKEN if action == CHECKOUT_REF else "")
                       for action in actions)

    @staticmethod
    def swap(text, old, new):
        assert old in text, "the fixture lost the text a case changes: %r" % old
        return text.replace(old, new, 1)

    def green(self, shared=SHARED_CHECKS):
        """The child workflow fixture of lint/test_all_jobs_passed.py (its one home), made ready for drafts and the queue.
        `shared`: the actions of one more job that the rollup needs and that has no `run:` step."""
        from test_all_jobs_passed import CHILD_GOOD, CHILD_IF
        text = self.swap(CHILD_GOOD, CHILD_IF, self.ROLLUP)
        text = self.swap(text, self.ON, self.ON_GOOD + "concurrency:\n" + self.GROUP + "  cancel-in-progress: true\n")
        text = self.swap(text, "  lint:\n", "  lint:\n" + self.GUARD)
        text = self.swap(text, "    if: ${{ github.event_name == 'pull_request' }}\n", self.GUARD)
        # Compliant with the hang stop: the default shell, and a download step in each job with a `run:` step.
        text = self.swap(text, "jobs:\n", HANG_GIT + HANG_DEFAULTS + "jobs:\n")
        for first in ('      - name: "Lint ', "      - name: Mac's step", "      - run: echo publish"):
            text = self.swap(text, first, HANG_DOWNLOAD + first)
        # The rollup asks the child's own CI to check its wiring: debt child-rollup-wiring, owner 14:57 CST Dec 26, 2026.
        text = self.swap(text, "          needs: ${{ toJSON(needs) }}",
                         "          workflow: %s\n          needs: ${{ toJSON(needs) }}" % self.WORKFLOW)
        if shared:
            text = ChildCiSteps.job(self, text, "shared", "", run=None, more=self.uses(*shared))  # a class may have its own job()
        return text

    def job(self, text, name, body, needed=True, run=HEAVY, step_id=None, more="", runner="ubuntu-latest"):
        first = "" if run is None else "      - %srun: %s\n" % ("id: %s\n        " % step_id if step_id else "", run)
        more += "" if run is None else HANG_DOWNLOAD
        text = self.swap(text, "  all-jobs-passed:\n",
                         "  %s:\n    runs-on: %s\n%s    steps:\n%s%s  all-jobs-passed:\n" % (name, runner, body, first, more))
        return self.swap(text, "      - lint\n", "      - lint\n      - %s\n" % name) if needed else text

    def detect(self, text, run=CHEAP_DETECT, needed=True, more=""):
        """A job `s` whose step `d` sets the output `full`."""
        return self.job(text, "s", self.OUTPUTS, needed=needed, run=run, step_id="d", more=more)

    def reader(self, text, expr, needed=True):
        """A job `reads` behind `s`, with `expr` as its `if:`."""
        return self.job(text, "reads", "    needs: s\n    if: ${{ %s }}\n" % expr, needed=needed)

    def step(self, text, step):
        """`step` as one more step of the needed job `lint`."""
        return self.swap(text, "  test-mac:\n", step + "  test-mac:\n")

    def base_step(self, expr, extra=""):
        return self.step(self.green(), "      - uses: example/check@" + PIN + "\n%s        with:\n          base: %s\n" % (extra, expr))

    # The child's replay profile is named by its origin, as pick_check.profile_of reads it. These fixtures hold no file
    # that q_max's `tests` pattern matches, so `edited-tests` adds no grade to their verdict.
    ORIGIN = "https://example.invalid/o/%s.git"

    def repo(self, text, stamp=None, extras=None, path=WORKFLOW, origin="q_max"):
        repo = Repo(self)
        if origin is not None:
            repo.git("remote", "add", "origin", self.ORIGIN % origin)
        if text is not None:
            repo.write(path, text)
        if stamp is not None:
            repo.write(".github/stamp.json", stamp)
        if extras is not None:
            repo.write(EXTRAS, extras)
        return repo

    def judge(self, repo, want_code, want_head, **grades):
        """Run `ci`; the group line, then each named item's grade (`draft_skip="gap"`), then the exit code. Returns the item lines."""
        code, out = repo.run("ci")
        if want_head is not None:
            self.assertEqual(head(out), "ci: " + want_head, out)
        lines = {}
        for key, want in grades.items():
            name = key.replace("_", "-")
            found = [line for line in out.splitlines() if line.startswith("  %s: " % name)]
            self.assertTrue(found, "no `%s` item line: %r" % (name, out))
            lines[name] = "\n".join(found)
            got = {line.split(": ", 1)[1].split(" - ")[0] for line in found}
            self.assertLessEqual(got, {"pass", "gap", "unknown"}, out)
            worst = next((g for g in ("gap", "unknown") if g in got), "pass")
            self.assertEqual(worst, want, out)
        self.assertEqual(code, want_code, out)
        return lines


class ChildCi(ChildCiSteps, unittest.TestCase):
    """`ci <child>` judges the workflow that holds all-jobs-passed, and only the jobs that job needs, from tracked files."""

    def test_a_ready_child_is_in_shape(self):
        for case, path in (("checks.yml", self.WORKFLOW), ("another file name", ".github/workflows/ci.yml")):
            with self.subTest(case=case):
                self.judge(self.repo(self.green(), path=path), 0, "in shape",
                           pull_request="pass", draft_skip="pass", queue_ready="pass")

    def test_a_pull_request_run_without_ready_for_review_is_a_gap(self):
        trigger = "  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review]\n"
        green = self.green()
        for case, text in (
                ("no pull_request trigger", self.swap(green, trigger, "  workflow_dispatch:\n")),
                ("no types: the default omits it", self.swap(green, trigger, "  pull_request:\n")),
                ("types without it", self.swap(green, ", ready_for_review]", "]")),
                ("types without opened", self.swap(green, "opened, ", "")),
                ("types without synchronize", self.swap(green, "synchronize, ", "")),
                ("types without reopened", self.swap(green, "reopened, ", "")),
                ("ready_for_review alone", self.swap(green, "opened, synchronize, reopened, ", "")),
                ("list form", self.swap(green, self.ON_GOOD, "on: [pull_request, merge_group]\n")),
                ("only a comment names it", self.swap(green, trigger, "  # pull_request: {types: [ready_for_review]}\n")),
                ("only a run block names it", self.step(
                    self.swap(green, trigger, "  workflow_dispatch:\n"),
                    "      - run: |\n          pull_request:\n            types: [ready_for_review]\n"))):
            with self.subTest(case=case):
                self.judge(self.repo(text), 1, "out", pull_request="gap")

    def test_the_block_list_form_of_types_passes(self):
        text = self.swap(self.green(), "types: [opened, synchronize, reopened, ready_for_review]\n",
                         "types:\n      - reopened\n      - opened\n      - synchronize\n"
                         "      - ready_for_review  # the queue's run\n")
        self.judge(self.repo(text), 0, "in shape", pull_request="pass")

    def test_a_trigger_of_another_or_an_untracked_workflow_does_not_count(self):
        text = self.swap(self.green(), self.ON_GOOD, "on:\n  workflow_dispatch:\n  merge_group:\n")
        repo = self.repo(text).write(".github/workflows/other.yml", self.ON_GOOD + HANG_DEFAULTS
                                     + "jobs:\n  x:\n    runs-on: ubuntu-latest\n    steps:\n" + HANG_DOWNLOAD + "      - run: echo x\n")
        self.judge(repo, 1, "out", pull_request="gap")
        untracked = Repo(self).write("src/a.py")
        os.makedirs(os.path.join(untracked.root, ".github", "workflows"))
        with open(os.path.join(untracked.root, *self.WORKFLOW.split("/")), "w", encoding="utf-8") as handle:
            handle.write(self.green())
        code, out = untracked.run("ci")
        self.assertTrue(head(out).startswith("ci: "), "the group printed no verdict line: %r" % out)
        self.assertNotEqual(head(out), "ci: in shape", out)

    def test_a_private_repo_with_no_required_check_waits_for_compliance(self):
        text = self.swap(self.green(), self.ON_GOOD, "on:\n  workflow_dispatch:\n  merge_group:\n")
        code, out = self.repo(text, stamp=self.NONE, extras=self.PRIVATE).run("ci")
        lines = [line for line in out.splitlines() if line.startswith("  pull-request: ")]
        self.assertTrue(lines and "waits for compliance" in lines[0], "no `waits for compliance` pull-request line: %r" % out)
        self.assertNotIn("pull-request: gap", out)
        self.assertNotIn("pull-request: unknown", out)
        self.assertEqual(code, 0, out)
        with self.subTest(case="another workflow names pull_request only in a comment and a string"):
            other = ("on:\n  workflow_dispatch:\n  # pull_request:\njobs:\n  x:\n    name: \"don't # pull_request:\"\n"
                     "    runs-on: ubuntu-latest\n    steps:\n      - run: echo x\n")
            repo = self.repo(text, stamp=self.NONE, extras=self.PRIVATE).write(".github/workflows/other.yml", other)
            out = repo.run("ci")[1]
            self.assertIn("  pull-request: known gap - waits for compliance", out)

    def test_a_missing_pull_request_run_waits_only_when_both_are_declared(self):
        text = self.swap(self.green(), self.ON_GOOD, "on:\n  workflow_dispatch:\n  merge_group:\n")
        for case, stamp, extras in (
                ("public", self.NONE, '{"visibility": "public"}'),
                ("visibility undeclared", self.NONE, "{}"),
                ("no extras file", self.NONE, None),
                ("private with a required check", '{"merge": {"requiredChecks": "first-proof"}}', self.PRIVATE),
                ("private with no stamp", None, self.PRIVATE)):
            with self.subTest(case=case):
                self.judge(self.repo(text, stamp=stamp, extras=extras), 1, "out", pull_request="gap")
        with self.subTest(case="private with no required check, another workflow runs on pull requests"):
            off = self.swap(text, "  merge_group:\n", "")
            repo = self.repo(off, stamp=self.NONE, extras=self.PRIVATE).write(
                ".github/workflows/other.yml",
                "on:\n  pull_request:\njobs:\n  x:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo x\n")
            self.judge(repo, 1, "out", pull_request="gap", queue_ready="gap")

    def test_an_unreadable_waiting_declaration_is_unknown(self):
        text = self.swap(self.green(), self.ON_GOOD, "on:\n  workflow_dispatch:\n  merge_group:\n")
        for case, stamp, extras in (("stamp", "{not json", self.PRIVATE), ("extras", self.NONE, "{not json")):
            with self.subTest(case=case):
                self.judge(self.repo(text, stamp=stamp, extras=extras), 2, "unknown", pull_request="unknown")

    def test_a_job_that_skips_through_needs_passes(self):
        text = self.job(self.green(), "mac", "    needs: [lint]\n")
        text = self.job(text, "report", "    needs:\n      - mac\n")  # two steps from the guard
        self.judge(self.repo(text), 0, "in shape", draft_skip="pass")

    def test_a_lint_job_of_setup_and_shared_lint_actions_is_light_on_a_draft(self):
        rows = [(action, (action,)) for action in self.SETUP_ACTIONS + self.LINT_ACTIONS]
        rows.append(("all of them in one job", self.SETUP_ACTIONS + self.LINT_ACTIONS))
        for case, actions in rows:
            with self.subTest(case=case):
                text = self.job(self.green(), "static", "", run=None, more=self.uses(CHECKOUT_REF, *actions))
                self.judge(self.repo(text), 0, "in shape", draft_skip="pass", queue_ready="pass")
        with self.subTest(case="checkout alone on macOS"):
            text = self.job(self.green(), "static", "", run=None, more=self.uses(CHECKOUT_REF), runner="macos-latest")
            self.judge(self.repo(text), 0, "in shape", draft_skip="pass")
        for runner in ("ubuntu-latest", "[self-hosted, linux]", "my-xcode-tools", "[self-hosted, my-xcode-tools]",
                       "ubuntu-latest  # not xcode-27"):
            with self.subTest(case="lint actions on " + runner):
                text = self.job(self.green(), "static", "", run=None, runner=runner, more=self.uses(
                    CHECKOUT_REF, self.SETUP_ACTIONS[0], self.LINT_ACTIONS[1]))
                self.judge(self.repo(text), 0, "in shape", draft_skip="pass")

    def test_a_needed_job_that_runs_on_a_draft_is_a_gap(self):
        for case, text, name in (
                ("no guard, no need", self.job(self.green(), "extra", ""), "extra"),
                ("needs a job that runs", self.job(self.job(self.green(), "free", ""), "after", "    needs: free\n"), "after"),
                ("always() past a skipped need", self.job(self.green(), "late", "    needs: lint\n    if: ${{ always() }}\n"), "late"),
                ("!cancelled() past a skipped need", self.job(self.green(), "late", "    needs: lint\n    if: ${{ !cancelled() }}\n"), "late"),
                ("the guard under ||", self.job(self.green(), "late",
                                                "    if: ${{ !github.event.pull_request.draft || github.event_name == 'pull_request' }}\n"), "late"),
                ("a test run beside a shared lint action",
                 self.job(self.green(), "suite", "", run="npm test", more=self.uses(self.LINT_ACTIONS[1])), "suite"),
                ("setup and a shared lint action on macOS",
                 self.job(self.green(), "static", "", run=None, runner="macos-latest",
                          more=self.uses(CHECKOUT_REF, self.SETUP_ACTIONS[0], self.LINT_ACTIONS[1])), "static"),
                *(("setup and a shared lint action on " + runner,
                   self.job(self.green(), "static", "", run=None, runner=runner,
                            more=self.uses(CHECKOUT_REF, self.SETUP_ACTIONS[0], self.LINT_ACTIONS[1])), "static")
                  for runner in ("xcode-27", "'xcode-27'", "[self-hosted, xcode-27]"))):
            with self.subTest(case=case):
                lines = self.judge(self.repo(text), 1, "out", draft_skip="gap")
                self.assertIn(name, lines["draft-skip"])

    def test_a_plain_lint_job_that_runs_on_a_draft_is_unknown(self):
        # No package.json and no Makefile: neither command resolves.
        for command in ("npm run lint", "make lint"):
            with self.subTest(run=command):
                text = self.job(self.green(), "style", "", run=command)
                lines = self.judge(self.repo(text), 2, "unknown", draft_skip="unknown", queue_ready="pass")
                self.assertIn("style", lines["draft-skip"])
                for way in ("merge.lintJobs", "ci-heavy-on-draft"):
                    self.assertIn(way, lines["draft-skip"], "the unknown line names no edit that clears it")
        with self.subTest(case="an install before a shared lint action"):
            text = self.job(self.green(), "style", "", run="npm ci", more=self.uses(self.LINT_ACTIONS[1]))
            self.judge(self.repo(text), 0, "in shape", draft_skip="pass", queue_ready="pass")
        matrix = "    strategy:\n      matrix:\n        os: [macos-latest]\n"
        for runner, body in (("macOS-latest", ""), ("[self-hosted, macOS, ARM64]", ""), ("\n      - macos-latest", ""),
                             ("\n      labels: macos-latest", ""), ("${{ matrix.os }}", matrix), ("${{ vars.RUNNER }}", ""),
                             ("self-hosted\n      macos", ""), ("*mac", "")):
            with self.subTest(case="lint actions on a runner not shown to be off macOS", runner=runner):
                text = self.job(self.green(), "static", body, run=None, runner=runner, more=self.uses(
                    CHECKOUT_REF, self.SETUP_ACTIONS[0], self.LINT_ACTIONS[1]))
                lines = self.judge(self.repo(text), 2, "unknown", draft_skip="unknown")
                self.assertIn("static", lines["draft-skip"])

    # banchi's Makefile shape: a guard variable over several lines, then an npm script of another folder.
    BANCHI_MAKE = ("NPM_GUARD = @[ -d app/node_modules ] || { \\\n\techo \"no install\"; \\\n\texit 1; }\n\n"
                   "unit:\n\t$(NPM_GUARD)\n\t@npm --prefix app run unit\n")

    def linted(self, command, files):
        """The green child with a needed job `style` whose one step runs `command`, and `files` tracked."""
        repo = self.repo(self.job(self.green(), "style", "", run=command))
        for rel, text in files.items():
            repo.write(rel, text)
        return repo

    def test_a_run_step_that_resolves_to_known_light_lint_passes_on_a_draft(self):
        package = json.dumps({"scripts": {"lint": "eslint ."}})
        for case, command, files in (
                ("a linter by its own name", "ruff check .", {}),
                ("another linter", "eslint .", {}),
                ("a Make target", "make lint", {"Makefile": "lint:\n\truff check .\n"}),
                ("a Make variable", "make lint", {"Makefile": "RUFF := ruff\nlint:\n\t@$(RUFF) check .\n"}),
                ("a heavy word in a recipe comment", "make lint",
                 {"Makefile": "lint:\n\t# never playwright test here\n\truff check .\n"}),
                ("an npm script", "npm run lint", {"package.json": package}),
                ("an npm script of another folder", "npm --prefix app run lint", {"app/package.json": package})):
            with self.subTest(case=case):
                self.judge(self.linted(command, files), 0, "in shape", draft_skip="pass")
        banchi = ("|\n          python -m pip install --upgrade pip\n          pip install -r requirements.txt\n"
                  "          npm ci --prefix app")
        for command in ("npm ci", "npm ci --prefix app", "npm install", "pip install -r requirements.txt",
                        "python3 -m pip install -r requirements.txt", "sudo apt-get install -y ripgrep", banchi):
            with self.subTest(case="a package install", run=command):
                self.judge(self.linted(command, {}), 0, "in shape", draft_skip="pass")

    def test_an_install_hides_nothing_else_in_its_step(self):
        for command, grade in (("npm ci && npm test", "gap"), ("pip install -r requirements.txt && pytest", "gap"),
                               ("npm ci && python3 scripts/records.py", "unknown"),
                               ("pip install $(python3 scripts/pick.py)", "unknown"),
                               ("npm run install", "unknown")):
            with self.subTest(run=command):
                self.judge(self.linted(command, {}), 1 if grade == "gap" else 2,
                           "out" if grade == "gap" else "unknown", draft_skip=grade)
        with self.subTest(case="npm's install-and-test command"):
            out = self.linted("npm install-ci-test", {}).run("ci")[1]
            self.assertIn("  draft-skip: ", out)
            self.assertNotIn("draft-skip: pass", out)
        with self.subTest(case="an install on macOS"):
            text = self.job(self.green(), "style", "", run="npm ci", runner="macos-latest")
            self.judge(self.repo(text), 1, "out", draft_skip="gap")

    STATIC = "make ci-check-static"  # a lint step the probe cannot weigh: no Makefile is tracked

    # Runners that hide a Mac: (runs-on, the job's text before its steps).
    HIDDEN_MAC = (("${{ matrix.os }}", "    strategy:\n      matrix:\n        os: [macos-latest]\n"),
                  ("${{ vars.RUNNER }}", ""), ("\n      labels: [self-hosted, mac-mini]", ""))

    def lint_job(self, stamp, more="", runner="ubuntu-latest", body=""):
        """A needed job `style` that runs STATIC on a draft, and the text of .github/stamp.json."""
        text = self.job(self.green(), "style", body, run=self.STATIC, more=more, runner=runner)
        return self.repo(text, stamp=stamp)

    @staticmethod
    def lint_jobs(value):
        return json.dumps({"merge": {"lintJobs": value}})

    def test_a_job_that_merge_lintJobs_lists_is_light_on_a_draft(self):
        listed = self.lint_jobs(["checks", "style"])
        with self.subTest(case="listed"):
            self.judge(self.lint_job(listed), 0, "in shape", draft_skip="pass", queue_ready="pass")
        with self.subTest(case="listed, with a script that is not read"):
            repo = self.lint_job(listed, more="      - run: python3 scripts/revert.py\n")
            self.judge(repo, 0, "in shape", draft_skip="pass")
        with self.subTest(case="listed, with a test step"):
            lines = self.judge(self.lint_job(listed, more="      - run: npm test\n"), 1, "out", draft_skip="gap")
            self.assertIn("lintJobs", lines["draft-skip"], "the gap does not say why the list excuses nothing")
        with self.subTest(case="listed, on macOS"):
            self.judge(self.lint_job(listed, runner="macos-latest"), 1, "out", draft_skip="gap")
        for runner, body in self.HIDDEN_MAC:
            with self.subTest(case="listed, on a runner not shown to be off macOS", runner=runner):
                self.judge(self.lint_job(listed, runner=runner, body=body), 2, "unknown", draft_skip="unknown")
        with self.subTest(case="a list without `checks`, which the merge tool refuses"):
            lines = self.judge(self.lint_job(self.lint_jobs(["style"])), 2, "unknown", draft_skip="unknown")
            self.assertIn("lintJobs", lines["draft-skip"])
        with self.subTest(case="the unknown line's edit keeps `checks` in the list"):
            lines = self.judge(self.lint_job("{}"), 2, "unknown", draft_skip="unknown")
            self.assertRegex(lines["draft-skip"], r"(?<![\w./-])checks(?![\w./-])",
                             "a list of only the named job is one the merge tool refuses")
        with self.subTest(case="the list does not excuse the queue run"):
            repo = self.lint_job(listed, more="      - run: make queue-only\n        if: github.event_name == 'pull_request'\n")
            self.judge(repo, 2, "unknown", draft_skip="pass", queue_ready="unknown")
        for value in (["checks", "other"], ["checks", "style-static"]):
            with self.subTest(case="not listed", value=value):
                self.judge(self.lint_job(self.lint_jobs(value)), 2, "unknown", draft_skip="unknown")
        for value in ("style", ["style", 1], {"style": True}, 7):
            with self.subTest(case="no list of names", value=value):
                lines = self.judge(self.lint_job(self.lint_jobs(value)), 2, "unknown", draft_skip="unknown")
                self.assertIn("lintJobs", lines["draft-skip"])
        with self.subTest(case="a stamp that is not JSON"):
            self.judge(self.lint_job("{not json"), 2, "unknown", draft_skip="unknown")

    SCRIPT = "python3 scripts/revert.py"  # a second step the probe cannot weigh

    def read_job(self, reading, second=False, runner="ubuntu-latest", more="", comment="", run=STATIC):
        """A committed child whose job `style` runs `run`, with `reading` as its committed `ci-heavy-on-draft` reading
        (None: no reading). `second`: one more job `guard` that runs SCRIPT, or the script that `second` holds."""
        text = self.job(self.green(), "style", comment, run=run, more=more, runner=runner)
        if second:
            text = self.job(text, "guard", "", run=self.SCRIPT if second is True else second)
        repo = self.repo(text).commit("base")
        return read_by_hand(repo, change={"ci-heavy-on-draft": reading})

    def by_ran(self, *quotes):
        """A `pass` reading in the `ran` form that holds each quote, joined by `" and "`."""
        return 'pass - "%s" (ran git grep -n run: %s)' % ('" and "'.join(quotes), self.WORKFLOW)

    def test_a_committed_hand_reading_of_a_jobs_own_line_clears_its_unknown_line(self):
        quote = "run: " + self.STATIC
        ran = 'pass - "%s" (ran git grep -n "%s" %s)' % (quote, self.STATIC, self.WORKFLOW)
        with self.subTest(case="the ran form"):
            self.judge(self.read_job(ran), 0, "in shape", draft_skip="pass", queue_ready="pass")
        with self.subTest(case="the path:line form"):
            with open(os.path.join(self.read_job(None).root, *self.WORKFLOW.split("/")), encoding="utf-8") as handle:
                number = next(n for n, line in enumerate(handle, 1) if quote in line)
            reading = 'pass - "%s" (%s:%d)' % (quote, self.WORKFLOW, number)
            self.judge(self.read_job(reading), 0, "in shape", draft_skip="pass")
        with self.subTest(case="only the job whose line is quoted"):
            lines = self.judge(self.read_job(ran, second=True), 2, "unknown", draft_skip="unknown")
            self.assertIn("job guard ", lines["draft-skip"])
            self.assertNotIn("job style ", lines["draft-skip"])
        for case, how in (
                ("no reading", {"reading": None}),
                ("a reading that quotes no line of the job", {"reading": READING}),
                ("a reading that is a gap", {"reading": ran.replace("pass - ", "gap - ", 1)}),
                ("a quote that only a comment of the job holds",
                 {"reading": ran.replace(quote, "a light check only"), "comment": "    # a light check only\n"})):
            with self.subTest(case=case):
                self.judge(self.read_job(**how), 2, "unknown", draft_skip="unknown")
        with self.subTest(case="a stale reading: the child changed after it"):
            repo = self.read_job(ran).write("src/later.py").commit()
            self.judge(repo, 2, "unknown", draft_skip="unknown")
        with self.subTest(case="a test step stays a gap, quoted or not"):
            reading = self.by_ran(quote, "run: npm test")
            self.judge(self.read_job(reading, more="      - run: npm test\n"), 1, "out", draft_skip="gap")
        other = "      - run: %s\n" % self.SCRIPT
        with self.subTest(case="one reading with two quotes clears two jobs"):
            self.judge(self.read_job(self.by_ran(quote, self.SCRIPT), second=True), 0, "in shape", draft_skip="pass")
        with self.subTest(case="two unweighed steps in one job, both quoted"):
            self.judge(self.read_job(self.by_ran(quote, self.SCRIPT), more=other), 0, "in shape", draft_skip="pass")
        for held, left in ((self.STATIC, self.SCRIPT), (self.SCRIPT, self.STATIC)):
            with self.subTest(case="two unweighed steps in one job, one quoted", quoted=held):
                lines = self.judge(self.read_job(self.by_ran(held), more=other), 2, "unknown", draft_skip="unknown")
                self.assertIn(left, lines["draft-skip"], "the line does not print the command still to quote")
        with self.subTest(case="the line of a named step prints its command"):
            named = "      - name: Static\n        run: %s\n" % self.STATIC
            lines = self.judge(self.read_job(None, run=None, more=named + HANG_DOWNLOAD), 2, "unknown",
                               draft_skip="unknown")
            self.assertIn(self.STATIC, lines["draft-skip"], "the line does not print the command to quote")
        for whole in (self.STATIC, "- run: " + self.STATIC):
            with self.subTest(case="a whole line of the script", quote=whole):
                self.judge(self.read_job(self.by_ran(whole)), 0, "in shape", draft_skip="pass")
        for part in ("run:", "- run:", "runs-on: ubuntu-latest", "make", "ci-check-static", "run: make ci-check"):
            with self.subTest(case="a quote that is not a whole line of the script", quote=part):
                self.judge(self.read_job(self.by_ran(part)), 2, "unknown", draft_skip="unknown")
        block = "|\n          # a light check only\n          " + self.STATIC
        with self.subTest(case="a line of a block script"):
            self.judge(self.read_job(self.by_ran(self.STATIC), run=block), 0, "in shape", draft_skip="pass")
        with self.subTest(case="a comment line of the script"):
            reading = self.by_ran("# a light check only")
            self.judge(self.read_job(reading, run=block), 2, "unknown", draft_skip="unknown")
        with self.subTest(case="a macOS job stays a gap"):
            self.judge(self.read_job(ran, runner="macos-latest"), 1, "out", draft_skip="gap")
        for runner, body in self.HIDDEN_MAC:
            with self.subTest(case="quoted, on a runner not shown to be off macOS", runner=runner):
                self.judge(self.read_job(ran, runner=runner, comment=body), 2, "unknown", draft_skip="unknown")
        setup, browser = "set -euo pipefail", "python3 scripts/browser.py"
        first, other = ("|\n          %s\n          %s" % (setup, work) for work in (self.STATIC, browser))
        with self.subTest(case="two jobs that share their first line: the line names the work to quote"):
            lines = self.judge(self.read_job(None, run=first, second=other), 2, "unknown", draft_skip="unknown")
            self.assertIn(browser, lines["draft-skip"], "the line does not print the command that does the work")
        with self.subTest(case="two jobs that share their first line, only that line quoted"):
            lines = self.judge(self.read_job(self.by_ran(setup), run=first, second=other), 2, "unknown",
                               draft_skip="unknown")
            for job in ("style", "guard"):
                self.assertIn("job %s " % job, lines["draft-skip"], "a shared setup line cleared a job")
        with self.subTest(case="two jobs that share their first line, every line quoted"):
            reading = self.by_ran(setup, self.STATIC, browser)
            self.judge(self.read_job(reading, run=first, second=other), 0, "in shape", draft_skip="pass")
        with self.subTest(case="an unread action beside an unweighed step: the line keeps both reasons"):
            unknown = "      - uses: some/unread-action@%s\n" % PIN
            lines = self.judge(self.read_job(None, more=unknown), 2, "unknown", draft_skip="unknown")
            self.assertIn("unknown weight", lines["draft-skip"], "the quote alone does not clear this job")
            self.assertIn("ci-heavy-on-draft", lines["draft-skip"])

    def test_a_run_step_that_resolves_to_a_test_is_a_gap_on_a_draft(self):
        def package(**scripts):
            return json.dumps({"scripts": scripts})

        for case, command, files in (
                ("banchi's make unit starts a browser suite", "make unit",
                 {"Makefile": self.BANCHI_MAKE,
                  "app/package.json": package(unit="playwright test -c playwright.unit.config.ts")}),
                ("a target named lint that runs tests", "make lint", {"Makefile": "lint:\n\tnpm test\n"}),
                ("a script named lint that runs a browser suite", "npm run lint",
                 {"package.json": package(lint="eslint . && playwright test")})):
            with self.subTest(case=case):
                lines = self.judge(self.linted(command, files), 1, "out", draft_skip="gap")
                self.assertIn("style", lines["draft-skip"])

    def listed(self, ready, job="checks", more_steps="", runner="ubuntu-latest", name="Unit tests", head="",
               flow="name: checks\n"):
        """A needed job `job` that runs on a draft, with the test step "Unit tests", and `merge.readyChecks` `ready`."""
        step = '      - name: "%s"  # the step the ready pass reads\n        run: npm test\n' % name
        text = self.job(self.green(), job, head, run=None, runner=runner, more=HANG_DOWNLOAD + step + more_steps)
        text = self.swap(text, "name: checks\n", flow)
        return self.repo(text, stamp=None if ready is None else json.dumps({"merge": {"readyChecks": ready}}))

    def test_a_test_step_the_ready_pass_reads_from_the_draft_run_is_no_gap(self):
        for case, ready, job in (("a bare name, job checks", ["Unit tests"], "checks"),
                                 ("a job:step name", ["unit:Unit tests"], "unit")):
            with self.subTest(case=case):
                self.judge(self.listed(ready, job=job), 0, "in shape", draft_skip="pass")
        second = "      - name: Browser tests\n        run: npm test\n"
        for case, how, name in (
                ("nothing listed", {"ready": None}, "Unit tests"),
                ("a bare name is read from job checks only", {"ready": ["Unit tests"], "job": "unit"}, "Unit tests"),
                ("another job's job:step name", {"ready": ["other:Unit tests"], "job": "unit"}, "Unit tests"),
                ("a second test step that is not listed", {"ready": ["Unit tests"], "more_steps": second},
                 "Browser tests")):
            with self.subTest(case=case):
                lines = self.judge(self.listed(**how), 1, "out", draft_skip="gap")
                self.assertIn(name, lines["draft-skip"])
        # The merge tool's own limits on what it reads from a draft run, from its constants.
        folder = os.path.join(os.path.dirname(HERE), "merge")
        sys.path.append(folder)
        self.addCleanup(sys.path.remove, folder)
        import merge
        never = next(iter(merge._rp.DRAFT_READY_NOT_READ))
        matrix = "    strategy:\n      matrix:\n        shard: [1, 2]\n"
        for case, how, name in (
                ("a workflow not named %s" % merge.Host.READY_FLOW, {"flow": "name: suite\n"}, "Unit tests"),
                ("a workflow with no name", {"flow": ""}, "Unit tests"),
                ("a row the merge tool never reads from a draft", {"ready": [never], "name": never}, never),
                ("a matrix job, whose check rows carry other names", {"head": matrix}, "Unit tests")):
            with self.subTest(case=case):
                lines = self.judge(self.listed(**{"ready": ["Unit tests"], **how}), 1, "out", draft_skip="gap")
                self.assertIn(name[:30], lines["draft-skip"])
        with self.subTest(case="a stamp that is not UTF-8 lists nothing"):
            repo = self.listed(None)
            _test_install.write(os.path.join(repo.root, ".github", "stamp.json"), b"\xff")
            repo.git("add", "-f", ".github/stamp.json")
            self.judge(repo, 1, "out", draft_skip="gap")
        with self.subTest(case="a listed step on macOS stays a gap, and the line says so"):
            lines = self.judge(self.listed(["Unit tests"], runner="macos-latest"), 1, "out", draft_skip="gap")
            self.assertIn("readyChecks", lines["draft-skip"])
            self.assertIn("macOS", lines["draft-skip"])

    def test_a_make_prerequisite_and_an_npm_pre_or_post_script_are_read(self):
        for case, command, files in (
                ("a Make prerequisite", "make lint", {"Makefile": "lint: unit\n\truff check .\nunit:\n\tnpm test\n"}),
                ("an npm pre script", "npm run lint",
                 {"package.json": json.dumps({"scripts": {"prelint": "npm test", "lint": "eslint ."}})}),
                ("an npm post script", "npm run lint",
                 {"package.json": json.dumps({"scripts": {"lint": "eslint .", "postlint": "npm test"}})})):
            with self.subTest(case=case):
                self.judge(self.linted(command, files), 1, "out", draft_skip="gap")

    def test_a_make_rule_line_with_a_slash_that_names_a_walked_target_is_not_read(self):
        makefile = "lint:\n\truff check .\nlint sub/all: unit\nunit:\n\tnpm test\n"
        self.judge(self.linted("make lint", {"Makefile": makefile}), 2, "unknown", draft_skip="unknown")
        with self.subTest(control="the line names no walked target"):
            makefile = "lint:\n\truff check .\nout/all: unit\nunit:\n\tnpm test\n"
            self.judge(self.linted("make lint", {"Makefile": makefile}), 0, "in shape", draft_skip="pass")

    def test_an_npm_script_is_read_in_the_steps_working_directory(self):
        step = "      - run: npm run lint\n        working-directory: app\n"
        text = self.job(self.green(), "style", "", run=None, more=step + HANG_DOWNLOAD)
        repo = self.repo(text).write("package.json", json.dumps({"scripts": {"lint": "eslint ."}}))
        repo.write("app/package.json", json.dumps({"scripts": {"lint": "playwright test"}}))
        self.judge(repo, 1, "out", draft_skip="gap")

    def test_a_run_step_that_does_not_resolve_is_unknown_and_named(self):
        for case, command, files in (
                ("a script that is not read", "python3 scripts/records.py", {}),
                ("a light linter beside a script", "make lint",
                 {"Makefile": "lint:\n\truff check .\n\tpython3 scripts/records.py\n"}),
                ("a target the Makefile lacks", "make lint", {"Makefile": "other:\n\truff check .\n"}),
                ("a package.json that is not JSON", "npm run lint", {"package.json": "{not json"})):
            with self.subTest(case=case):
                self.judge(self.linted(command, files), 2, "unknown", draft_skip="unknown")
        with self.subTest(case="the line names the step"):
            named = "      - name: Records check\n        run: python3 scripts/records.py\n"
            text = self.job(self.green(), "style", "", run=None, more=named + HANG_DOWNLOAD)
            lines = self.judge(self.repo(text), 2, "unknown", draft_skip="unknown")
            self.assertIn("Records check", lines["draft-skip"])

    def test_a_head_ref_test_beside_the_draft_guard_skips_a_draft(self):
        # q_max's `if:`: false on a draft whatever the branch is named. What it reads in the queue stays unknown.
        head_ref = "startsWith(github.head_ref, 'batch-')"
        for case, expr, draft in (
                ("q_max's form", "github.event_name != 'pull_request' || (!github.event.pull_request.draft && %s)" % head_ref,
                 "pass"),
                ("the head ref alone", head_ref, "unknown"),
                ("the head ref or a draft", "github.event.pull_request.draft || " + head_ref, "not pass")):
            with self.subTest(case=case):
                out = self.repo(self.job(self.green(), "batch", "    if: ${{ %s }}\n" % expr)).run("ci")[1]
                found = [line for line in out.splitlines() if line.startswith("  draft-skip: ")]
                self.assertTrue(found, out)
                if draft == "pass":
                    self.assertTrue(found[0].startswith("  draft-skip: pass - "), out)
                else:
                    self.assertIn("batch", found[0], out)
                    self.assertFalse(found[0].startswith("  draft-skip: pass"), out)

    def test_an_if_on_an_output_whose_values_disagree_is_unknown(self):
        out = "needs.s.outputs.full"
        for expr in (out + " != 'false'", out + " == 'true'"):
            with self.subTest(expr=expr):
                text = self.reader(self.detect(self.green()), expr)
                lines = self.judge(self.repo(text), 2, "unknown", draft_skip="unknown", queue_ready="unknown")
                self.assertIn("reads", lines["draft-skip"])
                self.assertIn("reads", lines["queue-ready"])
        for case, expr, code, head_line, draft, queue in (
                ("every value agrees", out + " == 'false' || " + out + " != 'false'", 1, "out", "gap", "pass"),
                ("the draft guard settles the draft", "!github.event.pull_request.draft && " + out + " != 'false'",
                 2, "unknown", "pass", "unknown"),
                ("the event settles the queue", "github.event_name == 'merge_group' || " + out + " != 'false'",
                 2, "unknown", "unknown", "pass")):
            with self.subTest(case=case):
                self.judge(self.repo(self.reader(self.detect(self.green()), expr)), code, head_line,
                           draft_skip=draft, queue_ready=queue)

    def detect_step(self, step):
        """A repo whose needed job `s` has `step` as the step `d` whose output `full` is read."""
        text = self.swap(self.detect(self.green()), "run: %s\n" % self.CHEAP_DETECT, step + "\n")
        return self.repo(self.reader(text, "needs.s.outputs.full == 'true'", needed=False))

    def gated(self, step_if):
        """A needed heavy job behind the output `skip` of a job `gate`, whose output step has the `if:` line `step_if`."""
        text = self.job(self.green(), "gate", "    outputs:\n      skip: ${{ steps.d.outputs.skip }}\n",
                        run='echo "skip=true" >> "$GITHUB_OUTPUT"' + step_if, step_id="d")
        return self.job(text, "reads", "    needs: gate\n    if: ${{ !cancelled() && needs.gate.outputs.skip != 'true' }}\n")

    def test_an_output_of_a_step_the_event_skips_is_empty(self):
        lines = self.judge(self.repo(self.gated("\n        if: ${{ github.event_name == 'schedule' }}")), 1, "out",
                           draft_skip="gap", queue_ready="pass")
        self.assertIn("job reads ", lines["draft-skip"])
        with self.subTest(case="the step runs on every event"):
            self.judge(self.repo(self.gated("")), 2, "unknown", draft_skip="unknown", queue_ready="unknown")

    # The child's `scope` job of skills/ci-hygiene/snippets.md, merge queue form. The action's answers have one home: actions/queue-scope.
    QUEUE_SCOPE = "swlshiv/claude-settings/actions/queue-scope@stable"
    STAGE_OUTPUTS = ("pr_full", "draft_unqueued", "draft_proven")

    def scoped(self, uses=QUEUE_SCOPE, script=None, test="!= 'false'", skips=True, output="pr_full"):
        """A job `scope` whose step `stage` is `uses`, or with `script` a tracked script of the child's own, and a heavy needed job
        `shards` whose `if:` compares the output `pr_full` by `test`. `skips`: the rollup's `scope-skips` names `shards`.
        `output`: the step output that the job output `pr_full` maps."""
        outputs = "    outputs:\n" + "".join("      %s: ${{ steps.stage.outputs.%s }}\n"
                                            % (name, output if name == "pr_full" else name) for name in self.STAGE_OUTPUTS)
        text = self.job(self.green(), "scope", outputs, run="STEP", step_id="stage")
        text = self.swap(text, "run: STEP\n", "run: bash .github/scripts/scope.sh\n" if script else "uses: %s\n" % uses)
        text = self.job(text, "shards", "    needs: [scope]\n    if: ${{ !cancelled() && needs.scope.outputs.pr_full %s }}\n" % test)
        if skips:
            text = self.swap(text, "# every job above\n",
                             "# every job above\n          scope-skips: '{\"shards\": [\"pr_full\"]}'\n")
        repo = self.repo(text)
        return repo.write(".github/scripts/scope.sh", script) if script else repo

    def test_a_job_behind_the_shared_scope_actions_output_gets_the_actions_answer(self):
        self.judge(self.scoped(), 0, "in shape", draft_skip="pass", queue_ready="pass")
        with self.subTest(case="not named by scope-skips, and skips in the queue"):
            lines = self.judge(self.scoped(test="== 'false'", skips=False), 1, "out", queue_ready="gap")
            self.assertIn("job shards ", lines["queue-ready"])

    def test_an_output_of_the_childs_own_script_stays_unknown(self):
        script = ("case \"${EVENT:-}:${DRAFT:-}\" in\n"
                  "  pull_request:true) echo \"pr_full=false\" >> \"$GITHUB_OUTPUT\" ;;\n"
                  "  *) echo \"pr_full=true\" >> \"$GITHUB_OUTPUT\" ;;\n"
                  "esac\n")
        self.judge(self.scoped(script=script), 2, "unknown", draft_skip="unknown", queue_ready="unknown")

    def test_a_scope_answer_the_shared_action_does_not_vouch_for_is_unknown(self):
        with self.subTest(case="pinned to @main"):
            # The exit code is left open: a claude-settings action at another ref is also a matter for the pin item.
            out = self.scoped(uses=self.QUEUE_SCOPE.replace("@stable", "@main")).run("ci")[1]
            graded = [line for line in out.splitlines() if line.startswith("  draft-skip: ")]
            self.assertEqual({line.split(" - ")[0] for line in graded}, {"  draft-skip: unknown"}, out)
        for case, changed in (("an output the action does not have", {"output": "full"}),
                              ("another repo's action of that name", {"uses": "example/x/actions/queue-scope@" + PIN})):
            with self.subTest(case=case):
                self.judge(self.scoped(**changed), 2, "unknown", draft_skip="unknown")

    def test_a_detect_job_excuses_its_cheap_detect_step(self):
        block = ("run: |\n"
                 "          if [ -n \"$BASE\" ] && test -f x; then\n"
                 "            git diff --name-only | grep -v md | sed 's/a/b/' | awk '{print}' | cut -c1 | cat\n"
                 "          else\n"
                 "            printf '%s' \"$(jq -r .a x.json)\"\n"
                 "          fi\n"
                 "          echo \"full=true\" >> \"$GITHUB_OUTPUT\"")
        for case, step in (
                ("an echo to the output", "run: " + self.CHEAP_DETECT),
                ("git diff", 'run: git diff --name-only HEAD^ >> "$GITHUB_OUTPUT"'),
                ("a bash script under .github/scripts", "run: bash .github/scripts/ci-scope.sh"),
                ("a python script under .github/scripts", "run: python3 .github/scripts/ci_scope.py"),
                ("light commands and control words", block),
                ("a bookkeeping action", "uses: %s\n%s" % (CHECKOUT_REF, NO_TOKEN.rstrip("\n"))),
                ("set -euo pipefail", "run: |\n          set -euo pipefail\n          git diff --name-only"),
                ("|| true", 'run: git diff --name-only | grep -v md >> "$GITHUB_OUTPUT" || true'),
                ("while read", "run: |\n          git diff --name-only | while read -r path; do\n"
                               "            echo \"$path\"\n          done")):
            with self.subTest(case=case):
                # Debt child-rollup-wiring, owner 14:57 CST Dec 26, 2026: `reads` runs on a pull request outside needs, on an if: the rules do not read.
                self.judge(self.detect_step(step), 2, "unknown", draft_skip="pass")

    def test_a_step_not_shown_light_is_not_a_detect_step(self):
        for case, step in (
                ("yarn jest", "run: yarn jest"),
                ("bundle exec rspec", "run: bundle exec rspec"),
                ("vite build", "run: vite build"),
                ("maven wrapper", "run: ./mvnw verify"),
                ("a light command, then an unknown one", "run: git diff --name-only && yarn jest"),
                ("inside a substitution", 'run: echo "full=$(yarn jest)" >> "$GITHUB_OUTPUT"'),
                ("inside shell control words", "run: if true; then vite build; fi"),
                ("a script outside .github/scripts", "run: bash scripts/scope.sh"),
                ("an action outside the bookkeeping list", "uses: example/detect@" + PIN),
                ("the shared mutation run", "uses: swlshiv/claude-settings/actions/mutation-report@stable"),
                ("the shared test run", "uses: swlshiv/claude-settings/actions/touched-tests@stable"),
                ("the shared browser setup", "uses: swlshiv/claude-settings/actions/playwright-setup@stable"),
                ("another repo's action named as a lint", "uses: someone/claude-settings/actions/zizmor@" + PIN),
                ("after set -euo pipefail", "run: |\n          set -euo pipefail\n          yarn jest"),
                ("before || true", "run: yarn jest || true"),
                ("in a while read body", "run: |\n          git diff --name-only | while read -r path; do\n"
                                         "            yarn jest \"$path\"\n          done"),
                ("feeding a while read", "run: |\n          while read -r path; do echo \"$path\"; done < <(yarn jest)")):
            with self.subTest(case=case):
                self.judge(self.detect_step(step), 2, "unknown", draft_skip="unknown")
        # A script shown to test may grade as a gap once it is read, so either grade holds it out.
        for case, step in (("a heavy script", "run: " + self.HEAVY),
                           ("indented block scalar", "run: |2\n          npm test")):
            with self.subTest(case=case):
                code, out = self.detect_step(step).run("ci")
                self.assertIn("  draft-skip: ", out)
                self.assertNotIn("draft-skip: pass", out, "the step was excused")
                self.assertIn(code, (1, 2), out)

    def test_a_detect_job_does_not_excuse_its_heavy_steps(self):
        text = self.detect(self.green(), more="      - run: %s\n" % self.HEAVY)
        text = self.reader(text, "needs.s.outputs.full == 'true'", needed=False)
        lines = self.judge(self.repo(text), 1, "out", draft_skip="gap")
        self.assertIn("job s ", lines["draft-skip"])

    def test_a_quoted_job_if_reads_as_its_expression(self):
        for quote in ('"', "'"):
            with self.subTest(quote=quote):
                body = "    if: %s${{ !github.event.pull_request.draft }}%s\n" % (quote, quote)
                self.judge(self.repo(self.job(self.green(), "quoted", body)), 0, "in shape",
                           draft_skip="pass", queue_ready="pass")

    def test_a_needed_job_that_skips_on_merge_group_is_a_gap(self):
        body = "    if: ${{ github.event_name == 'pull_request' && !github.event.pull_request.draft }}\n"
        text = self.job(self.green(), "pr-only", body)
        lines = self.judge(self.repo(text), 1, "out", queue_ready="gap")
        self.assertIn("pr-only", lines["queue-ready"])
        named = self.swap(text, "# every job above\n",
                          "# every job above\n          scope-skips: '{\"pr-only\": [\"full\"]}'\n")
        with self.subTest(case="scope-skips names it"):
            # Debt child-rollup-wiring, owner 14:57 CST Dec 26, 2026: scope-skips may name only the pr_full flag, so the rollup is a gap.
            self.judge(self.repo(named), 1, "out", queue_ready="pass")

    def test_a_step_the_queue_skips_that_may_hold_the_tests_is_unknown(self):
        pr_only = "      - if: github.event_name == 'pull_request'\n        %s\n"
        own_step = "      - id: gate\n        run: bash .github/scripts/gate.sh\n"
        for case, step in (
                ("a script not shown to be light", pr_only % "run: ./run-suite"),
                ("a test command", pr_only % "run: npm test"),
                ("an action of unknown weight", pr_only % ("uses: example/check@" + PIN)),
                ("an action whose name only opens like a light one", pr_only % ("uses: actions/cache-check@" + PIN)),
                ("docker rm", pr_only % "run: docker rm -f db"),
                *(("the lint " + action, pr_only % ("uses: " + action)) for action in self.LINT_ACTIONS),
                ("an `if:` on the output of the child's own script",
                 own_step + "      - if: steps.gate.outputs.run == 'true'\n        run: npm test\n")):
            with self.subTest(case=case):
                self.judge(self.repo(self.step(self.green(), step)), 2, "unknown", queue_ready="unknown")
        for case, step in (
                ("no `if:`", "      - run: npm test\n"),
                ("an `if:` true on merge_group", "      - if: github.event_name == 'merge_group'\n        run: npm test\n"),
                ("a light step the queue skips", pr_only % "run: echo done"),
                *(("a skipped step that proves nothing: " + action, pr_only % ("uses: " + action))
                  for action in (*self.SETUP_ACTIONS, *("actions/%s@%s" % (name, PIN) for name in (
                      "upload-artifact", "download-artifact", "cache", "cache/save", "cache/restore")))),
                ("an artifact upload on failure",
                 "      - if: failure()\n        uses: actions/upload-artifact@%s\n" % PIN)):
            with self.subTest(case=case):
                self.judge(self.repo(self.step(self.green(), step)), 0, "in shape", queue_ready="pass")

    # A step narrowed by a scope output (skill ci-hygiene, platforms.md): job `scope` sets `slow`, job `slow-check` reads it.
    SCOPE_BASE = "${{ github.event.merge_group.base_sha }}"
    SCOPE_SCRIPT = 'git diff --name-only "$BASE" HEAD'
    NARROW_IF = "needs.scope.outputs.slow != 'false'"
    WORK = "needs.scope.result != 'success' || needs.scope.outputs.slow != 'false'"
    RUNS = "!cancelled() && !github.event.pull_request.draft"

    def narrowed(self, step_if=NARROW_IF, job_if=RUNS, work=None, base=SCOPE_BASE, script=SCOPE_SCRIPT, needed=True):
        """The workflow text: the needed job `slow-check` runs `npm test` under `step_if`, behind the job `scope`. `needed`: the
        rollup needs `scope` too. It does by default: a job that runs on a pull request outside needs is itself a gap (debt
        child-rollup-wiring, owner 14:57 CST Dec 26, 2026)."""
        detect = ("      - id: d\n        env:\n          BASE: %s\n        run: |\n          %s\n"
                  '          echo "slow=true" >> "$GITHUB_OUTPUT"\n') % (base, script)
        body = self.GUARD + "    outputs:\n      slow: ${{ steps.d.outputs.slow }}\n"
        text = self.job(self.green(), "scope", body, needed=needed, run=None, more=HANG_DOWNLOAD + detect)
        env = "    env:\n      WORK: ${{ %s }}\n" % work if work else ""
        body = "    needs: [scope]\n    if: ${{ %s }}\n%s" % (job_if, env)
        return self.job(text, "slow-check", body, run=None,
                        more=HANG_DOWNLOAD + "      - if: %s\n        run: npm test\n" % step_if)

    def test_a_step_narrowed_by_a_scope_output_is_ready_and_the_line_says_so(self):
        for case, how in (("the output compared with 'false'", {}),
                          ("the shipped Mac form", {"step_if": "env.WORK == 'true'", "work": self.WORK}),
                          ("the rollup needs the scope job, so the job needs no status function",
                           {"job_if": "!github.event.pull_request.draft"})):
            with self.subTest(case=case):
                lines = self.judge(self.repo(self.narrowed(**how)), 0, "in shape", queue_ready="pass")
                self.assertIn("narrowed by scope.slow; its script is not read", lines["queue-ready"])
        with self.subTest(case="the script says false on merge_group: the probe cannot see it, so it says what it did not read"):
            script = 'git diff "$BASE" HEAD\n          [ "$GITHUB_EVENT_NAME" != merge_group ] || echo "slow=false" >> "$GITHUB_OUTPUT"'
            out = self.repo(self.narrowed(script=script)).run("ci")[1]
            found = [line for line in out.splitlines() if line.startswith("  queue-ready: ")]
            self.assertTrue(found and all("unknown" in line or "its script is not read" in line for line in found), out)

    def test_a_narrowing_that_an_empty_or_unmade_scope_answer_would_skip_stays_unknown(self):  # control: green on the old code
        mac = {"step_if": "env.WORK == 'true'"}
        for case, how in (
                # The rollup needs `scope` here, so a failed scope job is no gap and only queue-ready is in doubt.
                ("an empty output skips it", {"step_if": "needs.scope.outputs.slow == 'true'", "needed": True}),
                ("mailaudit's WORK, which an empty output leaves false",
                 dict(mac, work="needs.scope.result != 'success' || needs.scope.outputs.slow == 'true'")),
                ("a second part that is not read", {"step_if": self.NARROW_IF + " && steps.x.outputs.y == 'true'"}),
                ("a base that is empty on merge_group", {"base": "${{ github.event.pull_request.base.sha }}"}),
                ("a script that never reads the base", {"script": "git status"}),
                ("a base only inside single quotes", {"script": "echo '$BASE'"})):
            with self.subTest(case=case):
                self.judge(self.repo(self.narrowed(**how)), 2, "unknown", queue_ready="unknown")
        with self.subTest(case="no status function, and the rollup does not need the scope job"):
            # Debt child-rollup-wiring, owner 14:57 CST Dec 26, 2026: that rollup lacks a job that runs, so the run is out.
            text = self.narrowed(job_if="!github.event.pull_request.draft", needed=False)
            self.judge(self.repo(text), 1, "out", queue_ready="unknown")

    def test_an_env_expression_is_a_guessed_output_only_when_it_reads_one(self):
        step = "      - if: env.W == 'true'\n        run: npm test\n"
        guess = "steps.env-W.outputs.value == 'true'"
        for expr, want in (("github.event_name", "env.W == 'true'"),
                           ("github.ref == 'x' && 'a' || 'b'", "env.W == 'true'"),
                           ("steps.d.outputs.slow", guess),
                           ("needs.scope.outputs.slow", guess),
                           ("needs.scope.result", guess)):
            with self.subTest(expr=expr):
                text = "env:\n  W: ${{ %s }}\njobs:\n  j:\n    steps:\n%s" % (expr, step)
                flow = load_probes().CiWorkflow(text, unlabeled=True)
                self.assertEqual(flow.step_if("j", step, "pull_request", False), want)

    def matrix_job(self, step_if, shards="        shard: [1, 2, 3]\n"):
        """A needed job `shards` with that matrix, whose one heavy step runs under `step_if`."""
        body = "    if: ${{ !github.event.pull_request.draft }}\n    strategy:\n      matrix:\n" + shards
        return self.job(self.green(), "shards", body, run=None,
                        more=HANG_DOWNLOAD + "      - if: %s\n        run: npm test\n" % step_if)

    def test_a_step_that_one_matrix_leg_runs_is_ready(self):
        for case, text in (("mailaudit's flow list", self.matrix_job("matrix.shard == 2")),
                           ("a block list", self.matrix_job("matrix.shard == 3",
                                                            "        shard:\n          - 1\n          - 3\n"))):
            with self.subTest(case=case):
                self.judge(self.repo(text), 0, "in shape", queue_ready="pass")
        for case, text in (
                ("no leg has the value", self.matrix_job("matrix.shard == 4")),
                ("a second part that is not read", self.matrix_job("matrix.shard == 2 && env.ON == 'true'")),
                ("legs built by an expression",
                 self.matrix_job("matrix.shard == 2", "        shard: ${{ fromJSON(vars.SHARDS) }}\n")),
                ("a quoted `exclude` key drops the only leg that runs the step",
                 self.matrix_job("matrix.shard == 2",
                                 '        shard: [1, 2, 3]\n        "exclude":\n          - shard: 2\n'))):
            with self.subTest(case=case):
                self.judge(self.repo(text), 2, "unknown", queue_ready="unknown")

    def test_a_step_for_a_push_only_does_not_hold_the_queue(self):
        heavy = "      - if: %s\n        run: npm test\n"
        for case, expr in (("a push to main", "github.event_name == 'push' && github.ref == 'refs/heads/main'"),
                           ("mailaudit's milestone dispatch", "${{ github.event_name == 'push' && env.AUTO == 'on' }}"),
                           ("plainly for a push", "github.event_name == 'push'"),
                           ("plainly for a push, as an expression", "${{ github.event_name == 'push' }}"),
                           ("plainly for a push that succeeded", "github.event_name == 'push' && success()")):
            with self.subTest(case=case):
                self.judge(self.repo(self.step(self.green(), heavy % expr)), 0, "in shape", queue_ready="pass")
        for case, expr in (("a push or another test", "github.event_name == 'push' || github.ref == 'refs/heads/x'"),
                           ("all but the queue", "github.event_name != 'merge_group' && github.ref == 'refs/heads/x'")):
            with self.subTest(case=case):
                self.judge(self.repo(self.step(self.green(), heavy % expr)), 2, "unknown", queue_ready="unknown")
        with self.subTest(case="a plain `if:` that goes on to a deeper line"):
            expr = "github.event_name == 'push'\n          || github.ref != 'refs/heads/x'"
            self.judge(self.repo(self.step(self.green(), heavy % expr)), 2, "unknown", queue_ready="unknown")
        for name in ("p", '"p"'):
            with self.subTest(case="plainly for a push, with an output that the rollup's chain reads", id=name):
                step = "      - id: %s\n        if: github.event_name == 'push'\n        run: npm test\n" % name
                text = self.job(self.green(), "made", "    outputs:\n      v: ${{ steps.p.outputs.v }}\n", run=None,
                                more=HANG_DOWNLOAD + step)
                text = self.job(text, "takes", "    needs: made\n", run="echo ${{ needs.made.outputs.v }}")
                self.judge(self.repo(text), 2, "unknown", queue_ready="unknown")

    def test_a_step_that_only_a_hand_started_run_can_run_does_not_hold_the_queue(self):
        heavy = "      - if: %s\n        run: npm test\n"
        for case, expr in (("mailaudit's record step", "${{ !cancelled() && inputs.record }}"),
                           ("plainly an input", "inputs.record"),
                           ("a dispatch only", "github.event_name == 'workflow_dispatch' && success()")):
            with self.subTest(case=case):
                self.judge(self.repo(self.step(self.green(), heavy % expr)), 0, "in shape", queue_ready="pass")
        for case, expr in (("an input or another test", "${{ inputs.record || always() }}"),
                           ("an empty input, true on a queue run", "${{ inputs.record == '' }}")):
            with self.subTest(case=case):
                self.judge(self.repo(self.step(self.green(), heavy % expr)), 2, "unknown", queue_ready="unknown")
        with self.subTest(case="a called workflow, whose caller can set the input"):
            text = self.swap(self.green(), "  merge_group:\n", "  merge_group:\n  workflow_call:\n")
            self.judge(self.repo(self.step(text, heavy % "${{ !cancelled() && inputs.record }}")), 2, "unknown",
                       queue_ready="unknown")

    # banchi's three jobs as they stood at its origin/main, cut to the lines the queue row reads.
    BANCHI_SCOPE = (
        "      - name: Does the change reach what a browser draws?\n        id: scope\n"
        "        run: python3 scripts/browser-scope.py classify\n")
    BANCHI_PASSED = (
        "      - if: github.event_name == 'push'\n        uses: " + CHECKOUT_REF + "\n" + NO_TOKEN +
        "      - name: Look the tree up\n        id: lookup\n        if: github.event_name == 'push'\n"
        "        env:\n          GH_TOKEN: ${{ github.token }}\n"
        "        run: |\n          found=\"$(gh api repos/o/r/actions/artifacts --jq length)\"\n"
        "          echo \"skip=$found\" >> \"$GITHUB_OUTPUT\"\n")
    BANCHI_RUN = "needs.already-passed.outputs.skip != 'true' && needs.browser-scope.outputs.run != 'false'"
    QUEUE_TERM = "github.event_name == 'merge_group' || ("

    @staticmethod
    def flag_step(name, var, expr, write=None, head=""):
        """A step `gate` that writes the output `name` from the env value `var`, which is the expression `expr`."""
        write = write or 'echo "%s=${%s}" >> "$GITHUB_OUTPUT"' % (name, var)
        return ("      - name: The gate\n        id: gate\n%s        env:\n          %s: ${{ %s }}\n"
                "        run: |\n          echo \"the gate: ${%s}\"\n          %s\n") % (head, var, expr, var, write)

    def banchi(self, run=BANCHI_RUN, flag=None):
        """green() with banchi's `already-passed` and `browser-scope` jobs and `design-check`, whose steps sit behind
        the step `gate` (`flag`: another text of that step)."""
        outputs = "    outputs:\n      skip: ${{ steps.lookup.outputs.skip }}\n"
        text = self.job(self.green(), "already-passed", outputs, run=None, more=HANG_DOWNLOAD + self.BANCHI_PASSED)
        outputs = "    outputs:\n      run: ${{ steps.scope.outputs.run }}\n"
        text = self.job(text, "browser-scope", outputs, run=None, more=HANG_DOWNLOAD + self.BANCHI_SCOPE)
        head = ("    needs: [already-passed, browser-scope]\n    if: ${{ !cancelled() }}\n    strategy:\n      matrix:\n"
                "        shard: ${{ fromJSON(%s && '[1,2]' || '[1]') }}\n") % self.BANCHI_RUN
        steps = ((flag or self.flag_step("run", "RUN", run))
                 + "      - name: Install\n        if: steps.gate.outputs.run == 'true'\n        run: npm ci\n"
                 + "      - name: make design-check\n        if: steps.gate.outputs.run == 'true'\n"
                   "        run: make design-check\n")
        return self.job(text, "design-check", head, run=None, more=HANG_DOWNLOAD + steps)

    def queue_lines(self, text):
        out = self.repo(text).run("ci")[1]
        return [line for line in out.splitlines() if line.startswith("  queue-ready: ")]

    @staticmethod
    def of_job(lines, job):
        return [line for line in lines if " job %s: " % job in line]

    def test_a_push_only_lookup_that_other_jobs_read_as_empty_is_excused(self):
        lines = self.queue_lines(self.banchi())
        self.assertEqual(self.of_job(lines, "already-passed"), [], lines)
        need = "needs.already-passed.outputs.skip == 'true'"
        steps = "      - name: The suite\n        if: %s\n        run: npm test\n" % need
        text = self.job(self.banchi(), "reads", "    needs: already-passed\n", run=None, more=HANG_DOWNLOAD + steps)
        with self.subTest(case="a reader needs the output to be 'true' to run a test"):
            self.judge(self.repo(text), 2, "unknown", queue_ready="unknown")
            self.assertTrue(self.of_job(self.queue_lines(text), "reads"), "the reader's skipped test is not named")
        # A script takes an `env:` value as it is, so an empty output there can skip the test and nothing judges it.
        passes = self.banchi(self.QUEUE_TERM + self.BANCHI_RUN + ")")
        shell = '        run: \'[ "$RUN" = true ] && npm test || echo skip\'\n'
        reader = "      - name: The suite\n%s" + shell
        step_env = "        env:\n          RUN: ${{ %s == 'false' }}\n"
        across = "needs.already-passed.outputs.skip"
        flag = self.flag_step("run", "RUN", across + " == 'false'") + '          [ "$RUN" = true ] && npm test || echo skip\n'
        for case, head, steps in (
                ("the same job, through a step's `env:`", "",
                 lambda read: self.BANCHI_PASSED + reader % (step_env % (read or "steps.lookup.outputs.skip"))),
                ("another job, through a step's `env:`", "    needs: already-passed\n",
                 lambda read: reader % (step_env % (read or across))),
                ("another job, through the job's `env:`",
                 "    needs: already-passed\n    env:\n      RUN: ${{ %s == 'false' }}\n",
                 lambda read: reader % ""),
                ("a gate script that also tests the value itself", "    needs: already-passed\n",
                 lambda read: flag.replace(across, read or across))):
            for read, want in ((None, "unknown"), ("github.sha", "pass")):
                with self.subTest(case=case, read=read or "the push-only output"):
                    body = head % (read or across) if "%s" in head else head
                    text = self.job(passes, "takes", body, run=None, more=HANG_DOWNLOAD + steps(read))
                    lines = self.queue_lines(text)
                    grades = {line.split(": ", 1)[1].split(" - ")[0] for line in lines}
                    self.assertEqual("unknown" if "unknown" in grades else "pass", want, lines)
        # A job that hands the output on under its own name: each further hop is read the same way.
        hop = "    needs: %s\n    outputs:\n      x: ${{ %s }}\n"
        direct = ('      - name: The suite\n'
                  '        run: \'[ "${{ needs.%s.outputs.x }}" = false ] && npm test || echo skip\'\n')
        through_env = reader % (step_env % "needs.%s.outputs.x")
        for case, last, step in (("a re-export read through `env:`", "relay", through_env),
                                 ("a re-export read by the script itself", "relay", direct),
                                 ("two re-exports in a row", "again", through_env)):
            for source, want in ((across, "unknown"), ("github.sha", "pass")):
                with self.subTest(case=case, source=source):
                    text = passes
                    jobs = [("relay", "already-passed", source)]
                    if last == "again":
                        jobs.append(("again", "relay", "needs.relay.outputs.x"))
                    for name, need, value in jobs:
                        text = self.job(text, name, hop % (need, value), run="echo done")
                    text = self.job(text, "takes", "    needs: %s\n" % last, run=None,
                                    more=HANG_DOWNLOAD + step % last)
                    lines = self.queue_lines(text)
                    grades = {line.split(": ", 1)[1].split(" - ")[0] for line in lines}
                    self.assertEqual("unknown" if "unknown" in grades else "pass", want, lines)
        with self.subTest(case="q_max's form: the re-export is read only in an `if:` that is evaluated"):
            value = "needs.already-passed.outputs.skip == 'true' && 'false' || 'true'"
            text = self.job(passes, "relay", hop % ("already-passed", value), run="echo done")
            steps = "      - name: The suite\n        if: needs.relay.outputs.x != 'false'\n        run: npm test\n"
            text = self.job(text, "takes", "    needs: relay\n", run=None, more=HANG_DOWNLOAD + steps)
            lines = self.queue_lines(text)
            self.assertEqual(self.of_job(lines, "already-passed"), [], lines)

    def test_the_record_job_with_only_an_upload_behind_a_flag_passes(self):
        record = ("github.event_name != 'push' && needs.design-check.result == 'success' && "
                  "needs.browser-scope.outputs.run != 'false'")
        steps = (self.flag_step("record", "RECORD", record)
                 + CI_CHECKOUT + "        if: steps.gate.outputs.record == 'true'\n"
                 + "      - name: Name the tree\n        id: tree\n        if: steps.gate.outputs.record == 'true'\n"
                   "        run: |\n          tree=\"$(git rev-parse 'HEAD^{tree}')\"\n"
                   "          echo \"tree=${tree}\" >> \"$GITHUB_OUTPUT\"\n"
                 + "      - uses: actions/upload-artifact@%s\n        if: steps.gate.outputs.record == 'true'\n" % PIN)
        text = self.job(self.banchi(), "design-check-passed", "    needs: [design-check, browser-scope]\n", run=None,
                        more=HANG_DOWNLOAD + steps)
        lines = self.queue_lines(text)
        self.assertEqual(self.of_job(lines, "design-check-passed"), [], lines)

    def test_a_flag_step_is_judged_by_its_env_expression(self):
        for case, run in (("true on a queue run", "github.event_name != 'push'"),
                          ("true with the empty output of a push-only step",
                           "needs.already-passed.outputs.skip != 'true'"),
                          ("design-check with the edit", self.QUEUE_TERM + self.BANCHI_RUN + ")")):
            with self.subTest(case=case):
                # The group reads unknown from the draft row alone: the cut jobs have no draft guard.
                self.judge(self.repo(self.banchi(run)), 2, "unknown", queue_ready="pass", draft_skip="unknown")
        green_run = "github.event_name != 'push'"
        twice = 'echo "run=${RUN}" >> "$GITHUB_OUTPUT"\n          echo "run=false" >> "$GITHUB_OUTPUT"'
        behind_if = 'if [ -n "$X" ]; then\n            echo "run=${RUN}" >> "$GITHUB_OUTPUT"\n          fi'
        write = 'echo "run=${RUN}" >> "$GITHUB_OUTPUT"\n          %s'
        for case, later in (("a later line that names another output", 'echo "sha=abc" >> "$GITHUB_OUTPUT"'),
                            ("a later plain line", "echo done")):
            with self.subTest(case=case):
                flag = self.flag_step("run", "RUN", green_run, write=write % later)
                self.judge(self.repo(self.banchi(flag=flag)), 2, "unknown", queue_ready="pass", draft_skip="unknown")
        for case, how in (
                *(("a later line that can write the name: " + later,
                   {"flag": self.flag_step("run", "RUN", green_run, write=write % later)})
                  for later in ('python3 scope.py >> "$GITHUB_OUTPUT"', 'echo "$LINE" >> "$GITHUB_OUTPUT"',
                                'printf "%s=%s\\n" run false >> "$GITHUB_OUTPUT"')),
                ("banchi as it stands: the classifier's answer is unread", {}),
                ("false on a queue run", {"run": "github.event_name == 'push'"}),
                ("the name written twice", {"flag": self.flag_step("run", "RUN", green_run, write=twice)}),
                ("a write behind a shell if", {"flag": self.flag_step("run", "RUN", green_run, write=behind_if)}),
                ("a value that is not exactly the variable",
                 {"flag": self.flag_step("run", "RUN", green_run, write='echo "run=no-${RUN}" >> "$GITHUB_OUTPUT"')}),
                ("a gate behind its own `if:`",
                 {"flag": self.flag_step("run", "RUN", green_run, head="        if: github.event_name == 'push'\n")})):
            with self.subTest(case=case):
                code, out = self.repo(self.banchi(**how)).run("ci")
                found = self.of_job(out.splitlines(), "design-check")
                self.assertTrue(found, out)
                self.assertIn(code, (1, 2), out)
        with self.subTest(case="ten flag steps in a chain are walked a few times each, not once per order"):
            self.walks_a_flag_chain(10)

    def walks_a_flag_chain(self, count):
        """Run `ci` in this process on `count` flag steps, each reading the output of the one before, and count the calls
        of CiWorkflow.outputs_judged. The call past the limit ends the run, so a walk of each order cannot hang it."""
        flags, read = [], "github.event_name != 'push'"
        for at in range(count):
            flags.append(self.flag_step("run", "RUN%d" % at, read).replace("id: gate\n", "id: g%d\n" % at))
            read = "steps.g%d.outputs.run == 'true'" % at
        steps = "".join(flags) + "      - name: The suite\n        if: %s\n        run: npm test\n" % read
        text = self.job(self.banchi(self.QUEUE_TERM + self.BANCHI_RUN + ")"), "chain", "", run=None,
                        more=HANG_DOWNLOAD + steps)
        repo = self.repo(text)
        probes = load_probes()
        walk, calls, limit = probes.CiWorkflow.outputs_judged, [0], 30 * count

        class PastLimit(BaseException):  # no `except Exception` of the probe takes it
            pass

        def counted(*args, **kwargs):
            calls[0] += 1
            if calls[0] > limit:
                raise PastLimit
            return walk(*args, **kwargs)

        out = io.StringIO()
        try:
            with mock.patch.object(probes.CiWorkflow, "outputs_judged", counted), contextlib.redirect_stdout(out):
                probes.main(["ci", repo.root])
        except PastLimit:
            self.fail("over %d calls of CiWorkflow.outputs_judged for %d flag steps" % (limit, count))
        self.assertGreater(calls[0], 0, "the walk did not run, so the count proves nothing")
        self.assertEqual([line for line in out.getvalue().splitlines()
                          if line.startswith("  queue-ready: ") and " pass - " not in line], [], out.getvalue())

    def test_a_step_the_queue_may_skip_is_named_with_the_edit_that_clears_it(self):
        with self.subTest(case="behind a `steps.` gate"):
            found = self.of_job(self.queue_lines(self.banchi()), "design-check")
            self.assertEqual(len(found), 1, found)
            for part in ("Install", "steps.gate.outputs.run == 'true'", self.QUEUE_TERM):
                self.assertIn(part, found[0])
            self.assertLessEqual(len(found[0]), 300, found[0])
        with self.subTest(case="behind a scope job's output"):
            steps = "      - name: The suite\n        if: needs.browser-scope.outputs.run == 'true'\n        run: npm test\n"
            text = self.job(self.banchi(), "reads", "    needs: browser-scope\n", run=None, more=HANG_DOWNLOAD + steps)
            found = self.of_job(self.queue_lines(text), "reads")
            self.assertEqual(len(found), 1, found)
            for part in ("The suite", "needs.browser-scope.outputs.run == 'true'", "queue-scope", "merge_group"):
                self.assertIn(part, found[0])
            self.assertNotIn(self.QUEUE_TERM, found[0])
            self.assertLessEqual(len(found[0]), 300, found[0])

    def test_the_3a_template_skips_the_slow_check_only_when_grep_finds_no_match(self):
        """grep exits 1 for no match, and 2 for a pattern file it cannot use: only the first may set `slow=false`."""
        block = snippet_blocks("## 3a. Run a slow check only on its inputs")[0]
        from workflow_steps import run_body, step_blocks, step_value
        script = next((run_body(step) for step in step_blocks(block) if step_value(step, "id") == "d"), None)
        self.assertIsNotNone(script, "the template holds no step `d` with a script")
        pattern = "'^(src/|slow-check/)'"
        self.assertIn(pattern, script, "the template lost the pattern this case swaps for a file")
        repo = Repo(self)
        repo.write("readme.md", "a\n").commit("base")
        repo.write("src/a.py", "x\n").commit("head")
        repo.write("match.regex", "^src/\n").write("other.regex", "^docs/\n").write("bad.regex", "(\n")
        output = os.path.join(repo.root, "github-output")
        for case, name, want in (("a pattern that matches", "match.regex", "true"),
                                 ("a pattern that matches nothing", "other.regex", "false"),
                                 ("a missing pattern file", "missing.regex", "true"),
                                 ("an invalid pattern file", "bad.regex", "true")):
            with self.subTest(case=case):
                if os.path.exists(output):
                    os.remove(output)
                done = subprocess.run(
                    [load_probes().find_git_bash(), "--noprofile", "--norc", "-e", "-o", "pipefail", "-c",
                     script.replace(pattern, "-f %s" % name)], cwd=repo.root, capture_output=True, text=True,
                    env=dict(os.environ, EVENT="pull_request", QUEUE_BASE="", GITHUB_OUTPUT=output))
                self.assertEqual(done.returncode, 0, done.stderr)
                with open(output, encoding="utf-8") as handle:
                    self.assertEqual(handle.read().strip(), "slow=" + want, done.stderr)

    def test_jobs_outside_the_rollups_needs_are_not_judged(self):
        nightly = "    if: ${{ github.event_name == 'schedule' }}\n"
        alarm = self.job(self.green(), "alarm", self.UNREADABLE, needed=False)
        done = self.job(self.green(), "ci-done", "    needs: all-jobs-passed\n", needed=False)
        for case, text in (("a nightly job", self.job(self.green(), "nightly", nightly, needed=False)),
                           ("a comment job", done), ("an alarm the evaluator cannot read", alarm)):
            with self.subTest(case=case):
                self.judge(self.repo(text), 0, "in shape", pull_request="pass", draft_skip="pass", queue_ready="pass")

    def test_a_needed_jobs_unreadable_if_is_unknown(self):
        # Debt child-rollup-wiring, owner 14:57 CST Dec 26, 2026: a form that no rule reads; `contains(needs...)` reads false, which is another case.
        for case, body in (("an unread name", "    if: ${{ github.actor != 'x' }}\n"),
                           ("block scalar", "    if: >-\n      ${{ !github.event.pull_request.draft }}\n")):
            with self.subTest(case=case):
                lines = self.judge(self.repo(self.job(self.green(), "odd", body)), 2, "unknown", draft_skip="unknown")
                self.assertIn("odd", lines["draft-skip"])

    def test_a_gap_beside_an_unknown_is_out(self):
        text = self.job(self.job(self.green(), "odd", self.UNREADABLE), "extra", "")
        self.judge(self.repo(text), 1, "out", draft_skip="gap")

    def test_the_draft_state_must_be_in_the_concurrency_group(self):
        bare = "  group: ${{ github.workflow }}-${{ github.ref }}\n"
        for case, group in (("left out", bare),
                            ("only a comment names it", "  # the draft state: github.event.pull_request.draft\n" + bare),
                            ("only a trailing comment", bare[:-1] + "  # github.event.pull_request.draft\n"),
                            ("only another key names it", bare + "  cancel-in-progress: ${{ !github.event.pull_request.draft }}\n")):
            with self.subTest(case=case):
                text = self.swap(self.green(), self.GROUP, group)
                if "cancel-in-progress: ${{" in group:
                    text = self.swap(text, "  cancel-in-progress: true\n", "")
                self.judge(self.repo(text), 1, "out", draft_skip="gap")

    def test_a_group_with_a_hash_inside_a_string_still_reads_its_draft_state(self):
        text = self.swap(self.green(), self.GROUP,
                         "  group: ${{ format('{0} #{1}', github.ref, github.event.pull_request.draft) }}  # don't share\n")
        self.judge(self.repo(text), 0, "in shape", draft_skip="pass")

    # GitHub fails a job at once, with no step and no log, when its group is the group its workflow holds
    # (mailaudit pull request 506, run 51773195203). Group names are case insensitive:
    # https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency
    SAME = "checks-${{ github.ref }}-${{ github.event.pull_request.draft }}"

    def grouped(self, group, text=None, form="    concurrency:\n      group: %s\n"):
        """The child with a needed job `checks` whose concurrency is `group`."""
        body = self.GUARD + ("" if group is None else form % group)
        return self.job(self.green() if text is None else text, "checks", body)

    def test_a_job_group_that_is_its_workflow_group_is_a_gap(self):
        real = ("${{ github.ref == 'refs/heads/main' && %s || "
                "format('{0}-{1}', github.ref, github.event.pull_request.draft) }}")
        before = self.swap(self.green(), self.GROUP,
                           "  group: ${{ github.workflow }}-" + real % "github.run_id" + "\n")
        nameless = self.swap(self.green(), "name: checks\n", "")
        later = self.swap(self.green(), self.GROUP,
                          "  group: ci-${{ github.workflow }}-${{ github.ref }}-${{ github.event.pull_request.draft }}\n")
        string = self.swap(self.green(), "concurrency:\n" + self.GROUP + "  cancel-in-progress: true\n",
                           "concurrency: " + self.GROUP.split("group: ", 1)[1])
        hashed = "${{ format('{0} #{1}', github.ref, github.run_id) }}"
        quoted = self.swap(self.green(), self.GROUP,
                           "  group: checks-%s-${{ github.event.pull_request.draft }}\n" % hashed)
        for case, text in (
                ("mailaudit 506 before the fix", self.grouped("checks-" + real % "github.sha", before)),
                ("github.job is the job id", self.grouped(self.SAME.replace("checks", "${{ github.job }}"))),
                ("github.workflow after other text", self.grouped("ci-" + self.SAME, later)),
                ("no name: the workflow is its path", self.grouped(self.SAME.replace("checks", self.WORKFLOW), nameless)),
                ("the string form at both levels", self.grouped(self.SAME, string, form="    concurrency: %s\n")),
                ("a case difference", self.grouped(self.SAME.replace("checks", "Checks"))),
                ("a comment with a lone quote after the group", self.grouped(self.SAME + "  # don't share")),
                ("a hash inside a string", self.grouped("checks-%s-${{ github.event.pull_request.draft }}" % hashed,
                                                       quoted))):
            with self.subTest(case=case):
                line = self.judge(self.repo(text), 1, "out", group_clash="gap")["group-clash"]
                self.assertIn("job checks", line)
                self.assertIn("own group", line)
                self.assertIn(self.WORKFLOW, line)

    def test_a_job_group_that_cannot_match_its_workflow_group_passes(self):
        for case, text in (
                ("other fixed text", self.grouped(self.SAME.replace("checks-", "checks-job-"))),
                ("a matrix job with another prefix", self.grouped("suite-${{ matrix.shard }}-" + self.SAME)),
                ("a job with no group", self.grouped(None)),
                ("a job group only in a comment",
                 self.grouped(self.SAME, form="    # concurrency:\n    #   group: %s\n"))):
            with self.subTest(case=case):
                self.judge(self.repo(text), 0, "in shape", group_clash="pass")
        with self.subTest(case="a workflow with no group"):
            bare = self.swap(self.green(), "concurrency:\n" + self.GROUP + "  cancel-in-progress: true\n", "")
            self.judge(self.repo(self.grouped(self.SAME, bare)), 1, "out", group_clash="pass")

    def test_a_job_group_that_may_match_its_workflow_group_is_unknown(self):
        for case, group in (("literal text where the workflow has expressions", "checks-refs/heads/main-false"),
                            ("a matrix value, which cannot be compared", self.SAME.replace("github.ref", "matrix.ref"))):
            with self.subTest(case=case):
                line = self.judge(self.repo(self.grouped(group)), 2, "unknown", group_clash="unknown")["group-clash"]
                self.assertIn("job checks", line)

    def paired(self, top, own):
        """The workflow group holds the expression `top`, the job `checks` holds `own`, between the same fixed texts."""
        group = "checks-${{ %s }}-${{ github.event.pull_request.draft }}"
        return self.grouped(group % own, self.swap(self.green(), self.GROUP, "  group: %s\n" % (group % top)))

    def test_two_expressions_in_one_place_are_a_gap_only_when_they_can_be_equal(self):
        for case, top, own, code, verdict, grade in (
                ("the run id is never a ref", "github.run_id", "github.ref", 0, "in shape", "pass"),
                ("a ref against an input", "github.ref", "inputs.environment", 2, "unknown", "unknown"),
                ("two format calls", "format('a{0}', github.ref)", "format('b{0}', github.ref)", 2, "unknown", "unknown"),
                ("a `||` inside a string is no operand", "format('x || {0}', github.ref)",
                 "format('y || {0}', github.ref)", 2, "unknown", "unknown"),
                ("the other expression names the run id", "github.run_id", "format('{0}', github.run_id)",
                 2, "unknown", "unknown"),
                ("other spacing and case", "github.ref", "  GitHub.Ref   ", 1, "out", "gap")):
            with self.subTest(case=case):
                self.judge(self.repo(self.paired(top, own)), code, verdict, group_clash=grade)

    def test_a_top_level_key_after_jobs_is_no_part_of_the_last_job(self):
        block = "concurrency:\n" + self.GROUP + "  cancel-in-progress: true\n"
        with self.subTest(case="the workflow group after jobs, and a last job with no group"):
            text = self.swap(self.green(), block, "") + block
            self.judge(self.repo(text), 0, "in shape", group_clash="pass")
        with self.subTest(case="env after jobs, and a last job whose group is the workflow's"):
            text = self.green() + "    concurrency:\n      group: %s\nenv:\n  A: b\n" % self.SAME
            line = self.judge(self.repo(text), 1, "out", group_clash="gap")["group-clash"]
            self.assertIn("job all-jobs-passed", line)

    def test_no_merge_group_trigger_is_a_gap(self):
        green = self.green()
        for case, text in (
                ("absent", self.swap(green, "  merge_group:\n", "")),
                ("only a comment", self.swap(green, "  merge_group:\n", "  # merge_group:\n")),
                ("only a quoted string", self.step(self.swap(green, "  merge_group:\n", ""),
                                                   '      - name: "on: merge_group: # not a trigger"\n        run: echo x\n')),
                ("only a run block", self.step(self.swap(green, "  merge_group:\n", ""),
                                               "      - run: |\n          merge_group:\n"))):
            with self.subTest(case=case):
                self.judge(self.repo(text), 1, "out", queue_ready="gap")
        text = self.swap(green, "  merge_group:\n", "")
        with self.subTest(case="a private repo with no required check and no pull_request trigger waits"):
            off = self.swap(green, self.ON_GOOD, "on:\n  workflow_dispatch:\n")
            code, out = self.repo(off, stamp=self.NONE, extras=self.PRIVATE).run("ci")
            self.assertEqual([line.split(" (")[0] for line in out.splitlines() if line.startswith("  queue-ready: ")],
                             ["  queue-ready: known gap - waits for compliance: private repo, no required check"], out)
            self.assertEqual(code, 0, out)
        for case, stamp, extras in (("public", self.NONE, '{"visibility": "public"}'),
                                    ("private with a required check", '{"merge": {"requiredChecks": "first-proof"}}',
                                     self.PRIVATE),
                                    ("private with no required check, its CI on for pull requests", self.NONE,
                                     self.PRIVATE)):
            with self.subTest(case=case):
                self.judge(self.repo(text, stamp=stamp, extras=extras), 1, "out", queue_ready="gap")

    def test_a_rollup_that_is_false_on_merge_group_is_a_gap(self):
        rollup = ("    if: ${{ always() && (github.event_name == 'workflow_dispatch' || "
                  "(github.event_name == 'pull_request' && !github.event.pull_request.draft)) }}\n")
        self.judge(self.repo(self.swap(self.green(), self.ROLLUP, rollup)), 1, "out", queue_ready="gap")

    def test_an_unreadable_rollup_if_is_unknown(self):
        # Debt child-rollup-wiring, owner 14:57 CST Dec 26, 2026: the rollup item names an if: that holds more than its rules read as a gap.
        self.judge(self.repo(self.swap(self.green(), self.ROLLUP, self.UNREADABLE)), 1, "out", queue_ready="unknown")

    def test_a_diff_base_that_is_empty_on_merge_group_is_a_gap(self):
        for expr in ("${{ github.event.pull_request.base.sha || github.event.before }}",
                     "${{ github.event.pull_request.base.sha }}", "${{ github.base_ref }}"):
            with self.subTest(base=expr):
                self.judge(self.repo(self.base_step(expr)), 1, "out", queue_ready="gap")
        with self.subTest(case="a step whose if the queue passes"):
            text = self.base_step("${{ github.event.pull_request.base.sha || github.event.before }}",
                                  "        if: ${{ !cancelled() }}\n")
            self.judge(self.repo(text), 1, "out", queue_ready="gap")

    def test_an_env_base_the_shell_reads_unguarded_is_not_a_pass(self):
        step = ("      - env:\n          BASE: ${{ github.event.pull_request.base.sha }}\n"
                "        run: git diff \"$BASE\" HEAD\n")
        code, out = self.repo(self.step(self.green(), step)).run("ci")
        grades = [line.split(": ", 1)[1].split(" - ")[0] for line in out.splitlines() if line.startswith("  queue-ready: ")]
        self.assertTrue(grades, "no `queue-ready` item line: %r" % out)
        self.assertTrue({"gap", "unknown"} & set(grades), out)
        self.assertIn(code, (1, 2), out)

    def test_a_diff_base_with_a_fallback_or_a_step_the_queue_skips_passes(self):
        env = "      - env:\n          BASE_REF: ${{ github.base_ref || 'main' }}\n        run: git diff \"origin/$BASE_REF...HEAD\"\n"
        url = '      - env:\n          BASE_URL: ${{ vars.SITE }}\n        run: curl "$BASE_URL"\n'
        skipped = ("      - if: github.event_name == 'pull_request'\n        env:\n"
                   '          BASE: ${{ github.event.pull_request.base.sha }}\n        run: git diff "$BASE" HEAD\n')
        for case, text in (
                ("a key that only holds the word base", self.step(self.green(), url)),
                ("a GITHUB_BASE_REF with a fallback",
                 self.step(self.green(), '      - run: git diff "origin/${GITHUB_BASE_REF:-main}...HEAD"\n')),
                ("merge_group base", self.base_step("${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha }}")),
                ("main", self.base_step("${{ github.event.pull_request.base.sha || 'main' }}")),
                ("env falls back to main", self.step(self.green(), env)),
                ("the step skips the queue", self.step(self.green(), skipped))):
            with self.subTest(case=case):
                self.judge(self.repo(text), 0, "in shape", queue_ready="pass")

    def shell_base(self, script, more="", step_id=None):
        """A step of `lint` that runs `script` with the pull request base in BASE and the event in EVENT. `more` is
        further steps after it. `step_id` is the step's `id`, for a later step that reads its outputs."""
        first = "      - id: %s\n        env:\n" % step_id if step_id else "      - env:\n"
        step = (first + "          EVENT: ${{ github.event_name }}\n          BASE: ${{ github.event.pull_request.base.sha }}\n"
                "          OTHER: x\n        run: |\n" + "".join("          %s\n" % line for line in script.split("\n")))
        return self.repo(self.step(self.green(), step + more))

    def test_a_diff_base_the_script_guards_passes(self):
        for case, script in (
                ("only on a pull request", 'if [ "$EVENT" = pull_request ]; then git diff "$BASE" HEAD; fi'),
                ("only when set", 'if [ -n "$BASE" ]; then\n  git diff "$BASE" HEAD\nfi'),
                ("a guarded diff whose output is thrown away",
                 'if [ -n "$BASE" ]; then git diff --name-only "$BASE" > /dev/null 2>&1; fi'),
                ("a guarded log", 'if [ -n "$BASE" ]; then git log --oneline "$BASE..HEAD"; fi'),
                ("a guarded merge-base", 'if [ -n "$BASE" ]; then git merge-base "$BASE" HEAD; fi'),
                ("a guarded diff after git's own -C", 'if [ -n "$BASE" ]; then git -C . diff --name-only "$BASE"; fi')):
            with self.subTest(case=case):
                self.judge(self.shell_base(script), 0, "in shape", queue_ready="pass")
        with self.subTest(case="the heavy test in its own step, which the queue always runs"):
            repo = self.shell_base('if [ "$EVENT" = pull_request ]; then git diff "$BASE" HEAD; fi',
                                   more="      - run: npm test\n")
            self.judge(repo, 0, "in shape", queue_ready="pass")
        with self.subTest(case="GITHUB_BASE_REF only when set"):
            run = ('      - run: |\n          if [ -n "$GITHUB_BASE_REF" ]; then\n'
                   '            git diff "origin/$GITHUB_BASE_REF...HEAD"\n          fi\n')
            self.judge(self.repo(self.step(self.green(), run)), 0, "in shape", queue_ready="pass")

    def test_a_guard_that_does_not_cover_the_base_is_no_pass(self):
        gated = "      - if: %s\n        run: npm test\n"
        for case, script, *later in (
                ("guards another variable", 'if [ -n "$OTHER" ]; then git diff "$BASE" HEAD; fi'),
                ("used before the guard", 'git diff "$BASE" HEAD\nif [ -n "$BASE" ]; then echo ok; fi'),
                ("used after the guard", 'if [ -n "$BASE" ]; then echo ok; fi\ngit diff "$BASE" HEAD'),
                ("used in the else", 'if [ -n "$BASE" ]; then echo ok; else git diff "$BASE" HEAD; fi'),
                ("a guard only in a comment", '# if [ -n "$BASE" ]; then\ngit diff "$BASE" HEAD'),
                ("a guard only in a string", "echo 'if [ -n \"$BASE\" ]; then'\ngit diff \"$BASE\" HEAD"),
                ("the guard wraps the test itself, on the event",
                 'if [ "$EVENT" = pull_request ]; then npx jest --changedSince="$BASE"; fi'),
                # No command in the guard reads the base, so this one is expected to read unknown already.
                ("the guard wraps a test that names no base", 'if [ -n "$BASE" ]; then npm test; fi'),
                # A guard that is not light is no pass: the probe cannot prove that an `else` runs the same tests in full.
                ("an else that runs the same test in full",
                 'if [ -n "$BASE" ]; then npx jest --changedSince="$BASE"; else npx jest; fi'),
                ("an else that runs another test command",
                 'if [ -n "$BASE" ]; then npx jest --changedSince="$BASE"; else npm test; fi'),
                ("a variable made from the base, read outside the guard",
                 '[ -n "$BASE" ] && RANGE="$BASE...HEAD"\ngit diff --name-only $RANGE'),
                ("a variable printf makes from the base, read outside the guard",
                 '[ -n "$BASE" ] && printf -v RANGE %s "$BASE"\ngit diff --name-only $RANGE'),
                ("a step output made from the base, which gates the test",
                 'if [ -n "$BASE" ]; then echo "files=$(git diff --name-only $BASE)" >> $GITHUB_OUTPUT; fi',
                 gated % "steps.d.outputs.files != ''"),
                ("a quoted step output made from the base, which gates the test",
                 'if [ -n "$BASE" ]; then echo "files=$(git diff --name-only $BASE)" >> "$GITHUB_OUTPUT"; fi',
                 gated % "steps.d.outputs.files != ''"),
                ("a job variable made from the base, which gates the test",
                 'if [ -n "$BASE" ]; then echo "files=$(git diff --name-only $BASE)" >> $GITHUB_ENV; fi',
                 gated % "env.files != ''"),
                ("a file made from the base, which gates the test",
                 'if [ -n "$BASE" ]; then git diff --name-only "$BASE" > files.txt; fi',
                 "      - run: if [ -s files.txt ]; then npm test; fi\n"),
                ("a variable read makes from the base, read outside the guard",
                 '[ -n "$BASE" ] && read -r RANGE <<< "$BASE"\ngit diff --name-only $RANGE'),
                ("a variable a default expansion makes from the base, read outside the guard",
                 '[ -n "$BASE" ] && : "${RANGE:=$BASE}"\ngit diff --name-only $RANGE'),
                # A git command that keeps the base lets a later step read it under another name.
                ("a guarded fetch of the base, diffed later as FETCH_HEAD",
                 'if [ -n "$BASE" ]; then git fetch origin "$BASE"; fi',
                 "      - run: git diff --quiet FETCH_HEAD HEAD\n"),
                ("a guarded ref made at the base, diffed later",
                 'if [ -n "$BASE" ]; then git update-ref refs/x "$BASE"; fi',
                 "      - run: git diff --quiet refs/x HEAD\n"),
                ("a guarded tag made at the base, diffed later",
                 'if [ -n "$BASE" ]; then git tag x "$BASE"; fi',
                 "      - run: git diff --quiet x HEAD\n")):
            with self.subTest(case=case):
                code, out = self.shell_base(script, "".join(later), step_id="d").run("ci")
                self.assertIn("  queue-ready: ", out)
                self.assertIn("queue-ready: unknown", out, "an empty base read as guarded")
                self.assertIn(code, (1, 2), out)

    def test_a_diff_base_it_cannot_read_is_unknown(self):
        self.judge(self.repo(self.base_step("${{ steps.find.outputs.base }}")), 2, "unknown", queue_ready="unknown")
        for name in ("$GITHUB_BASE_REF", "${GITHUB_BASE_REF}"):
            with self.subTest(script=name):
                text = self.step(self.green(), '      - run: git diff "origin/%s...HEAD"\n' % name)
                self.judge(self.repo(text), 2, "unknown", queue_ready="unknown")

    def test_an_unreadable_workflow_is_unknown(self):
        repo = self.repo(self.green())
        with open(os.path.join(repo.root, *self.WORKFLOW.split("/")), "wb") as handle:
            handle.write(b"# \xff\n" + self.green().encode("utf-8"))
        code, out = repo.run("ci")
        self.assertTrue(head(out).startswith("ci: unknown"), out)
        self.assertEqual(code, 2, out)

    def test_probes_md_has_a_row_that_runs_the_ci_group(self):
        with open(PROBES_MD, encoding="utf-8") as handle:
            rows = [line for line in handle.read().splitlines()
                    if line.startswith("|") and "compliance_probes.py ci " in line]
        self.assertTrue(rows, "probes.md has no table row that runs `compliance_probes.py ci`")


class ChildCiRollup(ChildCiSteps, unittest.TestCase):
    """Item `rollup` of `ci`: all_jobs_passed_rules.child_problems on the workflow that holds all-jobs-passed, and the shared
    action's `workflow:` input. Debt child-rollup-wiring; owner, 14:57 CST Dec 26, 2026: "mechanically resolving it so things
    dont ever fall out of compliance"."""

    FORM = "; the form is in actions/all-jobs-passed/action.yml of claude-settings (%s)"
    WITH_WORKFLOW = "          workflow: .github/workflows/checks.yml\n"
    ACTION_STEP = re.compile(r"      - uses: swlshiv/claude-settings/actions/all-jobs-passed@stable.*\n"
                             r"        with:\n(?:          .*\n)+")

    def left_out(self, text=None, body="", job_line="  left:\n"):
        """The fixture with a job `left` that runs `echo` and that the rollup does not need. `job_line`: its key line."""
        text = self.job(self.green() if text is None else text, "left", body, needed=False, run="echo test")
        return self.swap(text, "  left:\n", job_line)

    def run_by(self, run):
        """The fixture whose rollup is written by hand: `run`, and no shared action."""
        text, count = self.ACTION_STEP.subn(lambda _: HANG_DOWNLOAD + "      - run: %s\n" % run, self.green())
        assert count == 1, "the fixture lost the action step"
        return text

    def rollup_lines(self, repo):
        """(exit code, output, the `rollup` item lines) of one `ci` run."""
        code, out = repo.run("ci")
        return code, out, [line for line in out.splitlines() if line.startswith("  rollup: ")]

    def assert_passes(self, repo, path=ChildCiSteps.WORKFLOW):
        out, found = self.rollup_lines(repo)[1:]
        self.assertEqual(found, ["  rollup: pass - each job that runs on a ready pull request is in needs:, and this repo's "
                                 "CI checks that on each run (%s)" % path], out)

    def assert_gap(self, text, cause):
        lines = self.judge(self.repo(text), 1, "out", rollup="gap")["rollup"]
        self.assertIn(cause, lines)
        for line in lines.splitlines():
            self.assertTrue(line.endswith(" (%s)" % self.WORKFLOW), line)

    def test_a_job_left_out_of_needs_is_a_gap(self):
        missing = "missing ['left']"
        two_lines = ("    if: github.event_name == 'schedule'\n"
                     "      || github.event_name == 'pull_request'\n")
        for case, how in (("a plain job", {}),
                          ("a comment on its job line", {"job_line": "  left: # why\n"}),
                          ("quotes on its job line", {"job_line": '  "left":\n'}),
                          ("an if: on two lines", {"body": two_lines})):
            with self.subTest(case=case):
                self.assert_gap(self.left_out(**how), missing + ", extra []" + self.FORM % self.WORKFLOW)

    def test_a_rollup_without_always_is_a_gap(self):
        self.assert_gap(self.swap(self.green(), "always() && ", ""), "lacks always()")

    def test_a_hand_written_rollup_is_a_gap(self):
        for case, run in (("echo ok", "echo ok"),
                          ("jq over the needs", "echo '${{ toJSON(needs) }}' | jq -e 'all(.result == \"success\")'")):
            with self.subTest(case=case):
                self.assert_gap(self.run_by(run), "has 0 steps that use swlshiv/claude-settings/actions/all-jobs-passed")

    def test_the_action_without_a_workflow_input_is_a_gap(self):
        want = ("  rollup: gap - the all-jobs-passed step sets no workflow:, so this repo's CI does not check its needs: on a "
                "change; add workflow: {0} under with:, and before it an actions/checkout step with "
                "persist-credentials: false ({0})").format(self.WORKFLOW)
        for case, new in (("no input", ""), ("an empty quoted value", "          workflow: ''\n"),
                          ("only a comment", "          workflow: # none\n")):
            with self.subTest(case=case):
                text = self.swap(self.green(), self.WITH_WORKFLOW, new)
                lines = self.judge(self.repo(text), 1, "out", rollup="gap")["rollup"]
                self.assertEqual(lines, want)

    def test_a_left_out_job_on_an_unread_if_is_unknown(self):
        for case, expr in (("a ref", "github.ref == 'refs/heads/main'"),
                           ("a label", "contains(github.event.pull_request.labels.*.name, 'x')")):
            with self.subTest(case=case):
                text = self.left_out(body="    if: ${{ %s }}\n" % expr)
                lines = self.judge(self.repo(text), 2, "unknown", rollup="unknown")["rollup"]
                self.assertIn("left: job-level if is unreadable", lines)
                self.assertTrue(lines.endswith("; add the job to needs:, or write its if: in a form that the rules read "
                                               "(%s)" % self.WORKFLOW), lines)
                self.assertNotIn("missing", lines)

    def test_a_with_block_that_is_not_read_is_unknown_and_never_a_gap(self):
        text = self.swap(self.green(), self.WITH_WORKFLOW, '          "workflow": .github/workflows/checks.yml\n')
        self.judge(self.repo(text), 2, "unknown", rollup="unknown")

    def test_a_problem_under_an_unread_on_block_is_unknown(self):
        text = self.swap(self.left_out(), "on:\n", "on: &events\n")
        lines = self.rollup_lines(self.repo(text))
        self.assertTrue(lines[2], "no `rollup` item line: %r" % lines[1])
        self.assertTrue(all(line.startswith("  rollup: unknown - ") for line in lines[2]), lines[1])
        self.assertTrue(any(line.endswith("; the on: of this file cannot be read (%s)" % self.WORKFLOW)
                            for line in lines[2]), lines[1])

    def test_the_snippet_rollups_of_a_repo_that_skips_drafts_pass(self):
        blocks = [block for block in snippet_blocks("## 5a. Skip every job on a draft") if "all-jobs-passed@" in block]
        self.assertEqual(len(blocks), 2, "section 5a lost a rollup block")
        for number, block in enumerate(blocks):
            with self.subTest(block=number):
                self.assert_passes(self.repo(block))

    def test_a_job_the_rollup_need_not_hold_passes(self):
        schedule = "    if: ${{ github.event_name == 'schedule' }}\n"
        other = "on: schedule\njobs:\n  nightly:\n    runs-on: ubuntu-latest\n    steps: []\n"
        for case, repo in (
                ("a schedule-only job left out", lambda: self.repo(self.left_out(body=schedule))),
                ("a job of another workflow", lambda: self.repo(self.green()).write(".github/workflows/nightly.yml", other))):
            with self.subTest(case=case):
                self.assert_passes(repo())

    def test_the_shared_form_in_other_layouts_passes(self):
        needed = self.job(self.green(), "tagged", "    if: ${{ startsWith(github.ref, 'refs/') }}\n", run="echo test")
        flow, count = re.subn(r"    needs:\n(?:      .*\n)+?(?=    steps:)", "    needs: [lint, test-mac, shared]\n",
                              self.green())
        self.assertEqual(count, 1, "the fixture lost the needs list")
        for case, text in (("startsWith() on a needed job", needed), ("needs as a flow list", flow),
                           ("CRLF line ends", self.green().replace("\n", "\r\n"))):
            with self.subTest(case=case):
                self.assert_passes(self.repo(text))
        with self.subTest(case="a workflow path with a space"):
            path = ".github/workflows/my checks.yml"
            text = self.swap(self.green(), self.WITH_WORKFLOW, "          workflow: %s\n" % path)
            self.assert_passes(self.repo(text, path=path), path)

    def test_the_parents_own_rollup_is_not_judged_by_the_child_rules(self):
        repo = settings_copy(self).write(self.WORKFLOW, self.run_by("echo ok"))
        out, found = self.rollup_lines(repo)[1:]
        self.assertEqual(found, ["  rollup: n/a - lint/check_all_jobs_passed.py checks claude-settings' own rollup (%s)"
                                 % self.WORKFLOW], out)

    def test_an_empty_or_unreadable_workflow_is_never_in_shape(self):  # control: green on the old code
        for case, data in (("an empty file", b""), ("bytes that are not UTF-8", b"\xff\xfe not text\n")):
            with self.subTest(case=case):
                repo = self.repo("x\n")
                with open(os.path.join(repo.root, *self.WORKFLOW.split("/")), "wb") as handle:
                    handle.write(data)
                code, out = repo.run("ci")
                self.assertNotIn("Traceback", out)
                self.assertNotEqual(head(out), "ci: in shape", out)
                self.assertNotEqual(code, 0, out)


class ChildCiSharedChecks(ChildCiSteps, unittest.TestCase):
    """The `shared-checks` item of `ci <child>`: the shared actions that a repo of its shape calls at `@stable`."""

    STE, CITES, ZIZMOR, CODE = ChildCiSteps.SHARED_CHECKS
    FULL = {"README.md": "# A child\n", "src/app.py": "def main():\n    return 1\n"}

    def item(self, text, files):
        repo = self.repo(text)
        for rel, body in files.items():
            repo.write(rel, body)
        _, out = repo.run("ci")
        lines = [line for line in out.splitlines() if line.startswith("  shared-checks: ")]
        self.assertTrue(lines, "no `shared-checks` item line: %r" % out)
        return lines, out

    def passes(self, shared, files=FULL):
        lines, out = self.item(self.green(shared=shared), files)
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("  shared-checks: pass - "), out)

    def lacks(self, text, missing, present=(), files=FULL):
        lines, out = self.item(text, files)
        for line in lines:
            self.assertTrue(line.startswith("  shared-checks: gap - "), out)
        joined = "\n".join(lines)
        for name in missing:
            self.assertIn(name, joined, out)
        for name in present:
            self.assertNotIn(name, joined, out)
        self.assertEqual(head(out), "ci: out", out)

    def test_a_repo_that_calls_each_check_of_its_shape_passes(self):
        with self.subTest(case="in the rollup's workflow"):
            self.passes(self.SHARED_CHECKS)
        # Decision strict-run; owner, 14:57 CST Dec 26, 2026: a check that no pull request starts is not in compliance.
        with self.subTest(case="in another workflow, started by hand"):
            other = ("on:\n  workflow_dispatch:\n" + HANG_DEFAULTS + "jobs:\n  lint:\n    runs-on: ubuntu-latest\n"
                     "    steps:\n" + self.uses(*self.SHARED_CHECKS))
            self.lacks(self.green(shared=()), ("is in a workflow with no all-jobs-passed job",),
                       files=dict(self.FULL, **{".github/workflows/lint.yml": other}))

    def test_a_missing_shared_check_is_a_gap_that_names_it(self):
        for missing, name in ((self.STE, "ste-lint"), (self.CITES, "claude-md-cites"), (self.ZIZMOR, "zizmor"),
                              (self.CODE, "code-check")):
            with self.subTest(missing=name):
                self.lacks(self.green(shared=tuple(one for one in self.SHARED_CHECKS if one != missing)), (name,))

    def test_a_check_named_but_not_called_at_stable_is_a_gap(self):
        others = (self.STE, self.CITES, self.CODE)
        for case, text in (
                ("a SHA pin", self.green(shared=others + (self.ZIZMOR.replace("@stable", "@" + "0123abcd" * 5),))),
                ("a comment", self.green(shared=others) + "# uses: %s\n" % self.ZIZMOR),
                ("a run block", self.step(self.green(shared=others),
                                          "      - run: |\n          echo 'uses: %s'\n" % self.ZIZMOR))):
            with self.subTest(case=case):
                self.lacks(text, ("zizmor",))
        for ref in ("0123abcd" * 5, "main"):
            with self.subTest(says_the_ref=ref):
                lines, out = self.item(self.green(shared=others + (self.ZIZMOR.replace("@stable", "@" + ref),)), self.FULL)
                self.assertIn("pinned at %s, not @stable" % ref, "\n".join(lines), out)

    def test_a_step_that_never_runs_calls_no_check_and_a_local_action_does(self):
        others = (self.STE, self.CITES, self.CODE)
        with self.subTest(case="an `if: false` step"):
            self.lacks(self.step(self.green(shared=others), "      - if: false\n        uses: %s\n" % self.ZIZMOR),
                       ("zizmor",))
        with self.subTest(case="a local action that a step uses"):
            action = "runs:\n  using: composite\n  steps:\n    - uses: %s\n" % self.ZIZMOR
            self.passes(others + ("./.github/actions/lint",),
                        files=dict(self.FULL, **{".github/actions/lint/action.yml": action}))

    def test_a_check_that_the_shape_has_no_use_for_is_not_asked(self):
        with self.subTest(case="a workflow alone needs zizmor alone"):
            self.passes((self.ZIZMOR,), files={})
        with self.subTest(case="zizmor is asked of every workflow"):
            self.lacks(self.green(shared=()), ("zizmor",), present=("ste-lint", "claude-md-cites", "code-check"), files={})
        with self.subTest(case="Markdown asks the two Markdown checks"):
            self.lacks(self.green(shared=(self.ZIZMOR,)), ("ste-lint", "claude-md-cites"), present=("code-check",),
                       files={"README.md": "# A child\n"})


class ChildCiSharedWiring(ChildCiSteps, unittest.TestCase):
    """The `shared-checks` item counts a call only when it runs whole on every pull request: a job that all-jobs-passed
    needs, a start on a ready pull request and on merge_group, a red step that fails, and no input that narrows it."""

    FULL = ChildCiSharedChecks.FULL
    NAMES = ("ste-lint", "claude-md-cites", "zizmor", "code-check")
    ROLLUP_FILE = ".github/workflows/checks.yml"
    LINT_FILE = ".github/workflows/lint.yml"
    # A workflow that a pull request starts and that calls no shared check, so the repo's CI is on.
    OTHER_ON = ("on:\n  pull_request:\njobs:\n  other:\n    runs-on: ubuntu-latest\n    steps:\n"
                + CI_CHECKOUT)
    BATCH = "startsWith(github.head_ref, 'batch-')"

    @staticmethod
    def action(name):
        return "swlshiv/claude-settings/actions/%s@stable" % name

    def step_of(self, name):
        """The head of the fixture's step of the action `name`."""
        return "      - name: %s-step\n        uses: %s\n" % (name, self.action(name))

    def child(self, job="", **steps):
        """green() with each shared step named `<action>-step`. `job`: more keys of the job `shared`. A keyword (`zizmor`,
        `ste_lint`, `code_check`) is more keys of that action's step."""
        text = self.green()
        for name in self.NAMES:
            text = self.swap(text, "      - uses: %s\n" % self.action(name),
                             self.step_of(name) + steps.get(name.replace("-", "_"), ""))
        return self.swap(text, "  shared:\n    runs-on: ubuntu-latest\n", "  shared:\n    runs-on: ubuntu-latest\n" + job)

    def inputs(self, name, *lines):
        """child() with `lines` as the `with:` of the step of `name`."""
        return self.child(**{name.replace("-", "_"): "        with:\n" + "".join("          %s\n" % one for one in lines)})

    def base(self, value):
        """child() with `value` as code-check's `base`, or with no `with:` when it is None."""
        return self.swap(self.child(), self.BASE_WITH,
                         "" if value is None else "        with:\n          base: %s\n" % value)

    def skips(self, text):
        """`text` whose rollup's `scope-skips` names the job `shared`."""
        return self.swap(text, "# every job above\n",
                         "# every job above\n          scope-skips: '{\"shared\": [\"full\"]}'\n")

    def unneeded(self, text):
        return self.swap(text, "      - shared\n", "")

    def lines(self, text, files=None, waits=False):
        """(the `shared-checks` lines, all output) of `ci` on the child."""
        repo = self.repo(text, stamp=self.NONE, extras=self.PRIVATE) if waits else self.repo(text)
        for rel, body in (self.FULL if files is None else files).items():
            if isinstance(body, bytes):
                repo.write(rel, "")
                with open(os.path.join(repo.root, *rel.split("/")), "wb") as handle:
                    handle.write(body)
                repo.git("add", "-f", rel)
            else:
                repo.write(rel, body)
        _, out = repo.run("ci")
        lines = [line for line in out.splitlines() if line.startswith("  shared-checks: ")]
        self.assertTrue(lines, "no `shared-checks` item line: %r" % out)
        return lines, out

    def assert_line(self, grade, sentence, text, files=None, where=ROLLUP_FILE, **more):
        lines, out = self.lines(text, files, **more)
        self.assertIn("  shared-checks: %s - %s (%s)" % (grade, sentence, where), lines, out)

    def assert_parts(self, grade, start, parts, text, files=None, **more):
        """One `grade` line starts with `start` and holds each of `parts`. No other grade but pass is printed."""
        lines, out = self.lines(text, files, **more)
        head_of = "  shared-checks: %s - %s" % (grade, start)
        self.assertTrue([line for line in lines if line.startswith(head_of) and all(part in line for part in parts)],
                        "no line starts %r and holds %r: %r" % (head_of, parts, lines))
        self.assertEqual([line for line in lines if not line.startswith("  shared-checks: %s - " % grade)], [], out)

    def assert_pass(self, text, files=None, part="in a job that all-jobs-passed needs", **more):
        lines, out = self.lines(text, files, **more)
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("  shared-checks: pass - "), out)
        self.assertIn(part, lines[0], out)

    def at(self, name):
        return "%s: job shared, step %s-step" % (self.action(name), name)

    def test_a_job_that_the_rollup_does_not_need_directly_is_a_gap(self):
        sentence = "%s: job shared is not in the `needs:` of all-jobs-passed; add shared there" % self.action("zizmor")
        with self.subTest(case="not needed"):
            self.assert_line("gap", sentence, self.unneeded(self.child()))
        with self.subTest(case="needed only through another job"):
            text = self.job(self.unneeded(self.child()), "after", "    needs: shared\n", run=None,
                            more=self.uses(CHECKOUT_REF))
            self.assert_line("gap", sentence, text)

    def test_a_call_in_a_workflow_with_no_rollup_is_a_gap(self):
        other = ("on:\n  pull_request:\njobs:\n  shared:\n    runs-on: ubuntu-latest\n    steps:\n"
                 + "".join(self.step_of(name) + (self.BASE_WITH if name == "code-check" else "") for name in self.NAMES))
        self.assert_line("gap", "%s is in a workflow with no all-jobs-passed job; move the step to a job that "
                         "all-jobs-passed needs" % self.at("zizmor"), self.green(shared=()),
                         dict(self.FULL, **{self.LINT_FILE: other}), where=self.LINT_FILE)

    def test_no_rollup_in_any_workflow_is_unknown(self):
        lint = ("on:\n  pull_request:\njobs:\n  shared:\n    runs-on: ubuntu-latest\n    steps:\n"
                + self.uses(*self.SHARED_CHECKS))
        lines, out = self.lines(None, dict(self.FULL, **{self.LINT_FILE: lint}))
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("  shared-checks: unknown - no workflow has an all-jobs-passed job, so "
                                            "whether a red shared check stops a merge cannot be told"), out)

    def test_a_rollup_workflow_that_no_pull_request_starts_is_a_gap_while_ci_is_on(self):
        text = self.swap(self.child(), self.ON_GOOD, "on:\n  workflow_dispatch:\n")
        self.assert_line("gap", "%s: no pull request starts this workflow; add `pull_request` to its `on:`"
                         % self.at("zizmor"), text, dict(self.FULL, **{self.LINT_FILE: self.OTHER_ON}))

    def test_a_step_or_job_that_a_ready_pull_request_skips_is_a_gap(self):
        start = "  shared-checks: gap - %s is skipped on a ready pull request (if: " % self.at("zizmor")
        condition = "${{ github.event_name == 'merge_group' }}"
        for case, text in (("job", self.child(job="    if: %s\n" % condition)),
                           ("step", self.child(zizmor="        if: %s\n" % condition))):
            with self.subTest(case=case):
                lines, out = self.lines(text)
                self.assertTrue([line for line in lines if line.startswith(start)
                                 and "); make the `if:` true there" in line], out)
        # True on the open alone: each later push skips it and stays green.
        opened = "${{ github.event_name == 'merge_group' || github.event.action == 'opened' }}"
        for case, text in (("a job on the open alone", self.child(job="    if: %s\n" % opened)),
                           ("a step on the open alone", self.child(zizmor="        if: %s\n" % opened))):
            with self.subTest(case=case):
                lines, out = self.lines(text)
                self.assertTrue([line for line in lines if line.startswith(("  shared-checks: gap - ",
                                                                            "  shared-checks: unknown - "))
                                 and self.at("zizmor") in line], out)

    def test_a_step_that_merge_group_skips_is_a_gap(self):
        self.assert_parts("gap", self.at("zizmor") + " is skipped on merge_group (if: ",
                          ("); make the `if:` true there",),
                          self.child(zizmor="        if: ${{ github.event_name == 'pull_request' }}\n"))

    def test_a_job_skip_on_merge_group_is_a_gap_only_when_scope_skips_names_the_job(self):
        text = self.child(job="    if: ${{ github.event_name == 'pull_request' }}\n")
        with self.subTest(case="named, so the rollup stays green"):
            lines, out = self.lines(self.skips(text))
            self.assertTrue([line for line in lines if line.startswith(
                "  shared-checks: gap - %s is skipped on merge_group (if: " % self.at("zizmor"))], out)
        with self.subTest(case="not named: the rollup turns red, and queue-ready says it"):
            lines, out = self.lines(text)
            self.assertEqual([line.split(" - ")[0] for line in lines], ["  shared-checks: pass"], out)
            self.assertIn("  queue-ready: gap - ", out)

    def test_an_unread_job_if_is_unknown_only_when_scope_skips_names_the_job(self):
        text = self.child(job="    if: ${{ %s }}\n" % self.BATCH)
        with self.subTest(case="not named: a skipped needed job fails the rollup"):
            self.assert_pass(text)
        with self.subTest(case="named"):
            self.assert_parts("unknown", self.at("zizmor") + ": whether it runs on a ready pull request cannot be told"
                              " (if: ", ("batch-",), self.skips(text))
        start = self.at("zizmor") + ": whether it runs on a ready pull request cannot be told (if: "
        hand = self.swap(text, "      - uses: swlshiv/claude-settings/actions/all-jobs-passed@stable # v1.2.0\n"
                         "        with:\n          workflow: %s\n          needs: ${{ toJSON(needs) }} # every job above\n"
                         % self.WORKFLOW, "      - run: echo ok\n")
        with self.subTest(case="a hand-written rollup, which a skip may not turn red"):
            self.assert_parts("unknown", start, ("batch-",), hand)
        for case, value in (("a block", ">-\n            {\"shared\": [\"full\"]}"),
                            ("an expression", "${{ needs.shared.outputs.skips }}")):
            with self.subTest(case="`scope-skips` as %s" % case):
                unread = self.swap(text, "# every job above\n",
                                   "# every job above\n          scope-skips: %s\n" % value)
                self.assert_parts("unknown", start, ("batch-",), unread)

    def test_a_step_if_that_cannot_be_told_is_unknown(self):
        start = self.at("zizmor") + ": whether it runs on a ready pull request cannot be told (if: "
        with self.subTest(case="an unread expression"):
            self.assert_parts("unknown", start, ("drop the test",),
                              self.child(zizmor="        if: ${{ %s }}\n" % self.BATCH))
        with self.subTest(case="a script's output, which may answer 'false'"):
            # A skipped step leaves its job green, and the script of the job `s` is not read.
            text = self.detect(self.child(job="    needs: s\n", zizmor="        if: needs.s.outputs.full != 'false'\n"),
                               run='test -f x && echo full=false >> "$GITHUB_OUTPUT"')
            self.assert_parts("unknown", start, ("needs.s.outputs.full",), text)

    def test_a_skip_on_drafts_alone_and_a_matrix_pass(self):
        with self.subTest(case="a job skipped only on drafts"):
            self.assert_pass(self.child(job=self.GUARD))
        with self.subTest(case="a test that names each default pull_request action"):
            actions = " || ".join("github.event.action == '%s'" % one for one in ("opened", "synchronize", "reopened"))
            self.assert_pass(self.child(job="    if: ${{ github.event_name == 'merge_group' || %s }}\n" % actions))
        with self.subTest(case="a job-level output test that scope-skips does not name"):
            text = self.detect(self.child(job="    needs: s\n    if: ${{ needs.s.outputs.full != 'false' }}\n"))
            self.assert_pass(text)
        with self.subTest(case="a matrix job and a step of one leg"):
            self.assert_pass(self.child(job="    strategy:\n      matrix:\n        os: [a, b]\n",
                                        zizmor="        if: matrix.os == 'a'\n"))

    def test_continue_on_error_hides_a_red_check(self):
        gap = "%s has `continue-on-error`, so a red check passes; delete that key" % self.at("zizmor")
        with self.subTest(case="on the step"):
            self.assert_line("gap", gap, self.child(zizmor="        continue-on-error: true\n"))
        with self.subTest(case="on the job"):
            self.assert_line("gap", gap, self.child(job="    continue-on-error: true\n"))
        for case, value in (("an expression", "${{ github.event_name == 'pull_request' }}"),
                            ("a matrix value", "${{ matrix.x }}"), ("a quoted true", "'true'")):
            with self.subTest(case=case):
                self.assert_parts("unknown", self.at("zizmor"), ("continue-on-error",),
                                  self.child(zizmor="        continue-on-error: %s\n" % value))
        with self.subTest(case="a literal false"):
            self.assert_pass(self.child(zizmor="        continue-on-error: false # keep it red\n"))

    def test_code_check_without_a_base_on_a_pull_request_is_a_gap(self):
        no_base = ("%s has no `base`, so its comment check and scope check skip; add `base: ${{ "
                   "github.event.pull_request.base.sha || github.event.merge_group.base_sha || github.event.before }}`"
                   % self.at("code-check"))
        exact = ("`${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha || "
                 "github.event.before }}`")
        with self.subTest(case="no `with:`"):
            self.assert_line("gap", no_base, self.base(None))
        with self.subTest(case="an empty base"):
            self.assert_parts("gap", self.at("code-check"), ("`base`",), self.base("''"))
        with self.subTest(case="`event.before` alone"):
            self.assert_parts("gap", self.at("code-check") + ": `base` is empty on a pull request (",
                              ("); start it with `github.event.pull_request.base.sha ||`",),
                              self.base("${{ github.event.before }}"))
        with self.subTest(case="a step output"):
            self.assert_parts("unknown", self.at("code-check") + ": input `base` cannot be read (",
                              ("steps.d.outputs.base", exact), self.base("${{ steps.d.outputs.base }}"))
        for case, value in (("the default branch", "origin/${{ github.event.repository.default_branch }}"),
                            ("the head commit", "${{ github.event.pull_request.head.sha }}"),
                            ("`github.sha` as the last term", "${{ github.event.pull_request.base.sha || github.sha }}")):
            with self.subTest(case=case):
                self.assert_parts("unknown", self.at("code-check") + ": input `base` cannot be read (", (exact,),
                                  self.base(value))

    def test_a_base_that_a_pull_request_sets_passes(self):
        self.assert_pass(self.base("${{ github.event_name == 'merge_group' && github.event.merge_group.base_sha "
                                   "|| 'HEAD^1' }}"))

    def test_fail_false_is_a_gap_and_a_second_advisory_call_is_not(self):
        start = self.at("ste-lint") + ": `fail` is "
        tail = (", so a finding does not fail the step; delete the input",)
        flow = self.child(ste_lint="        with: {fail: false}\n")
        for case, text in (("plain", self.inputs("ste-lint", "fail: false")),
                           ("quoted", self.inputs("ste-lint", "fail: 'false'")), ("a flow map", flow)):
            with self.subTest(case=case):
                self.assert_parts("gap", start, tail, text)
        with self.subTest(case="a quoted true with a comment"):
            self.assert_pass(self.inputs("ste-lint", 'fail: "true" # red on a finding'))
        with self.subTest(case="an advisory call beside a whole one"):
            self.assert_pass(self.step(self.child(), "      - uses: %s\n        with:\n          fail: false\n"
                                       % self.action("ste-lint")))

    def test_a_scope_of_all_on_a_pull_request_is_a_gap(self):
        with self.subTest(case="all"):
            self.assert_parts("gap", self.at("ste-lint"), ("`scope`",), self.inputs("ste-lint", "scope: all"))
        with self.subTest(case="all with paths"):
            self.assert_parts("gap", self.at("ste-lint"), ("`scope`",),
                              self.inputs("ste-lint", "scope: all", "paths: 'docs/**/*.md'"))
        with self.subTest(case="unread"):
            self.assert_parts("unknown", self.at("ste-lint"), ("`scope`",),
                              self.inputs("ste-lint", "scope: ${{ steps.d.outputs.scope }}"))
        with self.subTest(case="all on a schedule only"):
            self.assert_pass(self.inputs("ste-lint",
                                         "scope: ${{ github.event_name == 'schedule' && 'all' || 'changed' }}"))

    def test_changed_paths_narrows_the_lint(self):
        self.assert_line("gap", "%s: `changed_paths` narrows the check; delete the input" % self.at("ste-lint"),
                         self.inputs("ste-lint", "changed_paths: 'docs/**'"))

    def test_an_exclude_of_the_repos_own_files_is_a_gap(self):
        start = self.at("ste-lint") + ": `exclude` leaves out "
        tail = ("which has no SOURCE.txt or LICENSE beside it; take the pattern out, or name the source of copied text "
                "in a SOURCE.txt")
        code = {"src/app.py": self.FULL["src/app.py"]}
        for case, pattern, files in (
                ("an own doc", "docs/own.md", dict(self.FULL, **{"docs/own.md": "x\n"})),
                # run.sh also drops a file by the bash `[[ ]]` test, where `*` crosses `/`.
                ("`docs/*` over nested files", "'docs/*'", dict(self.FULL, **{"docs/decisions/x.md": "x\n"})),
                ("`*.md` over nested files", "'*.md'", dict(code, **{"docs/x.md": "x\n"})),
                ("an app screen file", "'web/**'", dict(self.FULL, **{"web/App.tsx": "export const a = 1\n"})),
                ("a LICENSE at the root alone", "docs/own.md",
                 dict(self.FULL, **{"LICENSE": "x\n", "docs/own.md": "x\n"}))):
            with self.subTest(case=case):
                self.assert_parts("gap", start, ("(1 file", tail), self.inputs("ste-lint", "exclude: %s" % pattern), files)

    def test_an_exclude_of_copied_files_with_a_named_source_passes(self):
        files = dict(self.FULL, **{"my vendor/SKILL.md": "x\n", "my vendor/SOURCE.txt": "x\n",
                                   "third/LICENSE.md": "x\n", "third/deep/notes.md": "x\n"})
        self.assert_pass(self.inputs("ste-lint", "exclude: |", "  my vendor/SKILL.md", "  third/**"), files)

    def test_zizmor_paths_that_leave_out_an_audited_file_is_a_gap(self):
        for left in (".github/actions/x/action.yml", ".github/dependabot.yml"):
            with self.subTest(left=left):
                self.assert_line("gap", "%s: `paths` leaves out %s; delete the input, or add %s"
                                 % (self.at("zizmor"), left, left), self.inputs("zizmor", "paths: .github/workflows"),
                                 dict(self.FULL, **{left: "x: 1\n"}))
        # actions/zizmor/run.sh passes each word of `paths` to zizmor, so a flag there changes the check.
        for flag in ("--no-exit-codes", "--min-severity=high"):
            with self.subTest(flag=flag):
                self.assert_parts("gap", self.at("zizmor"), (flag, "delete"),
                                  self.inputs("zizmor", "paths: %s .github/" % flag))

    def test_zizmor_paths_that_cover_each_audited_file_pass(self):
        files = dict(self.FULL, **{".github/actions/my action/action.yml": "x: 1\n"})
        with self.subTest(case="a block of folders"):
            self.assert_pass(self.inputs("zizmor", "paths: |", "  .github/workflows", "  .github/actions"), files)
        with self.subTest(case="the folder that holds them"):
            self.assert_pass(self.inputs("zizmor", "paths: .github/"), files)

    def test_an_unreadable_input_list_is_unknown(self):
        for case, body in (("no list", None), ("not JSON", "{")):
            with self.subTest(case=case):
                actions = tempfile.mkdtemp(prefix="actions-", dir=RUN_FOLDER)
                self.addCleanup(shutil.rmtree, actions, True)
                if body is not None:
                    with open(os.path.join(actions, "shared-check-inputs.json"), "w", encoding="utf-8") as handle:
                        handle.write(body)
                repo = self.repo(self.child())
                for rel, text in self.FULL.items():
                    repo.write(rel, text)
                probes, out = load_probes(), io.StringIO()
                probes.ACTIONS_DIR = actions  # a fresh module per call: the patch reaches no other case
                with contextlib.redirect_stdout(out):
                    probes.main(["ci", repo.root])
                self.assertIn("  shared-checks: unknown - the list of shared check inputs cannot be read "
                              "(actions/shared-check-inputs.json)", out.getvalue())

    def test_a_called_workflow_counts_through_its_caller(self):
        called = ("on:\n  workflow_call:\njobs:\n  inner:\n    runs-on: ubuntu-latest\n    steps:\n"
                  + self.uses(*self.SHARED_CHECKS))
        call = "    uses: ./.github/workflows/lint.yml%s\n" % LOCAL_OK
        text = self.job(self.green(shared=()), "shared", call, run=None)
        text = self.swap(text, call + "    steps:\n", call)
        files = dict(self.FULL, **{self.LINT_FILE: called})
        with self.subTest(case="a needed caller"):
            self.assert_pass(text, files)
        with self.subTest(case="a caller that the rollup does not need"):
            lines, out = self.lines(self.unneeded(text), files)
            self.assertTrue([line for line in lines if line.startswith("  shared-checks: gap - ")
                             and "is not in the `needs:` of all-jobs-passed" in line], out)

    def test_a_remote_called_workflow_leaves_a_missing_check_unknown(self):
        text = self.green(shared=tuple(one for one in self.SHARED_CHECKS if "/zizmor@" not in one))
        call = "    uses: example/repo/.github/workflows/lint.yml@%s\n" % PIN
        text = self.job(text, "far", call, run=None)
        text = self.swap(text, call + "    steps:\n", call)
        lines, out = self.lines(text)
        self.assertEqual([line.split(" - ")[0] for line in lines], ["  shared-checks: unknown"], out)

    def test_an_unread_workflow_leaves_a_missing_check_unknown(self):
        text = self.green(shared=tuple(one for one in self.SHARED_CHECKS if "/zizmor@" not in one))
        for case, body in (("empty", ""), ("not UTF-8", b"on: push\n# \xff\n")):
            with self.subTest(case=case):
                lines, out = self.lines(text, dict(self.FULL, **{self.LINT_FILE: body}))
                self.assertEqual([line.split(" - ")[0] for line in lines], ["  shared-checks: unknown"], out)

    def test_a_child_that_waits_with_ci_off_is_judged_on_needs_and_inputs_alone(self):
        off = self.swap(self.child(zizmor="        if: ${{ github.event_name == 'merge_group' }}\n"), self.ON_GOOD,
                        "on:\n  workflow_dispatch:\n")
        with self.subTest(case="whole calls: no new miss"):
            self.assert_pass(off, part="no pull request starts it yet (item pull-request)", waits=True)
        with self.subTest(case="not needed"):
            self.assert_line("gap", "%s: job shared is not in the `needs:` of all-jobs-passed; add shared there"
                             % self.action("zizmor"), self.unneeded(off), waits=True)

    def test_a_waiting_child_with_an_unread_on_is_unknown(self):
        off = self.swap(self.child(), self.ON_GOOD, "on:\n  workflow_dispatch:\n")
        other = self.swap(self.OTHER_ON, "  pull_request:\n", "  pull_request: {types: [opened]}\n")
        lines, out = self.lines(off, dict(self.FULL, **{self.LINT_FILE: other}), waits=True)
        self.assertEqual([line.split(" - ")[0] for line in lines], ["  shared-checks: unknown"], out)
        self.assertIn(self.LINT_FILE, lines[0], out)


class ChildCiHangStop(ChildCiSteps, unittest.TestCase):
    """The `hang-stop` item of `ci <child>` (decision hang-stop): every tracked workflow, each job with a `run:` step under
    bin/hang-shell at the fixed path, and no time cap. Most cases add a second workflow, extra.yml, to the green child."""

    EXTRA = ".github/workflows/extra.yml"
    RUN = "      - run: echo x\n"
    CODES = {"pass": (0, "in shape"), "gap": (1, "out"), "unknown": (2, "unknown")}

    @staticmethod
    def wf(*jobs, top=HANG_DEFAULTS):
        return "on:\n  workflow_dispatch:\n" + top + "jobs:\n" + "".join(jobs)

    @classmethod
    def one(cls, steps=HANG_DOWNLOAD + RUN, more="", name="probed"):
        """A job with `steps`; `more` is further job keys."""
        return "  %s:\n    runs-on: ubuntu-latest\n%s    steps:\n%s" % (name, more, steps)

    def extra(self, text):
        return self.repo(self.green()).write(self.EXTRA, text)

    def hang(self, repo, want, *named):
        """The `hang-stop` lines hold the grade `want`, one `want` line holds every name in `named`, and the group agrees."""
        code, out = repo.run("ci")
        lines = [line for line in out.splitlines() if line.startswith("  hang-stop: ")]
        self.assertTrue(lines, "no `hang-stop` item line: %r" % out)
        graded = [line for line in lines if line.startswith("  hang-stop: %s" % want)]
        self.assertTrue(graded, "no `hang-stop: %s` line: %r" % (want, out))
        if want != "gap":
            self.assertEqual(graded, lines, "another `hang-stop` grade beside %s" % want)
        self.assertTrue(any(all(name in line for name in named) for line in graded),
                        "no `%s` line names all of %r: %r" % (want, named, out))
        self.assertEqual((code, head(out)), (self.CODES[want][0], "ci: " + self.CODES[want][1]), out)
        return graded

    @staticmethod
    def indented(block):
        """A top-level block as a job's key."""
        return "".join("    %s\n" % line for line in block.splitlines())

    def test_a_checkout_with_no_silence_stop_for_git_is_a_gap(self):
        checkout = CI_CHECKOUT
        limit, seconds = '  GIT_HTTP_LOW_SPEED_LIMIT: "1"\n', '  GIT_HTTP_LOW_SPEED_TIME: "600"\n'
        steps = HANG_DOWNLOAD + checkout + self.RUN
        for case, text in (
                ("no variable", self.wf(self.one(steps))),
                ("a checkout job with no run step", self.wf(self.one(checkout), top="")),
                ("a quoted ref", self.wf(self.one('      - uses: "%s"  # the tree\n%s' % (CHECKOUT_REF, NO_TOKEN)), top="")),
                ("the limit alone", self.wf(self.one(steps), top="env:\n" + limit + HANG_DEFAULTS)),
                ("the time alone", self.wf(self.one(steps), top="env:\n" + seconds + HANG_DEFAULTS)),
                ("a time of 0, which turns the stop off",
                 self.wf(self.one(steps), top="env:\n" + limit + seconds.replace("600", "0") + HANG_DEFAULTS)),
                ("the two lines only in a comment",
                 self.wf(self.one(steps), top="".join("# %s\n" % line for line in HANG_GIT.splitlines()) + HANG_DEFAULTS)),
                ("the stop on another job only",
                 self.wf(self.one(more=self.indented(HANG_GIT), name="other"), self.one(steps)))):
            with self.subTest(case=case):
                self.hang(self.extra(text), "gap", "probed", "extra.yml", 'GIT_HTTP_LOW_SPEED_LIMIT: "1"',
                          'GIT_HTTP_LOW_SPEED_TIME: "%d"' % _nowindow.HANG_SECONDS_DEFAULT)

    def test_a_silence_stop_that_cannot_be_read_is_unknown(self):
        steps = HANG_DOWNLOAD + CI_CHECKOUT + self.RUN
        for case, top in (
                ("an expression", HANG_GIT.replace('"600"', "${{ vars.LOW_SPEED }}")),
                ("a flow map", "env: {GIT_HTTP_LOW_SPEED_LIMIT: 1, GIT_HTTP_LOW_SPEED_TIME: 600}\n")):
            with self.subTest(case=case):
                self.hang(self.extra(self.wf(self.one(steps), top=top + HANG_DEFAULTS)), "unknown", "probed", "extra.yml")

    def test_a_hang_stopped_child_passes(self):
        step = "      - shell: %s\n        run: echo x\n"
        job_default = "    defaults:\n      run:\n        shell: %s\n" % hang_line()
        checkout = CI_CHECKOUT
        tree = checkout + HANG_DOWNLOAD + self.RUN
        own = ("        env:\n          GIT_HTTP_LOW_SPEED_LIMIT: 1000  # a child's own numbers\n"
               "          GIT_HTTP_LOW_SPEED_TIME: '20'\n")
        pairs = ('env:\n  GIT_CONFIG_COUNT: "2"\n  GIT_CONFIG_KEY_0: http.lowSpeedLimit\n  GIT_CONFIG_VALUE_0: "1"\n'
                 '  GIT_CONFIG_KEY_1: http.lowSpeedTime\n  GIT_CONFIG_VALUE_1: "600"\n')
        # The form a real child writes: the folder above RUNNER_WORKSPACE in its own name, then the file only if it is there.
        real = (hang_line().replace("p=os.path.dirname(os.environ['RUNNER_WORKSPACE'])+",
                                    "w=os.path.dirname(os.environ['RUNNER_WORKSPACE']); p=w+")
                .replace("runpy.run_path(", "os.path.exists(p) and runpy.run_path("))
        for case, text in (
                ("a real child's line", self.wf(self.one(), top="defaults:\n  run:\n    shell: %s\n" % real)),
                ("the workflow default", self.wf(self.one())),
                ("the job default alone", self.wf(self.one(more=job_default), top="")),
                ("a checkout under a top-level silence stop", self.wf(self.one(tree), top=HANG_GIT + HANG_DEFAULTS)),
                ("a checkout under its job's silence stop", self.wf(self.one(tree, more=self.indented(HANG_GIT)))),
                ("a checkout step's own silence stop", self.wf(self.one(checkout + own + HANG_DOWNLOAD + self.RUN))),
                ("a checkout under git config pairs", self.wf(self.one(tree), top=pairs + HANG_DEFAULTS)),
                ("checkout only in a comment and a run block", self.wf(self.one(
                    HANG_DOWNLOAD + "      # - uses: actions/checkout@v4\n      - run: |\n          uses: actions/checkout@v4\n"))),
                ("a job default with no shell keeps the workflow's",
                 self.wf(self.one(more="    defaults:\n      run:\n        working-directory: a\n"))),
                ("a step shell that wraps bash", self.wf(self.one(HANG_DOWNLOAD + step % hang_line(shell="bash")), top="")),
                ("a step shell that wraps pwsh", self.wf(self.one(HANG_DOWNLOAD + step % hang_line(shell="pwsh")))),
                ("an expression default that the step overrides",
                 self.wf(self.one(HANG_DOWNLOAD + step % hang_line(shell="bash")),
                         top="defaults:\n  run:\n    shell: ${{ vars.SHELL }}\n"))):
            with self.subTest(case=case):
                self.hang(self.extra(text), "pass")

    ACTION = ".github/actions/x/action.yml"

    def local_action(self, action, uses, download=HANG_DOWNLOAD, inner=None):
        """The green child, a job that runs the local action `uses` after `download`, `action` as that action's file
        (None: no file) and `inner` as the file of a second action, ./.github/actions/y."""
        repo = self.extra(self.wf(self.one(download + "      - uses: %s%s\n" % (uses, LOCAL_OK))))
        if inner is not None:
            repo.write(self.ACTION.replace("/x/", "/y/"), inner)
        return repo if action is None else repo.write(self.ACTION, action)

    @staticmethod
    def composite(shell):
        return "name: x\nruns:\n  using: composite\n  steps:\n    - run: echo x\n      shell: %s\n" % shell

    def test_a_local_composite_action_runs_its_steps_under_hang_shell(self):
        path, node = "./.github/actions/x", "name: x\nruns:\n  using: node20\n  main: index.js\n"
        for case, want, action, uses in (
                ("a composite step with shell bash", "gap", self.composite("bash"), path),
                ("a composite step with the hang line", "pass", self.composite(hang_line(shell="bash")), path),
                ("a local node action", "pass", node, path),
                ("no action file", "unknown", None, path),
                ("a flow-style action file", "unknown",
                 "name: x\nruns: {using: composite, steps: [{run: echo x, shell: bash}]}\n", path),
                ("a path with an expression", "unknown", self.composite(hang_line(shell="bash")),
                 "./.github/actions/${{ vars.ACTION }}")):
            with self.subTest(case=case):
                self.hang(self.local_action(action, uses), want)
        wrapped = self.composite(hang_line(shell="bash"))
        outer = "name: x\nruns:\n  using: composite\n  steps:\n    - uses: ./.github/actions/y%s\n" % LOCAL_OK
        with self.subTest(case="a nested action's step with shell bash"):
            self.hang(self.local_action(outer, path, inner=self.composite("bash")), "gap")
        with self.subTest(case="only the action runs, and the job downloads nothing"):
            self.hang(self.local_action(wrapped, path, download=""), "gap")
        with self.subTest(case="a time cap on a composite step"):
            self.hang(self.local_action(wrapped + "      timeout-minutes: 5\n", path), "gap")

    def published(self):
        """(the `defaults:` block, the download step) as section "Hang stop in a child repo" of the skill publishes them."""
        blocks = snippet_blocks("## Hang stop in a child repo")
        self.assertEqual(len(blocks), 2, "the section no longer holds the line and the download step")
        return blocks

    def test_the_published_hang_stop_text_passes(self):
        defaults, download = self.published()
        # The block gives git's silence stop above `defaults:`, so a child that copies it gets both.
        self.assertIn(HANG_GIT, defaults.split("defaults:")[0], "the published block does not give git's silence stop above `defaults:`")
        download += CI_CHECKOUT
        value = defaults.split("shell: ", 1)[1].rstrip("\n")
        double = '"%s"' % value.replace("\\", "\\\\").replace('"', '\\"')
        for case, shell in (("as published", value), ("in YAML single quotes", "'%s'" % value.replace("'", "''")),
                            ("in YAML double quotes", double)):
            with self.subTest(case=case):
                top = self.swap(defaults, value, shell)
                self.hang(self.extra(self.wf(self.one(download + self.RUN), top=top)), "pass")

    def test_the_published_child_templates_pass_under_the_published_line(self):
        defaults = self.published()[0]
        for case, heading, mark in (
                ("3a", "## 3a. Run a slow check only on its inputs", "\n  slow-check:\n"),
                ("5a shards", "## 5a. Skip every job on a draft", "- run: npm ci\n"),
                ("queue-deferred", "## 5a. Skip every job on a draft", "\n  queue-deferred:\n")):
            with self.subTest(case=case):
                found = [block for block in snippet_blocks(heading) if mark in block]
                self.assertEqual(len(found), 1, "no single template holds %r" % mark)
                text = found[0]
                if not re.search(r"^defaults:", text, re.M):
                    text = self.swap(text, "jobs:\n", defaults + "jobs:\n")
                out = self.extra(text).run("ci")[1]
                lines = [line for line in out.splitlines() if line.startswith("  hang-stop: ")]
                self.assertEqual([line.split(" - ")[0] for line in lines], ["  hang-stop: pass"], out)

    def test_a_time_cap_is_a_gap_at_its_line(self):
        uses = CI_CHECKOUT
        cont = "      - run: |\n          echo a \\\n            b \\\n            c\n"
        for case, text in (
                ("on a job", self.wf(self.one(uses, more="    timeout-minutes: 5\n"), top="")),
                ("on a step", self.wf(self.one(uses + "        timeout-minutes: 5\n"), top="")),
                ("as a step's first key", self.wf(self.one("      - timeout-minutes: 5\n        uses: a/b@%s\n" % PIN), top="")),
                ("after continued lines", self.wf(self.one(HANG_DOWNLOAD + cont + "        timeout-minutes: 5\n"))),
                ("after a lone quote in a name",
                 self.wf(self.one("      - name: Don't stop\n        uses: a/b@%s\n        timeout-minutes: 5\n" % PIN), top="")),
                ("after a hash inside a string",
                 self.wf(self.one('      - name: "a # b"\n        uses: a/b@%s\n        timeout-minutes: 5\n' % PIN), top=""))):
            with self.subTest(case=case):
                number = next(n for n, line in enumerate(text.split("\n"), 1) if "timeout-minutes" in line)
                self.hang(self.extra(text), "gap", "probed", "extra.yml:%d" % number)

    def test_time_cap_words_that_cap_nothing_pass(self):
        for case, step in (
                ("a comment", "      # timeout-minutes: 5\n"),
                ("a run block body", "      - run: |\n          timeout-minutes: 5\n          echo '/* # //'\n"),
                ("a quoted name", '      - name: "timeout-minutes: 5"\n        run: echo x\n'),
                ("an action input", "      - uses: a/b@%s\n        with:\n          timeout-minutes: 5\n" % PIN)):
            with self.subTest(case=case):
                self.hang(self.extra(self.wf(self.one(HANG_DOWNLOAD + step + self.RUN))), "pass")
        with self.subTest(case="a matrix key"):
            matrix = "    strategy:\n      matrix:\n        timeout-minutes: [5]\n"
            self.hang(self.extra(self.wf(self.one(more=matrix))), "pass")

    def test_a_run_step_outside_hang_shell_is_a_gap(self):
        mention = 'python3 -I -c "print(\'/_actions/swlshiv/claude-settings/stable/bin/hang-shell\')" {0}'
        step = HANG_DOWNLOAD + "      - shell: %s\n        run: echo x\n"
        for case, text in (
                ("no shell anywhere", self.wf(self.one(), top="")),
                ("a job default over the workflow's",
                 self.wf(self.one(more="    defaults:\n      run:\n        shell: bash\n"))),
                ("a step shell over the default", self.wf(self.one(step % "bash"))),
                ("a later step shell over the default", self.wf(self.one(HANG_DOWNLOAD + self.RUN + "      - shell: bash\n        run: echo x\n"))),
                ("a step shell line at the child's own path", self.wf(self.one(
                    step % hang_line("/bin/hang-shell", var="GITHUB_WORKSPACE", shell="bash")))),
                ("a step shell line that wraps nothing", self.wf(self.one(step % "bash -e {0}"))),
                ("a quoted shell key", self.wf(self.one(HANG_DOWNLOAD + '      - "shell": bash\n        run: echo x\n'))),
                ("a default that only names the wrapper", self.wf(self.one(), top="defaults:\n  run:\n    shell: %s\n" % mention)),
                ("the default only in a comment",
                 self.wf(self.one(), top="".join("# %s\n" % line for line in HANG_DEFAULTS.splitlines()))),
                ("the default only in a run block",
                 self.wf(self.one(HANG_DOWNLOAD + "      - run: |\n          shell: %s\n" % hang_line()), top=""))):
            with self.subTest(case=case):
                self.hang(self.extra(text), "gap", "probed", "extra.yml")

    def test_a_hang_shell_line_at_another_path_is_a_gap(self):
        fixed = "/_actions/swlshiv/claude-settings/stable/bin/hang-shell"
        for case, line in (
                ("a glob", hang_line(fixed.replace("stable", "*"))),
                ("another ref", hang_line(fixed.replace("stable", "main"))),
                ("another repo", hang_line(fixed.replace("swlshiv", "someone"))),
                ("the child's own checkout", hang_line("/bin/hang-shell", var="GITHUB_WORKSPACE")),
                ("the fixed tail under the child's checkout", hang_line(var="GITHUB_WORKSPACE")),
                ("the fixed path only in an unused string",
                 hang_line("/bin/hang-shell", var="GITHUB_WORKSPACE").replace("; p=", "; q='%s'; p=" % fixed))):
            with self.subTest(case=case):
                self.hang(self.extra(self.wf(self.one(), top="defaults:\n  run:\n    shell: %s\n" % line)),
                          "gap", "probed", "extra.yml")

    def test_claude_settings_reads_the_wrapper_from_its_own_checkout(self):
        from test_workflow_steps import WORKFLOW_SHELL_LINE  # a copy of this repo's own line, which names bash
        line = "defaults:\n  run:\n    shell: %s\n" % WORKFLOW_SHELL_LINE.replace(" bash {0}", " {0}")
        # Both workflows hold the parent's line, and the extra job holds no `uses:`: its own checkout has the wrapper.
        repo = settings_copy(self).write(self.WORKFLOW, self.swap(self.green(), HANG_DEFAULTS, line))
        repo.git("remote", "add", "origin", self.ORIGIN % "claude-settings")
        repo.write(self.EXTRA, self.wf(self.one(self.RUN), top=line))
        self.hang(repo, "pass")

    def test_a_run_job_with_no_claude_settings_action_is_a_gap(self):
        ref = "swlshiv/claude-settings/actions/push-skip@stable"
        for case, steps in (
                ("none", ""),
                ("commented", "      # - uses: %s\n" % ref),
                ("another ref", "      - uses: %s\n" % ref.replace("@stable", "@main")),
                ("another repo", "      - uses: %s\n" % ref.replace("swlshiv", "someone")),
                ("only in a run block", "      - run: |\n          uses: %s\n" % ref),
                ("only in a string", '      - run: echo "uses: %s"\n' % ref)):
            with self.subTest(case=case):
                self.hang(self.extra(self.wf(self.one(steps + self.RUN))), "gap", "probed", "extra.yml")
        with self.subTest(case="only in another job"):
            graded = self.hang(self.extra(self.wf(self.one(name="other"), self.one(self.RUN))), "gap", "probed", "extra.yml")
            self.assertFalse([line for line in graded if "other" in line], graded)

    def test_any_claude_settings_step_at_stable_downloads_the_wrapper(self):
        ref = "swlshiv/claude-settings/actions/push-skip@stable"
        for case, step in (
                ("an `if: false` step", "      - if: false\n        uses: %s\n" % ref),
                ("a quoted ref with a comment", '      - uses: "%s"  # download\n' % ref),
                ("an action outside actions/", "      - uses: swlshiv/claude-settings/tools/x@stable\n")):
            with self.subTest(case=case):
                self.hang(self.extra(self.wf(self.one(step + self.RUN))), "pass")

    def test_a_workflow_or_job_with_no_run_step_needs_no_hang_shell(self):
        call = "  called:\n    uses: example/x/.github/workflows/y.yml@%s\n" % PIN
        uses = self.one("      - uses: %s\n        with:\n          persist-credentials: false\n          path: 'run: x'\n"
                        % CHECKOUT_REF)
        for case, text in (("only `uses:` steps", self.wf(uses, top=HANG_GIT)),
                           ("a reusable-workflow call", self.wf(call, top=""))):
            with self.subTest(case=case):
                self.hang(self.extra(text), "pass")

    def test_a_shell_that_is_an_expression_is_unknown(self):
        expr = "${{ matrix.shell }}"
        for case, text in (
                ("on a step", self.wf(self.one(HANG_DOWNLOAD + "      - shell: %s\n        run: echo x\n" % expr))),
                ("a job default", self.wf(self.one(more="    defaults:\n      run:\n        shell: %s\n" % expr))),
                ("the workflow default", self.wf(self.one(), top="defaults:\n  run:\n    shell: %s\n" % expr))):
            with self.subTest(case=case):
                self.hang(self.extra(text), "unknown", "probed", "extra.yml")

    def test_a_workflow_the_reader_cannot_read_is_unknown(self):
        with self.subTest(case="flow-style jobs"):
            flow = self.wf("  probed: {runs-on: ubuntu-latest, steps: [{run: echo x}]}\n", top="")
            self.hang(self.extra(flow), "unknown", "extra.yml")
        with self.subTest(case="steps at another indent"):
            code, out = self.extra(self.wf(self.one("    - run: echo x\n"), top="")).run("ci")
            lines = [line for line in out.splitlines() if line.startswith("  hang-stop: ")]
            self.assertTrue(lines, "no `hang-stop` item line: %r" % out)
            self.assertTrue(any("extra.yml" in line and not line.startswith("  hang-stop: pass") for line in lines),
                            "a `run:` step the reader missed reads as no `run:` step: %r" % out)
            self.assertIn(code, (1, 2), out)
        with self.subTest(case="not UTF-8"):
            repo = self.extra(self.wf(self.one()))
            with open(os.path.join(repo.root, *self.EXTRA.split("/")), "wb") as handle:
                handle.write(b"# \xff\n")
            self.hang(repo, "unknown", "extra.yml")


class ChildCiCommandCaps(ChildCiSteps, unittest.TestCase):
    """The `hang-stop` item of `ci <child>` on a time cap in a command (decision hang-stop): `timeout` and `gtimeout` in a
    `run:` script or a script that a step calls, and a runner's cap on its whole run."""

    EXTRA, RUN, ACTION, CODES = (ChildCiHangStop.EXTRA, ChildCiHangStop.RUN, ChildCiHangStop.ACTION,
                                 ChildCiHangStop.CODES)
    wf, one = ChildCiHangStop.__dict__["wf"], ChildCiHangStop.__dict__["one"]
    extra, hang = ChildCiHangStop.extra, ChildCiHangStop.hang
    composite = ChildCiHangStop.__dict__["composite"]

    @staticmethod
    def block(script, more=""):
        """A block-scalar `run:` step that holds `script`; `more` is further step keys."""
        return "      - run: |\n%s%s" % ("".join("          %s\n" % line for line in script.split("\n")), more)

    def ran(self, script, files=None, more=""):
        """The green child and a job that runs `script`, with `files` {path: text} tracked."""
        repo = self.extra(self.wf(self.one(HANG_DOWNLOAD + self.block(script, more))))
        for path, text in (files or {}).items():
            repo.write(path, text)
        return repo

    def capped(self, repo, *named):
        return self.hang(repo, "gap", "caps", *named)

    def test_a_timeout_command_in_a_run_script_is_a_gap(self):
        for case, script, shown in (
                ("plain", "timeout 600 npm test", "timeout 600 npm test"),
                ("gtimeout", "gtimeout 60 make x", "gtimeout 60"),
                ("under sudo, with a flag value", "sudo timeout -k 10 100 x", "timeout -k 10 100"),
                ("by path, with a long flag", "/usr/bin/timeout --signal=KILL 30 x", "timeout --signal=KILL 30"),
                ("a duration in a variable", 'timeout "$LIMIT" x', "timeout"),
                ("a continued line", "timeout 5m \\\n  npm test", "timeout 5m"),
                ("in a substitution", 'out="$(timeout 9 x)"', "timeout 9"),
                ("after then", "if true; then timeout 9 x; fi", "timeout 9"),
                ("in a case arm", 'case "$1" in\n  a) timeout 9 x ;;\nesac', "timeout 9"),
                ("in a function", "f() { timeout 9 x; }\nf", "timeout 9"),
                ("in bash -c", 'bash -c "timeout 9 x"', "timeout 9"),
                ("after a lone &", "serve & timeout 9 x", "timeout 9"),
                ("after comment openers in a string", "echo '/* // #'; timeout 9 x", "timeout 9"),
                ("after a lone quote in text", "echo '<p>Don'\\''t</p>'; timeout 9 x", "timeout 9"),
                ("a test run in a wait loop", "timeout 600 bash -c 'until npm test; do sleep 5; done'", "timeout 600"),
                ("an install that a sleeping loop retries",
                 "for i in 1 2 3; do timeout 600 npm ci && break; sleep 5; done", "timeout 600 npm ci"),
                ("an install retried with `while !`", "while ! timeout 60 npm ci; do sleep 5; done", "timeout 60 npm ci"),
                ("a fetch retried", "for i in 1 2 3; do timeout 300 git fetch origin main && break; sleep 5; done",
                 "timeout 300 git fetch"),
                ("a package install retried in sh -c",
                 'for i in 1 2 3; do timeout 130 sh -c "apt-get update && apt-get install -y make" && break; sleep 5; done',
                 "timeout 130 sh -c"),
                ("an image pull retried", "for i in 1 2 3; do timeout 600 docker pull img && break; sleep 5; done",
                 "timeout 600 docker pull"),
                ("a make check retried", "for i in 1 2 3; do timeout 1200 make check && break; sleep 5; done",
                 "timeout 1200 make check"),
                ("a script retried", "for i in 1 2 3; do timeout 600 ./scripts/e2e.sh && break; sleep 5; done",
                 "timeout 600 ./scripts/e2e.sh"),
                ("a curl redirected to a file, retried",
                 "for i in 1 2 3; do timeout 600 curl -fsSL URL > t.tgz && break; sleep 5; done",
                 "timeout 600 curl -fsSL URL"),
                ("a curl piped into an unpack, retried",
                 "for i in 1 2 3; do timeout 600 curl -fsSL URL | tar xz && break; sleep 5; done",
                 "timeout 600 curl -fsSL URL"),
                ("a curl redirected to a file in a wait loop",
                 "timeout 600 bash -c 'until curl -fsSL URL > t.tgz; do sleep 5; done'", "timeout 600"),
                ("a test run in a container, in a wait loop",
                 "timeout 600 bash -c 'until docker compose exec -T app npm test; do sleep 5; done'", "timeout 600"),
                ("under xvfb-run", "xvfb-run -a timeout 600 npm test", "timeout 600 npm test"),
                ("under stdbuf", "stdbuf -oL timeout 600 npm test", "timeout 600 npm test"),
                ("in bash with options before -c", 'bash -euo pipefail -c "timeout 9 x"', "timeout 9")):
            with self.subTest(case=case):
                self.capped(self.ran(script), "probed", "extra.yml", shown)

    def test_a_cap_in_a_script_that_a_step_calls_is_a_gap(self):
        for case, call, path, more in (
                ("an interpreter's operand", "bash tools/a.sh", "tools/a.sh", ""),
                ("a path", "./tools/a.sh", "tools/a.sh", ""),
                ("under working-directory", "./a.sh", "tools/a.sh", "        working-directory: tools\n"),
                ("a quoted path with a space", 'bash "my tools/a b.sh"', "my tools/a b.sh", ""),
                ("an operand after shell options", "bash -euo pipefail tools/a.sh", "tools/a.sh", ""),
                ("under a wrapper", "xvfb-run -a tools/a.sh", "tools/a.sh", "")):
            with self.subTest(case=case):
                repo = self.ran(call, {path: "#!/bin/sh\ntimeout 600 npm test\n"}, more)
                self.capped(repo, "probed", path, "timeout 600 npm test")
        with self.subTest(case="a test run in a test script"):
            repo = self.ran("bash tests/run.sh", {"tests/run.sh": "#!/bin/sh\ntimeout 600 npm test\n"})
            self.capped(repo, "probed", "tests/run.sh", "timeout 600 npm test")

    def test_a_cap_in_a_local_action_step_is_a_gap(self):
        action = self.composite(hang_line(shell="bash")).replace("run: echo x", "run: timeout 600 npm test")
        repo = self.extra(self.wf(self.one(HANG_DOWNLOAD + "      - uses: ./.github/actions/x\n")))
        self.capped(repo.write(self.ACTION, action), "probed", "action.yml", "timeout 600 npm test")

    CONFIG = "playwright.config.ts"
    HEAD = "import { defineConfig } from '@playwright/test';\nexport default defineConfig({\n"

    def config(self, body):
        return self.repo(self.green()).write(self.CONFIG, self.HEAD + body + "\n});\n")

    def test_a_cap_on_a_whole_playwright_run_is_a_gap(self):
        for case, body in (
                ("a product of numbers", "  globalTimeout: 60 * 60 * 1000,"),
                ("after a lone quote in a comment", "  // Don't stop\n  globalTimeout: 600000,"),
                ("after comment openers in a string", "  grep: '/* // #',\n  globalTimeout: 600000,")):
            with self.subTest(case=case):
                self.hang(self.config(body), "gap", "`globalTimeout`", self.CONFIG)
        for case, flag in (("flag with =", "--global-timeout=600000"), ("flag with a space", "--global-timeout 600000")):
            with self.subTest(case=case):
                self.hang(self.ran("npx playwright test " + flag), "gap", "probed", "`--global-timeout`", "extra.yml")

    def test_a_cap_that_cannot_be_read_is_unknown(self):
        with self.subTest(case="a called script that is not UTF-8"):
            repo = self.ran("bash tools/a.sh", {"tools/a.sh": "x\n"})
            with open(os.path.join(repo.root, "tools", "a.sh"), "wb") as handle:
                handle.write(b"# \xff\n")
            self.hang(repo, "unknown", "probed", "tools/a.sh")
        with self.subTest(case="a globalTimeout that is a name"):
            self.hang(self.config("  globalTimeout: LIMIT,"), "unknown", "`globalTimeout: LIMIT`", self.CONFIG)
        with self.subTest(case="a script that does not parse as shell"):
            self.hang(self.ran('bash "tools/a.sh'), "unknown", "probed")
        with self.subTest(case="a called script with a command that does not parse"):
            script = "echo '<p>Don'\\''t</p> # //'\ntimeout 600 npm test\n"
            self.hang(self.ran("bash tools/a.sh", {"tools/a.sh": script}), "unknown", "tools/a.sh")

    def test_timeout_words_that_cap_nothing_pass(self):
        fn = 'timeout -k 5 30 sh -c "$fn"'
        for case, script, files in (
                ("a comment", "# timeout 5 x\necho x", None),
                ("a quoted string", 'echo "timeout 5 x"', None),
                ("a heredoc body with a lone quote", "cat <<'EOF'\ntimeout 5 x\nDon't\nEOF", None),
                ("a commit message", 'git commit -m "timeout 5 x"', None),
                ("a lookup", "command -v timeout", None),
                ("the version", "timeout --version", None),
                ("a duration of 0", "timeout 0 x", None),
                ("a curl limit", "curl --max-time 20 https://example.invalid", None),
                ("a pip option", "pip install --timeout 60 x", None),
                ("a warm-up loop under timeout", "timeout 60 bash -c 'until curl -sf URL; do sleep 1; done'", None),
                ("a probe in a loop that sleeps",
                 "for i in 1 2 3; do timeout 2 bash -c '</dev/tcp/localhost/3000' && break; sleep 1; done", None),
                ("a wget probe in a loop that sleeps",
                 "for i in 1 2 3; do timeout 5 wget -q --spider URL && break; sleep 1; done", None),
                ("a database probe retried with `while !`", "while ! timeout 5 pg_isready; do sleep 1; done", None),
                ("a port probe in sh -c in a loop",
                 'for i in 1 2 3; do timeout 2 sh -c "nc -z localhost 3000" && break; sleep 1; done', None),
                ("a curl read through `grep -q`",
                 "timeout 60 bash -c 'until curl -s URL | grep -q ok; do sleep 2; done'", None),
                ("a database probe in a container",
                 "timeout 60 bash -c 'until docker compose exec -T db pg_isready; do sleep 2; done'", None),
                ("a ping with flags after it",
                 "timeout 60 bash -c 'until mysqladmin ping -h 127.0.0.1 --silent; do sleep 2; done'", None),
                ("a test of what a curl answers",
                 """timeout 60 bash -c 'until [ -n "$(curl -sf URL)" ]; do sleep 2; done'""", None),
                ("a curl sent to /dev/null, retried",
                 "for i in 1 2 3; do timeout 5 curl -sf URL > /dev/null 2>&1 && break; sleep 1; done", None),
                ("an empty script", "bash tools/a.sh", {"tools/a.sh": ""}),
                ("a script that nothing calls", "echo x", {"tools/a.sh": "timeout 600 npm test\n"}),
                ("an install case in a test script", "bash tests/run.sh",
                 {"tests/run.sh": "timeout 60 bash ./install.sh\n%s\n" % fn})):
            with self.subTest(case=case):
                self.hang(self.ran(script, files), "pass")
        with self.subTest(case="a step name"):
            step = HANG_DOWNLOAD + '      - name: "timeout 5 x"\n        run: echo x\n'
            self.hang(self.extra(self.wf(self.one(step))), "pass")

    def test_playwright_limits_of_one_test_pass(self):
        for case, body in (
                ("per test and per assert", "  timeout: 30000,\n  expect: { timeout: 5000 },"),
                ("a globalTimeout of 0", "  globalTimeout: 0,"),
                ("in a line comment", "  // globalTimeout: 600000,"),
                ("in a block comment", "  /* globalTimeout: 600000, */"),
                ("in a string", "  grep: 'globalTimeout: 600000',"),
                ("in a multi-line template literal", "  name: `a\n  globalTimeout: 600000,\n  b`,")):
            with self.subTest(case=case):
                self.hang(self.config(body), "pass")


class ChildCiScopeFlag(ChildCiSteps, unittest.TestCase):
    """The `scope-flag` item of `ci <child>` (skill ci-hygiene, steps 3, 16 and 19): a scope output must not turn a check
    off on a push, the daily run, a hand-started run or a failed scope job."""

    OTHER_EVENTS = "  push:\n  schedule:\n    - cron: '0 6 * * *'\n  workflow_dispatch:\n"
    SHELL = "      - id: d\n        env:\n          EVENT: ${{ github.event_name }}\n        run: |\n"
    FULL = "needs.s.outputs.full == 'true'"
    PR_ONLY = ('if [ "$EVENT" = pull_request ]; then echo "full=true" >> "$GITHUB_OUTPUT"; fi',)
    ALL_EVENTS = ("a push", "the daily run", "a hand-started run")
    ESCAPE = "!= 'pull_request'"

    def scoped(self, script=PR_ONLY, test=FULL, outputs=("full",), job_if=None, job_env="", step_more="",
               needed=True, reads_needed=True, events=OTHER_EVENTS, detect=None, steps=None):
        """The green child, a job `s` whose step `d` runs `script` and sets `outputs`, and a job `reads` behind it whose
        `npm test` step has `test` as its `if:`. `detect` replaces the step of `s`, `steps` the steps of `reads`."""
        text = self.swap(self.green(), self.ON_GOOD, self.ON_GOOD + events)
        head = self.GUARD + "    outputs:\n" + "".join(
            "      %s: ${{ steps.d.outputs.%s }}\n" % (name, name) for name in outputs)
        detect = detect or self.SHELL + "".join("          %s\n" % line for line in script)
        text = self.job(text, "s", head, needed=needed, run=None, more=HANG_DOWNLOAD + detect)
        head = "    needs: s\n" + (self.GUARD if job_if is None else "    if: ${{ %s }}\n" % job_if) + job_env
        if steps is None:
            steps = "      - %srun: npm test\n%s" % ("if: %s\n        " % test if test else "", step_more)
        return self.repo(self.job(text, "reads", head, needed=reads_needed, run=None, more=HANG_DOWNLOAD + steps))

    def flagged(self, repo, grade, *named):
        """One `scope-flag` line of `grade` names each of `named`; a gap turns the group out, and `pass` is alone.
        The group's other items are not judged: `queue-ready` cannot read a step that an output gates."""
        code, out = repo.run("ci")
        lines = [line for line in out.splitlines() if line.startswith("  scope-flag: ")]
        self.assertTrue(lines, "no `scope-flag` item line: %r" % out)
        graded = [line for line in lines if line.startswith("  scope-flag: %s" % grade)]
        if grade != "gap":
            self.assertEqual(graded, lines, "another `scope-flag` grade than %s: %r" % (grade, out))
        self.assertTrue(any(all(name in line for name in named) for line in graded),
                        "no `%s` line names all of %r: %r" % (grade, named, out))
        if grade == "gap":
            self.assertEqual((code, head(out)), (1, "ci: out"), out)

    def fine(self, repo, *named):
        self.flagged(repo, "pass", *named)

    def edit(self, test):
        """The edit the line prints for the comparison `test`, kept as written."""
        return "`(%s || github.event_name != 'pull_request')`" % test

    def test_a_flag_that_only_a_pull_request_sets_is_a_gap(self):
        by_if = ('      - id: d\n        if: github.event_name == \'pull_request\'\n'
                 '        run: echo "full=true" >> "$GITHUB_OUTPUT"\n')
        out = 'echo "full=$full" >> "$GITHUB_OUTPUT"'
        in_branch = ("full=false", 'if [ "$EVENT" = pull_request ]; then full=true; fi', out)
        for case, kwargs in (
                ("the output step's `if:`", {"detect": by_if}),
                ("written only in the pull_request branch", {}),
                ("false by default, true in the branch", {"script": in_branch}),
                ("the same, tested `!= 'false'`", {"script": in_branch, "test": "needs.s.outputs.full != 'false'"}),
                ("a skip flag, true by default", {
                    "script": ("skip=true", 'if [ "$EVENT" = pull_request ]; then skip=false; fi',
                               'echo "skip=$skip" >> "$GITHUB_OUTPUT"'),
                    "outputs": ("skip",), "test": "needs.s.outputs.skip != 'true'"}),
                ("tested against another word", {"test": "needs.s.outputs.full == 'all'"}),
                ("a bare output", {"test": "needs.s.outputs.full"})):
            with self.subTest(case=case):
                ref = "needs.s.outputs.%s" % kwargs.get("outputs", ("full",))[0]
                test = kwargs.get("test", self.FULL)
                written = [self.edit(test)] if case in ("a skip flag, true by default", "tested against another word") else []
                self.flagged(self.scoped(**kwargs), "gap", "job reads", ref, self.ESCAPE, *written, *self.ALL_EVENTS)
        with self.subTest(case="two flags, one tested for a word"):
            script = ('if [ "$EVENT" = pull_request ]; then printf \'code=true\\nsuites=all\\n\' >> "$GITHUB_OUTPUT"; fi',)
            test = ("needs.s.outputs.code == 'true' && (needs.s.outputs.suites == 'all' "
                    "|| contains(needs.s.outputs.suites, ' x'))")
            repo = self.scoped(script=script, outputs=("code", "suites"), test=test)
            self.flagged(repo, "gap", "job reads", "needs.s.outputs.code", *self.ALL_EVENTS)

    def test_a_flag_that_the_daily_run_sets_false_is_a_gap(self):
        script = ("full=true", 'if [ "$EVENT" = schedule ]; then full=false; fi',
                  'echo "full=$full" >> "$GITHUB_OUTPUT"')
        self.flagged(self.scoped(script=script), "gap", "job reads", "needs.s.outputs.full", "the daily run")

    def test_a_job_that_a_flag_turns_off_is_a_gap(self):
        with self.subTest(case="the job's `if:`"):
            repo = self.scoped(job_if="!github.event.pull_request.draft && " + self.FULL, test=None)
            self.flagged(repo, "gap", "job reads skips", "needs.s.outputs.full", *self.ALL_EVENTS)
        with self.subTest(case="through the job's env"):
            repo = self.scoped(job_env="    env:\n      WORK: ${{ %s }}\n" % self.FULL, test="env.WORK == 'true'")
            self.flagged(repo, "gap", "job reads", "needs.s.outputs.full", *self.ALL_EVENTS)

    def test_a_step_that_a_failed_scope_job_turns_off_is_a_gap_when_the_rollup_lacks_it(self):
        repo = self.scoped(script=('echo "full=true" >> "$GITHUB_OUTPUT"',), needed=False,
                           job_if="!cancelled() && !github.event.pull_request.draft")
        self.flagged(repo, "gap", "job reads", "job s fails", "does not need s")

    def test_a_flag_whose_source_cannot_be_read_is_unknown(self):
        picked = self.SHELL + "          python3 pick.py\n"
        for case, kwargs in (
                ("a program sets it", {"detect": picked}),
                ("a form that is not read", {"test": "fromJSON(needs.s.outputs.full)"})):
            with self.subTest(case=case):
                self.flagged(self.scoped(**kwargs), "unknown", "job reads", "needs.s.outputs.full", self.ESCAPE)
        with self.subTest(case="two flags, the second comparison fails"):
            repo = self.scoped(detect=picked, outputs=("skip", "suites"),
                               test="needs.s.outputs.skip != 'true' && needs.s.outputs.suites == 'all'")
            self.flagged(repo, "unknown", "job reads", self.edit("needs.s.outputs.suites == 'all'"))

    def test_a_flag_that_a_skipped_block_may_set_true_is_unknown(self):
        out = 'echo "full=$full" >> "$GITHUB_OUTPUT"'
        for case, script in (
                ("a `case` on the event", ("full=false", 'case "$EVENT" in',
                                           '  pull_request) git diff --quiet "$BASE" -- src || full=true ;;',
                                           "  *) full=true ;;", "esac", out)),
                ("an `if` on the ref", ("full=false", 'if [ "$GITHUB_REF" = refs/heads/main ]; then full=true; fi', out)),
                ("a `case` behind `do`",
                 ("full=false", 'for f in $files; do case "$f" in src/*) full=true ;; esac; done', out))):
            with self.subTest(case=case):
                self.flagged(self.scoped(script=script), "unknown", "job reads", "needs.s.outputs.full", self.ESCAPE)

    def test_text_in_a_scope_script_that_looks_like_shell_is_not_read(self):
        for case, text in (
                ("comment openers in a string", ("echo '/* // #'",)),
                ("a lone quote in text", ("echo '<p>Don'\\''t</p>'",)),
                ("a string of several lines that holds an `if`",
                 ('notes="first', 'if [ "$EVENT" = push ]; then', 'last"'))):
            with self.subTest(case=case, flag="only a pull request sets it"):
                self.flagged(self.scoped(script=text + self.PR_ONLY), "gap", "job reads", "needs.s.outputs.full")
            with self.subTest(case=case, flag="true by default"):
                script = ("full=true", *text, 'echo "full=$full" >> "$GITHUB_OUTPUT"')
                self.fine(self.scoped(script=script))

    def test_one_line_names_a_flag_that_many_jobs_read(self):
        repo = self.scoped(detect=self.SHELL + "          python3 pick.py\n")
        with open(os.path.join(repo.root, *self.WORKFLOW.split("/")), encoding="utf-8") as handle:
            text = handle.read()
        for name in ("reads-two", "reads-three"):
            text = self.job(text, name, "    needs: s\n" + self.GUARD, run=None,
                            more=HANG_DOWNLOAD + "      - if: %s\n        run: npm test\n" % self.FULL)
        out = repo.write(self.WORKFLOW, text).run("ci")[1]
        lines = [line for line in out.splitlines() if line.startswith("  scope-flag: ")]
        self.assertEqual(len(lines), 1, "one flag, more than one `scope-flag` line: %r" % out)
        self.assertRegex(lines[0], r"unknown.*\b3\b", "the line gives no count of the 3 jobs: %r" % out)

    def test_a_scope_test_that_runs_the_check_on_other_events_passes(self):
        out = 'echo "full=$full" >> "$GITHUB_OUTPUT"'
        narrowed = ("full=true", 'if [ "$EVENT" = pull_request ]; then git diff --quiet "$BASE" -- src && full=false; fi',
                    out)
        chain = ('if [ "$EVENT" = push ]; then',
                 "  printf 'full=true\\n' >> \"$GITHUB_OUTPUT\"",
                 'elif [ "$EVENT" = pull_request ]; then',
                 '  if git show "$BASE":scope.sh > "$RUNNER_TEMP/scope.sh"; then',
                 '    sh "$RUNNER_TEMP/scope.sh" "$BASE" >> "$GITHUB_OUTPUT"',
                 "  fi",
                 "else",
                 "  printf 'full=true\\n' >> \"$GITHUB_OUTPUT\"   # dispatch runs everything",
                 "fi")
        partner = ("tests=true", "readers=", 'echo "tests=$tests" >> "$GITHUB_OUTPUT"',
                   'echo "readers=$readers" >> "$GITHUB_OUTPUT"')
        cache = ("      - id: c\n        uses: actions/cache@v4\n"
                 "      - if: steps.c.outputs.cache-hit != 'true'\n        run: npm test\n")
        other = 'if [ "$EVENT" != pull_request ] || [ -z "$BASE" ]; then '
        either = ("full=false", other + "full=true; fi", out)
        early = (other + 'echo "full=true" >> "$GITHUB_OUTPUT"; exit 0; fi', 'echo "full=false" >> "$GITHUB_OUTPUT"')
        hung = ("full=false", '[ "$EVENT" != pull_request ] || [ -z "$BASE" ] && full=true', out)
        for case, kwargs in (
                ("an `||` with a second test", {"script": either}),
                ("the same, as an early exit", {"script": early}),
                ("the same, on one line with `&&`", {"script": hung}),
                ("`!= 'false'`", {"test": "needs.s.outputs.full != 'false'"}),
                ("or not a pull request", {"test": "%s || github.event_name != 'pull_request'" % self.FULL}),
                ("true by default, a diff sets false", {"script": narrowed}),
                ("a `case` behind `do` in the pull_request arm", {"script": (
                    "full=true",
                    'if [ "$EVENT" = pull_request ]; then full=false; for f in $files; do case "$f" in a) : ;; esac; done; '
                    "full=false; fi", out)}),
                ("a `case` behind `then` in the pull_request arm", {"script": (
                    "full=true",
                    'if [ "$EVENT" = pull_request ]; then if [ -n "$B" ]; then case "$B" in a) : ;; esac; fi; '
                    "full=false; fi", out)}),
                ("an event if-chain with else true", {"script": chain}),
                ("a failed scope job or true", {
                    "script": narrowed, "test": "env.WORK == 'true'",
                    "job_env": "    env:\n      WORK: ${{ needs.s.result != 'success' || %s }}\n" % self.FULL}),
                ("a partner step", {
                    "script": partner, "outputs": ("tests", "readers"),
                    "test": "needs.s.outputs.tests == 'false' && needs.s.outputs.readers != ''"}),
                ("a shard", {"script": narrowed, "test": "%s && matrix.shard == 1" % self.FULL}),
                ("a cache miss", {"script": narrowed, "steps": cache}),
                ("a step off by event name", {"test": "github.event_name == 'pull_request' && " + self.FULL}),
                ("a failed scope job that the rollup needs", {
                    "script": narrowed, "job_if": "!cancelled() && !github.event.pull_request.draft"}),
                ("a job the rollup does not need", {"reads_needed": False}),
                ("only setup steps gated", {"steps": (
                    "      - if: %s\n        uses: actions/checkout@v4\n"
                    "      - if: %s\n        uses: actions/setup-node@v4\n      - run: npm test\n")
                    % (self.FULL, self.FULL)}),
                ("no push, schedule or hand-started run", {"events": ""})):
            with self.subTest(case=case):
                self.fine(self.scoped(**kwargs))

    def test_a_push_branch_that_sets_false_passes_and_is_named(self):
        script = ("full=true", 'if [ "$EVENT" = push ]; then full=false; fi', 'echo "full=$full" >> "$GITHUB_OUTPUT"')
        self.fine(self.scoped(script=script), "turns off on a push", "full")

    def test_a_script_that_is_not_read_passes_a_not_false_test_and_says_so(self):
        repo = self.scoped(detect=self.SHELL + "          node harness/ci-changes.mjs\n",
                           test="needs.s.outputs.full != 'false'")
        self.fine(repo, "not read")


class ChildCiEditedTests(ChildCiSteps, unittest.TestCase):
    """The `edited-tests` item of `ci <child>`: a draft push runs the test files the pull request edits, through
    actions/touched-tests, in any tracked workflow (decision child-ci-split)."""

    TOUCHED = ".github/workflows/touched.yml"
    TEST_FILE = "harness/tests/a.test.mjs"  # matches q_max's `tests` pattern
    ON_DRAFT = "on:\n  pull_request:\n    types: [opened, synchronize, reopened, converted_to_draft]\n"
    DRAFT_IF = "    if: ${{ github.event.pull_request.draft }}\n"
    ACTION = "swlshiv/claude-settings/actions/touched-tests@stable"
    STEP = "      - uses: %s\n        with:\n          profile: q_max\n" % ACTION
    CODES = {"pass": (0, "in shape"), "known gap": (0, "in shape"), "n/a": (0, "in shape"), "gap": (1, "out"),
             "unknown": (2, "unknown")}

    @classmethod
    def job(cls, more=DRAFT_IF, steps=STEP, name="touched"):
        return "  %s:\n    runs-on: ubuntu-latest\n%s    steps:\n%s" % (name, more, steps)

    @classmethod
    def flow(cls, *jobs, on=ON_DRAFT):
        return on + HANG_DEFAULTS + "jobs:\n" + "".join(jobs or (cls.job(),))

    def child(self, *flows, test=TEST_FILE, origin="q_max", rollup=None, stamp=None, extras=None):
        """The green child with `test` tracked (None: no test file) and each of `flows` as one more workflow."""
        repo = self.repo(self.green() if rollup is None else rollup, stamp=stamp, extras=extras, origin=origin)
        if test is not None:
            repo.write(test)
        for number, text in enumerate(flows):
            repo.write(self.TOUCHED if number == 0 else ".github/workflows/more%d.yml" % number, text)
        return repo

    def item(self, repo):
        """(exit code, group line, the one `edited-tests` line, the whole output) of `ci`."""
        code, out = repo.run("ci")
        lines = [line for line in out.splitlines() if line.startswith("  edited-tests: ")]
        self.assertEqual(len(lines), 1, "not exactly one `edited-tests` item line: %r" % out)
        return code, head(out), lines[0], out

    def graded(self, repo, want, *named):
        """The item's grade is `want`, its line names each of `named`, and the group verdict agrees."""
        code, first, line, out = self.item(repo)
        self.assertTrue(line.startswith("  edited-tests: %s - " % want), "not `edited-tests: %s`: %r" % (want, out))
        for word in named:
            self.assertIn(word, line)
        self.assertEqual((code, first), (self.CODES[want][0], "ci: " + self.CODES[want][1]), out)
        return line

    def test_a_job_that_runs_the_action_on_a_draft_passes(self):
        blocks = snippet_blocks("### Child's edited-tests job")
        self.assertEqual([re.findall(r"runs-on: (\S+)", block) for block in blocks],
                         [["ubuntu-latest"], ["windows-latest"], ["ubuntu-latest", "ubuntu-latest"]],
                         "the skill no longer publishes a Linux, a Windows and then a sharded edited-tests job")
        # The Windows and sharded forms keep the triggers and permissions of the Linux one, so they publish neither.
        linux, windows, sharded = (block.replace("<REPLAY_PROFILES name>", "q_max").replace("<full-sha>", PIN)
                                   for block in blocks)
        for case, text in (
                ("the published Linux job", linux),
                ("the published Windows job", linux.split("jobs:\n", 1)[0] + windows),
                ("the published sharded jobs", linux.split("jobs:\n", 1)[0] + sharded),
                ("the fixture job", self.flow()),
                ("a quoted ref with a comment", self.flow(self.job(steps=self.STEP.replace(self.ACTION, '"%s"  # run them' % self.ACTION)))),
                ("no job if", self.flow(self.job(more=""))),
                ("a compound if that holds on a draft", self.flow(self.job(
                    more="    if: ${{ !cancelled() && github.event.pull_request.draft }}\n"))),
                ("default types", self.flow(on="on:\n  pull_request:\n")),
                ("list form of on", self.flow(on="on: [pull_request]\n"))):
            with self.subTest(case=case):
                line = self.graded(self.child(text), "pass")
                self.assertTrue(line.endswith("(%s)" % self.TOUCHED), line)
        with self.subTest(case="another ref"):
            # The exit code is left open: a claude-settings action at another ref is also a matter for the pin item.
            other = self.flow(self.job(steps=self.STEP.replace("@stable", "@0123abc")))
            line = self.item(self.child(other))[2]
            self.assertTrue(line.startswith("  edited-tests: pass - ") and line.endswith("(%s)" % self.TOUCHED), line)
        with self.subTest(case="the merge tool reads the sharded jobs' check names"):
            self.judged_by_the_merge_tool(sharded)

    def judged_by_the_merge_tool(self, block, parts=2):
        """The check names `block`'s jobs get, read from its own YAML with `parts` matrix legs, judged by the merge tool's draft_run_state:
        green parts pass, a failed part stops and a running part waits. The job named `touched` only counts and needs nothing."""
        sys.path.append(os.path.join(os.path.dirname(HERE), "merge"))  # appended, so no merge module shadows a lint module
        from test_merge import DraftRunReads, draft_row  # the one home of the scripted check-run read and row
        pieces = re.split(r"^  ([\w-]+):\n", block.split("\njobs:\n", 1)[1] if "\njobs:\n" in block else block.split("jobs:\n", 1)[1], flags=re.M)
        names, counting = [], None
        for key, body in zip(pieces[1::2], pieces[2::2]):
            named = re.search(r"^    name: (.+)$", body, re.M)
            matrix = re.search(r"^      matrix:", body, re.M)
            for leg in range(1, parts + 1 if matrix else 2):
                if named:
                    name = re.sub(r"\$\{\{ *matrix\.\w+ *\}\}", str(leg), named.group(1).strip())
                    name = re.sub(r"\$\{\{ *strategy\.job-total *\}\}", str(parts), name)
                else:
                    name = "%s (%d)" % (key, leg) if matrix else key  # as GitHub names an unnamed matrix leg
                names.append(name)
                if name == "touched":
                    counting = body
        sha = "c" * 40

        def judged(last_conclusion="success", last_status="completed"):
            rows = [draft_row(name, job=at) for at, name in enumerate(names, 1)]
            rows[-1] = draft_row(names[-1], last_conclusion, last_status, job=len(names))
            return DraftRunReads({sha: rows}, []).draft_run_state(sha)[0]

        got = {"green parts": judged(), "a failed part": judged("failure"), "a running part": judged(last_status="in_progress")}
        self.assertEqual(got, {"green parts": "pass", "a failed part": "fail", "a running part": "wait"},
                         "the merge tool does not judge the published check names %s" % names)
        self.assertNotIn("needs:", counting, "the `touched` job waits on another job, so its check is late")
        self.assertNotIn(self.ACTION.split("@")[0], counting, "the `touched` job runs tests, so it does not only count")

    def test_the_item_follows_the_rollup_items_and_reads_every_workflow(self):
        inside = self.swap(self.green(), "  all-jobs-passed:\n", self.job() + "  all-jobs-passed:\n")
        with self.subTest(case="in the rollup's workflow, not in its needs"):
            line = self.graded(self.child(rollup=inside), "pass")
            self.assertTrue(line.endswith("(%s)" % self.WORKFLOW), line)
        with self.subTest(case="after the rollup items"):
            out = self.item(self.child(self.flow()))[3]
            names = [line.split(":")[0].strip() for line in out.splitlines()[1:]]
            self.assertLess(max(names.index(name) for name in ("pull-request", "draft-skip", "queue-ready")),
                            names.index("edited-tests"), out)

    def test_a_child_with_no_job_that_runs_the_action_is_a_gap(self):
        run = self.job(steps=HANG_DOWNLOAD + "      - run: %s\n")
        for case, text in (
                ("no other workflow", None),
                ("only in a comment", self.flow(self.job(steps=HANG_DOWNLOAD + "      # - uses: %s\n" % self.ACTION))),
                ("only in a string", self.flow(run % ('echo "uses: %s"' % self.ACTION))),
                ("only in a run block", self.flow(run % ("|\n          uses: %s" % self.ACTION))),
                ("a multi-line string with comment openers and a lone quote", self.flow(run % (
                    "|\n          echo \"don't /* # //\n          uses: %s\n          \"" % self.ACTION))),
                ("another action", self.flow(self.job(steps=self.STEP.replace("touched-tests@", "push-skip@")))),
                ("another owner", self.flow(self.job(steps=self.STEP.replace("swlshiv", "someone")))),
                ("the parent's script form", self.flow(run % "python3 .github/scripts/touched-tests.py"))):
            with self.subTest(case=case):
                self.graded(self.child(*(() if text is None else (text,))), "gap")

    def test_a_job_that_a_draft_skips_is_a_gap(self):
        first = "  first:\n    runs-on: ubuntu-latest\n    if: false\n    steps:\n" + HANG_DOWNLOAD
        for case, text in (
                ("ready runs only", self.flow(self.job(more="    if: ${{ !github.event.pull_request.draft }}\n"))),
                ("if false", self.flow(self.job(more="    if: false\n"))),
                ("a job it needs is skipped", self.flow(first, self.job(more="    needs: first\n"))),
                ("a step `if: false`",
                 self.flow(self.job(steps=self.STEP.replace("- uses:", "- if: false\n        uses:"))))):
            with self.subTest(case=case):
                self.graded(self.child(text), "gap", "draft", self.TOUCHED)

    def test_a_workflow_that_no_draft_push_starts_is_a_gap(self):
        for case, on, named in (
                ("no pull_request trigger", "on:\n  workflow_dispatch:\n  push:\n", "pull_request"),
                ("types without synchronize", "on:\n  pull_request:\n    types: [opened, converted_to_draft]\n",
                 "synchronize")):
            with self.subTest(case=case):
                self.graded(self.child(self.flow(on=on)), "gap", named, self.TOUCHED)

    def test_a_job_that_cannot_be_read_is_unknown(self):
        for case, text in (
                ("an `if:` on a repo variable", self.flow(self.job(more="    if: ${{ vars.RUN_TESTS == 'yes' }}\n"))),
                ("an `if:` over two lines",
                 self.flow(self.job(more="    if: >-\n      github.event.pull_request.draft\n"))),
                ("a needed job that is not there", self.flow(self.job(more="    needs: gone\n"))),
                ("an `on:` flow mapping", self.flow(on="on:\n  pull_request: {types: [synchronize]}\n"))):
            with self.subTest(case=case):
                self.graded(self.child(text), "unknown", self.TOUCHED)

    def test_one_passing_job_is_enough(self):
        skipped = self.job(more="    if: false\n", name="never")
        unread = self.job(more="    if: ${{ vars.X == 'y' }}\n", name="maybe")
        no_trigger = self.flow(on="on:\n  workflow_dispatch:\n")
        for case, flows in (
                ("beside a skipped job", (self.flow(skipped, self.job()),)),
                ("beside an unreadable job", (self.flow(unread, self.job()),)),
                ("after a workflow with no trigger", (no_trigger, self.flow()))):
            with self.subTest(case=case):
                self.graded(self.child(*flows), "pass")

    def test_a_private_child_with_no_required_check_waits_for_compliance(self):
        waits = {"stamp": self.NONE, "extras": self.PRIVATE}
        off = self.swap(self.green(), self.ON_GOOD, "on:\n  workflow_dispatch:\n  merge_group:\n")
        with self.subTest(case="no job, and no workflow runs on pull requests"):
            self.graded(self.child(rollup=off, **waits), "known gap", "waits for compliance: private repo, no required check")
        with self.subTest(case="no job, and the rollup's workflow runs on pull requests"):
            self.graded(self.child(**waits), "gap")
        with self.subTest(case="no job, and only another workflow runs on pull requests"):
            other = self.flow(self.job(steps=HANG_DOWNLOAD + "      - run: echo x\n"))
            self.graded(self.child(other, rollup=off, **waits), "gap")
        with self.subTest(case="a job that a draft skips is still a gap"):
            self.graded(self.child(self.flow(self.job(more="    if: false\n")), **waits), "gap")

    def test_a_child_with_no_file_its_profile_calls_a_test_is_not_applicable(self):
        for case, test in (("no test file", None), ("a test of another profile's shape", "tests/test_a.py")):
            with self.subTest(case=case):
                self.graded(self.child(test=test), "n/a")
        with self.subTest(case="the second part of a two-part profile matches"):
            self.graded(self.child(test="harness/tests/t1_a.py", origin="banchi"), "gap")

    def test_a_child_with_no_profile_is_unknown(self):
        for case, test, origin in (("a repo no profile names", self.TEST_FILE, "nobody-home"),
                                   ("no test file either", None, "nobody-home"),
                                   ("no origin", self.TEST_FILE, None)):
            with self.subTest(case=case):
                self.graded(self.child(test=test, origin=origin), "unknown")

    def test_the_steps_profile_names_the_childs_own(self):
        bare = "      - uses: %s\n" % self.ACTION
        named = bare + "        with:\n          profile: %s\n"
        for case, want, steps in (
                ("the right name, quoted", "pass", named % '"q_max"  # this repo'),
                ("another profile's name", "gap", named % "banchi"),
                ("another name, quoted", "gap", named % "'banchi'"),
                ("no `with:` block", "gap", bare),
                ("a `with:` block without it", "gap", bare + "        with:\n          other: q_max\n"),
                ("only in a comment", "gap", bare + "        with:\n          # profile: q_max\n          other: x\n"),
                ("only under `env:`", "gap", bare + "        env:\n          profile: q_max\n"),
                ("an expression", "unknown", named % "${{ vars.PROFILE }}")):
            with self.subTest(case=case):
                self.graded(self.child(self.flow(self.job(steps=steps))), want, self.TOUCHED)

    def test_the_job_and_step_hold_on_a_synchronize_push(self):
        first = "  first:\n    runs-on: ubuntu-latest\n    if: %s\n    steps:\n" + HANG_DOWNLOAD
        for want, expr in (
                ("gap", "github.event.action == 'opened'"),
                ("gap", "github.event.pull_request.draft && github.event.action != 'synchronize'"),
                ("pass", "github.event.action == 'synchronize'")):
            for where, jobs in (
                    ("the job", (self.job(more="    if: ${{ %s }}\n" % expr),)),
                    ("a job it needs", (first % ("${{ %s }}" % expr), self.job(more="    needs: first\n"))),
                    ("the step", (self.job(steps=self.STEP.replace(
                        "- uses:", "- if: ${{ %s }}\n        uses:" % expr)),))):
                with self.subTest(where=where, expr=expr):
                    self.graded(self.child(self.flow(*jobs)), want, self.TOUCHED)

    def test_a_draft_call_of_a_local_workflow_that_holds_the_job_is_unknown(self):
        called = ".github/workflows/x.yml"
        call = "  call:\n%s    uses: ./%s%s\n" % (self.DRAFT_IF, called, LOCAL_OK)
        for case, want, jobs in (("the call alone", "unknown", (call,)),
                                 ("beside a passing job", "pass", (call, self.job()))):
            with self.subTest(case=case):
                repo = self.child(self.flow(*jobs))
                repo.write(called, self.flow(on="on:\n  workflow_call:\n"))
                self.graded(repo, want)

    def test_claude_settings_may_run_them_with_its_own_workflow(self):
        rel = ".github/workflows/lane-touched-tests.yml"
        with open(os.path.join(os.path.dirname(HERE), *rel.split("/")), encoding="utf-8") as handle:
            own = handle.read()
        ready_only = self.swap(own, "if: ${{ github.event.pull_request.draft }}",
                               "if: ${{ !github.event.pull_request.draft }}")
        for case, workflow, want in (("its own workflow", own, "pass"), ("without it", None, "gap"),
                                     ("its job skips a draft", ready_only, "gap")):
            with self.subTest(case=case):
                repo = settings_copy(self).write("lint/test_a.py")
                repo.git("remote", "add", "origin", self.ORIGIN % "claude-settings")
                repo.write(self.WORKFLOW, self.green())
                if workflow is not None:
                    repo.write(rel, workflow)
                line = self.item(repo)[2]
                self.assertTrue(line.startswith("  edited-tests: %s - " % want), line)


LAG_PIN = PIN
LAG_RAW = "https://raw.githubusercontent.com/swlshiv/claude-settings/%s/lint/ste_lint.py" % LAG_PIN
# A grant as strict takes it, somewhere in a message: a date, a time, then double-quoted words.
LAG_GRANT_EXAMPLE = r'\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}[^"]*"[^"]+"'
LAG_STEPS = "jobs:\n  checks:\n    steps:\n      - name: Unit tests\n        run: python3 -m unittest\n"


def lag_files(repo, extras=None, merge=None, stamp=None, workflow=LAG_STEPS, files=(), test_file=True):
    """Write into `repo` the files of a child that is in shape for `lag`, changed as the arguments say. `extras` and `stamp`
    are False for no file."""
    if extras is not False:
        repo.write(EXTRAS, extras if isinstance(extras, str) else
                   json.dumps(dict({"kinds": {}, "rolled-out": True}, **(extras or {}))))
    if stamp is not False:
        merge = dict({"requiredChecks": ["all-jobs-passed"], "readyChecks": ["Unit tests"]}, **(merge or {}))
        repo.write(".github/stamp.json", stamp if stamp is not None else
                   json.dumps({"merge": {k: v for k, v in merge.items() if v is not None}}))
    repo.write(".github/workflows/ci.yml", workflow)
    if test_file:
        repo.write("tests/test_a.py")
    for rel, text in files:
        repo.write(rel, text)
    return repo


class ChildLag(unittest.TestCase):
    """`lag <child>`: the setup a child repo lacks (roadmap step c-lag), one indented line per item. Each case starts from a child
    that is in shape and changes one thing, so the one item line is that thing's. The child list read is the real docs/children.txt."""

    LISTED = "swlshiv/banchi"
    CONFIG = ".github/stamp.json"

    def child(self, slug=LISTED, **files):
        return lag_files(Repo(self).git("remote", "add", "origin", "https://github.com/%s.git" % slug), **files)

    def clean(self, case, **child):
        code, out = self.child(**child).run("lag")
        self.assertEqual(code, 0, "%s: a child with no gap is not exit 0: %r" % (case, out))
        self.assertTrue(out.startswith("lag: in shape"), "%s: a child with no gap is not `lag: in shape`: %r" % (case, out))

    def one_item(self, case, *named, **child):
        """`named`: words the one item line holds, in any letter case."""
        code, out = self.child(**child).run("lag")
        lines = out.splitlines()
        self.assertEqual(code, 1, "%s: a gap is not exit 1: %r" % (case, out))
        self.assertEqual(lines[0], "lag: out - 1 item(s)", "%s: the verdict line: %r" % (case, out))
        items = [line for line in lines[1:] if line.startswith("  ")]
        self.assertEqual(len(items), 1, "%s: want one item line: %r" % (case, out))
        for word in named:
            self.assertIn(word.lower(), items[0].lower(), "%s: the item line does not name it: %r" % (case, out))

    def test_a_child_in_shape_and_claude_settings_itself(self):
        with open(os.path.join(os.path.dirname(HERE), "docs", "children.txt"), encoding="utf-8") as handle:
            self.assertIn(self.LISTED + " ", handle.read(), "scope: the listed child of these cases left docs/children.txt")
        self.clean("in shape")
        self.clean("a listed repo of the owner outside the org", slug="compassdc/q_max")
        code, out = self.child(slug="swlshiv/claude-settings", stamp=False, extras=False).run("lag")
        self.assertEqual((code, out.startswith("lag: n/a")), (0, True), "claude-settings itself is not `lag: n/a`: %r" % out)

    def test_each_item_line_is_graded_a_gap(self):
        ios = (("ios/project.yml", "targets:\n  App:\n    platform: iOS\n"),)
        pin = LAG_STEPS + "      - run: curl %s\n" % LAG_RAW
        none = {"requiredChecks": "none", "readyChecks": ["Ghost"]}
        for case, child, names in (
                ("a bare repo", {"slug": "swlshiv/made-up-unlisted", "extras": False, "stamp": False, "workflow": pin},
                 ["children.txt", "layout-extras.json", ".github/stamp.json", "pinned commit"]),
                ("an app with no kind", {"extras": '{"kinds": {}}', "merge": none, "files": ios},
                 ["rolled-out mark", "kind", "no test on merge", "readyChecks"]),
                ("iOS devices with no Duo pose", {"extras": {"kind": "ios", "devices": ["iphone-regular"]}, "files": ios},
                 ["Duo poses"])):
            with self.subTest(case=case):
                code, out = self.child(**child).run("lag")
                lines = out.splitlines()
                self.assertEqual((code, lines[0]), (1, "lag: out - %d item(s)" % len(names)), out)
                graded = [re.match(r"  ([^:]+): gap - \S", line) for line in lines[1:]]
                self.assertEqual(sorted(found.group(1) if found else line for found, line in zip(graded, lines[1:])),
                                 sorted(names), "not each item is `<name>: gap - <fix>`: %r" % out)

    def test_a_repo_missing_from_the_child_list_or_the_layout_mark(self):
        self.one_item("not listed", "children.txt", slug="swlshiv/made-up-unlisted")
        self.one_item("no extras file", "layout-extras.json", extras=False)
        self.one_item("no rolled-out mark", "rolled-out", extras='{"kinds": {}}')
        self.one_item("rolled-out is the string", "rolled-out", extras='{"kinds": {}, "rolled-out": "true"}')

    def test_an_app_or_screen_repo_without_its_kind_or_duo_poses(self):
        ios = (("ios/project.yml", "targets:\n  App:\n    platform: iOS\n"),)
        web = (("web/index.html", "<p>Don't</p>\n"),)
        self.one_item("iOS app, no kind", "kind", files=ios)
        self.one_item("screen repo, no kind", "kind", files=web)
        self.one_item("iOS devices without the Duo poses", "duo", files=ios,
                      extras={"kind": "ios", "devices": ["iphone-regular"]})
        self.one_item("iOS devices with one Duo pose", "duo", files=ios,
                      extras={"kind": "ios", "devices": ["iphone-duo-folded", "iphone-regular"]})
        self.clean("iOS kind, the default devices", files=ios, extras={"kind": "ios"})
        self.clean("iOS kind, both Duo poses listed", files=ios,
                   extras={"kind": "ios", "devices": ["iphone-duo-folded", "iphone-duo-unfolded"]})
        self.clean("web kind", files=web, extras={"kind": "web"})
        with self.subTest(case="an iPhone app beside web files: the fix says what a repo with both writes"):
            _, out = self.child(files=ios + web).run("lag")
            line = [line for line in out.splitlines() if line.startswith("  kind: ")]
            self.assertEqual(len(line), 1, out)
            for word in ("both", '"ios"', "devices", layout.DUO_FOLDED, layout.DUO_UNFOLDED):
                self.assertIn(word, line[0], "the kind fix does not say what a repo with both writes")

    def test_a_merge_config_that_is_missing_or_holds_no_merge_key(self):
        self.one_item("no stamp.json", "stamp.json", stamp=False)
        self.one_item("no merge block", "stamp.json", "merge", stamp='{"defaultBranch": "main", "kinds": []}')
        self.one_item("empty merge block", "stamp.json", "merge", stamp='{"merge": {}}')

    def test_a_merge_that_runs_no_test(self):
        none = {"requiredChecks": "none", "readyChecks": None}
        self.one_item("none, tests, no list", "test", merge=none)
        self.one_item("none, tests, both lists empty", "test", merge=dict(none, lintSuites=[]))
        self.clean("none with readyChecks", merge={"requiredChecks": "none"})
        self.clean("none with lintSuites", merge=dict(none, lintSuites=["Unit tests"]))
        self.clean("none with no test file", merge=none, test_file=False)
        steps = LAG_STEPS + "      - name: STE lint\n        run: python3 lint/ste_lint.py docs\n"
        none = {"requiredChecks": "none", "readyChecks": ["STE lint"]}
        self.one_item("readyChecks holds only a lint step", "test", merge=none, workflow=steps)
        self.one_item("lintSuites holds only a lint step", "test", merge=dict(none, readyChecks=None, lintSuites=["STE lint"]),
                      workflow=steps)
        self.clean("a test step beside the lint step", merge=dict(none, readyChecks=["STE lint", "Unit tests"]), workflow=steps)
        unread = LAG_STEPS + "      - name: Checks\n        run: ${{ vars.CHECK_COMMAND }}\n"
        code, out = self.child(merge={"requiredChecks": "none", "readyChecks": ["Checks"]}, workflow=unread).run("lag")
        self.assertNotEqual(code, 0, "an unread command is silence: %r" % out)
        self.assertIn("unknown", out)
        self.clean("an unread command beside a test step", workflow=unread,
                   merge={"requiredChecks": "none", "readyChecks": ["Checks", "Unit tests"]})

    def merge_item(self, workflow):
        """The one `no test on merge` item line of a child with requiredChecks "none" and no listed step."""
        _, out = self.child(merge={"requiredChecks": "none", "readyChecks": None}, workflow=workflow).run("lag")
        items = [line for line in out.splitlines() if line.startswith("  no test on merge: ")]
        self.assertEqual(len(items), 1, "no single `no test on merge` item: %r" % out)
        return items[0]

    def test_the_merge_item_says_which_test_steps_can_be_listed(self):
        step = "jobs:\n  checks:\n    steps:\n      - %srun: python3 -m unittest\n%s"
        named = "name: Unit tests\n        "

        def env(value):
            return "        env:\n          SHARD: %s\n" % value

        def when(expr):
            return "        if: %s\n" % expr

        for case, workflow in (
                ("a named test step", step % (named, "")),
                ("a step with no name", step % ("", "")),
                ("a plain env value", step % (named, env("1"))),
                ("an if: that reads a scope output", step % (named, when("needs.scope.outputs.tests == 'true'"))),
                ("one step that runs beside one that does not",
                 step % (named, env("${{ matrix.shard }}")) + "      - name: Lint tests\n        run: python3 -m unittest\n")):
            with self.subTest(can_be_listed=case):
                line = self.merge_item(workflow)
                for word in ("name", "matrix", "strategy", "needs", "merge.readyChecks"):
                    self.assertIn(word, line, "the item does not say what works")
                for part in ("env", "script"):  # the bar on a needs value is on these two: an `if:` may read one
                    self.assertRegex(line, r"\b%s\b" % part, "the item bars more of a step than its env and script")
                for word in ("if:", "job-level", "env:", "defaults:"):
                    self.assertIn(word, line, "the item does not say what else stops bin/ci-job")
                self.assertNotIn("cannot run", line)
        for case, workflow in (
                ("a matrix env value", step % (named, env("${{ matrix.shard }}"))),
                ("a strategy env value", step % (named, env("${{ strategy.job-total }}"))),
                ("a needs env value", step % (named, env("${{ needs.scope.outputs.shard }}"))),
                ("an if: that bin/ci-job cannot read", step % (named, when("needs.changes.outputs.tests != 'false'"))),
                ("an if: on a matrix value", step % (named, when("matrix.shard == 1"))),
                ("a matrix value in the script",
                 step.replace("unittest", "unittest ${{ matrix.shard }}") % (named, ""))):
            with self.subTest(cannot_run=case):
                self.assertIn("cannot run", self.merge_item(workflow),
                              "the item does not say that ci-job cannot run the only test step")

    def test_the_duo_item_takes_the_pose_ids_from_the_layout(self):
        repo = self.child(files=(("ios/project.yml", "targets:\n  App:\n    platform: iOS\n"),),
                          extras={"kind": "ios", "devices": ["phone-width", "iphone-regular"]})
        with mock.patch.object(layout, "DUO_FOLDED", "phone-width", create=True), \
                mock.patch.object(layout, "DUO_UNFOLDED", "iphone-regular", create=True):
            code, out = in_process(repo.root, "lag", load_probes())
        self.assertEqual((code, out.startswith("lag: in shape")), (0, True), "the ids are typed in the probe: %r" % out)

    def test_a_claude_settings_file_fetched_at_a_fixed_commit(self):
        run = LAG_STEPS + "      - run: curl -fsSL %s -o l.py\n" % LAG_RAW
        ref = LAG_STEPS + ("      - uses: actions/checkout@v4\n        with:\n          repository: swlshiv/claude-settings\n"
                           "          ref: %s\n" % LAG_PIN)
        env = LAG_STEPS + "env:\n  CLAUDE_SETTINGS_REF: \"%s\"\n" % LAG_PIN
        for case, workflow in (("URL", run), ("ref:", ref), ("env value", env)):
            self.one_item(case, "ci.yml", workflow=workflow)
        with self.subTest(case="the fix names the way of skill ci-hygiene first"):
            _, out = self.child(workflow=run).run("lag")
            line = [line for line in out.splitlines() if "pinned commit" in line][0]
            for word in ("uses:", "@stable", "download", "pinned:"):
                self.assertIn(word, line, "the fix names no `uses: ...@stable` download folder, or drops the comment form")
            self.assertLess(line.index("@stable"), line.index("pinned:"), "the comment way comes first: %r" % line)
            self.assertIn("YYYY-MM-DD HH:MM", line, "the fix does not name the date form of a grant")
            self.assertRegex(line, LAG_GRANT_EXAMPLE, "the fix shows no example of a grant")
        self.one_item("a script path with a space", "get lint.sh",
                      files=(("tools/get lint.sh", "curl -fsSL %s -o l.py\n" % LAG_RAW),))
        self.clean("a uses: pin is the ci group's", workflow=LAG_STEPS +
                   "      - uses: swlshiv/claude-settings/actions/code-check@%s\n" % LAG_PIN)
        self.clean("a commented-out fetch", workflow=LAG_STEPS + "      # was: curl %s\n" % LAG_RAW)
        self.clean("the stable branch", workflow=LAG_STEPS + "      - run: curl %s\n" % LAG_RAW.replace(LAG_PIN, "stable"))
        self.clean("another repo's commit", workflow=LAG_STEPS +
                   "      - run: curl %s\n" % LAG_RAW.replace("swlshiv/claude-settings", "someone/else"))

    def test_a_pin_with_its_reason_is_listed_as_pinned_on_purpose(self):
        workflow = LAG_STEPS + "      - run: curl %s  # pinned: a later copy breaks the release build\n" % LAG_RAW
        _, out = self.child(workflow=workflow).run("lag")
        items = [line for line in out.splitlines() if "pinned on purpose" in line]
        self.assertEqual(len(items), 1, "a pin whose own comment says why is not listed as pinned on purpose: %r" % out)
        self.assertIn("ci.yml", items[0], out)
        fetch = "      - run: curl %s\n" % LAG_RAW
        above = "      # pinned: a later copy breaks the release build,\n      # so it moves only by a commit here\n"
        _, out = self.child(workflow=LAG_STEPS + above + fetch).run("lag")
        items = [line for line in out.splitlines() if "pinned on purpose" in line]
        self.assertEqual(len(items), 1, "a pin with its reason in the block above is not listed as pinned on purpose: %r" % out)
        self.assertTrue(out.startswith("lag: in shape"), out)
        self.one_item("a reason that a step cuts off from the pin", "ci.yml",
                      workflow=LAG_STEPS + above + "      - run: true\n" + fetch)
        self.one_item("a block above that gives no reason", "ci.yml",
                      workflow=LAG_STEPS + "      # fetch the lint script\n" + fetch)
        for comment, listed in (("# pinned: signing keys", True), ("# pinned: keys", True), ("# pinned:", False),
                                ("# pinned so ci", False)):
            with self.subTest(comment=comment):
                _, out = self.child(workflow=LAG_STEPS + "      - run: curl %s  %s\n" % (LAG_RAW, comment)).run("lag")
                self.assertEqual("pinned on purpose" in out, listed, out)
        # The reason may sit above the first line of the step that holds the pin.
        step = ("      - name: Shared resources\n        env:\n          CS: %s\n"
                "        run: |\n          curl -fsS -O \"$CS\"\n" % LAG_RAW)
        shared = "      # The checker comes from claude-settings at a pinned commit, because its reader moves with it.\n" + step
        # Two real workflows name the pin and no reason.
        for case, words in (("a pin named with no reason", "come from claude-settings at a pinned commit; standard library only."),
                            ("a pin named with what it is not", "come from claude-settings at the pinned commit in the raw URL "
                                                               "below, which is no `uses:` call.")):
            self.one_item(case, "ci.yml", workflow=LAG_STEPS + "      # The checker and its one reader %s\n" % words + step)
        head = ("      - name: Fetch ios-ship\n        env:\n          IOS_SHIP_SHA: %s\n        run: |\n"
                "          curl -fsSL -o s \"https://raw.githubusercontent.com/swlshiv/claude-settings/$IOS_SHIP_SHA/bin/ios-ship\"\n"
                % LAG_PIN)
        why = ("      # The tool is fetched at a full commit sha of claude-settings (public), so a change there reaches this job only\n"
               "      # by a commit here. It lives under RUNNER_TEMP, outside the workspace.\n")
        for case, step in (("comment above the step, says pinned", shared), ("comment above the step, says full commit sha", why + head)):
            with self.subTest(case):
                _, out = self.child(workflow=LAG_STEPS + step).run("lag")
                self.assertTrue(out.startswith("lag: in shape"), "%s: still counted as a gap: %r" % (case, out))
                self.assertIn("pinned on purpose", out, "%s: the pin is not listed: %r" % (case, out))
        self.one_item("a block above the step before the pin's step", "ci.yml",
                      workflow=LAG_STEPS + why + "      - name: Build\n        run: true\n" + head)
        self.one_item("a block above the job", "ci.yml",
                      workflow=LAG_STEPS + why.replace("      #", "  #") + "  ship:\n    steps:\n" + head)
        self.one_item("a block that a blank line and another key cut off", "ci.yml",
                      workflow=LAG_STEPS + "  ship:\n    steps:\n" + why + "\n    env:\n      A: b\n    other:\n" + head)
        self.one_item("a comment above the right step that only names it", "ci.yml",
                      workflow=LAG_STEPS + "      # Fetch ios-ship, the upload tool of claude-settings\n" + head)

    def test_a_ready_check_that_no_workflow_holds(self):
        self.one_item("no such step", "Typecheck", merge={"readyChecks": ["Unit tests", "Typecheck"]})
        self.one_item("the name only in a comment", "Typecheck", merge={"readyChecks": ["Typecheck"]},
                      workflow=LAG_STEPS + "      # - name: Typecheck\n")
        self.clean("a quoted name with a comment", workflow=LAG_STEPS.replace("Unit tests", '"Unit tests"  # fast'))
        records = LAG_STEPS + "  records:\n    steps:\n      - name: STE lint\n        run: true\n"
        self.clean("a job:step row", merge={"readyChecks": ["records:STE lint"]}, workflow=records)
        self.one_item("a bare name that only another job holds", "STE lint", merge={"readyChecks": ["STE lint"]},
                      workflow=records)

    def test_a_file_that_cannot_be_read_is_unknown(self):
        for case, rel, raw in (("stamp.json not UTF-8", self.CONFIG, b"\xff\xfe{}"), ("stamp.json empty", self.CONFIG, b""),
                               ("stamp.json not JSON", self.CONFIG, b"{"), ("extras not JSON", EXTRAS, b"{")):
            repo = self.child()
            with open(os.path.join(repo.root, *rel.split("/")), "wb") as handle:
                handle.write(raw)
            code, out = repo.run("lag")
            self.assertEqual((code, out.startswith("lag: unknown")), (2, True), "%s is not `lag: unknown`: %r" % (case, out))
        repo = self.child()
        with open(os.path.join(repo.root, "project.yml"), "wb") as handle:
            handle.write(b"targets:\n  App:\n    platform: iOS  # caf\xe9\n")
        repo.git("add", "-A")
        code, out = repo.run("lag")
        self.assertEqual((code, out.startswith("lag: unknown")), (2, True), "an unread project.yml is no app: %r" % out)
        self.assertIn("project.yml", out)
        for rel in ("tools/get.sh", "Makefile"):
            repo = self.child()
            path = os.path.join(repo.root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(b"# caf\xe9\n\tcurl -fsSL " + LAG_RAW.encode() + b"\n")
            repo.git("add", "-A")
            code, out = repo.run("lag")
            self.assertNotEqual(code, 0, "%s: a pin in a script that is not UTF-8 reads as in shape: %r" % (rel, out))
        repo = self.child()
        os.makedirs(os.path.join(repo.root, "tools"))
        with open(os.path.join(repo.root, "tools", "blob"), "wb") as handle:
            handle.write(b"\x00\xff\xfe\x00")
        repo.git("add", "-A")
        code, out = repo.run("lag")
        self.assertEqual(code, 0, "a binary file in a script folder is not in shape: %r" % out)


class Playwright(unittest.TestCase):
    WORKFLOW = ".github/workflows/ci.yml"

    def test_apt_installs_are_red(self):
        wf = self.WORKFLOW
        for rel, text in (
                (wf, "jobs:\n  t:\n    steps:\n      - run: npx playwright install --with-deps chromium\n"),
                (wf, "      - run: npx playwright install-deps chromium\n"),
                (wf, "      - run: |\n          npx playwright install \\\n            --with-deps chromium\n"),
                (wf, "      - run: echo \"a # b\" && npx playwright install --with-deps\n"),
                (wf, "      - name: Don't skip\n        run: npx playwright install --with-deps\n"),
                (wf, "      - run: >\n          npx playwright install\n          --with-deps chromium\n"),
                ("Dockerfile", "RUN npx playwright install --with-deps chromium\n"),
                ("justfile", "e2e:\n    npx playwright install --with-deps\n"),
                ("Taskfile.yml", "tasks:\n  e2e:\n    cmds:\n      - npx playwright install --with-deps\n"),
                (".devcontainer/devcontainer.json", '{"postCreateCommand": "npx playwright install --with-deps"}\n'),
                (".github/actions/web/action.yml", "    - run: npx playwright install --with-deps\n"),
                ("Makefile", "e2e:\n\tnpx playwright install --with-deps\n"),
                ("scripts/ci.sh", "npx playwright install --with-deps chromium\n"),
                ("app/package.json", '{"scripts": {"postinstall": "playwright install --with-deps"}}\n')):
            with self.subTest(rel=rel, text=text):
                code, out = Repo(self).write(rel, text).run("playwright")
                self.assertEqual(code, 1, out)
                self.assertIn("apt install: " + rel, out)

    def test_no_apt_comments_and_other_files_pass(self):
        repo = Repo(self).write(self.WORKFLOW, "      # was: npx playwright install --with-deps\n"
                                               "      - run: npx playwright install chromium  # never --with-deps\n"
                                               "      - run: echo \"don't\"  # playwright install-deps\n"
                                               "      - name: Don't use apt  # playwright install --with-deps\n")
        repo.write(".github/workflows/b.yml", "      - run: >\n          npx playwright install chromium\n"
                                              "      - run: echo done --with-deps\n")
        repo.write("docs/ci.md", "Never run `playwright install --with-deps`.\n")
        code, out = repo.run("playwright")
        self.assertEqual((code, out.strip()), (0, "playwright: in shape - no apt step"))

    def test_no_playwright_is_na(self):
        code, out = Repo(self).write(self.WORKFLOW, "      - run: npm test\n").run("playwright")
        self.assertEqual((code, out.strip()), (0, "playwright: n/a - no Playwright install"))

    def test_a_binary_tool_and_python_text_that_only_prints_the_words_are_no_install(self):
        python = "#!/usr/bin/env python3\nimport os\n%s\n"
        words = "npx playwright install --with-deps chromium"
        binary = Repo(self).write(self.WORKFLOW, "      - run: npx playwright install chromium\n").write("bin/x")
        with open(os.path.join(binary.root, "bin", "x"), "wb") as handle:
            handle.write(b"\x7fELF\x02\x01\x01\x00\xff\xfe\x00\x80")
        for case, repo in (("binary", binary.git("add", "bin/x")),
                           ("printed", Repo(self).write("bin/x", python % ('print("to set up, run: %s")' % words)))):
            with self.subTest(case):
                code, out = repo.run("playwright")
                self.assertEqual((code, head(out).startswith(("playwright: in shape", "playwright: n/a"))), (0, True), out)
        with self.subTest("control: a Python tool that runs the install"):
            code, out = Repo(self).write("bin/x", python % ('os.system("%s")' % words)).run("playwright")
            self.assertEqual(code, 1, out)
            self.assertIn("apt install: bin/x:", out)

    def test_an_install_file_that_cannot_be_read_is_unknown_and_named(self):
        def spoiled(rel):
            repo = Repo(self).write(rel)
            with open(os.path.join(repo.root, *rel.split("/")), "wb") as handle:
                handle.write(b"# caf\xe9\nnpx playwright install --with-deps\n")
            return repo.git("add", rel)

        with self.subTest(control="a file the probe does not read"):
            code, out = spoiled("docs/old note.md").run("playwright")
            self.assertEqual((code, head(out).startswith("playwright: n/a")), (0, True), out)
        with self.subTest("a PNG under .devcontainer is no text file to read"):
            repo = Repo(self).write(self.WORKFLOW, "      - run: npx playwright install chromium\n")
            repo.write(".devcontainer/app icon.png")
            with open(os.path.join(repo.root, ".devcontainer", "app icon.png"), "wb") as handle:
                handle.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01")
            code, out = repo.git("add", ".devcontainer/app icon.png").run("playwright")
            self.assertEqual((code, out.strip()), (0, "playwright: in shape - no apt step"))
        for rel in ("scripts/ci setup.sh", "app/package.json", self.WORKFLOW, ".devcontainer/devcontainer.json"):
            with self.subTest(rel=rel):
                repo = spoiled(rel)
                code, out = repo.run("playwright")
                self.assertTrue(head(out).startswith("playwright: unknown"), out)
                self.assertEqual(code, 2, out)
                self.assertIn(rel, out)
                repo.write("Makefile", "e2e:\n\tnpx playwright install --with-deps\n")  # a gap already found stays a gap
                code, out = repo.run("playwright")
                self.assertEqual((code, head(out).startswith("playwright: out")), (1, True), out)
                self.assertIn(rel, out)


def in_process(root, group="words", probes=None):
    """(exit code, stdout) of the probes' main on `root`, run in this process. `probes`: a module a case patched."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = (probes or load_probes()).main([group, root])
    return code, out.getvalue()


def head(out):
    return out.partition("\n")[0]


# An item line of the words group: `  <word>: <file>:<line> <detail>`. The word may hold spaces; the line is `-` for a path hit.
ITEM = re.compile(r"^\s+(?:- )?([^:]+?): (\S+?):(\d+|-)(?=\s|$)")
SPARE = {"claim", "try", "gap"}  # names another lane is restoring: no case plants one


def hits(out):
    """(word, file, line) of each item line."""
    return [m.groups() for m in map(ITEM.match, out.splitlines()[1:]) if m]


def planted(prose=False, one_word=False, nth=0):
    """The first "not" name of the live glossary, read on each run, so no case writes one. `prose`
    takes an everyday name, tagged (prose), in place of a retired one. `one_word`: a name of one word, which a
    child term wraps in a prefix. `nth`: the later names of that kind, for a case that needs two."""
    table = check_glossary.rows(check_glossary.read(check_glossary.GLOSSARY))
    found = []
    for _, _, names in table:
        for name in names:
            tagged = name.endswith(check_glossary.THIS_SENSE)
            word = name[:-len(check_glossary.THIS_SENSE)] if tagged else name
            if tagged == prose and word not in SPARE and not (one_word and re.search(r"[\s-]", word)) and word not in found:
                found.append(word)
    if nth >= len(found):
        raise AssertionError("the glossary holds no such name")
    return found[nth]


def dropping(word):
    """check_glossary.rows as it is, with `word` taken out of every "not" cell."""
    real_rows = check_glossary.rows

    def rows(text):
        return [(term, homes, [name for name in names if name != word]) for term, homes, names in real_rows(text)]
    return rows


CHILD_ROW = 9  # the line of the first term row that child_glossary writes
CHILD_MARK = "<!-- child glossary -->"  # a patched rows() tells the child's file from this repo's by it


def child_glossary(repo, *terms, where="GLOSSARY.md"):
    """`repo` with a glossary of its own domain terms: the same `## Terms` table as this repo's (GLOSSARY.md line 4)."""
    rows = "".join("| %s | A term of this repo. | `README.md` | - |\n" % term for term in terms)
    return repo.write(where, "# Glossary\n\n%s\n\n## Terms\n\n| Term | Meaning | Home | Not |\n|---|---|---|---|\n%s" % (CHILD_MARK, rows))


class Words(unittest.TestCase):
    """The words group reads the glossary's "not" names on each run, and reports each hit in a checked repo."""

    def test_retired_word_in_a_path_is_red(self):
        word = planted()
        path = "docs/%s_notes.md" % word.replace(" ", "_")
        code, out = Repo(self).write(path).run("words")
        self.assertEqual(code, 1, out)
        self.assertTrue(head(out).startswith("words: out"), out)
        self.assertEqual(hits(out), [(word, path, "-")], out)

    def test_retired_word_in_a_rule_anchor_is_red(self):
        word = planted()
        repo = Repo(self).write("src/cap.py", "VALUE = 1\n# Keep to rule:%s-cap.\n" % word.replace(" ", "-"))
        # The probe reads names, not prose: a comment and a guard case name of the child are not read
        repo.write("src/note.py", "# the %s note\nVALUE = 1\n" % word)
        repo.write("tests/guard/s1.py", 'add("the %s case", f)\n' % word)
        code, out = repo.run("words")
        self.assertEqual(code, 1, out)
        self.assertEqual(hits(out), [(word, "src/cap.py", "2")], out)

    def test_retired_word_in_a_backticked_slug_is_red(self):
        word = planted()
        hyphen = word.replace(" ", "-")
        text = "Intro line.\nSee `%s-cap-rule` for the cap.\nNot `%s` here.\n" % (hyphen, hyphen)
        code, out = Repo(self).write("docs/guide.md", text).run("words")
        self.assertEqual(code, 1, out)
        self.assertEqual(hits(out), [(word, "docs/guide.md", "2")], out)

    def test_a_cite_of_a_tracked_record_by_its_slug_is_not_read(self):
        # A record keeps its old name, so a text that cites it by that name is clean, in backticks or bare.
        word = planted()
        slug = word.replace(" ", "-") + "-cap-%s"
        for rolled in (False, True):  # the child's own record folders, before and after the layout
            with self.subTest(rolled=rolled):
                extras = [(EXTRAS, '{"kinds": {}, "rolled-out": true}')] if rolled else []
                repo = self.based(*extras, ("docs/keep.md", "x\n"))
                folders = layout.folders(repo.root, "record") + (layout.path(repo.root, "notes"),)
                slugs = [slug % kind for kind in ("decision", "debt", "note")]
                for folder, name in zip(folders, slugs):
                    repo.write("%s/%s.md" % (folder, name), "# Record\n")
                repo.publish()
                self.changed(repo, ("docs/guide.md", "".join("See `%s` here.\nSee %s too.\n" % (s, s) for s in slugs)))
                code, out = repo.run("words")
                self.assertEqual((code, head(out), hits(out)), (0, "words: in shape", []), out)

    def test_a_slug_with_no_record_and_a_new_record_name_are_still_red(self):
        word = planted()
        slug = word.replace(" ", "-") + "-cap-rule"
        # a file of that name outside the record folders is no record
        repo = self.based(("docs/guides/%s.md" % slug, "x\n"))
        new = "%s/%s-new-rule.md" % (layout.folders(repo.root, "record")[0], word.replace(" ", "-"))
        self.changed(repo, ("docs/guide.md", "See `%s` here.\n" % slug), (new, "# Record\n"))
        code, out = repo.run("words")
        self.assertEqual(code, 1, out)
        self.assertEqual(sorted(hits(out)), sorted([(word, "docs/guide.md", "1"), (word, new, "-")]), out)

    def test_everyday_word_as_an_identifier_is_not_read(self):
        # An everyday name is read in a path, an anchor or a slug, never in a code name.
        word = planted(prose=True)
        code_text = "%s = 3\n\n\ndef run(%s):\n    return %s\n" % (word, word, word)
        code, out = Repo(self).write("src/pool.py", code_text).run("words")
        self.assertEqual((code, head(out)), (0, "words: in shape"), out)
        repo = Repo(self).write("src/pool.py", code_text)
        repo.write("docs/guide.md", "See rule:%s-limit.\n" % word)
        code, out = repo.run("words")
        self.assertEqual(hits(out), [(word, "docs/guide.md", "1")], out)

    def test_clean_repo_is_in_shape_and_names_the_glossary_commit(self):
        repo = Repo(self).write("src/app.py", "def main():\n    return 1\n")
        repo.write("docs/guide.md", "A %s in prose is fine.\n" % planted())
        code, out = repo.run("words")
        self.assertEqual((code, head(out)), (0, "words: in shape"), out)
        self.assertEqual(hits(out), [], out)
        glossary_commit = subprocess.run(["git", "-C", check_glossary.ROOT, "rev-parse", "HEAD"],
                                         capture_output=True, text=True, check=True).stdout.strip()
        self.assertIn(glossary_commit[:7], out)

    def test_the_word_list_is_read_from_the_glossary_not_copied(self):
        word = planted()
        path = "docs/%s_notes.md" % word.replace(" ", "_")
        repo = Repo(self).write(path)
        code, out = in_process(repo.root)
        self.assertEqual(code, 1, out)
        self.assertEqual(hits(out), [(word, path, "-")], out)
        with mock.patch.object(check_glossary, "rows", dropping(word)):
            code, out = in_process(repo.root)
        self.assertEqual((code, head(out)), (0, "words: in shape"), out)
        self.assertEqual(hits(out), [], out)

    def test_probe_output_is_a_scorecard_group(self):
        word = planted()
        out = Repo(self).write("docs/%s_notes.md" % word.replace(" ", "_")).run("words")[1]
        group = load_probes().GROUP_LINE.match(head(out))
        self.assertIsNotNone(group, out)
        self.assertEqual(group.group(1, 2), ("words", "out"), out)
        _, body = Scorecard.run_card(self, Repo(self), out)  # the scorecard step, from its one home
        self.assertIn("| words | out |", body)
        self.assertIn("| words: %s | finding |" % word, body)

    def test_unreadable_or_empty_glossary_and_unparsable_python_are_unknown(self):
        root = Repo(self).write("docs/guide.md").root
        for text in (None, "# Glossary\n\nNo table here.\n"):
            with self.subTest(glossary=text), mock.patch.object(check_glossary, "read", return_value=text):
                code, out = in_process(root)
                self.assertEqual(code, 2, out)
                self.assertTrue(head(out).startswith("words: unknown"), out)
        code, out = Repo(self).write("src/broken.py", "def (:\n").run("words")
        self.assertEqual(code, 2, out)
        self.assertTrue(head(out).startswith("words: unknown"), out)

    def test_scanners_respect_strings_comments_and_lone_quotes(self):
        word = planted()
        under = word.replace(" ", "_")
        cases = (
            ("src/app.js", 'const open = "/*";\nconst url = "https://x // y";\nconst %s_count = 2;\n' % under
             + "// the %s note\n" % word, "3"),
            ("src/tpl.js", "const text = `\n/* a block\n`;\nconst %s_total = 3;\n" % under, "4"),
            ("src/view.tsx", "const note = <p>Don't stop</p>;\nconst %s_view = 1;\n" % under, "2"),
        )
        for rel, text, line in cases:
            with self.subTest(rel=rel):
                code, out = Repo(self).write(rel, text).run("words")
                self.assertEqual(hits(out), [(word, rel, line)], out)

    # A repo's own domain words (`block` in an ad blocker, `worker` for a Cloudflare Worker) are spelled in its own
    # GLOSSARY.md. A child term is a spelling that spans a retired word, like a term of this repo's glossary.

    def test_a_child_term_spans_a_retired_word_wherever_a_name_is_read(self):
        for prose in (False, True):  # a retired word, and an everyday word tagged (this sense)
            word = planted(prose, one_word=True)
            kebab = "ad-" + word
            repo = child_glossary(Repo(self), "ad " + word)
            repo.write("src/ad_%s.py" % word).write("src/ad%sList.js" % word.capitalize())  # snake and camel path
            repo.write("docs/guide.md", "See `%s-list-rule` and rule:%s-list.\n" % (kebab, kebab))  # a slug, an anchor
            if not prose:
                repo.write("src/rules.py", "ad_%s = 1\n" % word)  # an identifier: read for a retired word only
            with self.subTest(word=word):
                code, out = repo.run("words")
                self.assertEqual((code, head(out), hits(out)), (0, "words: in shape", []), out)

    def test_the_bare_word_still_hits_beside_a_child_term(self):
        word, other = planted(one_word=True), planted(one_word=True, nth=1)
        repo = child_glossary(Repo(self), "ad " + word)
        repo.write("src/ad_%s.py" % word)  # spanned by the term
        repo.write("src/%s_list.py" % word).write("src/%s_ad_%s.py" % (word, word))  # bare, alone and beside the term
        repo.write("src/ad_%s_%s.py" % (word, other))  # a second retired word is no part of the term
        repo.write("src/rules.py", "ad_%s = 1\n%s_total = 2\n" % (word, word))
        code, out = repo.run("words")
        self.assertEqual(code, 1, out)
        self.assertEqual(sorted(hits(out)), sorted([
            (word, "src/%s_list.py" % word, "-"), (word, "src/%s_ad_%s.py" % (word, word), "-"),
            (other, "src/ad_%s_%s.py" % (word, other), "-"), (word, "src/rules.py", "2")]), out)

    def test_a_child_term_that_is_the_retired_word_is_not_honoured(self):
        for prose in (False, True):
            word = planted(prose, one_word=True)
            for term in (word, word + "s"):  # the bare word, and its plural, which the check reads as the word
                with self.subTest(word=word, term=term):
                    repo = child_glossary(Repo(self), term).write("src/%s_list.py" % term)
                    code, out = repo.run("words")
                    # A tagged word retires one sense, so only the untagged one is a glossary clash. Neither spans.
                    clashes = [] if prose else [(term, "GLOSSARY.md", str(CHILD_ROW))]
                    self.assertEqual((code, sorted(hits(out))), (1, sorted(
                        clashes + [(word, "src/%s_list.py" % term, "-")])), out)

    def test_a_child_term_that_repeats_a_claude_settings_term_is_not_honoured(self):
        # This repo's glossary never lets a repo define a term again that it defines. Here it defines `ad <word>` too.
        word = planted(one_word=True)
        term, path = "ad " + word, "src/ad_%s.py" % word
        repo = child_glossary(Repo(self), term).write(path)
        real_rows = check_glossary.rows

        def repeated(text):
            found = real_rows(text)
            return found if CHILD_MARK in text else found + [(term, ["README.md"], [])]
        with mock.patch.object(check_glossary, "rows", repeated):
            code, out = in_process(repo.root)
        self.assertEqual((code, sorted(hits(out))), (1, sorted([(term, "GLOSSARY.md", str(CHILD_ROW)), (word, path, "-")])), out)
        code, out = in_process(repo.root)  # the same child file, with the term this repo's own: honoured
        self.assertEqual((code, hits(out)), (0, []), out)

    def test_a_child_term_that_defines_a_claude_settings_term_again_is_red(self):
        # Plan c146 section 6 item 2: a child glossary adds terms and never defines a claude-settings term again.
        table = check_glossary.rows(check_glossary.read(check_glossary.GLOSSARY))
        term = next(t for t, _homes, _names in table if ":" not in t)
        for child in (term, term + "s", term.upper()):  # the term, its plural and another case all read as the term
            with self.subTest(child=child):
                code, out = child_glossary(Repo(self), "ad lane", child).run("words")
                self.assertEqual((code, head(out), hits(out)), (1, "words: out", [(child, "GLOSSARY.md", str(CHILD_ROW + 1))]), out)
                self.assertIn("defines the claude-settings term '%s' again" % term, out)

    def test_a_tagged_or_camel_child_term_that_defines_a_claude_settings_term_again_is_red(self):
        table = check_glossary.rows(check_glossary.read(check_glossary.GLOSSARY))
        term = next(t for t, _homes, _names in table if ":" not in t)
        pair = next(t for t, _homes, _names in table if re.fullmatch(r"[a-z]+ [a-z]+", t))
        camel = pair.split()[0] + pair.split()[1].capitalize()
        for child, shared in ((term + " (this sense)", term), ("`%s` (This Sense)" % term, term), (camel, pair)):
            with self.subTest(child=child):
                code, out = child_glossary(Repo(self), "ad lane", child).run("words")
                self.assertEqual((code, [h[1:] for h in hits(out)]), (1, [("GLOSSARY.md", str(CHILD_ROW + 1))]), out)
                self.assertIn("defines the claude-settings term '%s' again" % shared, out)

    def test_a_child_term_may_name_its_own_sense_of_a_tagged_word(self):
        # GLOSSARY.md: a "not" name tagged (this sense) retires one sense of an everyday word, so `block` in an ad
        # blocker's glossary names its own sense.
        word = planted(prose=True, one_word=True)
        code, out = child_glossary(Repo(self), word).run("words")
        self.assertEqual((code, head(out), hits(out)), (0, "words: in shape", []), out)

    def test_an_unreadable_child_glossary_is_unknown(self):
        repo = child_glossary(Repo(self), "ad lane").write("README.md")  # one readable file, so the read is not empty
        with open(os.path.join(repo.root, "GLOSSARY.md"), "w", encoding="utf-16") as handle:
            handle.write("# Glossary\n")
        code, out = repo.run("words")
        self.assertEqual(code, 2, out)
        self.assertTrue(head(out).startswith("words: unknown"), out)

    def test_no_child_glossary_at_the_root_changes_nothing(self):
        word = planted(one_word=True)
        path = "src/ad_%s.py" % word
        for repo in (Repo(self).write(path), child_glossary(Repo(self).write(path), "ad " + word, where="docs/GLOSSARY.md")):
            code, out = repo.run("words")  # a glossary anywhere but the root is no child glossary
            self.assertEqual((code, hits(out)), (1, [(word, path, "-")]), out)

    def test_registered_in_groups(self):
        probes = load_probes()
        self.assertIn("words", probes.GROUPS)
        self.assertIs(probes.GROUPS["words"], probes.probe_words)

    # A change is read on what it adds, against the merge base with origin/main: the paths and the lines that its
    # commits, its work tree and its untracked files add. A file already on origin/main is not read again.

    @staticmethod
    def anchored(word):
        """A Python file whose line 2 names `word` in a rule anchor."""
        return "VALUE = 1\n# Keep to rule:%s-cap.\n" % word.replace(" ", "-")

    def based(self, *files):
        """A child repo whose origin/main holds `files`, (path, text) pairs: the base that a change is read against."""
        repo = Repo(self, origin=True)
        for rel, text in files:
            repo.write(rel, text)
        return repo.publish()

    def changed(self, repo, *files):
        """`repo` with one commit that adds or edits `files`, so HEAD is ahead of origin/main."""
        for rel, text in files:
            repo.write(rel, text)
        return repo.commit("change")

    def test_a_retired_word_on_origin_main_and_untouched_is_not_read(self):
        word = planted()
        repo = self.based(("docs/%s_old.md" % word.replace(" ", "_"), "x\n"), ("src/cap.py", self.anchored(word)))
        code, out = repo.run("words")
        self.assertEqual((code, head(out), hits(out)), (0, "words: in shape", []), out)

    def test_a_retired_word_added_after_the_base_is_read_on_its_path_and_line_only(self):
        word = planted()
        under = word.replace(" ", "_")
        repo = self.based(("docs/%s_old.md" % under, "x\n"), ("src/app.py", "VALUE = 1\n"))
        self.changed(repo, ("docs/%s_notes.md" % under, "x\n"), ("src/app.py", self.anchored(word)))
        code, out = repo.run("words")
        self.assertEqual(code, 1, out)
        self.assertEqual(sorted(hits(out)), sorted([(word, "docs/%s_notes.md" % under, "-"), (word, "src/app.py", "2")]),
                         out)

    def test_an_old_line_with_a_retired_word_is_not_read_when_its_file_gets_a_clean_line(self):
        word = planted()
        repo = self.based(("src/cap.py", self.anchored(word)))
        self.changed(repo, ("src/cap.py", self.anchored(word) + "NEW = 2\n"))
        code, out = repo.run("words")
        self.assertEqual((code, head(out), hits(out)), (0, "words: in shape", []), out)

    def test_an_added_line_that_carries_glossary_ok_is_not_reported(self):
        word = planted()
        under = word.replace(" ", "_")
        repo = self.based(("src/app.py", "VALUE = 1\n"))
        self.changed(repo, ("src/app.py", "VALUE = 1\n%s_total = 2  # glossary-ok: the platform spells it so\n"
                                          "%s_count = 3\n" % (under, under)))
        code, out = repo.run("words")
        self.assertEqual((code, head(out), hits(out)), (1, "words: out", [(word, "src/app.py", "3")]), out)

    def test_without_origin_main_or_a_merge_base_the_whole_tree_is_read(self):
        word = planted()
        path = "docs/%s_notes.md" % word.replace(" ", "_")
        for origin in (False, True):  # no origin at all, and an origin that holds no main
            with self.subTest(origin=origin):
                code, out = Repo(self, origin=origin).write(path).run("words")
                self.assertEqual((code, hits(out)), (1, [(word, path, "-")]), out)
        repo = self.based(("src/app.py", "VALUE = 1\n"))
        repo.git("checkout", "-q", "--orphan", "lone")  # HEAD now shares no history with origin/main
        code, out = repo.write(path).commit("lone").run("words")
        self.assertEqual((code, hits(out)), (1, [(word, path, "-")]), out)

    def test_a_subfolder_root_reads_the_change_from_the_repo_top(self):
        word = planted()
        under = word.replace(" ", "_")
        repo = self.based(("sub/keep.md", "x\n"), ("docs/%s_old.md" % under, "x\n"), ("src/app.py", "VALUE = 1\n"))
        self.changed(repo, ("docs/%s_new.md" % under, "x\n"))
        with open(os.path.join(repo.root, "src", "app.py"), "w", encoding="utf-8") as handle:  # uncommitted, outside sub/
            handle.write(self.anchored(word))
        code, out = in_process(os.path.join(repo.root, "sub"))
        self.assertNotIn("unread", out)
        self.assertEqual((code, sorted(hits(out))),
                         (1, sorted([(word, "docs/%s_new.md" % under, "-"), (word, "src/app.py", "2")])), out)

    def test_untracked_non_utf8_text_is_unknown(self):
        repo = self.based(("docs/a.md", "x\n"))
        with open(os.path.join(repo.root, "docs", "latin.txt"), "wb") as handle:  # untracked, no NUL: text it cannot read
            handle.write(b"caf\xe9\n")
        code, out = repo.run("words")
        self.assertEqual((code, head(out).startswith("words: unknown")), (2, True), out)

    def test_untracked_binary_is_an_unread_note_not_unknown(self):
        repo = self.based(("docs/a.md", "x\n"))
        with open(os.path.join(repo.root, "docs", "pic.bin"), "wb") as handle:  # untracked, a NUL in its first bytes
            handle.write(b"\x00\x01\xff")
        code, out = repo.run("words")
        self.assertEqual((code, head(out)), (0, "words: in shape"), out)
        self.assertIn("unread: 1 files, docs/pic.bin", out)

    def test_committed_non_utf8_text_is_not_unknown(self):
        repo = self.based(("docs/a.md", "x\n"))
        with open(os.path.join(repo.root, "docs", "latin.txt"), "wb") as handle:
            handle.write(b"caf\xe9\n")
        repo.git("add", "docs/latin.txt").commit("latin")
        code, out = repo.run("words")
        self.assertEqual((code, head(out)), (0, "words: in shape"), out)
        self.assertIn("unread: 1 files, docs/latin.txt", out)

    def test_the_deadline_counts_the_files_of_the_whole_tree(self):
        probes = load_probes()
        repo = Repo(self).write("a.md").write("b.md").write("c.md")
        with mock.patch.object(probes, "WORDS_DEADLINE", -1):
            code, out = in_process(repo.root, probes=probes)
        self.assertEqual((code, "stopped at a.md, 0 of 3 read" in out), (2, True), out)

    def test_the_deadline_counts_a_changed_file_once_though_it_has_a_path_unit_and_a_code_unit(self):
        probes = load_probes()
        under = planted().replace(" ", "_")
        repo = self.based(("docs/a.md", "x\n"))
        self.changed(repo, ("docs/%s_n.py" % under, "x = 1\n"))
        with mock.patch.object(probes, "WORDS_DEADLINE", -1):
            code, out = in_process(repo.root, probes=probes)
        self.assertEqual((code, "stopped at docs/%s_n.py, 0 of 1 read" % under in out), (2, True), out)


def minified_bundle(word, entries=6000, blobs=160, blob_size=125000):
    """One line of JSON, the shape of a minified data bundle: many small entries, a few long hex blobs, and `word` as
    the last key. Each entry is two names to check (its key and its value); the blobs make the line about 20 MB."""
    entry = ",".join('{"cid":"%016x"}' % (i * 2654435761 % 2 ** 64) for i in range(entries))
    blob = '"%s"' % (("0123456789abcdef" * (blob_size // 16 + 1))[:blob_size])
    return '{"boxes":[%s],"blobs":[%s],"%s_note":1}' % (entry, ",".join([blob] * blobs), word)


# The words group's cost is its CPU time, and a loaded host stretches wall time, not CPU time. So a case caps a child's
# CPU seconds with the kernel's limit and reads what the limit did. The limit is set on POSIX only (CI runs this suite
# on ubuntu only); on Windows only the wall limit applies. The limit is per process: a grandchild, such as the git the
# probe runs, has its own CPU_CAP, so the CPU of the whole tree is not capped. That is a known limit.
CPU_CAP = 30  # seconds of CPU per child: the linear probe takes about 4 s, the quadratic one minutes
BACKSTOP = 900  # wall seconds, for a case that expects no stall
# Wall seconds for the giant line. The CPU cap cannot see a stall that burns no CPU, so wall time must. A sleep of 5 ms
# per name (12,000 names) takes 60 s or more, so the bound stays under 60 s. It stays far above the linear probe under
# load, and below WORDS_DEADLINE, so the probe's own deadline never ends the run first.
WALL_BOUND = 55


def capped_run(argv, wall=BACKSTOP):
    """The child's CompletedProcess, or None when it reached `wall` seconds. On POSIX the kernel stops it past CPU_CAP
    seconds of CPU (see killed_by_cap); on Windows only `wall` applies."""
    def cap():
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_CAP, CPU_CAP))
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=wall, preexec_fn=cap if resource else None)
    except subprocess.TimeoutExpired:
        return None


def killed_by_cap(returncode):
    """True when the kernel stopped the child at its CPU limit: SIGXCPU, or SIGKILL at the hard limit."""
    return resource is not None and returncode in (-signal.SIGXCPU, -signal.SIGKILL)


class WordsSpeed(unittest.TestCase):
    """The words group on a repo that holds one giant single-line data file, as banchi holds three of 36 to 42 MB under
    demo-assets/mirror/bundle/. check_glossary.code_problems checks the opt-out marker in its `hit()` for every name,
    and scans the whole line each time, so a one-line file costs its length times its names: minutes with no output."""

    REL = "data/bundle.json"

    def test_a_giant_single_line_file_does_not_stall_the_probe(self):
        word = planted(one_word=True)
        repo = Repo(self).write("src/app.py", "def main():\n    return 1\n").write(self.REL, minified_bundle(word))
        done = capped_run([sys.executable, PROBES, "words", repo.root], wall=WALL_BOUND)
        if done is None:
            self.fail("the words group did not finish %s (a 20 MB line, 12,000 names) in %d s of wall time" % (self.REL, WALL_BOUND))
        if killed_by_cap(done.returncode):
            self.fail("the words group used more than %d s of CPU on %s (a 20 MB line, 12,000 names)" % (CPU_CAP, self.REL))
        out = done.stdout
        reported = (word, self.REL, "1") in hits(out)
        # A note line such as `unread:`. Never the head: a deadline stop writes the file's name there, and that is no pass.
        declared = any(self.REL in line for line in out.splitlines()[1:] if not ITEM.match(line))
        # Reading the file, or saying it was skipped: never "in shape" with the word unread, and never a stop.
        self.assertTrue(reported or declared, "the words group neither reported the planted word nor declared %s skipped:\n%s" % (self.REL, out))
        if reported:
            self.assertEqual((done.returncode, head(out)), (1, "words: out"), out)

    def test_a_deadline_ends_the_probe_with_an_unknown_that_names_the_file(self):
        # WORDS_DEADLINE: a module constant of compliance_probes, in seconds, read when probe_words runs.
        probes = load_probes()
        repo = Repo(self)
        for n in range(6):
            repo.write("src/m%d.py" % n, "def f():\n    return %d\n" % n)
        with mock.patch.object(probes, "WORDS_DEADLINE", 1e-6, create=True):
            code, out = in_process(repo.root, probes=probes)
        found = re.fullmatch(r"words: unknown - stopped at (\S+), (\d+) of (\d+) read", head(out))
        self.assertEqual(code, 2, out)
        self.assertIsNotNone(found, out)
        stopped, read, total = found.group(1), int(found.group(2)), int(found.group(3))
        self.assertEqual(total, 6, out)  # M is the tracked files
        self.assertLess(read, total, out)  # N is how many were read before the stop
        self.assertIn(stopped, ["src/m%d.py" % n for n in range(6)], out)
        group = probes.GROUP_LINE.match(head(out))  # a scorecard group line: score unknown, the stop is its gap
        self.assertEqual(group.group(1, 2), ("words", "unknown"), out)
        _, body = Scorecard.run_card(self, Repo(self), out)
        self.assertIn("| words | unknown |", body)

    def test_a_deadline_also_stops_the_probe_inside_one_giant_file(self):
        # Banchi's chunks hold about 100 times the names per byte of the fixture above, so a probe that fixes the line scan and
        # checks its deadline only between files still runs minutes inside one file. The stop must come from inside it.
        # The child's clock moves 0.01 s per read, so the 0.5 s deadline passes after about 50 names on any host.
        repo = Repo(self).write("src/app.py", "def main():\n    return 1\n").write(self.REL, minified_bundle(planted(one_word=True)))
        script = ("import importlib.util, sys, types\n"
                  "spec = importlib.util.spec_from_file_location('probes_in_child', %r)\n"
                  "probes = importlib.util.module_from_spec(spec)\n"
                  "spec.loader.exec_module(probes)\n"
                  "reads = [0]\n"
                  "def monotonic():\n"
                  "    reads[0] += 1\n"
                  "    return reads[0] / 100\n"
                  "probes.time = types.SimpleNamespace(monotonic=monotonic)\n"
                  "probes.WORDS_DEADLINE = 0.5\n"
                  "sys.exit(probes.main(['words', %r]))\n") % (PROBES, repo.root)
        done = capped_run([sys.executable, "-c", script])
        if done is None:
            self.fail("the words group neither stopped at its deadline nor reached its CPU cap on %s" % self.REL)
        if killed_by_cap(done.returncode):
            self.fail("the words group used more than %d s of CPU, and its deadline did not stop it inside %s" % (CPU_CAP, self.REL))
        self.assertEqual(done.returncode, 2, "the deadline did not end the words group with an unknown:\n" + done.stdout)
        self.assertRegex(head(done.stdout), r"^words: unknown - stopped at %s, \d+ of 2 read$" % re.escape(self.REL), done.stdout)

    def test_the_default_deadline_leaves_a_normal_repo_alone(self):
        code, out = Repo(self).write("src/a.py", "def f():\n    return 1\n").run("words")
        self.assertEqual((code, head(out)), (0, "words: in shape"), out)
        self.assertNotIn("stopped at", out)


class Slugs(unittest.TestCase):
    """The slugs group: a slug over 32 characters in the child's own record folders or notes folder is one gap item,
    whether a change adds it against origin/main or main already holds it. The run that judges one change (the child CI
    step, `--report-only`) stays green on it."""

    OLD = ["b" * 33, "c" * 33, "d" * 33, "e" * 33]  # over 32 characters, in git's sort order

    def child(self, rolled=False, old=None):
        """(repo, record folders) of a child clone, its origin/main holding the `old` long slugs (the four of OLD by
        default) and a short one."""
        repo = Repo(self, origin=True)
        if rolled:
            repo.write(EXTRAS, '{"kinds": {}, "rolled-out": true}')
        folders = layout.folders(repo.root, "record")  # the child's own folders, never this repo's
        for slug in self.OLD if old is None else old:
            repo.write("%s/%s.md" % (folders[0], slug), "# Record\n")
        repo.write("%s/short.md" % folders[0])
        return repo.publish(), folders

    @staticmethod
    def items(out):
        return [line for line in out.splitlines()[1:] if line[:1].isspace()]

    @staticmethod
    def gap(path):
        return "  %s: gap - slug over 32 characters" % path

    def test_old_long_slugs_alone_are_each_a_gap(self):
        repo, folders = self.child()
        note = "%s/%s.md" % (layout.path(repo.root, "notes"), "n" * 33)
        repo.write(note).write("%s/%s.md" % (folders[0], "s" * 32)).publish()  # a note name too; 32 characters pass
        code, out = repo.run("slugs")
        self.assertEqual(code, 1, "an old long name is not a gap: " + out)
        self.assertTrue(head(out).startswith("slugs: out"), out)
        want = [self.gap("%s/%s.md" % (folders[0], slug)) for slug in self.OLD] + [self.gap(note)]
        self.assertEqual(sorted(self.items(out)), sorted(want), out)
        # The child CI step judges one change: it warns and never fails on a name main already holds.
        done = subprocess.run([sys.executable, PROBES, "slugs", repo.root, "--report-only"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, "the report-only run fails a change on an old long name: " + done.stdout)

    def test_an_added_long_slug_and_each_old_one_is_one_gap(self):
        repo, folders = self.child()
        new = "%s/%s.md" % (folders[0], "f" * 33)
        repo.branch("work").write(new).commit()
        code, out = repo.run("slugs")
        self.assertEqual(code, 1, out)
        self.assertTrue(head(out).startswith("slugs: out"), out)
        want = [self.gap("%s/%s.md" % (folders[0], slug)) for slug in self.OLD] + [self.gap(new)]
        self.assertEqual(sorted(self.items(out)), sorted(want), out)

    def test_a_short_slug_added_and_a_long_name_outside_a_record_folder_pass(self):
        repo, folders = self.child(old=())
        repo.branch("work").write("%s/%s.md" % (folders[0], "s" * 32))  # 32 characters pass
        repo.write("%s/%s.txt" % (folders[0], "t" * 40)).write("src/%s.md" % ("u" * 40)).commit()  # not a record: a .txt, another folder
        code, out = repo.run("slugs")
        self.assertEqual((code, self.items(out)), (0, []), out)
        self.assertTrue(head(out).startswith("slugs: in shape"), out)

    def test_the_childs_own_record_folders_are_read(self):
        # Not rolled out, a child keeps records at decisions/ and debts/; rolled out, under docs/. This repo's layout is rolled out.
        seen = set()
        for rolled in (False, True):
            repo, folders = self.child(rolled)
            seen.add(folders)
            for folder in folders:
                with self.subTest(rolled=rolled, folder=folder):
                    new = "%s/%s.md" % (folder, "g" * 33)
                    repo.branch("work-" + folder.replace("/", "-")).write(new).commit()
                    code, out = repo.run("slugs")
                    self.assertEqual(code, 1, out)
                    self.assertIn(new, "\n".join(self.items(out)))
        self.assertEqual(len(seen), 2, seen)  # the two children hold their records in different folders

    def test_a_child_with_no_origin_main_is_unknown(self):
        # With no base, an added slug cannot be told from an old one: unknown, never in shape.
        repo = Repo(self)
        folder = layout.folders(repo.root, "record")[0]
        repo.write("%s/%s.md" % (folder, self.OLD[0])).commit("base")
        code, out = repo.run("slugs")
        self.assertEqual(code, 2, out)
        self.assertTrue(head(out).startswith("slugs: unknown"), out)

    def test_probe_output_is_a_scorecard_group_and_each_old_slug_is_a_row(self):
        repo, folders = self.child()
        out = repo.branch("work").write("src/a.py").commit().run("slugs")[1]
        group = load_probes().GROUP_LINE.match(head(out))  # the scorecard's one reader of a group line
        self.assertIsNotNone(group, out)
        self.assertEqual(group.group(1, 2), ("slugs", "out"), "old long names leave the group in shape: " + out)
        _, body = Scorecard.run_card(self, Repo(self), out)
        rows = body.partition("## Notes")[0]
        self.assertIn("| slugs | out |", rows)
        scored = [r for r in rows.splitlines() if r.startswith("| slugs: ")]
        self.assertEqual(len(scored), len(self.OLD), body)
        for slug in self.OLD:
            self.assertEqual(len([r for r in scored if slug in r]), 1, body)

    def test_a_note_file_name_over_32_characters_is_out_of_shape(self):
        # A note file is a slug too: the notes folder is read with the record folders.
        repo, _ = self.child(old=())
        note = "%s/%s.md" % (layout.path(repo.root, "notes"), "n" * 33)
        repo.branch("work").write(note).commit()
        code, out = repo.run("slugs")
        self.assertEqual(code, 1, out)
        self.assertTrue(head(out).startswith("slugs: out"), out)
        items = self.items(out)
        self.assertEqual(len(items), 1, out)
        self.assertIn(note, items[0])

    def test_a_valid_note_file_and_the_notes_readme_read_in_shape(self):
        repo, _ = self.child(old=())
        folder = layout.path(repo.root, "notes")
        repo.branch("work").write("%s/%s.md" % (folder, "v" * 32)).write("%s/README.md" % folder).commit()
        code, out = repo.run("slugs")
        self.assertEqual((code, self.items(out)), (0, []), out)
        self.assertTrue(head(out).startswith("slugs: in shape"), out)

    def test_registered_in_groups(self):
        self.assertIn("slugs", load_probes().GROUPS)


class RecordRows(unittest.TestCase):
    """Four strict readings of a child's records. The item lines the builder prints:

      `  <path>: gap - slug over 32 characters`  (slugs; the cases are in class Slugs)
      `  <old notes file>:<n>: gap - added or edited after the notes folder came`  (slugs; <n> is the line at HEAD)
      `  <path>: gap - holds many records`  (layout)
      `  .claude/layout-extras.json: gap - <the LayoutError, on one line>`  (layout)
      A missing `holds` path in the owner repo starts `  .claude/layout-extras.json: gap - ` and names the path.

    A slugs run with no record file and no note file is `slugs: n/a`."""

    LATE = "  %s:%d: gap - added or edited after the notes folder came"
    MANY = "  %s: gap - holds many records"
    EXTRAS_GAP = "  %s: gap - " % EXTRAS
    ORIGIN = "https://github.com/me/child.git"

    @staticmethod
    def items(out):
        return Slugs.items(out)

    def noted(self, before=("- 1: one", "- 2: two"), note=True):
        """(repo, old notes file): a child with the old notes file, then (with `note`) its first one-file note."""
        repo = Repo(self, origin=True)
        old = layout.path(repo.root, "debt-notes")
        repo.write(old, "".join(line + "\n" for line in before)).commit("old notes")
        if note:
            repo.write("%s/first.md" % layout.path(repo.root, "notes"), "- first: a note\n").commit("first note")
        return repo, old

    @staticmethod
    def lines(repo, old, *lines):
        return repo.write(old, "".join(line + "\n" for line in lines)).publish()

    def rolled_out(self, repo, old):
        """The old notes file's new path, with the roll-out staged: the mark, and a `git mv` of the file."""
        repo.write(EXTRAS, json.dumps({"kinds": {}, "rolled-out": True}))
        new = layout.path(repo.root, "debt-notes")
        self.assertNotEqual(new, old, "the roll-out moves the old notes file")
        os.makedirs(os.path.join(repo.root, os.path.dirname(new)), exist_ok=True)
        repo.git("mv", old, new)
        return new

    def test_a_line_added_or_edited_after_the_first_note_is_a_gap(self):
        repo, old = self.noted()
        self.lines(repo, old, "- 1: one", "- 2: two, edited", "- 3: late")
        code, out = repo.run("slugs")
        self.assertEqual(code, 1, "a late line of the old notes file is not a gap: " + out)
        self.assertEqual(self.items(out), [self.LATE % (old, 2), self.LATE % (old, 3)], out)
        for case, apart in (("added with the move", False), ("added after the move", True)):
            with self.subTest(case=case):
                repo, old = self.noted()
                new = self.rolled_out(repo, old)
                if apart:
                    repo.commit("roll out")
                self.lines(repo, new, "- 1: one", "- 2: two", "- 3: late")
                code, out = repo.run("slugs")
                self.assertEqual((code, self.items(out)), (1, [self.LATE % (new, 3)]), out)

    def test_a_late_line_stays_a_gap_when_every_note_file_is_gone(self):
        repo, old = self.noted()
        repo.git("rm", "-q", "%s/first.md" % layout.path(repo.root, "notes")).commit("note done")
        self.lines(repo, old, "- 1: one", "- 2: two", "- 3: late")
        code, out = repo.run("slugs")
        self.assertEqual(self.items(out), [self.LATE % (old, 3)], "the notes folder once came: " + out)

    def test_a_deleted_or_moved_line_and_a_line_from_before_the_notes_are_no_gap(self):
        for case, before, after, note in (("deleted", ("- 1: one", "- 2: two"), ("- 2: two",), True),
                                          ("moved", ("- 1: one", "- 2: two"), ("- 2: two", "- 1: one"), True),
                                          ("no note ever", ("- 1: one",), ("- 1: one", "- 2: two"), False)):
            with self.subTest(case=case):
                repo, old = self.noted(before, note)
                self.lines(repo, old, *after)
                code, out = repo.run("slugs")
                self.assertEqual((code, self.items(out)), (0, []), out)
        with self.subTest(case="added before the first note"):
            repo, old = self.noted(note=False)
            repo.write(old, "- 1: one\n- 2: two\n- 3: before\n").commit("more")
            repo.write("%s/first.md" % layout.path(repo.root, "notes"), "- first: a note\n").publish()
            code, out = repo.run("slugs")
            self.assertEqual((code, self.items(out)), (0, []), out)
        with self.subTest(case="the file moved by the roll-out"):
            repo, old = self.noted()
            self.rolled_out(repo, old)
            repo.publish()
            code, out = repo.run("slugs")
            self.assertEqual((code, self.items(out)), (0, []), "a move with no change reads as late lines: " + out)

    def test_a_child_with_no_record_and_no_note_file_is_na(self):
        repo = Repo(self, origin=True).write("src/a.py").publish()
        code, out = repo.run("slugs")
        self.assertEqual(code, 0, out)
        self.assertTrue(head(out).startswith("slugs: n/a"), "no record and no note file is not n/a: " + out)

    def test_a_shallow_clone_is_unknown_for_the_old_notes_file(self):
        repo, old = self.noted()
        self.lines(repo, old, "- 1: one", "- 2: two", "- 3: late")
        bare = subprocess.run(["git", "-C", repo.root, "remote", "get-url", "origin"], check=True, capture_output=True,
                              text=True).stdout.strip()
        shallow = Repo(self)
        shutil.rmtree(shallow.root)
        url = "file:///" + os.path.abspath(bare).replace(os.sep, "/").lstrip("/")  # a path clone ignores --depth
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", "main", url, shallow.root],
                       check=True, capture_output=True)
        code, out = shallow.run("slugs")
        self.assertEqual(code, 2, "a shallow clone's history reads as complete: " + out)
        self.assertTrue(head(out).startswith("slugs: unknown"), out)

    def test_a_git_read_of_the_history_that_fails_is_unknown(self):
        repo, old = self.noted()
        blob = subprocess.run(["git", "-C", repo.root, "rev-parse", "HEAD:" + old], check=True, capture_output=True,
                              text=True).stdout.strip()
        self.lines(repo, old, "- 1: one", "- 2: two", "- 3: late")
        lost = os.path.join(repo.root, ".git", "objects", blob[:2], blob[2:])  # the file as the first note saw it
        os.chmod(lost, 0o600)  # git writes objects read-only, which Windows does not remove
        os.remove(lost)
        code, out = repo.run("slugs")
        self.assertEqual(code, 2, "a history git cannot read is judged: " + out)
        self.assertTrue(head(out).startswith("slugs: unknown"), out)

    def shaped(self, extras=None, origin=None, clone=False):
        """A rolled-out child that `layout` reads in shape: every core kind, and `extras` keys in its extras file.
        `origin`: its origin's URL. `clone`: a clone of a bare origin instead, for a `strict` run."""
        repo = Repo(self, origin=clone).core()
        kinds = {name: {"path": name} for name in ("src", "scripts")}
        repo.write(EXTRAS, json.dumps(dict({"kinds": kinds, "rolled-out": True}, **(extras or {}))))
        return repo.git("remote", "add", "origin", origin) if origin else repo

    @staticmethod
    def records():
        kinds = layout.layout()["kinds"]
        return [kinds[name]["path"] for name in ("decisions", "debts")]

    TWO = "# One\n\nDon't stop at `/*` or `<!--`, and a lone \" here.\n\n# Two\n"

    @staticmethod
    def crlf(text):
        return text.replace("\n", "\r\n")

    def recorded(self, texts):
        """(exit code, out, items) of one `layout` run on a rolled-out child that holds `texts`, {path: text}."""
        repo = self.shaped()
        for rel, text in texts.items():
            repo.write(rel, text)
        code, out = repo.run("layout")
        return code, out, self.items(out)

    def test_one_file_that_holds_many_records_is_a_gap(self):
        folder, debts = self.records()
        # A `<!--` in mid-line is text, so it hides no heading, whatever `-->` follows.
        mid = "# One\n\ntext <!--\n# Hidden\n-->\n"
        shapes = {
            "comment-mid-line": mid, "comment-mid-line-crlf": self.crlf(mid),
            "comment-mid-line-and-a-later-arrow": "# One\n\nWrite <!-- first.\n\n# Two\n\n```mermaid\nA --> B\n```\n",
            "tick-in-a-comment": "# One\n\n<!-- a ` --> b `\n\n# Two\n",
            "setext": "One\n===\n\nTwo\n===\n",
            "setext-crlf": self.crlf("One\n===\n\nTwo\n===\n"),
            "crlf": self.crlf(self.TWO),
            "bom": "\ufeff# One\n\n# Two\n",
            "comments-closed": "# One\n\ntext <!-- a --> and <!-- b -->\n# Two\n",
            "openers-in-inline-code": "# One\n\nWrite `<!--` or ``<pre>`` here.\n# Two\n",
            "openers-in-a-fence": "# One\n\n```\ntext <!--\n<pre>\n```\n\n# Two\n",
            "pre-in-a-comment": "# One\n\n<!--\n<pre>\n-->\n\n# Two\n",
            "pre-closed-on-its-line": "# One\n\n<pre>x</pre>\n\n# Two\n",
            "after-a-pre": "# One\n\n<pre>\n# no\n</pre>\n\n# Two\n",
            "comment-after-the-heading": "# One\n\n# Two <!--\n# Hidden\n-->\n",
        }
        texts = {"%s/%s.md" % (folder, name): text for name, text in shapes.items()}
        texts.update({folder + ".md": "# Records\n", debts.upper().replace("DOCS/", "docs/") + ".MD": "# Records\n",
                      folder + "/many.md": self.TWO, folder + "/upper.MD": self.TWO})
        code, out, items = self.recorded(texts)
        self.assertEqual(code, 1, "many records in one file pass: " + out)
        for rel in texts:
            with self.subTest(rel=rel):
                self.assertIn(self.MANY % rel, items, "%s holds many records and is no gap" % rel)
        self.assertEqual(len(items), len(texts), out)

    def test_fenced_headings_and_files_outside_the_record_folders_hold_one_record(self):
        folder = self.records()[0]
        fenced = ("# One\n\n## Part\n\n```sh\n# a comment\n```\n\n~~~\n# another\n~~~\n\n"
                  "````md\n```\n# inside the longer fence\n```\n````\n\n#hashtag\n")
        comment = "# One\n\n<!--\n# Hidden\n-->\n"
        pre = '# One\n\n<pre lang="sh">\n# Hidden\n</pre>\n'
        front = "---\n# a YAML comment\n---\n# One\n"
        shapes = {
            "fenced": fenced, "fenced-crlf": self.crlf(fenced),
            "unclosed-fence": "# One\n\n```\n# Two\n",
            "comment": comment, "comment-crlf": self.crlf(comment),
            "comment-reopened": "# One\n\n<!-- a --> b <!--\n# Hidden\n-->\n",
            "pre": pre, "pre-crlf": self.crlf(pre),
            "front-matter": front, "front-matter-crlf": self.crlf(front),
            "front-matter-bom": "\ufeff" + front,
        }
        texts = {"%s/%s.md" % (folder, name): text for name, text in shapes.items()}
        texts.update({kind_path("todo"): self.TWO, "docs/index.md": self.TWO})
        code, out, items = self.recorded(texts)
        for rel in texts:
            with self.subTest(rel=rel):
                self.assertNotIn(self.MANY % rel, items, "%s holds one record and is a gap" % rel)
        self.assertEqual((code, out.strip()), (0, "layout: in shape"))

    ENTRY = {"name": "box", "owner": "me/child", "preflight": "scripts/preflight.sh"}

    def shared(self, files=(), origin=ORIGIN, **entry):
        item = {key: value for key, value in dict(self.ENTRY, **entry).items() if value is not None}
        repo = self.shaped({"shared-resources": [item]}, origin)
        for rel in files:
            repo.write(rel)
        return repo

    def extras_gap(self, repo):
        """The one item of a `layout` run that is out for the extras file alone."""
        code, out = repo.run("layout")
        self.assertEqual(code, 1, "a bad shared-resources entry passes: " + out)
        items = self.items(out)
        self.assertEqual(len(items), 1, out)
        self.assertTrue(items[0].startswith(self.EXTRAS_GAP), out)
        return items[0]

    def test_a_shared_resources_entry_the_layout_refuses_is_a_gap(self):
        for case, repo in (("no preflight", self.shared(preflight=None)),
                           ("preflight file absent in the owner repo", self.shared()),
                           ("preflight outside the repo", self.shared(preflight="../out.sh"))):
            with self.subTest(case=case):
                with self.assertRaises(layout.LayoutError) as refused:
                    layout.shared_resources(repo.root)
                line = self.extras_gap(repo)
                reason = " ".join(str(refused.exception).split()).split(os.path.basename(EXTRAS) + ": ", 1)[1]
                self.assertTrue(line.endswith(reason), "the item does not give the layout's reason: " + line)
                self.assertNotIn(os.path.basename(repo.root), line, "the item prints the machine's path to the child")

    def test_a_holds_path_the_owner_repo_lacks_is_a_gap(self):
        line = self.extras_gap(self.shared(files=("scripts/preflight.sh",), holds="scripts/gone"))
        self.assertIn("scripts/gone", line)

    def test_a_good_entry_and_paths_of_another_repo_print_nothing(self):
        both = ("scripts/preflight.sh", "scripts/held/a.sh")
        for case, repo in (("owner with both paths", self.shared(files=both, holds="scripts/held")),
                           ("holds written with a backslash", self.shared(files=both, holds="scripts\\held\\a.sh")),
                           ("another repo owns them", self.shared(owner="me/other", holds="scripts/held"))):
            with self.subTest(case=case):
                code, out = repo.run("layout")
                self.assertEqual((code, out.strip()), (0, "layout: in shape"))

    def test_a_child_with_no_github_origin_cannot_judge_the_preflight(self):
        code, out = self.shared(origin=None).run("layout")
        self.assertEqual(code, 2, "an unjudged preflight reads as a verdict: " + out)
        self.assertTrue(head(out).startswith("layout: unknown"), out)


class LiveHooks(unittest.TestCase):
    """The hooks group: the clone's settings.json `.hooks` against the live $HOME/.claude/settings.json `.hooks`.
    hooks.SessionStart is ignored on both sides, since a cloud install rewrites it (install.sh). The fixtures read this
    checkout's settings.json at test time, so the hooks are the real full-size set and no case pastes them."""

    SOURCE = os.path.join(os.path.dirname(HERE), "settings.json")
    NEW_COMMAND = "python3 hooks/changed.py"
    # The SessionStart entry a cloud install writes, shortened. Its command text is unique to this class.
    REFRESH = {"matcher": "startup|resume",
               "hooks": [{"type": "command", "command": "i=$(cat); bash -s -- --cloud"}]}

    def source(self):
        """This checkout's settings.json as a new dict, so a case edits its own copy."""
        with open(self.SOURCE, encoding="utf-8") as handle:
            return json.load(handle)

    @staticmethod
    def text(doc):
        return json.dumps(doc, indent=2)

    @staticmethod
    def other_event(doc):
        """The first event other than SessionStart."""
        return next(event for event in doc["hooks"] if event != "SessionStart")

    @staticmethod
    def escaped(text):
        """`text` as the pretty-printed JSON writes it, so a command with quotes still finds its line."""
        return json.dumps(text)[1:-1]

    @staticmethod
    def changed(out):
        """The item lines that add or remove text, without their indent. The `---` and `+++` headers are not changes."""
        return [line[2:] for line in out.splitlines()[1:]
                if line[2:3] in ("+", "-") and not line.startswith(("  ---", "  +++"))]

    def dangling_link(self, path):
        """A symlink at `path` whose target does not exist. A case skips where this platform makes no symlinks."""
        try:
            os.symlink("missing.json", path)
        except (OSError, NotImplementedError):
            self.skipTest("no symlinks here")

    def clone(self, text, dangling=False):
        """A claude-settings clone whose settings.json holds `text`; with no settings.json when `text` is None.
        `dangling`: the settings.json is a symlink to a file that is not there, and git tracks it."""
        repo = Repo(self)
        if dangling:
            self.dangling_link(os.path.join(repo.root, "settings.json"))
            return repo.git("add", "-f", "settings.json")
        return repo.write("settings.json", text) if text is not None else repo.write("README.md")

    def live(self, text, dangling=False):
        """A HOME folder whose ~/.claude/settings.json holds `text`; with no file when `text` is None.
        `dangling`: that file is a symlink to a file that is not there."""
        home = tempfile.mkdtemp(prefix="home-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, home, True)
        if text is not None or dangling:
            os.makedirs(os.path.join(home, ".claude"))
        self.settings_file(os.path.join(home, ".claude", "settings.json"), text, dangling)
        return home

    def config_dir(self, text):
        """A CLAUDE_CONFIG_DIR folder whose settings.json holds `text`, as `live()` makes ~/.claude; no file when `text` is None."""
        folder = tempfile.mkdtemp(prefix="cfg-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        self.settings_file(os.path.join(folder, "settings.json"), text)
        return folder

    def settings_file(self, path, text, dangling=False):
        """Write `text` to `path`; leave no file when `text` is None. `dangling`: make `path` a link to a file that is not there."""
        if dangling:
            self.dangling_link(path)
        elif text is not None:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)

    def probe(self, repo, home, config=None, cwd=None):
        """(exit code, stdout, stderr) of the hooks group on `repo` with HOME at `home`. `config`: the CLAUDE_CONFIG_DIR the run
        gets, `""` included. None strips the variable, so this process's own value cannot leak into a case that does not set it.
        `cwd`: the folder the run starts in."""
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        if config is not None:
            env["CLAUDE_CONFIG_DIR"] = config
        env["HOME"] = env["USERPROFILE"] = home  # USERPROFILE is the home that expanduser reads on Windows
        done = subprocess.run([sys.executable, PROBES, "hooks", repo.root], capture_output=True, text=True, env=env, cwd=cwd)
        return done.returncode, done.stdout, done.stderr

    def check(self, clone_text, live_text):
        return self.probe(self.clone(clone_text), self.live(live_text))

    def test_identical_hooks_are_in_shape(self):
        clone, live = self.source(), self.source()
        live.setdefault("permissions", {}).setdefault("allow", []).append("Bash(cloud-only:*)")  # outside .hooks: not read
        reversed_keys = json.loads(self.text(live), object_pairs_hook=lambda pairs: dict(reversed(pairs)))
        for name, doc in (("the same hooks", live), ("the same hooks, keys in reverse order", reversed_keys)):
            with self.subTest(name):
                code, out, err = self.check(self.text(clone), self.text(doc))
                self.assertEqual(code, 0, err or out)
                self.assertTrue(head(out).startswith("hooks: in shape"), err or out)

    def test_a_session_start_only_difference_is_in_shape(self):
        def without_session_start(doc):
            doc["hooks"].pop("SessionStart")
            return doc

        rewritten = self.source()
        rewritten["hooks"]["SessionStart"] = [entry for entry in rewritten["hooks"]["SessionStart"]
                                              if "startup" not in entry.get("matcher", "")] + [self.REFRESH]
        cases = (("live rewritten as a cloud install writes it", self.source(), rewritten),
                 ("live without SessionStart", self.source(), without_session_start(self.source())),
                 ("clone without SessionStart", without_session_start(self.source()), self.source()))
        for name, clone, live in cases:
            with self.subTest(name):
                code, out, err = self.check(self.text(clone), self.text(live))
                self.assertEqual(code, 0, err or out)
                self.assertTrue(head(out).startswith("hooks: in shape"), err or out)

    def test_a_changed_command_in_another_event_is_out(self):
        clone, live = self.source(), self.source()
        event = self.other_event(live)
        old = live["hooks"][event][0]["hooks"][0]["command"]
        live["hooks"][event][0]["hooks"][0]["command"] = self.NEW_COMMAND
        code, out, err = self.check(self.text(clone), self.text(live))
        self.assertEqual(code, 1, err or out)  # scope first: the verdict, then the lines it names
        self.assertTrue(head(out).startswith("hooks: out"), err or out)
        self.assertTrue(all(line.startswith("  ") for line in out.splitlines()[1:]), out)
        changed = self.changed(out)
        self.assertTrue(any(self.escaped(self.NEW_COMMAND) in line for line in changed), out)  # the live command
        self.assertTrue(any(self.escaped(old) in line for line in changed), out)  # the clone's command
        self.assertFalse(any('"SessionStart"' in line for line in out.splitlines()[1:]), out)

    def test_a_hook_event_missing_live_is_out(self):
        clone, live = self.source(), self.source()
        event = self.other_event(live)
        command = live["hooks"].pop(event)[0]["hooks"][0]["command"]
        code, out, err = self.check(self.text(clone), self.text(live))
        self.assertEqual(code, 1, err or out)
        self.assertTrue(head(out).startswith("hooks: out"), err or out)
        changed = self.changed(out)
        self.assertTrue(any(('"%s"' % event) in line for line in changed), out)
        self.assertTrue(any(self.escaped(command) in line for line in changed), out)

    def test_an_extra_live_event_is_out(self):
        clone, live = self.source(), self.source()
        live["hooks"]["Notification"] = [{"hooks": [{"type": "command", "command": self.NEW_COMMAND}]}]
        code, out, err = self.check(self.text(clone), self.text(live))
        self.assertEqual(code, 1, err or out)
        self.assertTrue(head(out).startswith("hooks: out"), err or out)
        changed = self.changed(out)
        self.assertTrue(any('"Notification"' in line for line in changed), out)
        self.assertTrue(any(self.NEW_COMMAND in line for line in changed), out)

    def test_a_session_start_difference_beside_a_real_change_is_out(self):
        clone, live = self.source(), self.source()
        live["hooks"]["SessionStart"] = [self.REFRESH]
        live["hooks"][self.other_event(live)][0]["hooks"][0]["command"] = self.NEW_COMMAND
        code, out, err = self.check(self.text(clone), self.text(live))
        self.assertEqual(code, 1, err or out)
        self.assertTrue(head(out).startswith("hooks: out"), err or out)
        items = out.splitlines()[1:]
        self.assertFalse(any('"SessionStart"' in line or self.REFRESH["hooks"][0]["command"] in line for line in items), out)
        self.assertTrue(any(self.NEW_COMMAND in line for line in self.changed(out)), out)

    def test_a_live_file_that_is_missing_is_unknown(self):
        code, out, err = self.check(self.text(self.source()), None)
        self.assertEqual(code, 2, err or out)
        self.assertTrue(head(out).startswith("hooks: unknown - "), err or out)

    def test_invalid_json_on_either_side_is_unknown(self):
        good = self.text(self.source())
        for side, clone, live in (("live", good, "{ not json"), ("clone", "{ not json", good)):
            with self.subTest(side):
                code, out, err = self.check(clone, live)
                self.assertEqual(code, 2, err or out)
                self.assertTrue(head(out).startswith("hooks: unknown - "), err or out)

    def test_a_clone_settings_json_that_is_not_utf8_is_unknown(self):
        text = self.text(self.source())
        at = text.index('"command": "') + len('"command": "')
        raw = text[:at].encode("utf-8") + b"\xff" + text[at:].encode("utf-8")  # inside a string: only the decode refuses it
        repo = Repo(self)
        with open(os.path.join(repo.root, "settings.json"), "wb") as handle:
            handle.write(raw)
        code, out, err = self.probe(repo, self.live(text))
        self.assertEqual(code, 2, err or out)
        self.assertTrue(head(out).startswith("hooks: unknown - "), err or out)
        self.assertIn("UTF-8", head(out), err or out)  # the reason is the encoding, not a diff or a parse error
        self.assertNotIn("trusts:", out, err or out)

    def test_a_hooks_value_that_is_not_an_object_is_unknown(self):
        for side in ("clone", "live"):
            for value in ([], "none", None):
                with self.subTest(side=side, value=value):
                    doc = self.source()
                    doc["hooks"] = value
                    bad, good = self.text(doc), self.text(self.source())
                    clone_text, live_text = (bad, good) if side == "clone" else (good, bad)
                    code, out, err = self.check(clone_text, live_text)
                    self.assertEqual(code, 2, err or out)
                    self.assertTrue(head(out).startswith("hooks: unknown - "), err or out)
                    self.assertIn("%s settings.json has no `hooks` object" % side, head(out), err or out)

    def test_a_clone_without_settings_json_is_na(self):
        code, out, err = self.probe(self.clone(None), self.live(self.text(self.source())))
        self.assertEqual(code, 0, err or out)
        self.assertTrue(head(out).startswith("hooks: n/a"), err or out)

    def test_a_dangling_settings_json_link_is_unknown_not_na(self):
        """A settings.json link to a file that is gone is a file the probe cannot read: unknown. Only a file that is not there is n/a."""
        text = self.text(self.source())
        for side in ("clone", "live"):
            with self.subTest(side=side):
                if side == "clone":
                    repo, home = self.clone(None, dangling=True), self.live(text)
                    path = os.path.join(repo.root, "settings.json")
                else:
                    repo, home = self.clone(text), self.live(None, dangling=True)
                    path = os.path.join(home, ".claude", "settings.json")
                self.assertTrue(os.path.islink(path) and not os.path.exists(path), path)  # scope first: a link to nothing
                code, out, err = self.probe(repo, home)
                self.assertEqual(code, 2, err or out)
                self.assertTrue(head(out).startswith("hooks: unknown - "), err or out)
                self.assertNotIn("trusts:", out, err or out)

    def test_no_hooks_on_either_side_is_in_shape(self):
        empty = self.text({"hooks": {}})
        code, out, err = self.check(empty, empty)
        self.assertEqual(code, 0, err or out)
        self.assertTrue(head(out).startswith("hooks: in shape"), err or out)

    def test_a_config_dir_settings_file_is_the_live_file_when_set(self):
        """With CLAUDE_CONFIG_DIR set, the live file is <dir>/settings.json. The ~/.claude copy, equal to the clone, is not read."""
        edited = self.source()
        edited["hooks"][self.other_event(edited)][0]["hooks"][0]["command"] = self.NEW_COMMAND
        home = self.live(self.text(self.source()))
        cfg = self.config_dir(self.text(edited))
        repo = self.clone(self.text(self.source()))
        self.assertTrue(os.path.isfile(os.path.join(home, ".claude", "settings.json")))  # scope first: the home copy is there
        code, out, err = self.probe(repo, home, config=cfg)
        self.assertEqual(code, 1, err or out)
        self.assertTrue(head(out).startswith("hooks: out"), err or out)
        self.assertTrue(any(self.NEW_COMMAND in line for line in self.changed(out)), out)  # the <dir> copy is the one read
        self.assertEqual(out.splitlines()[1], self.trusts(repo, os.path.join(cfg, "settings.json")), out)

    def test_a_config_dir_settings_file_alone_decides_when_set(self):
        """With CLAUDE_CONFIG_DIR set, a missing ~/.claude/settings.json is not read: <dir>/settings.json decides."""
        text = self.text(self.source())
        home = self.live(None)
        cfg = self.config_dir(text)
        repo = self.clone(text)
        self.assertFalse(os.path.exists(os.path.join(home, ".claude", "settings.json")))  # scope first: no home copy
        self.assertTrue(os.path.isfile(os.path.join(cfg, "settings.json")))
        code, out, err = self.probe(repo, home, config=cfg)
        self.assertEqual(code, 0, err or out)
        self.assertTrue(head(out).startswith("hooks: in shape"), err or out)

    def test_a_config_dir_without_settings_file_is_unknown_and_home_is_not_read(self):
        """With CLAUDE_CONFIG_DIR set to a folder with no settings.json, the probe is unknown. It does not fall back to a good ~/.claude copy."""
        text = self.text(self.source())
        home = self.live(text)
        cfg = self.config_dir(None)
        repo = self.clone(text)
        self.assertFalse(os.path.exists(os.path.join(cfg, "settings.json")))  # scope first: the folder is there, its file is not
        self.assertTrue(os.path.isfile(os.path.join(home, ".claude", "settings.json")))
        code, out, err = self.probe(repo, home, config=cfg)
        self.assertEqual(code, 2, err or out)
        self.assertTrue(head(out).startswith("hooks: unknown - "), err or out)
        self.assertIn(repr(os.path.join(cfg, "settings.json")), head(out), err or out)  # the reason names the file it read
        self.assertNotIn("trusts:", out, err or out)

    def test_an_empty_config_dir_falls_back_to_home(self):
        """CLAUDE_CONFIG_DIR set to an empty string is unset: the live file is ~/.claude/settings.json. The run starts in an
        empty folder, so a relative read of `settings.json` finds no file and cannot pass for the fallback."""
        edited = self.source()
        edited["hooks"][self.other_event(edited)][0]["hooks"][0]["command"] = self.NEW_COMMAND
        home = self.live(self.text(edited))  # the home copy holds the change, so a fallback to it shows in the diff
        repo = self.clone(self.text(self.source()))
        empty = tempfile.mkdtemp(prefix="cwd-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, empty, True)
        self.assertEqual(os.listdir(empty), [])  # scope first: nothing relative to find
        self.assertTrue(os.path.isfile(os.path.join(home, ".claude", "settings.json")))
        code, out, err = self.probe(repo, home, config="", cwd=empty)
        self.assertEqual(code, 1, err or out)
        self.assertTrue(head(out).startswith("hooks: out"), err or out)
        self.assertTrue(any(self.NEW_COMMAND in line for line in self.changed(out)), out)  # the home copy is the one read
        self.assertEqual(out.splitlines()[1], self.trusts(repo), out)

    def test_in_shape_trusts_line_names_the_live_file_read(self):
        """The trusts line names the file the probe read: ~/.claude/settings.json when the variable is unset or empty,
        and <dir>/settings.json when it is set."""
        text = self.text(self.source())
        cfg = self.config_dir(text)
        for name, config, live in (("unset", None, "~/.claude/settings.json"),
                                   ("empty", "", "~/.claude/settings.json"),
                                   ("set", cfg, os.path.join(cfg, "settings.json"))):
            with self.subTest(name):
                repo = self.clone(text)
                code, out, err = self.probe(repo, self.live(text), config=config)
                self.assertEqual(code, 0, err or out)
                self.assertEqual(out.splitlines(), ["hooks: in shape", self.trusts(repo, live)], out)

    def trusts(self, repo, live="~/.claude/settings.json"):
        """The line `hooks` prints right after the verdict for in shape and out: the clone is the side it trusts, and `live` is the file read."""
        return "  trusts: clone (%s); live (%s) is the copy checked" % (os.path.join(repo.root, "settings.json"), live)

    def test_in_shape_prints_the_trusts_line_right_after_the_verdict(self):
        for name, doc in (("the same hooks", self.source()), ("no hooks on either side", {"hooks": {}})):
            with self.subTest(name):
                repo = self.clone(self.text(doc))
                code, out, err = self.probe(repo, self.live(self.text(doc)))
                self.assertEqual(code, 0, err or out)
                self.assertEqual(head(out), "hooks: in shape", err or out)
                self.assertEqual(out.splitlines(), ["hooks: in shape", self.trusts(repo)], out)

    def test_out_prints_the_trusts_line_right_after_the_verdict_and_before_the_diff(self):
        live = self.source()
        event = self.other_event(live)
        live["hooks"].pop(event)
        repo = self.clone(self.text(self.source()))
        code, out, err = self.probe(repo, self.live(self.text(live)))
        self.assertEqual(code, 1, err or out)
        self.assertEqual(head(out), "hooks: out", err or out)
        lines = out.splitlines()
        self.assertEqual(lines[1], self.trusts(repo), out)
        self.assertTrue(lines[2:] and all(line.startswith("  ") for line in lines[2:]), out)
        self.assertNotIn(self.trusts(repo), lines[2:], out)
        self.assertTrue(any('"%s"' % event in line for line in self.changed(out)), out)

    def test_unknown_and_na_print_no_trusts_line(self):
        text = self.text(self.source())
        cases = (("no clone settings.json", None, text, 0, "hooks: n/a"),
                 ("live file missing", text, None, 2, "hooks: unknown - "),
                 ("live file not JSON", text, "{ not json", 2, "hooks: unknown - "),
                 ("clone file not JSON", "{ not json", text, 2, "hooks: unknown - "))
        for name, clone_text, live_text, want_code, verdict in cases:
            with self.subTest(name):
                code, out, err = self.probe(self.clone(clone_text), self.live(live_text))
                self.assertEqual(code, want_code, err or out)
                self.assertTrue(head(out).startswith(verdict), err or out)
                self.assertNotIn("trusts:", out, err or out)

    def test_registered_in_groups(self):
        self.assertIn("hooks", load_probes().GROUPS)

    def test_probes_md_has_a_row_that_runs_the_hooks_group(self):
        with open(PROBES_MD, encoding="utf-8") as handle:
            rows = [line for line in handle.read().splitlines()
                    if line.startswith("|") and "compliance_probes.py hooks" in line]
        self.assertTrue(rows, "probes.md has no table row that runs `compliance_probes.py hooks`")

    def hooks_arguments(self):
        """The argument after `compliance_probes.py hooks` on each line of probes.md that runs the hooks group."""
        with open(PROBES_MD, encoding="utf-8") as handle:
            return re.findall(r"compliance_probes\.py hooks +([^\s`|]+)", handle.read())

    def test_probes_md_runs_the_hooks_group_on_the_parent_clone(self):
        """The probe reads the settings.json of the root it is given, so that root is the parent clone `$P`. A child root
        has no clone settings.json: `.` is n/a, and n/a passes."""
        args = self.hooks_arguments()
        self.assertTrue(args, "probes.md has no command that runs `compliance_probes.py hooks`")  # scope first
        for arg in args:
            with self.subTest(arg=arg):
                self.assertIn(arg, ("$P", '"$P"'), "probes.md runs the hooks probe on `%s`, not the parent clone `$P`" % arg)

    def skill_text(self):
        """SKILL.md as one run of words, so a line break cannot split a phrase."""
        with open(SKILL_MD, encoding="utf-8") as handle:
            return " ".join(handle.read().split())

    def test_skill_parent_covered_check_names_the_hooks_probe(self):
        text = self.skill_text()  # a boolean, not assertIn: a failure must not print the whole file
        self.assertTrue("compliance_probes.py hooks" in text, "SKILL.md's parent-covered check does not name the hooks probe")

    def test_skill_parent_covered_check_drops_the_same_hooks_block_comparison(self):
        text = self.skill_text()
        self.assertFalse("same `hooks` block" in text, "SKILL.md still compares the live hooks block with the parent's by hand")

    # A claim that the probe never reads CLAUDE_CONFIG_DIR: the variable named after `never`, or `not read` right after it.
    NEVER_READS = re.compile(r"\bnever\b[^.;]{0,40}CLAUDE_CONFIG_DIR|CLAUDE_CONFIG_DIR\W{0,3}(?:is )?not read\b")

    def probes_md_hooks(self):
        """The Hooks section of probes.md as one run of words."""
        with open(PROBES_MD, encoding="utf-8") as handle:
            text = handle.read()
        start = text.find("\n## Hooks\n")
        self.assertGreaterEqual(start, 0, "probes.md has no `## Hooks` section")  # scope first
        end = text.find("\n## ", start + 1)
        return " ".join(text[start:end if end > 0 else len(text)].split())

    def test_probe_docstring_hooks_paragraph_does_not_say_config_dir_is_never_read(self):
        doc = load_probes().__doc__ or ""
        start, end = doc.find("\nhooks:"), doc.find("\nscorecard:")
        self.assertTrue(start >= 0 and end > start, "the probe docstring has no `hooks:` paragraph before `scorecard:`")  # scope first
        paragraph = " ".join(doc[start:end].split())
        found = self.NEVER_READS.search(paragraph)
        self.assertIsNone(found, "the docstring's hooks paragraph still says: %s" % (found and found.group(0)))
        self.assertNotIn("always under the home folder", paragraph, "the hooks paragraph still says the live file is always under the home")

    def test_probes_md_hooks_section_does_not_say_config_dir_is_never_read(self):
        section = self.probes_md_hooks()
        self.assertIn("compliance_probes.py hooks", section, "probes.md's Hooks section does not name the hooks probe")  # scope first
        found = self.NEVER_READS.search(section)
        self.assertIsNone(found, "probes.md's Hooks section still says: %s" % (found and found.group(0)))

    def test_skill_names_the_hooks_probe_by_the_parent_placeholder(self):
        text = self.skill_text()
        self.assertTrue("<parent>/lint/compliance_probes.py hooks" in text,
                        "SKILL.md does not name the hooks probe as `<parent>/lint/compliance_probes.py hooks`, as the rest of SKILL.md does")
        self.assertFalse("$P/lint/compliance_probes.py" in text or "$PY" in text,
                         "SKILL.md still names the hooks probe with $PY or $P, not <parent>")

    def test_skill_does_not_say_config_dir_is_never_read(self):
        text = self.skill_text()
        found = self.NEVER_READS.search(text)
        self.assertIsNone(found, "SKILL.md's parent-covered check still says: %s" % (found and found.group(0)))


def live_anchors():
    """The anchors of the live shared rules, read through rule_audit on each call: no case writes one."""
    return rule_audit.claude_md_anchors(rule_audit.rule_text())


def settings_copy(test, drop=(), keep=None, merged=False):
    """A second claude-settings checkout: the rule files of this one at another path, less the anchors in `drop`.
    `keep`: only the first `keep` of them. `merged`: the text of all of them in the first file alone."""
    files = []
    for rel in rule_audit.RULE_FILES:
        with open(os.path.join(rule_audit.ROOT, rel), encoding="utf-8") as handle:
            text = handle.read()
        for anchor in drop:
            text = text.replace("<!-- rule:%s -->" % anchor, "")
        files.append((rel.replace(os.sep, "/"), text))
    if merged:
        files = [(files[0][0], "\n".join(text for _, text in files))]
    repo = Repo(test)
    for rel, text in files[:keep]:
        repo.write(rel, text)
    return repo


class Supersede(unittest.TestCase):
    """A shared rule supersedes a child's text on the same question, unless that text names it as a known exemption."""

    DEPARTS = "The designation is never inherited. A later session re-asks."

    def anchor(self, nth=0):
        return live_anchors()[nth]

    def unlisted(self, anchor):
        """`anchor`, once it is shown not to be a live id, so a case never plants one by luck."""
        self.assertNotIn(anchor, live_anchors())
        return anchor

    def child(self, *paragraphs, rel="CLAUDE.md"):
        """A child repo whose `rel` holds `paragraphs`, a blank line between each. The group reads a paragraph as one
        unit, so a case that wants two units gives two arguments. `starts` gives the line each one begins at."""
        return Repo(self).write(rel, "\n\n".join(paragraphs) + "\n")

    @staticmethod
    def starts(*paragraphs):
        """The first line number of each paragraph in the file `child` writes."""
        first, line = [], 1
        for text in paragraphs:
            first.append(line)
            line += text.count("\n") + 2
        return first

    def test_a_departure_with_no_exemption_is_red(self):
        code, out = self.child(self.DEPARTS).run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - 1 line(s) to read in 1 file(s)"), out)
        self.assertIn("  departs, no exemption: CLAUDE.md:1: " + self.DEPARTS, out.splitlines())

    def test_a_known_exemption_of_a_live_rule_passes(self):
        for nth in (0, 7):  # any live anchor, not the first one
            line = "%s Known exemption: rule:%s" % (self.DEPARTS, self.anchor(nth))
            with self.subTest(anchor=self.anchor(nth)):
                code, out = self.child(line).run("supersede")
                self.assertEqual((code, out.splitlines()), (0, [
                    "supersede: in shape - 1 file(s) read", "  known exemption, passes: CLAUDE.md:1: " + line]), out)

    def test_an_exemption_of_an_unknown_rule_is_red(self):
        fake = self.unlisted("no-such-rule")
        line = "%s Known exemption: rule:%s" % (self.DEPARTS, fake)
        code, out = self.child(line).run("supersede")
        self.assertEqual(code, 1, out)
        self.assertTrue(head(out).startswith("supersede: out - "), out)
        self.assertIn("  unknown exemption rule:%s: CLAUDE.md:1: %s" % (fake, line), out.splitlines())
        self.assertNotIn("known exemption, passes", out)

    def test_a_known_exemption_that_names_no_rule_is_red(self):
        line = "%s Known exemption: the lane owner decides." % self.DEPARTS
        code, out = self.child(line).run("supersede")
        self.assertEqual(code, 1, out)
        self.assertTrue(head(out).startswith("supersede: out - "), out)
        self.assertIn("  unknown exemption rule:?: CLAUDE.md:1: " + line, out.splitlines())
        self.assertNotIn("known exemption, passes", out)

    def test_a_bare_rule_mention_or_an_exemption_in_another_paragraph_still_departs(self):
        live = self.anchor()
        paragraphs = ("%s See rule:%s." % (self.DEPARTS, live),         # a bare mention, no "known exemption"
                      "%s Exemption: rule:%s" % (self.DEPARTS, live),   # "exemption" is not "known exemption"
                      self.DEPARTS,                                     # its exemption sits in the next paragraph
                      "Known exemption: rule:%s" % live)
        first = self.starts(*paragraphs)
        code, out = self.child(*paragraphs).run("supersede")
        self.assertEqual(code, 1, out)
        self.assertTrue(head(out).startswith("supersede: out - "), out)
        self.assertNotIn("known exemption, passes", out)
        for number in first[:3]:
            self.assertEqual(out.count("  departs, no exemption: CLAUDE.md:%d: " % number), 1, out)
        # The paragraph that holds only the exemption departs from nothing, and its rule is live: no flag of either kind.
        flags = [i for i in out.splitlines()[1:] if i.startswith(("  departs", "  unknown exemption"))]
        self.assertEqual([i for i in flags if "CLAUDE.md:%d:" % first[3] in i], [], out)

    def test_lines_that_agree_with_or_quote_a_shared_rule_are_not_flagged(self):
        own = self.unlisted("own-local-rule")
        repo = self.child(
            "We follow the global rule on lane caps: a brief never caps lanes on its own.",
            "The shared review cap applies here as written (rule:%s)." % self.anchor(),
            "Per the claude-settings rule, never merge failing CI. We run it on every pull request.",
            "The roster file is inherited from the parent repo and kept in sync with it.",
            "Unlike the old design, the new tabs hold one screen each.",
            "Use the make target instead of the shell script.",
            "> Solo: the request is a short list of edits with nothing to run in parallel.",
            # A line that names a claude-settings record and an override or "instead of" describes the record, not a departure.
            "Read the claude-settings record instead of copying it.",
            "Guard `roadmap-one-writer` still refuses the push unless the owner's `override` lifts it, until claude-settings "
            "debt `local-triage-tier-proof` lands.",
            "Our own gate holds in this repo only. <!-- rule:%s -->" % own)
        code, out = repo.run("supersede")
        self.assertEqual((code, out.splitlines()), (0, ["supersede: in shape - 1 file(s) read"]), out)

    def test_a_child_anchor_of_a_live_rule_is_red(self):
        live, own = self.anchor(), self.unlisted("own-local-rule")
        repo = self.child("Pick the mode from the request. <!-- rule:%s -->" % live,
                          "A rule of our own. <!-- rule:%s -->" % own)
        code, out = repo.run("supersede")
        self.assertEqual(code, 1, out)
        self.assertTrue(head(out).startswith("supersede: out - "), out)
        self.assertEqual(out.splitlines()[1:], ["  redefines rule:%s: CLAUDE.md:1" % live], out)
        other = self.anchor(3)  # every file the group reads, not only CLAUDE.md
        code, out = self.child("<!-- rule:%s -->" % other, rel="AGENTS.md").run("supersede")
        self.assertEqual((code, out.splitlines()[1:]), (1, ["  redefines rule:%s: AGENTS.md:1" % other]), out)

    def test_a_departure_in_a_rule_file_that_restates_reads_is_red(self):
        for rel in ("docs/rules/review.md", kind_path("rules").rstrip("/") + "/review.md",
                    "skills/ci-hygiene/merge.md", "output-styles/shiv-stylisms.md"):
            with self.subTest(rel=rel):
                code, out = self.child(self.DEPARTS, rel=rel).run("supersede")
                self.assertEqual(code, 1, out)
                self.assertIn("  departs, no exemption: %s:1: %s" % (rel, self.DEPARTS), out.splitlines())

    def cites(self, repo):
        """(exit code, lines) of the two groups that read rule ids: a dead cite may be listed by either."""
        runs = [repo.run(group) for group in ("supersede", "words")]
        return max(code for code, _ in runs), [line for _, out in runs for line in out.splitlines()]

    def test_a_cite_of_a_rule_id_that_no_rule_holds_is_red(self):
        renamed = "git-one-record-per-question"  # q_max d-289 cites the name the glossary's table retired for it
        with open(os.path.join(os.path.dirname(HERE), "GLOSSARY.md"), encoding="utf-8") as handle:
            table = re.findall(r"^\| `([\w-]+)` \| `%s` \|" % renamed, handle.read(), re.M)
        self.assertEqual(len(table), 1, "the retired table lost the row this case reads")
        gone = self.unlisted(table[0])
        for rel in ("docs/decisions/d-289-entry.md", "CLAUDE.md", "docs/a b/guide.md"):
            with self.subTest(rel=rel):
                code, lines = self.cites(Repo(self).write(rel, "# A record\n\nHome: rule:%s\n" % gone))
                found = [line for line in lines if "rule:" + gone in line and "%s:3" % rel in line]
                self.assertTrue(found, lines)
                self.assertIn(renamed, found[0], "the line lacks the new name")
                self.assertEqual(code, 1, lines)
        with self.subTest(case="an id the retired table never held"):
            never = self.unlisted("no-such-rule-anywhere")
            code, lines = self.cites(Repo(self).write("docs/guide.md", "See rule:%s.\n" % never))
            self.assertTrue([line for line in lines if "rule:" + never in line and "docs/guide.md:1" in line], lines)
            self.assertEqual(code, 1, lines)

    def test_a_cite_of_a_live_rule_or_of_the_childs_own_anchor_is_no_dead_cite(self):
        own = self.unlisted("own-local-rule")
        repo = Repo(self).write("CLAUDE.md", "Our own gate holds here. <!-- rule:%s -->\n" % own)
        repo.write("docs/guide.md", "Home: rule:%s\n\nSee rule:%s too.\n" % (self.anchor(), own))
        code, lines = self.cites(repo)
        self.assertEqual(code, 0, lines)

    def test_unreadable_rule_text_or_no_anchors_is_unknown(self):
        # The departure line would be red if the group went on: unknown must come first, as exit 2 and no item.
        root = self.child(self.DEPARTS).root
        real, live_root = rule_audit.rule_text, os.path.realpath(rule_audit.ROOT)

        def broken(text):
            """rule_text as it is for any other root (a child has no rule files), and `text` for the live rules:
            the group may read the live rules once or twice, and the child's root in between, in either order."""
            def rule_text(path=rule_audit.ROOT):
                if os.path.realpath(path) != live_root:
                    return real(path)
                if text is None:
                    raise OSError("no such file")
                return text
            return rule_text
        for name, text in (("unreadable", None), ("empty", ""), ("no anchors", "# Rules\n\nNo anchors here.\n")):
            with self.subTest(rule_text=name), mock.patch.object(rule_audit, "rule_text", broken(text)):
                code, out = in_process(root, "supersede")  # load_probes runs inside the patch, so a `from` import sees it
                self.assertEqual(code, 2, out)
                self.assertTrue(head(out).startswith("supersede: unknown"), out)
                self.assertEqual(out.splitlines()[1:], [], out)

    def test_claude_settings_itself_is_na(self):
        root = os.path.dirname(os.path.dirname(PROBES))  # the root the probes' own rule_audit.ROOT names
        folder = tempfile.mkdtemp(prefix="link-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        link = os.path.join(folder, "settings")
        try:
            os.symlink(root, link)
        except (OSError, NotImplementedError):
            link = None  # no symlinks here: the direct path still runs
        for name, where in (("path", root), ("symlink", link)):
            if where is None:
                continue
            with self.subTest(root=name):
                done = subprocess.run([sys.executable, PROBES, "supersede", where], capture_output=True, text=True)
                self.assertEqual((done.returncode, done.stdout.strip()),
                                 (0, "supersede: n/a - this is claude-settings"), done.stderr)

    FORMS = (
        "This repo's review rule is not inherited by its sub-folders.",
        "These briefs override the global lane rule.",
        "This file overrides the shared review rules.",
        "We run a two-round review instead of the parent review rule.",
        "Unlike the claude-settings default, we merge on green.",
        "The shared rules do not apply to this folder.",
        "The global rule does not apply to the docs folder.",
        "THE DESIGNATION IS NEVER INHERITED.",
        "The shared rules do not apply, and the designation is never inherited.",  # two forms, one paragraph: one flag
    )

    def test_each_departure_form_is_flagged_once(self):
        first = self.starts(*self.FORMS)
        code, out = self.child(*self.FORMS).run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - %d line(s) to read in 1 file(s)" % len(self.FORMS)), out)
        for number, line in zip(first, self.FORMS):
            with self.subTest(line=line):
                self.assertEqual(out.count("CLAUDE.md:%d:" % number), 1, out)
                self.assertIn("  departs, no exemption: CLAUDE.md:%d: %s" % (number, line), out.splitlines())

    def test_claude_md_at_any_depth_agents_md_and_claude_markdown_are_read(self):
        where = ("CLAUDE.md", "apps/web/CLAUDE.md", "AGENTS.md", ".claude/rules/style.md", ".claude/agents/deep/lane.md")
        repo = Repo(self)
        for rel in where:
            repo.write(rel, self.DEPARTS + "\n")
        code, out = repo.run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - %d line(s) to read in %d file(s)" % (len(where), len(where))), out)
        for rel in where:
            self.assertIn("  departs, no exemption: %s:1: %s" % (rel, self.DEPARTS), out.splitlines())

    def test_other_files_are_not_read(self):
        repo = self.child("Follow the shared rules.")
        for rel in ("README.md", "docs/guide.md", "src/notes.py", "hooks/guard.py", ".claude/settings.json", ".claude/hooks/run.sh"):
            repo.write(rel, self.DEPARTS + "\n")
        code, out = repo.run("supersede")
        self.assertEqual((code, out.splitlines()), (0, ["supersede: in shape - 1 file(s) read"]), out)

    TECHNICAL = (
        "Run `npx tsc` instead of the global tsc.",
        "A subclass overrides the parent method.",
        "This file overrides the global ESLint config.",
        "Env vars are not inherited by the spawned worker.",
        "Unlike the shared pool, each test gets its own database.",
        # The old wording of three forms above, now narrower: the rule noun or the cue word is missing, or sits in another sentence.
        "This repo's review gate is not inherited by its sub-folders.",
        "These briefs override the global lane cap.",
        "We run a two-round review instead of the parent review cap.",
        "Env vars are not inherited by workers. See the rule list for the full set.",
        # The wider cues of the departure forms below take no more than their rule noun or cue word.
        "Overriding the global ESLint config is fine here.",
        "We overrode the parent method in the subclass.",
        "Env vars aren't inherited by the spawned worker.",
        # A cue and a shared rule in two sentences are no departure: the limit of a one-sentence read.
        "We follow the global rules. Use pnpm instead of npm.",
    )

    def test_technical_prose_with_departure_words_is_not_flagged(self):
        code, out = self.child(*self.TECHNICAL).run("supersede")
        self.assertEqual((code, out.splitlines()), (0, ["supersede: in shape - 1 file(s) read"]), out)

    def test_a_departure_wrapped_across_lines_is_flagged_at_its_first_line(self):
        paragraphs = ("# Rules",
                      "The designation is never\ninherited by a later session.",
                      "We keep our own lane list instead of the\nglobal rule on lane caps.")
        first = self.starts(*paragraphs)
        code, out = self.child(*paragraphs).run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - 2 line(s) to read in 1 file(s)"), out)
        self.assertEqual(out.splitlines()[1:], [
            "  departs, no exemption: CLAUDE.md:%d: The designation is never inherited by a later session." % first[1],
            "  departs, no exemption: CLAUDE.md:%d: We keep our own lane list instead of the global rule on lane caps." % first[2]], out)

    def test_a_known_exemption_wrapped_across_lines_passes(self):
        text = "The designation is never inherited here, a known\nexemption of rule:%s for this folder." % self.anchor()
        first = self.starts("# Rules", text)
        code, out = self.child("# Rules", text).run("supersede")
        self.assertEqual((code, out.splitlines()), (0, [
            "supersede: in shape - 1 file(s) read",
            "  known exemption, passes: CLAUDE.md:%d: %s" % (first[1], text.replace("\n", " ")[:160])]), out)

    def test_known_exemptions_in_the_plural_passes(self):
        line = "%s Known exemptions: rule:%s" % (self.DEPARTS, self.anchor(2))
        code, out = self.child(line).run("supersede")
        self.assertEqual((code, out.splitlines()), (0, [
            "supersede: in shape - 1 file(s) read", "  known exemption, passes: CLAUDE.md:1: " + line]), out)

    def test_a_contracted_do_not_apply_is_a_departure(self):
        paragraphs = ("Global rules don't apply here.", "The shared rule doesn't apply to this folder.")
        first = self.starts(*paragraphs)
        code, out = self.child(*paragraphs).run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - 2 line(s) to read in 1 file(s)"), out)
        for number, text in zip(first, paragraphs):
            self.assertIn("  departs, no exemption: CLAUDE.md:%d: %s" % (number, text), out.splitlines())

    def test_a_fenced_departure_is_not_read(self):
        # The first fence holds a blank line: the fence, not the paragraph break, decides what is read.
        paragraphs = ("# Rules",
                      "```text\nsample output\n\nThe designation is never inherited.\n```",
                      "~~~\nThe shared rules do not apply to this folder.\n~~~",
                      "The designation is never inherited.")
        first = self.starts(*paragraphs)
        code, out = self.child(*paragraphs).run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - 1 line(s) to read in 1 file(s)"), out)
        self.assertEqual(out.splitlines()[1:], ["  departs, no exemption: CLAUDE.md:%d: The designation is never inherited." % first[3]], out)

    def test_a_child_lint_exemption_is_not_ours(self):
        # "known exemption" with no rule id is flagged only beside departure wording: a child's own lint exemption is not ours.
        code, out = self.child("`legacy/` is a known exemption from the no-print check.").run("supersede")
        self.assertEqual((code, out.splitlines()), (0, ["supersede: in shape - 1 file(s) read"]), out)

    def test_a_second_claude_settings_checkout_is_na(self):
        every = list(dict.fromkeys(live_anchors()))
        # Rule files all present, and nearly all the live anchors: the copy may lag a little behind this checkout.
        for name, drop in (("same anchors", []), ("one anchor less", every[5:6]), ("5% less", every[:len(every) // 20])):
            repo = settings_copy(self, drop=drop)
            with self.subTest(copy=name):
                held = set(rule_audit.claude_md_anchors(rule_audit.rule_text(repo.root)))
                self.assertEqual(len(held), len(every) - len(drop))  # the fixture holds what the case says
                code, out = repo.run("supersede")
                self.assertEqual((code, out.strip()), (0, "supersede: n/a - this is claude-settings"), out)

    def test_a_copy_with_too_few_anchors_or_a_missing_rule_file_is_read_as_a_child(self):
        every = list(dict.fromkeys(live_anchors()))
        cases = (("30% of the anchors less", settings_copy(self, drop=every[:len(every) * 3 // 10])),
                 ("the first rule file alone", settings_copy(self, keep=1)),
                 # All the anchors, but not in the rule files: the second path is missing.
                 ("all the anchors in one file", settings_copy(self, merged=True)))
        for name, repo in cases:
            with self.subTest(copy=name):
                code, out = repo.run("supersede")
                self.assertEqual(code, 1, out)
                self.assertTrue(head(out).startswith("supersede: out - "), out)

    def test_a_file_reached_twice_is_read_once(self):
        repo = self.child(self.DEPARTS)
        try:
            os.symlink("CLAUDE.md", os.path.join(repo.root, "AGENTS.md"))
        except (OSError, NotImplementedError):
            self.skipTest("no symlinks here")
        subprocess.run(["git", "-C", repo.root, "add", "-f", "AGENTS.md"], check=True)
        code, out = repo.run("supersede")
        self.assertEqual(code, 1, out)
        self.assertRegex(head(out), r"^supersede: out - 1 line\(s\) to read in \d+ file\(s\)$")
        items = out.splitlines()[1:]
        self.assertEqual(len(items), 1, out)
        self.assertRegex(items[0], r"^  departs, no exemption: (CLAUDE|AGENTS)\.md:1: " + re.escape(self.DEPARTS) + "$")

    def test_skill_md_names_supersede_among_the_groups_that_list_items(self):
        with open(SKILL_MD, encoding="utf-8") as handle:
            text = handle.read()
        found = re.search(r"([^.]*?)\blist each item under the\s+group line", text)
        self.assertIsNotNone(found, "SKILL.md no longer says which groups list each item")
        self.assertIn("Supersede", found.group(1))

    def test_each_list_item_is_its_own_unit(self):
        # Joined into one paragraph, the two bullets would read "global rules ... instead of": a cue and a shared rule.
        for marker in ("-", "*", "+", "1.", "1)", "  -"):
            with self.subTest(marker=marker):
                text = "%s Follow the global rules\n%s Use pnpm instead of npm\n" % (marker, marker)
                code, out = Repo(self).write("CLAUDE.md", text).run("supersede")
                self.assertEqual((code, out.splitlines()), (0, ["supersede: in shape - 1 file(s) read"]), out)

    def test_an_exemption_in_one_bullet_does_not_pass_another(self):
        for marker in ("-", "*", "+", "1.", "1)"):
            text = "%s The designation is never inherited here.\n%s Known exemption of rule:%s: the lane owner decides.\n" % (
                marker, marker, self.anchor())
            with self.subTest(marker=marker):
                code, out = Repo(self).write("CLAUDE.md", text).run("supersede")
                self.assertEqual((code, head(out)), (1, "supersede: out - 1 line(s) to read in 1 file(s)"), out)
                items = out.splitlines()[1:]
                self.assertEqual(len(items), 1, out)
                self.assertRegex(items[0], r"^  departs, no exemption: CLAUDE\.md:1: .*The designation is never inherited here\.$")
                self.assertNotIn("known exemption, passes", out)

    def test_a_departure_in_a_later_bullet_reports_its_own_line(self):
        bullets = ["- Item %d is fine." % number for number in range(1, 11)]
        bullets[7] = "- The designation is never inherited here."
        code, out = Repo(self).write("CLAUDE.md", "\n".join(bullets) + "\n").run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - 1 line(s) to read in 1 file(s)"), out)
        self.assertRegex(out.splitlines()[1], r"^  departs, no exemption: CLAUDE\.md:8: ")
        # A list that follows a line with no blank between: the bullet starts its own unit, at its own line.
        text = "Rules for sessions:\n- Keep notes short.\n- The designation is never\n  inherited by a later session.\n- Use pnpm.\n"
        code, out = Repo(self).write("CLAUDE.md", text).run("supersede")
        self.assertEqual(code, 1, out)
        self.assertEqual(len(out.splitlines()), 2, out)
        self.assertRegex(out.splitlines()[1], r"^  departs, no exemption: CLAUDE\.md:3: .*never\s+inherited by a later session\.$")

    def test_each_table_row_is_its_own_unit(self):
        head_rows = "| Rule | Note |\n| --- | --- |\n"
        text = head_rows + "| Follow the global rules | ok |\n| Use pnpm instead of npm | ok |\n"
        code, out = Repo(self).write("CLAUDE.md", text).run("supersede")
        self.assertEqual((code, out.splitlines()), (0, ["supersede: in shape - 1 file(s) read"]), out)
        text = head_rows + "| The designation is never inherited | here |\n| Use pnpm | ok |\n"
        code, out = Repo(self).write("CLAUDE.md", text).run("supersede")
        self.assertEqual(code, 1, out)
        self.assertEqual(len(out.splitlines()), 2, out)
        self.assertRegex(out.splitlines()[1], r"^  departs, no exemption: CLAUDE\.md:3: ")

    def test_a_heading_is_its_own_unit(self):
        text = "## Global rules\nUse pnpm instead of npm in scripts.\n"
        code, out = Repo(self).write("CLAUDE.md", text).run("supersede")
        self.assertEqual((code, out.splitlines()), (0, ["supersede: in shape - 1 file(s) read"]), out)
        code, out = Repo(self).write("CLAUDE.md", "# Rules\nThe designation is never inherited.\n").run("supersede")
        self.assertEqual(code, 1, out)
        self.assertEqual(out.splitlines()[1:], ["  departs, no exemption: CLAUDE.md:2: The designation is never inherited."], out)
        # A heading right after a line of text, with no blank between, is a unit of its own too.
        code, out = Repo(self).write("CLAUDE.md", "Use pnpm instead of npm\n## Global rules\n").run("supersede")
        self.assertEqual((code, out.splitlines()), (0, ["supersede: in shape - 1 file(s) read"]), out)
        code, out = Repo(self).write("CLAUDE.md", "Intro.\n\n## The designation is never inherited\n").run("supersede")
        self.assertEqual(code, 1, out)
        self.assertEqual(out.splitlines()[1:], ["  departs, no exemption: CLAUDE.md:3: ## The designation is never inherited"], out)

    def test_a_fence_left_open_at_the_end_of_the_file_is_unknown(self):
        for marker, rel in (("```", "CLAUDE.md"), ("~~~", ".claude/rules/style.md")):
            paragraphs = ("# Rules", "Intro.", "%ssh\nThe designation is never inherited." % marker)
            first = self.starts(*paragraphs)
            with self.subTest(marker=marker):
                code, out = self.child(*paragraphs, rel=rel).run("supersede")
                self.assertEqual(code, 2, out)
                self.assertTrue(head(out).startswith("supersede: unknown"), out)
                # The file and the line of the fence that never closed.
                self.assertRegex(head(out), re.escape(rel) + r"\D{1,24}" + str(first[2]) + r"\b")
                self.assertNotIn("departs", out)

    def test_backticks_that_close_on_the_same_line_open_no_fence(self):
        paragraphs = ("```x``` is code.", "The designation is never inherited.")
        first = self.starts(*paragraphs)
        code, out = self.child(*paragraphs).run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - 1 line(s) to read in 1 file(s)"), out)
        self.assertEqual(out.splitlines()[1:], ["  departs, no exemption: CLAUDE.md:%d: The designation is never inherited." % first[1]], out)
        # The next line, with no blank between: one paragraph or two, the departure is read.
        code, out = Repo(self).write("CLAUDE.md", "```x``` is code.\nThe designation is never inherited.\n").run("supersede")
        self.assertEqual(code, 1, out)
        self.assertEqual(len(out.splitlines()), 2, out)
        self.assertRegex(out.splitlines()[1], r"^  departs, no exemption: CLAUDE\.md:[12]: ")

    def test_overriding_overrode_and_a_contracted_not_inherited_are_departures(self):
        paragraphs = ("Overriding the global rule on lane caps is how we run here.",
                      "We overrode the global rule on lane caps last week.",
                      "The designation isn't inherited by a later session.",
                      "Tier assignments aren't inherited by sub-folders.",
                      "This repo overrides the claude-settings rule on line length.",
                      "Unlike the shared rules, we merge without review.",
                      # Cue-first forms: the cue comes before the shared rule, or a backtick or a comma sits between them.
                      "The shared rule is overridden for this repo.",
                      "The parent rule is overridden by this file.",
                      "We override the `claude-settings` rule on models.",
                      "Instead of the `claude-settings` rule, we push to main.",
                      "Unlike `claude-settings`, we merge without review.",
                      "The shared rule `lanecap` does not apply here.",
                      "We override, for merges, the global rule on review.",
                      "This repo overrides the review cap set by the shared rules.",
                      "The global rules on lane caps and merges do not apply here.",
                      "claude-settings' merge rule does not apply to this repo.",
                      # A cue beside a named claude-settings decision, step, debt or record is a departure. Reading one is not
                      # (the agreement case).
                      "Unlike the claude-settings decision on reviews, we skip review.",
                      "This repo overrides the claude-settings decision `review-cap` for solo work.",
                      "Instead of the claude-settings decision `review-cap`, one review round runs here.",
                      "claude-settings decision `x` does not apply to this repo.",
                      "The claude-settings records do not apply here.",
                      "This overrides claude-settings step `merge-reads-ruleset` for this repo.")
        first = self.starts(*paragraphs)
        code, out = self.child(*paragraphs).run("supersede")
        self.assertEqual((code, head(out)), (1, "supersede: out - %d line(s) to read in 1 file(s)" % len(paragraphs)), out)
        for number, text in zip(first, paragraphs):
            self.assertIn("  departs, no exemption: CLAUDE.md:%d: %s" % (number, text), out.splitlines())

    def test_the_docs_say_paragraph_or_list_item_and_never_the_same_line(self):
        record = os.path.join(os.path.dirname(HERE), *kind_path("decisions").split("/"), "compliance-defined.md")
        with open(record, encoding="utf-8") as handle:
            record_text = handle.read()
        with open(PROBES_MD, encoding="utf-8") as handle:
            probes_text = handle.read()
        section = re.search(r"(?ms)^## Supersede\n.*?(?=^## |\Z)", probes_text)
        self.assertIsNotNone(section, "probes.md has no Supersede section")
        paragraph = re.search(r"(?ms)^supersede: .*?(?=^\w+: |\Z)", load_probes().__doc__)
        self.assertIsNotNone(paragraph)
        # The check reads a unit, a paragraph or a list item, so no doc says it reads "the line" of an exemption.
        for name, text in (("the record", record_text), ("probes.md", probes_text), ("the docstring", paragraph.group(0))):
            with self.subTest(doc=name):
                self.assertNotRegex(text, r"(?i)\b(same|its) line\b")
        for name, text in (("the record", record_text), ("probes.md", section.group(0)), ("the docstring", paragraph.group(0))):
            with self.subTest(doc=name):
                self.assertIn("list item", text)

    def test_the_record_names_the_one_sentence_limit_under_not_mechanized(self):
        record = os.path.join(os.path.dirname(HERE), *kind_path("decisions").split("/"), "compliance-defined.md")
        with open(record, encoding="utf-8") as handle:
            text = handle.read()
        section = re.search(r"(?ms)^## Not mechanized\n.*?(?=^## |\Z)", text)
        self.assertIsNotNone(section, "the record has no Not mechanized section")
        self.assertIn("sentence", section.group(0))

    def test_a_long_paragraph_is_cut_to_160_characters(self):
        line = self.DEPARTS + " " + "a" * 200
        code, out = self.child(line).run("supersede")
        self.assertEqual(code, 1, out)
        self.assertEqual(out.splitlines()[1:], ["  departs, no exemption: CLAUDE.md:1: " + line[:160]], out)
        # A wrapped paragraph is cut after its lines are joined, and reports the line it starts at.
        wrapped = self.DEPARTS + "\n" + "a" * 200
        code, out = self.child("# Rules", wrapped).run("supersede")
        self.assertEqual(out.splitlines()[1:], ["  departs, no exemption: CLAUDE.md:3: " + line[:160]], out)

    def test_comment_openers_and_lone_quotes_in_text_hide_nothing(self):
        # building-scanner-respects-strings: no opener, quote or backtick in a paragraph reaches the next paragraph,
        # and a triple backtick in the middle of a line opens no fence.
        live = self.anchor()
        paragraphs = ("Issue #12 is closed. The designation is never inherited.",
                      "Open the /* block, then: the designation is never inherited.",
                      "See https://example.com/a // the designation is never inherited.",
                      "Don't re-ask: the designation is never inherited.",
                      'A lone " quote, and the designation is never inherited.',
                      "A lone ` tick, and the designation is never inherited.",
                      "Write ``` to start a fence in Markdown.",
                      "Don't",
                      "The designation is never inherited.",
                      "Don't stop here;\nthe designation is never inherited.",  # a lone quote, then a wrapped departure
                      "Don't pick alone. <!-- rule:%s -->" % live)
        first = self.starts(*paragraphs)
        code, out = self.child(*paragraphs).run("supersede")
        self.assertEqual(code, 1, out)
        items = out.splitlines()[1:]
        for index in (0, 1, 2, 3, 4, 5, 8, 9):
            self.assertIn("  departs, no exemption: CLAUDE.md:%d: %s" % (first[index], paragraphs[index].replace("\n", " ")), items)
        self.assertIn("  redefines rule:%s: CLAUDE.md:%d" % (live, first[10]), items)
        self.assertEqual(len(items), 9, out)  # eight departures and one anchor: the fence-like and lone-quote paragraphs add none

    def test_probe_output_is_a_scorecard_group(self):
        live = self.anchor()
        out = self.child(self.DEPARTS, "Pick alone. <!-- rule:%s -->" % live).run("supersede")[1]
        group = load_probes().GROUP_LINE.match(head(out))
        self.assertIsNotNone(group, out)
        self.assertEqual(group.group(1, 2), ("supersede", "out"), out)
        _, body = Scorecard.run_card(self, Repo(self), out)  # the scorecard step, from its one home
        self.assertIn("| supersede | out |", body)
        self.assertIn("| supersede: departs, no exemption | finding |", body)
        self.assertIn("| supersede: redefines rule:%s | finding |" % live, body)

    def test_registered_in_groups(self):
        probes = load_probes()
        self.assertIn("supersede", probes.GROUPS)

    def test_the_docstring_names_the_group_and_each_group_has_a_usage_line(self):
        probes = load_probes()
        doc = probes.__doc__
        self.assertRegex(doc, r"compliance_probes\.py supersede\s+<child root>")
        paragraph = re.search(r"(?ms)^supersede: .*?(?=^\w+: |\Z)", doc)
        self.assertIsNotNone(paragraph, doc)
        # The owner's typed prompt is the glossary's `override`: the group's own word for what it finds is "departure".
        self.assertIn("departure wording", paragraph.group(0))
        self.assertNotIn("override wording", paragraph.group(0))
        for group in probes.GROUPS:
            self.assertIn("compliance_probes.py %s" % group, doc, group)


class ProbesText(unittest.TestCase):
    """probes.md commands, as a session copies them into a shell."""

    def text(self):
        with open(PROBES_MD, encoding="utf-8") as handle:
            return handle.read()

    def test_the_slugs_row_runs_the_slugs_group_and_gives_the_lint_no_record_files(self):
        text = self.text()
        self.assertIn("compliance_probes.py slugs", text)
        git_rows = [line for line in text.splitlines() if line.startswith("| Git |") and "slug" in line]
        self.assertTrue(git_rows and all("compliance_probes.py slugs" in row for row in git_rows), git_rows)
        # A file list makes check_record_slugs.py skip git, so it fails every old slug.
        self.assertEqual(re.findall(r"check_record_slugs\.py[^\n|]*\*\.md", text), [])

    def test_a_role_or_skill_that_judges_one_change_runs_slugs_and_layout_report_only(self):
        root = os.path.dirname(os.path.dirname(PROBES_MD))  # skills/
        paths = glob.glob(os.path.join(os.path.dirname(root), "agents", "*.md")) + glob.glob(os.path.join(root, "*", "SKILL.md"))
        runs = []
        for path in paths:
            with open(path, encoding="utf-8") as handle:
                # A command ends at its code span's backtick or at the end of its line.
                runs += [(os.path.basename(path), found) for found in
                         re.findall(r'compliance_probes\.py"? (?:slugs|layout)\b[^`\n]*', handle.read())]
        self.assertIn("record-writer.md", [name for name, _ in runs], "the scan finds no run of slugs or layout")
        bare = [run for run in runs if "--report-only" not in run[1]]
        self.assertEqual(bare, [], "a run that judges one change fails on the child's old names without --report-only")

    def test_probes_fall_back_to_python(self):
        text = self.text()
        self.assertIn("PY=$(command -v python3 || command -v python)", text)
        self.assertNotRegex(text, r"\bpython3? \$P/")

    def test_cite_probe_finds_each_id_form(self):
        # Each pattern is unescaped as a shell does in double quotes, then run through grep.
        # The patterns travel in env vars, not argv: on Windows, argv reaches grep altered when it holds `\b`, `[` or `?`.
        row = next(line for line in self.text().splitlines() if line.startswith("| Speak plainly |"))
        first = row.split("finds numbered")[0]
        patterns = re.findall(r'-e "([^"]+)"', first)
        self.assertTrue(patterns, row)
        names = ["CITE_PROBE_P%d" % i for i in range(len(patterns))]
        env = dict(os.environ, **{name: re.sub(r'\\([`"$\\])', r"\1", p) for name, p in zip(names, patterns)})
        script = "grep -cE " + " ".join('-e "$%s"' % name for name in names)
        args = [git_bash_path(), "-c", script]
        for line in ("See D12.", "See D-570.", "Decision draft-until-reviewed holds.", "See D`one-layout-every-repo`.",
                     "See D `one-layout-every-repo`."):
            done = subprocess.run(args, input=line + "\n", capture_output=True, text=True, env=env)
            self.assertEqual(done.stdout.strip(), "1", "%s %s" % (line, done.stderr))
        done = subprocess.run(args, input="Deploy `one-layout` today.\n", capture_output=True, text=True, env=env)
        self.assertEqual(done.stdout.strip(), "0", done.stderr)


class ProbesRows(unittest.TestCase):
    """Each row that strict must cover says how it is covered, in one marker."""

    def section(self, rel, heading):
        with open(os.path.join(os.path.dirname(HERE), *rel.split("/")), encoding="utf-8") as handle:
            text = handle.read()
        return text.split("\n## %s\n" % heading, 1)[1].split("\n## ", 1)[0]

    def test_each_probe_row_and_audit_item_has_exactly_one_marker(self):
        rows = [line for line in self.section(SKILL_FILES[0], "Probes per group").splitlines() if line.startswith("|")][2:]
        audit = self.section(SKILL_FILES[1], "Audit a repo")
        items = ["%s" % part for part in re.split(r"(?m)^(?=\d+\. )", audit) if re.match(r"\d+\. ", part)]
        self.assertTrue(rows and items, "no probe row or no audit item was found")
        wrong = [one.split("\n")[0][:80] for one in rows + items if len(ANY_MARK.findall(one)) != 1]
        self.assertEqual(wrong, [], "rows without exactly one marker")
        text = "".join(rows + items)
        ids = [name for name, _ in HAND_MARK.findall(text)]
        self.assertEqual(sorted(ids), sorted(set(ids)), "one hand id marks two rows")
        groups = [found for found in ANY_MARK.findall(text) if found]
        self.assertEqual(sorted(set(groups) - set(load_probes().GROUPS)), [], "a probe: marker names no group")

    def test_each_child_file_group_has_a_probe_row(self):
        rows = self.section(SKILL_FILES[0], "Probes per group")
        missing = [group for group in ("secrets", "scripts", "markers", "map") if "<!-- probe:%s -->" % group not in rows]
        self.assertEqual(missing, [], "groups with no `probe` row in probes.md")


class Scorecard(unittest.TestCase):
    LINES = ("Layout: out - 1 folder (lint/compliance_probes.py layout)\n"
             "Design: in shape - one token file (lint/compliance_probes.py design)\n")

    def run_card(self, repo, text, env=None):
        # Bytes reach the pipe unchanged; a str is encoded by the locale codec, as the other cases expect.
        done = subprocess.run([sys.executable, PROBES, "scorecard", repo.root], input=text, capture_output=True,
                              text=not isinstance(text, bytes), env=env)
        path = os.path.join(repo.root, "docs", "health", "compliance.md")
        body = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                body = handle.read()
        return done.returncode, body

    def test_writes_one_table_with_a_gold_column(self):
        code, body = self.run_card(Repo(self), self.LINES)
        self.assertEqual(code, 0)
        self.assertIsNotNone(body)
        self.assertIn("| Group | Score | Gold standard | Gap | Source |", body)
        self.assertIn("| Layout | out | in shape | 1 folder | lint/compliance_probes.py layout |", body)
        self.assertIn("| Design | in shape | in shape | one token file | lint/compliance_probes.py design |", body)

    def test_writes_to_the_path_the_layout_kind_names(self):
        repo = Repo(self)
        done = subprocess.run([sys.executable, PROBES, "scorecard", repo.root], input=self.LINES, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(layout.path(repo.root, "scorecard"), kind_path("scorecard"))
        self.assertTrue(os.path.isfile(os.path.join(repo.root, *kind_path("scorecard").split("/"))))
        self.assertIn("wrote " + kind_path("scorecard") + " ", done.stdout)

    def test_second_run_overwrites_and_leaves_one_file(self):
        repo = Repo(self)
        self.run_card(repo, self.LINES)
        code, body = self.run_card(repo, "Layout: in shape - clean (command)\n")
        self.assertEqual(code, 0)
        self.assertIn("| Layout | in shape |", body)
        self.assertNotIn("| Design |", body)
        self.assertEqual(os.listdir(os.path.join(repo.root, "docs", "health")), ["compliance.md"])

    def test_same_input_gives_the_same_file(self):
        repo = Repo(self)
        self.run_card(repo, self.LINES)
        first = self.run_card(repo, self.LINES)[1]
        self.assertEqual(first, self.run_card(repo, self.LINES)[1])

    def test_a_pipe_with_no_group_line_leaves_the_scorecard_as_it_was(self):
        repo = Repo(self)
        first = self.run_card(repo, self.LINES)[1]
        for case, text in (("an empty pipe", ""), ("blank lines", "\n\n"),
                           ("a failed command's text", "python3: can't open file 'compliance_probes.py'\n")):
            with self.subTest(case=case):
                code, body = self.run_card(repo, text)
                self.assertEqual((code, body), (2, first))
        with self.subTest(case="no scorecard yet"):
            self.assertEqual(self.run_card(Repo(self), ""), (2, None))

    def test_item_line_becomes_a_row_after_its_group(self):
        text = "Design: partial - two gaps (a)\n  - screens: gap - no config (b)\n  - sizes: pass - ok\nLayout: in shape - ok (c)\n"
        _, body = self.run_card(Repo(self), text)
        rows = [line for line in body.splitlines() if line.startswith("| ")]
        at = rows.index("| Design | partial | in shape | two gaps | a |")
        self.assertEqual(rows[at + 1], "| Design: screens | gap | in shape | no config | b |", body)
        self.assertEqual(rows[at + 2], "| Design: sizes | pass | in shape | ok | none cited |", body)
        self.assertNotIn("## Notes", body)

    def test_skill_order_items_stay_under_their_lower_case_group(self):
        text = "layout: partial - x (a:1)\n  - extras: gap - none (f)\ndesign: out - bad (c)\n"
        _, body = self.run_card(Repo(self), text)
        rows = [line for line in body.splitlines() if line.startswith("| ")]
        at = rows.index("| layout | partial | in shape | x | a:1 |")
        self.assertEqual(rows[at + 1], "| layout: extras | gap | in shape | none | f |", body)
        self.assertNotIn("design: extras", body)
        self.assertEqual(rows[at + 2], "| design | out | in shape | bad | c |", body)

    def test_probe_output_files_its_items_under_its_own_group(self):
        repo = Repo(self).write("src/a.py")
        out = repo.run("layout")[1]
        self.assertTrue(out.startswith("layout: "), out)
        _, body = self.run_card(Repo(self), out + "design: in shape - ok (c)\n")
        rows = [line for line in body.splitlines() if line.startswith("| ")]
        names = [r.split(" | ")[0] for r in rows]
        self.assertTrue(any(n.startswith("| layout: ") for n in names), body)
        self.assertEqual([n for n in names if n.startswith("| design: ")], [], body)

    def test_every_probe_item_line_becomes_a_row_after_its_group(self):
        # Real probe output: each probe prints its group line, then its item lines.
        repo = Repo(self).write("src/App.tsx").write("src/tokens.css").write("Makefile", "screenshot:\n\tnode s.mjs\n")
        repo.write("briefs/b.md", "Run lanes one or two at a time.\nTwo lanes at a time (owner, 2026-10-12).\n")
        repo.write(".github/workflows/ci.yml", "      - run: npx playwright install --with-deps chromium\n")
        ios = Ios.gold(self)
        flow = os.path.join(ios.root, ".github", "workflows", "ios.yml")
        with open(flow, encoding="utf-8") as handle:
            ios.write(".github/workflows/ios.yml", handle.read().replace("runs-on: macos-26", "runs-on: macos-latest"))
        outs = [r.run(g)[1] for r, g in ((repo, "layout"), (repo, "design"), (repo, "lanecap"), (repo, "playwright"), (ios, "ios"))]
        outs.append("ci: in shape\n  pull-request: known gap - waits (a.yml)\n")  # these fixtures print no known gap
        _, body = self.run_card(Repo(self), "".join(outs))
        rows = [line for line in body.splitlines() if line.startswith("| ")]
        grades = set()
        for out in outs:
            lines = out.rstrip("\n").split("\n")
            items, group = lines[1:], lines[0].split(": ", 1)[0]
            self.assertTrue(items and all(i.startswith("  ") for i in items), out)
            at = [n for n, row in enumerate(rows) if row.startswith("| %s | " % group)]
            self.assertEqual(len(at), 1, body)
            for n, line in enumerate(items, at[0] + 1):
                name, rest = line.strip().split(": ", 1)
                self.assertTrue(rows[n].startswith("| %s: %s | " % (group, name)), (line, body))
                grades.add(rest.split(" - ", 1)[0] if " - " in rest else None)
        self.assertTrue({"pass", "gap", "partial", "known gap", None} <= grades, grades)
        self.assertNotIn("## Notes", body)

    def test_other_lines_are_kept_as_notes(self):
        out, body = self.run_card(Repo(self), "Layout: in shape - ok (c)\nCaution: rule x has no probe\n\n")
        self.assertIn("## Notes", body)
        self.assertIn("- Caution: rule x has no probe", body)
        self.assertEqual(body.count("rule x has no probe"), 1)

    def test_sourceless_line_says_none_cited(self):
        _, body = self.run_card(Repo(self), "Layout: out - no source here\n")
        self.assertIn("| Layout | out | in shape | no source here | none cited |", body)

    def test_pipe_is_escaped_and_dash_and_parens_survive(self):
        _, body = self.run_card(Repo(self), "Layout: out - a | b - c (d) e (src)\n")
        self.assertIn("| Layout | out | in shape | a \\| b - c (d) e | src |", body)

    def test_a_ui_file_gets_no_second_row(self):
        # The design group's own ui copy line is the one row: the scorecard adds none.
        _, body = self.run_card(Repo(self).write("src/App.tsx"), self.LINES)
        self.assertIn("| Layout | out |", body)
        self.assertNotIn("| STE lint on UI files |", body)

    def test_utf8_stdin_keeps_an_em_dash_under_a_cp1252_locale(self):
        # The probes write UTF-8, so the pipe holds UTF-8 bytes. PYTHONIOENCODING=cp1252 makes a text read of stdin
        # decode them as cp1252, which turns the dash into mojibake on every platform.
        env = dict(os.environ, PYTHONUTF8="0", PYTHONIOENCODING="cp1252")
        data = "Layout: out - a — b (src)\n".encode("utf-8")
        code, body = self.run_card(Repo(self), data, env=env)
        self.assertEqual(code, 0)
        self.assertIsNotNone(body)
        self.assertIn("| Layout | out | in shape | a — b | src |", body,
                      "scorecard decoded its UTF-8 stdin in the cp1252 locale codec")


def listing(folder):
    """Every path under `folder`, relative, so a case sees a file or folder a probe made."""
    return sorted(os.path.relpath(os.path.join(base, name), folder)
                  for base, dirs, files in os.walk(folder) for name in dirs + files)


class BadRoot(unittest.TestCase):
    """A root that is an option, or is no folder, is refused with the usage line and exit 2, for every group, and nothing
    is written: the scorecard group would otherwise write `--help/docs/health/compliance.md` under the cwd."""

    def refused(self, group, root, folder, *flags):
        before = listing(folder)
        done = subprocess.run([sys.executable, PROBES, group, root, *flags], cwd=folder, input="", capture_output=True, text=True)
        self.assertEqual(done.returncode, 2, (group, root, done.stdout, done.stderr))
        self.assertIn("usage:", done.stderr, (group, root))
        self.assertEqual(listing(folder), before, "%s %s made a file or folder" % (group, root))

    def test_each_group_refuses_an_option_a_missing_folder_and_a_file(self):
        for group in load_probes().GROUPS:
            folder = tempfile.mkdtemp(prefix="badroot-", dir=RUN_FOLDER)
            self.addCleanup(shutil.rmtree, folder, True)
            os.makedirs(os.path.join(folder, "-x"))  # a real folder whose name starts with `-`: still read as an option
            with open(os.path.join(folder, "a.txt"), "w", encoding="utf-8") as handle:
                handle.write("x\n")
            for root in ("--help", "-h", "-x", "no-such-folder", "a.txt"):
                with self.subTest(group=group, root=root):
                    self.refused(group, root, folder)

    def test_report_only_still_refuses_a_bad_group_or_root(self):
        folder = tempfile.mkdtemp(prefix="badroot-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        for group, root in (("no-such-group", "."), ("slugs", "no-such-folder"), ("hookpaths", "-x")):
            with self.subTest(group=group, root=root):
                self.refused(group, root, folder, "--report-only")

    def test_a_folder_given_as_dot_or_dot_slash_name_is_still_read(self):
        # The refusal must not catch the way probes.md passes a root (`.`) or a folder whose name starts with `-`.
        repo = Repo(self).write("src/a.py")
        folder = os.path.join(repo.root, "-x")
        os.makedirs(folder)
        subprocess.run(["git", "init", "-q", folder], check=True)
        for cwd, root in ((repo.root, "."), (repo.root, "./-x")):
            with self.subTest(root=root):
                done = subprocess.run([sys.executable, PROBES, "layout", root], cwd=cwd, capture_output=True, text=True)
                self.assertTrue(done.stdout.startswith("layout: "), (done.stdout, done.stderr))
                self.assertNotIn("usage:", done.stderr)
                self.assertIn(done.returncode, (0, 1), done.stdout)


# The restates group: a child unit that copies claude-settings record text is refused. A unit that names a record is a
# citation, with or without its ruling time, and passes. The fixtures read the records of this checkout at test time,
# so no case pastes record text.
CHECKOUT = os.path.dirname(os.path.dirname(PROBES))
RECORDS = os.path.join(CHECKOUT, layout.path(CHECKOUT, "decisions"))
GRANT = "standing-merge-grant"
DATE_TIME = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")
COMMON = "the owner withdraws it in chat"  # a short phrase the records use
RUN = "the merge tool of each repo"  # a six-word run the grant record holds
# Words that no record holds in a run of five: the filler a case joins to a copied run.
FILLER = ("Our lanes keep private labels for each sprint, and the squad reads them at the Friday sync "
          "before any folder moves; the wiki page stays the only index for the team.")


def record(slug):
    """One record's text, read on each call: a case never copies it."""
    with open(os.path.join(RECORDS, slug + ".md"), encoding="utf-8") as handle:
        return handle.read()


def record_slugs():
    return sorted(name[:-len(".md")] for name in os.listdir(RECORDS) if name.endswith(".md"))


def plain_tokens(text):
    """The lowercase letter runs of `text`. A case joins them with spaces, so every reader counts the same words."""
    return re.findall(r"[a-z]+", text.lower())


def grant_line():
    """The first body line of the grant record of 15 or more words, with no quote, code span, angle bracket, heading,
    colon or digit: nothing a reader strips or cuts."""
    for line in record(GRANT).splitlines():
        body = line.strip().lstrip("-").strip()
        if len(body.split()) >= 15 and not re.search(r"[\"`<>#:\d]", body):
            return body
    raise AssertionError("the grant record holds no plain body line of 15 words")


def grant_time():
    """The first `YYYY-MM-DD HH:MM` the grant record holds."""
    return DATE_TIME.search(record(GRANT)).group(0)


def other_time():
    """A time that another record holds and the grant record does not."""
    grant = record(GRANT)
    for slug in record_slugs():
        if slug == GRANT:
            continue
        for found in DATE_TIME.findall(record(slug)):
            if found not in grant:
                return found
    raise AssertionError("no other record holds a time the grant record lacks")


def grant_quote():
    """The first double-quoted span of 15 or more words in the grant record."""
    for quote in re.findall(r'"([^"\n]+)"', record(GRANT)):
        if len(quote.split()) >= 15:
            return quote
    raise AssertionError("the grant record holds no quote of 15 words")


def item_for(out, where):
    """The item line that names `where`, a file and line, or None."""
    pattern = re.compile(re.escape(where) + r"(?!\d)")
    return next((line for line in out.splitlines()[1:] if pattern.search(line)), None)


class RestatesSteps:
    """The steps the restates cases share: a child whose file holds units, and the two verdicts a case checks."""

    def child(self, *units, rel="CLAUDE.md"):
        """A child whose `rel` holds `units`, a blank line between each: each one is a unit of its own."""
        return Repo(self).write(rel, "\n\n".join(units) + "\n")

    def assert_refused(self, repo, where, slug=GRANT):
        """The probe refuses exactly one unit, at `where`, and that item names the record `slug`. The item comes first:
        it shows the unit was read at all, before the verdict is checked."""
        code, out, err = repo.probe("restates")
        item = item_for(out, where)
        self.assertIsNotNone(item, "the unit at %s was not refused: %s%s" % (where, out, err))
        self.assertTrue(head(out).startswith("restates: out - 1 line(s)"), "the verdict is not one refusal: " + out)
        self.assertEqual(code, 1, "the refusal exits with the wrong code: %s%s" % (out, err))
        self.assertIn(slug, item, "the item at %s names no record %s: %s" % (where, slug, item))

    def assert_passes(self, repo, files=1):
        """The probe reads `files` file(s) and refuses nothing. The file count comes first: it shows what was read."""
        code, out, err = repo.probe("restates")
        self.assertEqual(head(out), "restates: in shape - %d file(s) read" % files,
                         "the unit was refused, or the file was not read: %s%s" % (out, err))
        self.assertEqual(code, 0, "the verdict is in shape but the exit is not 0: %s%s" % (out, err))


class Restates(RestatesSteps, unittest.TestCase):
    """A unit that copies a run of record text is refused. A unit with under 12 shared words passes, a record citation
    included."""

    def test_a_copied_record_line_is_refused(self):
        self.assert_refused(self.child("- " + grant_line()), "CLAUDE.md:1")

    def test_a_named_record_with_its_ruling_time_passes(self):
        # A citation: it names the record and its ruling time, and copies no run of the record's words.
        unit = "- Merge grant (owner, %s): see claude-settings %s. Batch runner details here." % (grant_time(), GRANT)
        self.assert_passes(self.child(unit))

    def test_a_record_named_in_backticks_with_no_time_passes(self):
        self.assert_passes(self.child(
            "- Merge grant: claude-settings `standing-merge-grant`. In this repo, records-only PRs need green checks."))

    def test_a_short_phrase_the_records_also_use_passes(self):
        self.assert_passes(self.child("- Lane note: %s. This repo runs its own check on drafts only." % COMMON))

    def test_a_short_quoted_owner_phrase_passes(self):
        # Two phrases under 12 shared words: the records' own phrase, and eleven words of a record line.
        for phrase in (COMMON, " ".join(plain_tokens(grant_line())[:11])):
            with self.subTest(phrase=phrase):
                unit = '- Owner words: "%s". This repo runs its own check on drafts only.' % phrase
                self.assert_passes(self.child(unit))

    def test_a_quoted_record_name_passes(self):
        self.assert_passes(self.child('- The "%s" record names the grant, and this repo keeps its own check.' % GRANT))

    # A copy in quotes is still a copy.
    def test_a_quoted_owner_quote_beside_a_quoted_record_name_is_refused(self):
        unit = ('- The "%s" record names the grant, and this repo keeps its own check. Owner words: "%s"'
                % (GRANT, grant_quote()))
        self.assert_refused(self.child(unit), "CLAUDE.md:1")

    def test_a_copy_in_straight_double_quotes_is_refused(self):
        self.assert_refused(self.child('- "' + grant_line() + '"'), "CLAUDE.md:1")

    def test_a_copy_in_curly_double_quotes_is_refused(self):
        self.assert_refused(self.child("- “" + grant_line() + "”"), "CLAUDE.md:1")

    def test_a_lone_double_quote_does_not_hide_a_copy_after_it(self):
        # The lone quote would pair with the quote before "later" and hide the copy between them.
        unit = '- A lone " mark comes first, then %s and the word "later" ends it.' % grant_line()
        self.assert_refused(self.child(unit), "CLAUDE.md:1")

    def test_a_lone_curly_quote_does_not_hide_a_copy_after_it(self):
        unit = "- A lone “ mark comes first, then %s and the word “later” ends it." % grant_line()
        self.assert_refused(self.child(unit), "CLAUDE.md:1")

    def test_a_repo_rule_sharing_one_six_word_run_passes(self):
        unit = ("- Lane note for the team: %s stays the same, while our folder names, review tiers and draft labels "
                "follow the squad calendar that the wiki page keeps current for every sprint." % RUN)
        self.assert_passes(self.child(unit))

    def test_a_ruling_time_with_no_record_named_passes(self):
        self.assert_passes(self.child("- Owner pick, %s, sets the switch for this repo." % grant_time()))

    def test_a_record_named_with_a_time_from_another_record_passes(self):
        unit = "- Merge grant (owner, %s): see claude-settings %s. Batch runner details here." % (other_time(), GRANT)
        self.assert_passes(self.child(unit))

    def test_the_child_own_decisions_folder_is_not_a_record_source(self):
        # The child's own record holds FILLER, and no claude-settings record does: the copy in CLAUDE.md is ordinary text.
        repo = Repo(self).write("docs/decisions/own-rule.md", "# Own rule\n\n" + FILLER + "\n")
        self.assert_passes(repo.write("CLAUDE.md", "- " + FILLER + "\n"))

    def test_a_copy_in_a_heading_kind_line_comment_or_code_span_passes(self):
        line = grant_line()
        for wrap in ("# %s", "Kind: %s", "<!-- %s -->", "`%s`"):
            with self.subTest(wrap=wrap):
                self.assert_passes(self.child(wrap % line))

    def test_twelve_shared_words_of_twenty_four_are_refused(self):
        # Half the words, and twelve of them: both bounds are inclusive.
        unit = " ".join(plain_tokens(grant_line())[:12] + plain_tokens(FILLER)[:12])
        self.assert_refused(self.child("- " + unit), "CLAUDE.md:1")

    def test_twelve_shared_words_of_twenty_five_pass(self):
        unit = " ".join(plain_tokens(grant_line())[:12] + plain_tokens(FILLER)[:13])
        self.assert_passes(self.child("- " + unit))

    def test_eleven_shared_words_pass_even_at_half(self):
        unit = " ".join(plain_tokens(grant_line())[:11] + plain_tokens(FILLER)[:11])
        self.assert_passes(self.child("- " + unit))

    def test_runs_of_four_shared_words_never_count(self):
        shared, filler = plain_tokens(grant_line()), plain_tokens(FILLER)
        # Four runs of four shared words, each followed by two words that no record holds.
        unit = " ".join(" ".join(shared[5 * i:5 * i + 4] + filler[2 * i:2 * i + 2]) for i in range(4))
        self.assert_passes(self.child("- " + unit))

    def test_a_lone_backtick_does_not_hide_a_copy_in_the_next_unit(self):
        lone = "- A lone ` mark sits in this path."
        self.assert_passes(self.child(lone, "- Run `x` here, and keep this rule short."))
        self.assert_refused(self.child(lone, "- " + grant_line() + " Run `x` here."), "CLAUDE.md:3")

    def test_a_lone_quote_in_text_does_not_hide_a_copy(self):
        self.assert_passes(self.child("- Don't merge a red pull request, and keep this rule short."))
        self.assert_refused(self.child("- Don't merge: " + grant_line() + " The owner's grant decides."), "CLAUDE.md:1")

    def test_comment_marks_inside_a_code_span_do_not_cut_the_unit(self):
        self.assert_passes(self.child("- Run `git log # main` and `curl //host` before merge."))
        self.assert_refused(self.child("- Run `git log # main` and `curl //host`, then " + grant_line()), "CLAUDE.md:1")

    def test_a_copy_inside_a_fenced_block_is_not_read(self):
        fenced = "```\n- " + grant_line() + "\n```"
        self.assert_passes(self.child(fenced, "- Repo note: this repo keeps its own lane labels."))

    def test_an_unclosed_fence_makes_the_group_unknown(self):
        code, out, err = self.child("```\n- " + grant_line()).probe("restates")
        self.assertEqual(code, 2, "an unclosed fence was not unknown: %s%s" % (out, err))
        self.assertTrue(head(out).startswith("restates: unknown"), "the verdict is not unknown: " + out)

    def test_claude_settings_itself_is_na(self):
        done = subprocess.run([sys.executable, PROBES, "restates", CHECKOUT], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "restates: n/a - this is claude-settings"), done.stderr)

    def test_a_claude_settings_copy_that_holds_record_text_is_na(self):
        repo = settings_copy(self)
        with open(os.path.join(repo.root, "CLAUDE.md"), encoding="utf-8") as handle:
            text = handle.read()
        repo.write("CLAUDE.md", text + "\n- " + grant_line() + "\n")
        code, out = repo.run("restates")
        self.assertEqual((code, out.strip()), (0, "restates: n/a - this is claude-settings"), out)

    def test_an_empty_file_is_read_and_passes(self):
        self.assert_passes(Repo(self).write("CLAUDE.md", ""))

    def test_a_copy_at_the_end_of_a_long_file_is_refused_at_its_own_line(self):
        # 300 ordinary units, then one copy: the item names the copy's line, and no other unit is refused.
        units = ["- Repo note %d: %s" % (n, FILLER) for n in range(300)] + ["- " + grant_line()]
        self.assert_refused(self.child(*units), "CLAUDE.md:%d" % (2 * len(units) - 1))

    def agents_symlink_child(self, *units):
        """A child whose CLAUDE.md holds `units`, and whose root AGENTS.md is a symlink to it, as real child repos keep it."""
        repo = self.child(*units)
        os.symlink("CLAUDE.md", os.path.join(repo.root, "AGENTS.md"))
        return repo.git("add", "-f", "AGENTS.md")

    def test_an_agents_symlink_to_a_clean_claude_md_is_read_once(self):
        self.assert_passes(self.agents_symlink_child("- Repo note: this repo keeps its own lane labels."))

    def test_a_copy_read_through_an_agents_symlink_names_claude_md(self):
        # AGENTS.md is a symlink, so it is read last, after CLAUDE.md. The item still names CLAUDE.md, where the copy is.
        repo = self.agents_symlink_child("- Own rule for this repo.", "- " + grant_line())
        self.assert_refused(repo, "CLAUDE.md:3")
        self.assertNotIn("AGENTS.md", repo.run("restates")[1], "the item names the symlink AGENTS.md, not CLAUDE.md")


class RestatesRuleFiles(RestatesSteps, unittest.TestCase):
    """The restates group reads every rule file a child keeps: docs/rules, each rule file of the shared list, and the
    .claude rule files. A rule file it cannot read makes the group unknown, never clear."""

    def write_unreadable(self, repo, rel):
        """`rel`, tracked, with bytes that are not UTF-8 text: a file the probe cannot read."""
        full = os.path.join(repo.root, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(b"\xff\xfe not UTF-8 text\n")
        return repo.git("add", "-f", rel)

    def test_a_clean_docs_rules_file_is_read_and_passes(self):
        self.assert_passes(self.child("- Repo note: this repo keeps its own lane labels.", rel="docs/rules/merge.md"))

    def test_a_copy_in_a_docs_rules_file_is_refused(self):
        self.assert_refused(self.child("- " + grant_line(), rel="docs/rules/merge.md"), "docs/rules/merge.md:1")

    def test_a_copy_in_a_nested_docs_rules_file_is_refused(self):
        rel = "docs/rules/lanes/merge.md"
        self.assert_refused(self.child("- " + grant_line(), rel=rel), rel + ":1")

    def test_a_copy_in_each_shared_rule_file_is_refused(self):
        others = [rel.replace(os.sep, "/") for rel in rule_audit.RULE_FILES if rel != "CLAUDE.md"]
        self.assertTrue(others, "the shared rule list names no file but CLAUDE.md")
        for rel in others:
            with self.subTest(rel=rel):
                self.assert_refused(self.child("- " + grant_line(), rel=rel), rel + ":1")

    def test_a_copy_in_a_claude_rules_file_is_refused(self):  # green control: the old code already reads .claude/**/*.md
        rel = kind_path("rules") + "/merge.md"
        self.assert_refused(self.child("- " + grant_line(), rel=rel), rel + ":1")

    def test_an_unreadable_docs_rules_file_is_unknown(self):
        repo = self.write_unreadable(Repo(self), "docs/rules/bad.md")
        code, out, err = repo.probe("restates")
        self.assertIn("docs/rules/bad.md", out, "the group did not reach docs/rules/bad.md: %s%s" % (out, err))
        self.assertEqual(code, 2, "an unreadable docs/rules file did not make the group unknown: %s%s" % (out, err))
        self.assertTrue(head(out).startswith("restates: unknown"), out)

    def test_an_unreadable_claude_rules_file_is_unknown(self):  # green control: the old code already reads .claude/**/*.md
        rel = kind_path("rules") + "/bad.md"
        repo = self.write_unreadable(Repo(self), rel)
        code, out, err = repo.probe("restates")
        self.assertIn(rel, out, "the group did not reach %s: %s%s" % (rel, out, err))
        self.assertEqual(code, 2, "an unreadable .claude rule file did not make the group unknown: %s%s" % (out, err))


class RestatesFixtures(unittest.TestCase):
    """Controls: the record text the restates cases read is there, in the shape they need."""

    def test_the_records_are_the_checkouts_decisions_folder(self):
        self.assertTrue(os.path.isdir(RECORDS), RECORDS)
        self.assertIn(GRANT, record_slugs())

    def test_the_grant_record_gives_a_plain_line_a_time_and_a_quote(self):
        self.assertGreaterEqual(len(grant_line().split()), 15)
        self.assertRegex(grant_time(), DATE_TIME)
        self.assertGreaterEqual(len(grant_quote().split()), 15)

    def test_the_common_phrase_is_in_a_record(self):
        self.assertTrue(any(COMMON in record(slug) for slug in record_slugs()), "no record holds the common phrase")

    def test_the_six_word_run_is_in_the_grant_record(self):
        self.assertEqual(len(RUN.split()), 6)
        self.assertIn(RUN, record(GRANT))

    def test_another_record_holds_a_time_the_grant_record_lacks(self):
        self.assertNotIn(other_time(), record(GRANT))


class XcodebuildRuns(unittest.TestCase):
    """The argument list of each xcodebuild run, read by xcodebuild_runs. A command substitution or a backtick in an
    argument ends the run group there, so the action that follows it is lost from the run."""

    @staticmethod
    def runs(text):
        import compliance_probes
        return compliance_probes.xcodebuild_runs(text)

    def test_a_plain_run_keeps_its_action(self):  # green control: no substitution, so the action is kept
        runs = self.runs("xcodebuild -scheme App -derivedDataPath /tmp/derived test")
        self.assertEqual(len(runs), 1, runs)
        self.assertIn("test", runs[0], runs)

    def test_an_action_after_a_substitution_or_backticks_in_an_argument_stays_in_the_run(self):
        for line in ('xcodebuild -scheme App -derivedDataPath "$(mktemp -d)" test',
                     "xcodebuild -scheme App -derivedDataPath $(mktemp -d) test",
                     'xcodebuild -scheme App -derivedDataPath "`mktemp -d`" test'):
            with self.subTest(line=line):
                runs = self.runs(line)
                self.assertEqual(len(runs), 1, runs)  # the scope first: one xcodebuild command
                self.assertIn("test", runs[0], runs)  # then its action: the run keeps `test` after the substitution

    def test_a_lone_double_quote_in_an_argument_keeps_the_action_in_the_run(self):  # green control: passes on the old code too
        runs = self.runs('xcodebuild -scheme App -derivedDataPath "x test')
        self.assertEqual(len(runs), 1, runs)  # the scope first: one xcodebuild command
        self.assertIn("test", runs[0], runs)  # then its action: an unclosed quote is text, and `test` stays in the run


# The aligned group (brief rules-decisions-aligned): a decision record and each rule unit that cites it move together in a
# pull request, or the PR body says why not. Each case builds a child on origin/main, then one PR branch, and runs the
# probe with that PR's env (BASE_SHA, HEAD_SHA, PR_BODY). The record and the citing units are fixture text written here.
ALIGNED_ROUND = "hold-unsafe-after-round-3"  # the record slug a citing unit names in a code span
ALIGNED_HOME = "roles-review-cap-three"  # the anchor that record's Home line names
ALIGNED_RECORD = "docs/decisions/%s.md" % ALIGNED_ROUND
ALIGNED_SKILL_FILES = ["skills/ci-hygiene/%s.md" % name for name in ("SKILL", "snippets", "merge", "platforms")]
ALIGNED_DASH = "—"  # the em dash of the `Rules checked:` form
ALIGNED_LINE38 = "- Owner ruling: a passing round ends review."
ALIGNED_LINE38_NEW = "- Owner ruling: a passing round ends review, and so does a passing fix check after it."
ALIGNED_CITE = "- Review rounds: a change gets at most three review rounds. Decision `%s` holds the round rules." % ALIGNED_ROUND
ALIGNED_ANCHOR = "- Review rounds: a change gets at most three review rounds. <!-- rule:%s -->" % ALIGNED_HOME
ALIGNED_FILLER = ["- Repo note %d: this repo keeps its own lane labels." % n for n in range(1, 301)]
ALIGNED_RULES_CHECKED = "Rules checked: %s %s no change" % (ALIGNED_ROUND, ALIGNED_DASH)


def aligned_record(line38, home=ALIGNED_HOME):
    """A record of 43 lines: line 38 is `line38`, and the Home line names the anchor that citing units use."""
    lines = ["Fixture record line %d: text that no citing unit holds." % n for n in range(1, 38)]
    lines.append(line38)
    lines += ["Fixture record line %d: more text." % n for n in range(39, 42)]
    lines += ["Kind: process", "Home: rule:%s" % home]
    return "\n".join(lines) + "\n"


def unit_file(unit, before=ALIGNED_FILLER[:37], after=ALIGNED_FILLER[37:40]):
    """A rule file of `before` units, then `unit`, then `after`, a blank line between each. Returns (text, the unit's
    first line number)."""
    units = list(before) + [unit] + list(after)
    line = sum(part.count("\n") + 1 for part in before) + len(before) + 1
    return "\n\n".join(units) + "\n", line


def commit_sha(root, rev):
    return subprocess.run(["git", "-C", root, "rev-parse", rev], capture_output=True, text=True, check=True).stdout.strip()


def pr_env(base, head_sha, body=None, drop=(), event=None):
    """The environment of one PR's probe run: the base and head shas, PR_BODY when `body` is not None, and the event file
    GITHUB_EVENT_PATH when `event` is given. The CI's own event file is never read: GITHUB_EVENT_PATH is removed first."""
    env = dict(os.environ)
    env.pop("GITHUB_EVENT_PATH", None)
    env.update(BASE_SHA=base, HEAD_SHA=head_sha)
    if body is None:
        env.pop("PR_BODY", None)
    else:
        env["PR_BODY"] = body
    if event is not None:
        env["GITHUB_EVENT_PATH"] = event
    for key in drop:
        env.pop(key, None)
    return env


def run_aligned(root, env):
    """(exit code, stdout, stderr) of `compliance_probes.py aligned <root>` run with `env`."""
    done = subprocess.run([sys.executable, PROBES, "aligned", root], env=env, capture_output=True, text=True)
    return done.returncode, done.stdout, done.stderr


class AlignedSteps:
    """The steps the aligned cases share: a child on origin/main that holds a record and its citing units, one PR branch
    that changes some of them, and the probe run with that PR's env. Not `run`: that name is unittest's own."""

    def pr(self, base, change, delete=()):
        """A child on origin/main holding `base` ({path: text}), and a PR branch on it that writes `change` and removes
        the paths in `delete`."""
        repo = Repo(self, origin=True)
        for rel, text in base.items():
            repo.write(rel, text)
        repo.publish()
        repo.base_sha = commit_sha(repo.root, "HEAD")
        repo.branch("pr")
        for rel, text in change.items():
            repo.write(rel, text)
        for rel in delete:
            repo.git("rm", "-q", "-f", rel)
        return repo.commit("change")

    def scratch(self):
        folder = tempfile.mkdtemp(prefix="aligned-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        return folder

    def event(self, payload):
        """The path of an event file that holds `payload`, a string."""
        path = os.path.join(self.scratch(), "event.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(payload)
        return path

    def gap(self):
        """(the PR, where): a record change whose citing sentence is untouched, so the PR has a gap."""
        base, where = self.cited()
        return self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)}), where

    def cited(self, unit=ALIGNED_CITE, rel="CLAUDE.md", line38=ALIGNED_LINE38):
        """(base files, where): a base holding the record and one citing unit in `rel`, and the unit's `file:line`."""
        text, line = unit_file(unit)
        return {rel: text, ALIGNED_RECORD: aligned_record(line38)}, "%s:%d" % (rel, line)

    def probe_pr(self, repo, body="", drop=(), base=None, event=None):
        """(exit code, stdout, stderr) of the probe on the PR `repo` holds: its base, its head and its body. A body of ""
        is a PR body that is present and empty; None leaves PR_BODY unset, so the probe reads the event file."""
        return run_aligned(repo.root, pr_env(base or repo.base_sha, commit_sha(repo.root, "HEAD"), body, drop, event))

    def assert_refused(self, repo, where, *names, **kw):
        """The probe refuses the PR. It names the citing unit at `where` first, then exits 1, then names each of `names`."""
        code, out, err = self.probe_pr(repo, **kw)
        self.assertIsNotNone(item_for(out, where), "the citing unit at %s is not named: %s%s" % (where, out, err))
        self.assertEqual(code, 1, "the refusal exits with the wrong code: %s%s" % (out, err))
        for name in names:
            self.assertIn(name, out, "the refusal does not name %s: %s" % (name, out))

    def assert_clear(self, repo, **kw):
        """The probe reads the PR and clears it: in shape, exit 0."""
        code, out, err = self.probe_pr(repo, **kw)
        self.assertTrue(head(out).startswith("aligned: in shape"), "the PR is refused or not read: %s%s" % (out, err))
        self.assertEqual(code, 0, "the verdict is in shape but the exit is not 0: %s%s" % (out, err))


class AlignedRecord(AlignedSteps, unittest.TestCase):
    """Items 1, 2, 4 and 7: a record and the units that cite it move together, or the PR body says why not. The round-three
    fixture is the record of item 4: line 38 changes, and the citing unit sits in CLAUDE.md."""

    def test_round_three_record_change_without_its_citing_line_is_refused(self):
        base, where = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, where, ALIGNED_ROUND, "Rules checked:")

    def test_round_three_record_change_with_its_citing_line_changed_passes(self):  # green control
        base, _ = self.cited()
        changed, _ = unit_file(ALIGNED_CITE + " The rule covers a fix check too.")
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW), "CLAUDE.md": changed})
        self.assert_clear(repo)

    def test_round_three_record_change_with_a_rules_checked_line_passes(self):  # green control: the line sits among others
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_clear(repo, body="Summary of the change.\n%s\nTests: run." % ALIGNED_RULES_CHECKED)

    def test_a_rules_checked_line_for_another_record_does_not_clear(self):
        base, where = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, where, ALIGNED_ROUND, body="Rules checked: other-record-slug %s no change" % ALIGNED_DASH)

    def test_an_empty_pr_body_refuses_and_names_the_fix(self):  # an unset body is in AlignedBody
        base, where = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, where, ALIGNED_ROUND, "Rules checked:", body="")

    def test_a_citing_unit_change_without_its_record_is_refused(self):  # item 2, the reverse direction
        base, where = self.cited()
        changed, _ = unit_file(ALIGNED_CITE + " A second sentence.")
        repo = self.pr(base, {"CLAUDE.md": changed})
        self.assert_refused(repo, where, ALIGNED_ROUND, "Rules checked:")

    def test_a_citing_unit_change_with_its_record_changed_passes(self):  # green control
        base, _ = self.cited()
        changed, _ = unit_file(ALIGNED_CITE + " A second sentence.")
        repo = self.pr(base, {"CLAUDE.md": changed, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_clear(repo)

    def test_a_citing_unit_change_with_a_rules_checked_line_passes(self):  # green control
        base, _ = self.cited()
        changed, _ = unit_file(ALIGNED_CITE + " A second sentence.")
        repo = self.pr(base, {"CLAUDE.md": changed})
        self.assert_clear(repo, body=ALIGNED_RULES_CHECKED)

    def test_a_citing_anchor_alone_counts_as_a_citation(self):  # the second form: `<!-- rule:X -->` against a Home line
        base, where = self.cited(unit=ALIGNED_ANCHOR)
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, where, ALIGNED_ROUND)

    def test_a_citing_unit_at_the_end_of_a_long_file_is_refused_at_its_line(self):  # full size: 300 units before it
        text, line = unit_file(ALIGNED_CITE, before=ALIGNED_FILLER, after=[])
        base = {"CLAUDE.md": text, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38)}
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, "CLAUDE.md:%d" % line, ALIGNED_ROUND)


class AlignedLocations(AlignedSteps, unittest.TestCase):
    """Item 1: a citing unit counts in CLAUDE.md, in .claude/rules, in docs/rules and in each shared rule file."""

    def test_a_record_change_is_refused_for_a_citing_unit_in_each_rule_location(self):
        locations = ["CLAUDE.md", kind_path("rules") + "/review.md", "docs/rules/review.md"]
        locations += [rel.replace(os.sep, "/") for rel in rule_audit.RULE_FILES if rel != "CLAUDE.md"]
        locations += ALIGNED_SKILL_FILES  # a skill sentence can keep a ruling its record has dropped
        for rel in dict.fromkeys(locations):
            with self.subTest(rel=rel):
                base, where = self.cited(rel=rel)
                repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
                self.assert_refused(repo, where, ALIGNED_ROUND)

    def test_a_skill_with_a_changed_citing_sentence_or_no_cite_passes(self):  # green control
        cited, uncited = ALIGNED_SKILL_FILES[:2]
        other = "- Review rounds: this file names no record."
        base = {cited: unit_file(ALIGNED_CITE)[0], uncited: unit_file(other)[0],
                ALIGNED_RECORD: aligned_record(ALIGNED_LINE38)}
        changed, _ = unit_file(ALIGNED_CITE.replace("the round rules.", "the round and fix rules."))
        repo = self.pr(base, {cited: changed, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_clear(repo)


class AlignedScanner(AlignedSteps, unittest.TestCase):
    """Item 5: the citing scan respects code spans, comment openers, a span over several lines and a lone quote (rule
    building-scanner-respects-strings). Each case cites the record in a unit that holds one trap."""

    def scan_case(self, unit):
        """(the PR, where): a base whose citing unit is `unit`, and a PR that changes the record only."""
        text, line = unit_file(unit)
        base = {"CLAUDE.md": text, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38)}
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        return repo, "CLAUDE.md:%d" % line

    def test_comment_openers_inside_a_code_span_do_not_hide_the_citation(self):
        for trap in ("git log # main", "curl //host", "/* open"):
            with self.subTest(trap=trap):
                repo, where = self.scan_case("- Run `%s` before the merge. Decision `%s` holds the round rules."
                                             % (trap, ALIGNED_ROUND))
                self.assert_refused(repo, where, ALIGNED_ROUND)

    def test_a_comment_opener_at_a_line_start_does_not_split_a_citation(self):
        # The second line starts with `#`, which reads as a heading. The unit still starts at its list item.
        repo, where = self.scan_case("- Read `git log\n# main` and decision `%s` holds the round rules." % ALIGNED_ROUND)
        self.assert_refused(repo, where, ALIGNED_ROUND)

    def test_a_multi_line_code_span_with_a_comment_opener_keeps_its_citation(self):
        for second in ("// b` and decision `%s` holds the round rules.", "/* b` and decision `%s` holds the round rules."):
            with self.subTest(second=second):
                repo, where = self.scan_case("- Sample `const s = 'a\n" + second % ALIGNED_ROUND)
                self.assert_refused(repo, where, ALIGNED_ROUND)

    def test_a_lone_quote_in_text_does_not_hide_the_citation(self):
        for unit in ("- Don't merge a red pull request: decision `%s` holds the round rules." % ALIGNED_ROUND,
                     "- JSX `<p>Don't</p>` is text, and decision `%s` holds the round rules." % ALIGNED_ROUND):
            with self.subTest(unit=unit):
                repo, where = self.scan_case(unit)
                self.assert_refused(repo, where, ALIGNED_ROUND)

    def test_comment_openers_with_no_citation_pass(self):  # green control: the traps alone cite nothing
        repo, _ = self.scan_case("- Run `git log # main` and `curl //host` before the merge.")
        self.assert_clear(repo)


class AlignedCost(AlignedSteps, unittest.TestCase):
    """Item 6: the aligned check reads one git diff, writes no file, and makes no other git call. Its one python start is
    the CLI run that the other cases make."""

    def test_one_git_diff_and_no_file_written(self):
        probes = load_probes()
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        env = pr_env(repo.base_sha, commit_sha(repo.root, "HEAD"), body="")
        git_calls = []
        real_run = probes._nowindow.run

        def counting(argv, *args, **kwargs):
            git_calls.append(list(argv))
            return real_run(argv, *args, **kwargs)

        before = listing(repo.root)
        with mock.patch.dict(os.environ, clear=True):
            os.environ.update(env)
            with mock.patch.object(probes._nowindow, "run", side_effect=counting):
                in_process(repo.root, group="aligned", probes=probes)
        self.assertTrue(any("diff" in argv for argv in git_calls), "the probe made no git diff read: %r" % git_calls)
        self.assertEqual(len(git_calls), 1, "the probe made %d git calls, not one: %r" % (len(git_calls), git_calls))
        self.assertIn(repo.base_sha, " ".join(git_calls[0]), "the one git read does not name the PR base")
        self.assertEqual(listing(repo.root), before, "the probe wrote a file or a folder")


class AlignedEdges(AlignedSteps, unittest.TestCase):
    """Item 7 and the contract: an unreadable diff or a missing sha is unknown, exit 2. An empty PR and this checkout are
    clear."""

    def test_a_missing_base_sha_is_unknown(self):
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        code, out, err = run_aligned(repo.root, pr_env(repo.base_sha, commit_sha(repo.root, "HEAD"), drop=("BASE_SHA",)))
        self.assertTrue(head(out).startswith("aligned: "), "the probe did not run: %s%s" % (out, err))
        self.assertEqual(code, 2, "a missing BASE_SHA did not make the group unknown: %s%s" % (out, err))
        self.assertTrue(head(out).startswith("aligned: unknown"), out)

    def test_a_head_sha_unset_reads_the_checked_out_head(self):  # HEAD_SHA unset: the diff is base...HEAD, a refusal
        base, where = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, where, ALIGNED_ROUND, drop=("HEAD_SHA",))

    def test_an_unreadable_diff_names_the_full_depth_remedy(self):
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        code, out, err = self.probe_pr(repo, base="1" * 40)
        self.assertEqual(code, 2, out + err)
        self.assertIn("fetch-depth: 0", out, "the unknown line does not name the fix for a shallow checkout: %s" % out)

    def test_an_unreadable_base_sha_is_unknown(self):
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        code, out, err = self.probe_pr(repo, base="1" * 40)
        self.assertTrue(head(out).startswith("aligned: "), "the probe did not run: %s%s" % (out, err))
        self.assertEqual(code, 2, "an unreadable base did not make the group unknown: %s%s" % (out, err))
        self.assertTrue(head(out).startswith("aligned: unknown"), out)

    def test_an_empty_pr_is_clear(self):  # green control: base is the head commit, so the diff is empty
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_clear(repo, base=commit_sha(repo.root, "HEAD"))

    def test_this_checkout_runs_the_group_and_is_clear_with_no_change(self):  # green control: the live full-size files
        head_sha = commit_sha(CHECKOUT, "HEAD")
        code, out, err = run_aligned(CHECKOUT, pr_env(head_sha, head_sha))
        self.assertTrue(out.startswith("aligned: "), "the probe did not run on this checkout: %s%s" % (out, err))
        self.assertNotIn("n/a", head(out), "a claude-settings checkout must run the group, not print n/a")
        self.assertEqual(code, 0, "this checkout with no change is refused: %s%s" % (out, err))


# A unit is one sentence, from the previous rule anchor to its own. The paragraph shapes below are built here, in the
# shape of CLAUDE.md:13-38, so no case copies the live file.
ALIGNED_OTHER = "other-decision"  # a second record that a sentence of the same paragraph cites
ALIGNED_OTHER_RECORD = "docs/decisions/%s.md" % ALIGNED_OTHER
ALIGNED_OTHER_CHECKED = "Rules checked: %s %s no change" % (ALIGNED_OTHER, ALIGNED_DASH)
ALIGNED_PARA_BEFORE = ALIGNED_FILLER[:6]  # six units put a paragraph at line 13, where CLAUDE.md:13-38 starts
ALIGNED_LEAD = "**Review.** Earlier sentence one holds its own rule. <!-- rule:alpha-one -->"
ALIGNED_LEAD_EDITED = "**Review.** Earlier sentence one holds a changed rule. <!-- rule:alpha-one -->"
ALIGNED_TAIL = "Closing sentence has no citation. <!-- rule:alpha-three -->"
ALIGNED_CITE_LINE = "Decision `%s` holds the round rules. <!-- rule:%s -->" % (ALIGNED_ROUND, ALIGNED_HOME)
ALIGNED_CITE_LINE_EDITED = ("Decision `%s` holds the round rules and a fix check. <!-- rule:%s -->"
                            % (ALIGNED_ROUND, ALIGNED_HOME))
# The driver runs the real CLI with listing refused for one path. This user is root, so chmod cannot lock a folder.
ALIGNED_DRIVER = (
    "import os, runpy, sys\n"
    "locked, mode, probe, root = sys.argv[1:5]\n"
    "def refuse(real):\n"
    "    def wrapped(path='.', *args, **kwargs):\n"
    "        if os.path.abspath(path) == locked:\n"
    "            raise PermissionError(13, 'Permission denied', path)\n"
    "        return real(path, *args, **kwargs)\n"
    "    return wrapped\n"
    "if mode == 'listdir':\n"
    "    os.listdir = refuse(os.listdir)\n"
    "else:\n"
    "    os.scandir = refuse(os.scandir)\n"
    "sys.argv = [probe, 'aligned', root]\n"
    "runpy.run_path(probe, run_name='__main__')\n"
)


def other_record():
    return aligned_record(ALIGNED_LINE38, home="other-home")


def para_file(lines, before=ALIGNED_PARA_BEFORE):
    """A rule file: `before` units, a blank line, then one paragraph of `lines`, one physical line each, no blank line
    between. Returns (text, the paragraph's first line number)."""
    return "\n\n".join(list(before)) + "\n\n" + "\n".join(lines) + "\n", 2 * len(before) + 1


def para_base(lines):
    """(base files, the paragraph's first line): CLAUDE.md with the paragraph, and both records it cites."""
    text, first = para_file(lines)
    return {"CLAUDE.md": text, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38), ALIGNED_OTHER_RECORD: other_record()}, first


def short_paragraph():
    """Four sentences: an earlier one that cites the other record, the cited sentence third, then a tail with no citation."""
    return [ALIGNED_LEAD, "Earlier sentence two cites `%s` and stays as it is. <!-- rule:alpha-two -->" % ALIGNED_OTHER,
            ALIGNED_CITE_LINE, ALIGNED_TAIL]


def long_paragraph():
    """The shape of CLAUDE.md:13-38: one paragraph of 26 physical lines, a bold lead, an anchor ending each sentence, and
    the record cited in the last line. Sentence two cites the other record."""
    lines = [ALIGNED_LEAD]
    for n in range(1, 25):
        if n == 2:
            text = "Sentence two cites `%s` and keeps its wording." % ALIGNED_OTHER
        else:
            text = "Sentence %d keeps its own wording in the synthetic rule paragraph." % n
        lines.append("%s <!-- rule:synth-%d -->" % (text, n))
    lines.append(ALIGNED_CITE_LINE)
    return lines


class AlignedUnits(AlignedSteps, unittest.TestCase):
    """Items (a), (b) and (c): a unit is one sentence, so an edit to an earlier sentence of the same paragraph does not
    clear a cited record, a change to the cited sentence names that sentence's line, and that line demands only the records
    that sentence cites."""

    def test_an_earlier_sentence_edit_in_the_same_paragraph_does_not_clear_the_cited_record(self):
        lines = short_paragraph()
        base, first = para_base(lines)
        edited, _ = para_file([ALIGNED_LEAD_EDITED] + lines[1:])
        repo = self.pr(base, {"CLAUDE.md": edited, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, "CLAUDE.md:%d" % (first + 2), ALIGNED_ROUND, body=ALIGNED_OTHER_CHECKED)

    def test_a_change_at_the_last_sentence_demands_only_the_records_that_sentence_cites(self):
        lines = short_paragraph()
        base, first = para_base(lines)
        edited, _ = para_file(lines[:2] + [ALIGNED_CITE_LINE_EDITED] + lines[3:])
        repo = self.pr(base, {"CLAUDE.md": edited})
        code, out, err = self.probe_pr(repo)
        cite = first + 2
        self.assertIsNotNone(item_for(out, "CLAUDE.md:%d" % cite),
                             "the refusal does not name the sentence's line %d: %s%s" % (cite, out, err))
        self.assertIsNone(item_for(out, "CLAUDE.md:%d" % first),
                          "the refusal names the paragraph's first line, not the sentence: %s" % out)
        self.assertNotIn(ALIGNED_OTHER, out, "the refusal demands a record the changed sentence does not cite: %s" % out)
        self.assertIn(ALIGNED_ROUND, out, "the refusal does not name the record the sentence cites: %s" % out)
        self.assertEqual(code, 1, "the refusal exits with the wrong code: %s%s" % (out, err))

    def test_a_real_shape_paragraph_with_an_earlier_edit_is_refused_at_its_sentence(self):
        lines = long_paragraph()
        base, first = para_base(lines)
        cite = first + len(lines) - 1  # CLAUDE.md:38 in the live shape
        edited_lines = list(lines)
        edited_lines[5] = "Sentence 5 changed earlier in the same paragraph. <!-- rule:synth-5 -->"
        edited, _ = para_file(edited_lines)
        repo = self.pr(base, {"CLAUDE.md": edited, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, "CLAUDE.md:%d" % cite, ALIGNED_ROUND, body=ALIGNED_OTHER_CHECKED)


# A skill file holds no rule anchor, so in ALIGNED_SKILL_FILES a unit is one plain sentence. Each paragraph here is a
# numbered step with no anchor, in the shape of the ci-hygiene skill's long steps.
ALIGNED_SKILL_X = "8. Don't merge early: decision `%s` holds the round rules." % ALIGNED_ROUND
ALIGNED_SKILL_X_EDITED = "8. Don't merge early: decision `%s` holds the round and fix rules." % ALIGNED_ROUND
ALIGNED_SKILL_Y = "The batch waits for the run, as decision `%s` says." % ALIGNED_OTHER


class AlignedSkillSentences(AlignedSteps, unittest.TestCase):
    """In the ci-hygiene skill files a unit is one sentence: an end of sentence cuts it, one inside a code span does not.
    Every other rule file keeps its units."""

    def skill_pr(self, rel, unit, edited, record=ALIGNED_LINE38, other=ALIGNED_LINE38):
        """(the PR, the unit's first line): `rel` holds `unit` and the PR writes `edited` there, with each record's
        line 38 as `record` and `other`."""
        text, line = unit_file(unit)
        base = {rel: text, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38),
                ALIGNED_OTHER_RECORD: aligned_record(ALIGNED_LINE38, home="other-home")}
        change = {rel: unit_file(edited)[0], ALIGNED_RECORD: aligned_record(record),
                  ALIGNED_OTHER_RECORD: aligned_record(other, home="other-home")}
        return self.pr(base, change), line

    def owed(self, repo):
        """The probe's output for a PR it refuses."""
        code, out, err = self.probe_pr(repo)
        self.assertEqual(code, 1, "the PR is not refused: %s%s" % (out, err))
        return out

    def test_an_edit_to_one_sentence_owes_only_that_sentences_record(self):
        for rel in ALIGNED_SKILL_FILES:
            with self.subTest(rel=rel):
                repo, line = self.skill_pr(rel, ALIGNED_SKILL_X + " " + ALIGNED_SKILL_Y,
                                           ALIGNED_SKILL_X_EDITED + " " + ALIGNED_SKILL_Y)
                out = self.owed(repo)
                self.assertIn("%s: %s:%d changed" % (ALIGNED_ROUND, rel, line), out, "the edited sentence owes nothing")
                self.assertNotIn(ALIGNED_OTHER, out, "a sentence that did not change owes its record: %s" % out)

    def test_a_changed_record_is_owed_when_only_a_sibling_sentence_is_edited(self):
        rel = ALIGNED_SKILL_FILES[0]
        repo, line = self.skill_pr(rel, ALIGNED_SKILL_X + "\n" + ALIGNED_SKILL_Y,
                                   ALIGNED_SKILL_X_EDITED + "\n" + ALIGNED_SKILL_Y, other=ALIGNED_LINE38_NEW)
        out = self.owed(repo)
        where = "%s: %s:%d cites the record, the record changed and this sentence did not" % (ALIGNED_OTHER, rel, line + 1)
        self.assertIn(where, out, "a sibling edit cleared the changed record of an unchanged sentence: %s" % out)

    def test_a_period_inside_a_code_span_does_not_end_a_sentence(self):
        # The edit sits before the span and the citation after it: a cut inside the span would part them.
        spans = {"one line": "`merge. Then push`", "two lines, a comment opener": "`merge. // wait.\nThen push`"}
        for trap, span in spans.items():
            with self.subTest(trap=trap):
                unit = "8. Run %s first, as decision `%s` says. " + ALIGNED_SKILL_Y
                repo, _ = self.skill_pr(ALIGNED_SKILL_FILES[0], unit % (span, ALIGNED_ROUND),
                                        unit.replace("Run", "Always run") % (span, ALIGNED_ROUND))
                out = self.owed(repo)
                self.assertIn(ALIGNED_ROUND, out, "the cut parted the edit from the citation after the span: %s" % out)
                self.assertNotIn(ALIGNED_OTHER, out, "a sentence that did not change owes its record: %s" % out)

    def test_an_unanchored_paragraph_of_claude_md_still_owes_every_record_it_cites(self):  # green control
        repo, _ = self.skill_pr("CLAUDE.md", ALIGNED_SKILL_X + " " + ALIGNED_SKILL_Y,
                                ALIGNED_SKILL_X_EDITED + " " + ALIGNED_SKILL_Y)
        out = self.owed(repo)
        self.assertIn(ALIGNED_ROUND, out, "the paragraph's first record is not owed: %s" % out)
        self.assertIn(ALIGNED_OTHER, out, "the paragraph's second record is not owed: %s" % out)


class AlignedFolders(AlignedSteps, unittest.TestCase):
    """Item (d): a folder the probe cannot read is unknown, exit 2 with a verdict line, never clear and never a traceback."""

    def locked_run(self, repo, locked, mode):
        """(exit code, stdout, stderr) of the real CLI on `repo`, with listing refused for the path `locked`."""
        env = pr_env(repo.base_sha, commit_sha(repo.root, "HEAD"))
        done = subprocess.run([sys.executable, "-c", ALIGNED_DRIVER, locked, mode, PROBES, repo.root], env=env,
                              capture_output=True, text=True)
        return done.returncode, done.stdout, done.stderr

    def test_an_unreadable_folder_in_the_rule_walk_is_unknown(self):
        text, _ = unit_file(ALIGNED_CITE)
        base = {"docs/rules/locked/review.md": text, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38)}
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        locked = os.path.join(repo.root, "docs", "rules", "locked")
        code, out, err = self.locked_run(repo, locked, "scandir")
        self.assertTrue(out.startswith("aligned: "), "the probe did not run: %s%s" % (out, err))
        self.assertEqual(code, 2, "an unreadable folder in the rule walk was read as clear: %s%s" % (out, err))
        self.assertTrue(head(out).startswith("aligned: unknown"), out)

    def test_an_unreadable_decisions_folder_is_unknown_with_a_verdict_not_a_traceback(self):
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        locked = os.path.join(repo.root, "docs", "decisions")
        code, out, err = self.locked_run(repo, locked, "listdir")
        self.assertNotIn("Traceback", err, "an unreadable decisions folder raised a traceback, not a verdict: %s" % err)
        self.assertTrue(head(out).startswith("aligned: unknown"), "no unknown verdict line: %s%s" % (out, err))
        self.assertEqual(code, 2, "an unreadable decisions folder did not exit 2: %s%s" % (out, err))


class AlignedDeleted(AlignedSteps, unittest.TestCase):
    """Item (e): a PR that deletes a record still refuses the units that cite it, by its anchor or by its slug."""

    def test_a_deleted_record_cited_only_by_its_anchor_is_refused(self):
        base, where = self.cited(unit=ALIGNED_ANCHOR)
        repo = self.pr(base, {}, delete=(ALIGNED_RECORD,))
        self.assert_refused(repo, where, ALIGNED_ROUND)

    def test_a_deleted_record_cited_only_by_its_slug_is_refused(self):  # green control: the slug form already counts it
        base, where = self.cited()
        repo = self.pr(base, {}, delete=(ALIGNED_RECORD,))
        self.assert_refused(repo, where, ALIGNED_ROUND)


# CLAUDE.md:38 holds five anchored sentences on one physical line of about 3000 characters. A sentence counts as
# changed only when its text is new: the removed lines of the same diff hold the old text. Physical lines do not decide it.
SAME_FILLER = "This sentence keeps its wording and runs on across the synthetic line, as the live file does. " * 6


def same_line_sentences():
    """Five anchored sentences on one physical line. Sentence two cites the other record, sentence three cites the record
    under test, and sentences one, four and five cite nothing."""
    return [
        "**Lead.** Sentence one keeps its wording. %s<!-- rule:same-one -->" % SAME_FILLER,
        "Sentence two cites `%s` and stays as it is. %s<!-- rule:same-two -->" % (ALIGNED_OTHER, SAME_FILLER),
        "Sentence three: decision `%s` holds the round rules. %s<!-- rule:%s -->" % (ALIGNED_ROUND, SAME_FILLER, ALIGNED_HOME),
        "Sentence four keeps its wording. %s<!-- rule:same-four -->" % SAME_FILLER,
        "Sentence five closes the line. %s<!-- rule:same-five -->" % SAME_FILLER,
    ]


def with_sentence(sentences, index, old, new):
    """`sentences` with the text `old` in sentence `index` replaced by `new`: a one-line edit of that sentence."""
    edited = list(sentences)
    assert old in edited[index], "the sentence %d holds no %r" % (index, old)
    edited[index] = edited[index].replace(old, new, 1)
    return edited


class AlignedSameLine(AlignedSteps, unittest.TestCase):
    """Sentences are units on one physical line. The unit of change is the sentence's text, not its line, and a moved
    sentence with unchanged text is not a change."""

    def same_line_base(self):
        """(base files, the paragraph's line): the five sentences on one line of CLAUDE.md, and both records they cite."""
        base, first = para_base([" ".join(same_line_sentences())])
        return base, first

    def test_a_record_change_is_refused_when_only_a_same_line_sibling_is_edited(self):
        base, where = self.same_line_base()
        sentences = with_sentence(same_line_sentences(), 3, "Sentence four keeps its wording.",
                                  "Sentence four keeps its wording, edited.")
        text, _ = para_file([" ".join(sentences)])
        repo = self.pr(dict(base), {"CLAUDE.md": text, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, "CLAUDE.md:%d" % 13, ALIGNED_ROUND)

    def test_a_one_character_edit_to_a_sibling_citing_nothing_demands_nothing(self):
        base, _ = self.same_line_base()
        sentences = with_sentence(same_line_sentences(), 3, "keeps", "keepz")
        text, _ = para_file([" ".join(sentences)])
        repo = self.pr(base, {"CLAUDE.md": text})
        self.assert_clear(repo)

    def test_a_one_character_edit_demands_only_the_records_its_sentence_cites(self):
        base, _ = self.same_line_base()
        sentences = with_sentence(same_line_sentences(), 1, "stays", "stayd")
        text, _ = para_file([" ".join(sentences)])
        repo = self.pr(base, {"CLAUDE.md": text})
        code, out, err = self.probe_pr(repo)
        self.assertIsNotNone(item_for(out, "CLAUDE.md:13"), "the refusal does not name the sentence's line: %s%s" % (out, err))
        self.assertIn(ALIGNED_OTHER, out, "the refusal does not demand the record the edited sentence cites: %s" % out)
        self.assertNotIn(ALIGNED_ROUND, out, "the refusal demands a record the edited sentence does not cite: %s" % out)
        self.assertEqual(code, 1, "the refusal exits with the wrong code: %s%s" % (out, err))

    def test_an_edited_citing_sentence_with_its_record_changed_passes_beside_unchanged_siblings(self):
        base, _ = self.same_line_base()
        sentences = with_sentence(same_line_sentences(), 2, "round rules.", "round rule.")
        text, _ = para_file([" ".join(sentences)])
        repo = self.pr(base, {"CLAUDE.md": text, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_clear(repo)

    def test_a_sentence_moved_to_another_line_unchanged_is_not_a_change(self):
        base, _ = para_base([ALIGNED_CITE_LINE, ALIGNED_TAIL])
        text, _ = para_file([ALIGNED_TAIL, ALIGNED_CITE_LINE])
        repo = self.pr(base, {"CLAUDE.md": text})
        self.assert_clear(repo)


class AlignedVendor(AlignedSteps, unittest.TestCase):
    """A vendored or untracked CLAUDE.md that the probe cannot parse is not a rule file of this repo, so it does not make
    the group unknown."""

    def test_an_untracked_vendor_claude_md_with_an_unclosed_fence_does_not_fail_the_group(self):
        base, where = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        for folder in (".venv/lib/pkg", "node_modules/pkg"):
            with self.subTest(folder=folder):
                path = os.path.join(repo.root, *folder.split("/"), "CLAUDE.md")
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write("```\n- an unclosed fence in a vendored file\n")
                try:
                    code, out, err = self.probe_pr(repo)
                    self.assertNotEqual(code, 2, "a vendored CLAUDE.md made the group unknown: %s%s" % (out, err))
                    self.assertIsNotNone(item_for(out, where), "the citing unit at %s is not named: %s%s" % (where, out, err))
                    self.assertEqual(code, 1, "the refusal exits with the wrong code: %s%s" % (out, err))
                finally:
                    os.remove(path)


# A sentence's text is judged against the file's base side, rebuilt from head and the hunks. Two shapes the removed-line
# text alone gets wrong: a sentence that wraps, with only a sibling on its last line edited; a whole line deleted beside a
# citing sentence.
ALIGNED_GONE_LINE = "Sentence X keeps its own wording and is deleted. <!-- rule:gone-x -->"
ALIGNED_WRAP_LINES = [
    "**Review.** The citing sentence begins on this line and keeps going",
    "across the second line, and it cites decision `%s`" % ALIGNED_ROUND,
    "as the round rules say. <!-- rule:%s --> Sibling sentence on the last line keeps its wording. <!-- rule:wrap-sib -->"
    % ALIGNED_HOME,
]


class AlignedWrapped(AlignedSteps, unittest.TestCase):
    """An edit that touches a wrapped citing sentence's last line, or a deleted line beside a citing sentence, is no change
    for that sentence. A record that did not change is not demanded."""

    def test_a_sibling_edit_on_the_last_line_of_a_wrapped_citing_sentence_is_no_change_for_it(self):
        base, _ = para_base(ALIGNED_WRAP_LINES)
        edited = list(ALIGNED_WRAP_LINES)
        edited[2] = edited[2].replace("keeps its wording.", "keeps its wording, edited.", 1)
        text, _ = para_file(edited)
        repo = self.pr(base, {"CLAUDE.md": text})
        self.assert_clear(repo)

    def test_a_whole_line_deleted_beside_a_citing_sentence_is_no_change_for_it(self):
        base, _ = para_base([ALIGNED_GONE_LINE, ALIGNED_CITE_LINE, ALIGNED_TAIL])
        text, _ = para_file([ALIGNED_CITE_LINE, ALIGNED_TAIL])
        repo = self.pr(base, {"CLAUDE.md": text})
        self.assert_clear(repo)


# A probe step runs one python line and reads no GitHub expression: the probe takes the workspace and nothing else. Step two
# (aligned) takes HEAD as the checked-out commit and the PR body from the event file, so `bin/ci-job --lint` can run it locally.
ACTION_YML = os.path.join(os.path.dirname(HERE), "actions", "claude-md-cites", "action.yml")


def one_line_run(group, flag=""):
    """The one run line of the action's step that runs probe `group` on the workspace, with `flag` after it."""
    return re.compile((r'^python3 "\$\{\{ github\.action_path \}\}/\.\./\.\./lint/compliance_probes\.py" %s '
                       r'"\$GITHUB_WORKSPACE"%s$') % (group, flag and " " + flag))


def probe_steps(text, group):
    """The blocks of the action's steps that run probe `group`, each as text from its `- name:` line."""
    return [block for block in re.split(r"(?m)^    - name:", text)[1:]
            if re.search(r"compliance_probes\.py[^\n]*\b%s\b" % group, block)]


class AlignedHead(AlignedSteps, unittest.TestCase):
    """HEAD_SHA unset means the checked-out commit. The diff is still one git read, from base to HEAD."""

    def test_head_unset_still_makes_one_git_call_on_base_to_head(self):
        probes = load_probes()
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        env = pr_env(repo.base_sha, commit_sha(repo.root, "HEAD"), ALIGNED_RULES_CHECKED, drop=("HEAD_SHA",))
        git_calls = []
        real_run = probes._nowindow.run

        def counting(argv, *args, **kwargs):
            git_calls.append(list(argv))
            return real_run(argv, *args, **kwargs)

        before = listing(repo.root)
        with mock.patch.dict(os.environ, clear=True):
            os.environ.update(env)
            with mock.patch.object(probes._nowindow, "run", side_effect=counting):
                code, out = in_process(repo.root, group="aligned", probes=probes)
        self.assertTrue(any("diff" in argv for argv in git_calls), "the probe made no git diff read: %r" % git_calls)
        self.assertEqual(len(git_calls), 1, "the probe made %d git calls, not one: %r" % (len(git_calls), git_calls))
        self.assertIn("%s...HEAD" % repo.base_sha, " ".join(git_calls[0]), "the one git read is not base...HEAD: %r" % git_calls)
        self.assertEqual(listing(repo.root), before, "the probe wrote a file or a folder")
        self.assertEqual(code, 0, "a body that clears the gap did not clear it: %s" % out)


class AlignedBody(AlignedSteps, unittest.TestCase):
    """The PR body comes from env PR_BODY, else from the event file GITHUB_EVENT_PATH names. A gap with no body source is
    unknown: the body is the only way to clear it, and without it the probe cannot tell a refusal from a clear."""

    def test_a_rules_checked_line_in_the_event_body_clears_the_gap(self):
        repo, _ = self.gap()
        event = self.event(json.dumps({"pull_request": {"body": ALIGNED_RULES_CHECKED}}))
        self.assert_clear(repo, body=None, event=event)

    def test_a_null_event_body_is_empty_and_clears_nothing(self):  # green control: a gap with an empty body is a refusal
        repo, where = self.gap()
        event = self.event(json.dumps({"pull_request": {"body": None}}))
        self.assert_refused(repo, where, ALIGNED_ROUND, "Rules checked:", body=None, event=event)

    def test_a_gap_with_no_body_source_is_unknown_never_a_refusal_or_a_clear(self):
        repo, _ = self.gap()
        sources = {
            "no event file": None,
            "an absent event file": os.path.join(self.scratch(), "absent.json"),
            "a folder": self.scratch(),
            "malformed JSON": self.event("{not json"),
        }
        for label, event in sources.items():
            with self.subTest(source=label):
                code, out, err = self.probe_pr(repo, body=None, event=event)
                self.assertEqual(code, 2, "a gap with %s exits %d, not 2: %s%s" % (label, code, out, err))
                self.assertTrue(head(out).startswith("aligned: unknown"), "no unknown verdict line: %s%s" % (out, err))

    def test_no_gap_needs_no_body_source(self):  # green control: the citing sentence changed with its record
        base, _ = self.cited()
        changed, _ = unit_file(ALIGNED_CITE + " A second sentence.")
        repo = self.pr(base, {"CLAUDE.md": changed, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_clear(repo, body=None)


# The lines mode (brief rules-pr-body-lines-known): `compliance_probes.py lines <root> --base <ref>` prints, one per line, the
# `Rules checked: <record> — no change` lines that the aligned group demands for base..HEAD, and prints nothing when none is
# owed. The cases reuse aligned's fixtures and run the CLI in a subprocess. On origin/main the CLI has no lines mode: it prints
# its usage line and exits 2, which the success-path cases name in their first assert.
LINES_CHECKED = ALIGNED_RULES_CHECKED  # the one line aligned demands for the record of aligned_record()
ALIGNED_OTHER_CITE = "- Other rule: decision `%s` holds the other rule." % ALIGNED_OTHER
TEMPLATE = os.path.join(CHECKOUT, ".github", "pull_request_template.md")  # the PR template a PR body starts from
TEMPLATE_LINES = re.compile(r"compliance_probes\.py lines")  # the template names the lines command on one line


def lines_run(root, base):
    """(exit code, stdout, stderr) of `compliance_probes.py lines <root> --base <base>`. The PR variables are removed, so a
    case never passes by reading the CI's base, head or body."""
    env = dict(os.environ)
    for key in ("BASE_SHA", "HEAD_SHA", "PR_BODY", "GITHUB_EVENT_PATH"):
        env.pop(key, None)
    # The probe writes UTF-8 on every platform (_force_utf8_streams), so decode UTF-8, not the locale (cp1252 on Windows).
    done = subprocess.run([sys.executable, PROBES, "lines", root, "--base", base], env=env, capture_output=True,
                          encoding="utf-8", errors="replace")
    return done.returncode, done.stdout, done.stderr


def two_units(first, second):
    """A rule file of the filler units, with `first` and `second` as two units beside them. Returns its text."""
    return "\n\n".join(list(ALIGNED_FILLER[:37]) + [first, second] + ALIGNED_FILLER[37:40]) + "\n"


class AlignedLines(AlignedSteps, unittest.TestCase):
    """The lines mode prints the owed lines and nothing else. Each case first checks the fixture's gap, or its clear, through
    the aligned probe, which runs on origin/main."""

    def preflight(self, repo):
        """aligned refuses `repo` with an empty body: the fixture holds a gap that no body line clears."""
        code, out, err = self.probe_pr(repo, body="")
        self.assertEqual(code, 1, "fixture: aligned does not refuse this PR, so no line is owed: %s%s" % (out, err))

    def printed(self, repo, base):
        """The stdout of the lines mode on `repo`'s diff from `base`. The usage line and the exit code are asserted first, so
        a CLI with no lines mode names that cause."""
        code, out, err = lines_run(repo.root, base)
        self.assertNotIn("usage:", out + err, "the CLI has no `lines` mode: it printed its usage line")
        self.assertEqual(code, 0, "the lines mode exits %d, not 0: %s%s" % (code, out, err))
        return out

    def gap(self):
        """A PR that changes the record of ALIGNED_ROUND and not its citing sentence: aligned owes one line."""
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.preflight(repo)
        return repo

    def test_a_record_gap_prints_exactly_its_rules_checked_line(self):
        repo = self.gap()
        self.assertEqual(self.printed(repo, repo.base_sha).splitlines(), [LINES_CHECKED],
                         "the lines mode does not print the one line aligned demands for this gap")

    def test_the_printed_line_as_a_pr_body_clears_aligned_on_the_same_diff(self):  # round trip, one fixture repo
        repo = self.gap()
        out = self.printed(repo, repo.base_sha)
        self.assertEqual(out.splitlines(), [LINES_CHECKED], "the lines mode does not print the line the round trip needs")
        self.assert_clear(repo, body=out)

    def test_a_citing_change_without_its_record_prints_the_record_line(self):
        base, _ = self.cited()
        changed, _ = unit_file(ALIGNED_CITE + " A second sentence.")
        repo = self.pr(base, {"CLAUDE.md": changed})
        self.preflight(repo)
        self.assertEqual(self.printed(repo, repo.base_sha).splitlines(), [LINES_CHECKED],
                         "the lines mode does not print the record's line for a citing change with no record change")

    def test_a_gap_the_diff_closes_prints_nothing(self):  # green control in the same fixture shape
        base, _ = self.cited()
        changed, _ = unit_file(ALIGNED_CITE + " A second sentence.")
        repo = self.pr(base, {"CLAUDE.md": changed, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_clear(repo)
        self.assertEqual(self.printed(repo, repo.base_sha), "", "the lines mode prints a line that no gap owes")

    def test_an_empty_diff_prints_nothing(self):
        base, _ = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assertEqual(self.printed(repo, commit_sha(repo.root, "HEAD")), "", "the lines mode prints a line for an empty diff")

    def test_only_a_record_with_a_gap_prints_a_line(self):  # scope: the other record is moved and its sentence is not
        base, _ = para_base(short_paragraph())
        edited = short_paragraph()
        edited[2] = ALIGNED_CITE_LINE_EDITED  # the sentence that cites ALIGNED_ROUND changes with its record
        changed, _ = para_file(edited)
        repo = self.pr(base, {"CLAUDE.md": changed, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW),
                              ALIGNED_OTHER_RECORD: aligned_record(ALIGNED_LINE38_NEW, home="other-home")})
        self.preflight(repo)
        self.assertEqual(self.printed(repo, repo.base_sha).splitlines(), [ALIGNED_OTHER_CHECKED],
                         "the lines mode prints a line for a record whose citing sentence changed with it")

    def test_a_record_cited_from_two_files_prints_one_line(self):
        unit = unit_file(ALIGNED_CITE)[0]
        base = {"CLAUDE.md": unit, "docs/rules/review.md": unit, ALIGNED_RECORD: aligned_record(ALIGNED_LINE38)}
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.preflight(repo)
        self.assertEqual(self.printed(repo, repo.base_sha).splitlines(), [LINES_CHECKED],
                         "the lines mode prints a record once per citing unit, not once per record")

    def test_an_unreadable_base_exits_non_zero_and_names_it(self):
        repo = self.gap()
        code, out, err = lines_run(repo.root, "missing-base")
        self.assertNotEqual(code, 0, "an unreadable base exits 0: %s%s" % (out, err))
        self.assertIn("missing-base", out + err, "the output does not name the unreadable base: %s%s" % (out, err))
        self.assertNotIn("Rules checked:", out, "an unreadable base prints lines a session would paste: %s" % out)


class LinesUncommitted(AlignedSteps, unittest.TestCase):
    """The lines mode reads commits only, so it must not stay silent on a change that no commit holds: a changed file it
    would judge (staged, not staged, or new and not ignored) is named on one stderr line, with exit 2."""

    RULE = "docs/rules/review.md"
    UNTOUCHED = "docs/rules/other.md"
    TEST = "lint/test_thing.py"
    NOTE = "docs/notes/a-note.md"

    def clean(self):
        """A PR branch that owes no line, with nothing uncommitted. Its base holds two rule files, the record, a test, a
        note and a .gitignore."""
        base, _ = self.cited()
        base.update({self.RULE: "- A rule.\n", self.UNTOUCHED: "- Another rule.\n", self.TEST: "x = 1\n",
                     self.NOTE: "- a-note: text\n", ".gitignore": "docs/rules/scratch*\n"})
        return self.pr(base, {"code.py": "y = 1\n"})

    def assert_named(self, repo, *paths, lines=""):
        """Exit 2, one stderr line that names each of `paths`, and `lines` as the whole of stdout."""
        code, out, err = lines_run(repo.root, repo.base_sha)
        said = err.splitlines()
        self.assertEqual(len(said), 1, "stderr is not one line for the uncommitted %s: exit %d, %r" % (paths, code, err))
        self.assertIn("not committed", said[0], "the line does not say the change is not committed")
        for path in paths:
            self.assertIn(path, said[0], "the line does not name the uncommitted file")
        self.assertNotIn(self.UNTOUCHED, said[0], "the line names a rule file with no change")
        self.assertNotIn(self.TEST, said[0], "the line names a file the mode does not judge")
        self.assertEqual(code, 2, "an uncommitted rule file does not exit 2")
        self.assertEqual(out, lines, "stdout is not the lines of the commits")
        return said[0]

    def test_a_staged_rule_file_is_named(self):
        repo = self.clean().write(self.RULE, "- A changed rule.\n")
        repo.write(self.TEST, "x = 2\n")  # beside it, a changed test that the line leaves out
        self.assert_named(repo, self.RULE)

    def test_an_unstaged_change_of_a_rule_file_and_a_record_names_both(self):
        repo = self.clean().write(self.RULE, "- A changed rule.\n", stage=False)
        repo.write(ALIGNED_RECORD, aligned_record(ALIGNED_LINE38_NEW), stage=False)
        self.assert_named(repo, self.RULE, ALIGNED_RECORD)

    def test_a_deleted_record_is_named(self):  # its removal, once committed, owes the lines of the files that cite it
        repo = self.clean()
        os.remove(os.path.join(repo.root, *ALIGNED_RECORD.split("/")))
        self.assert_named(repo, ALIGNED_RECORD)

    def test_a_new_rule_file_in_a_new_folder_is_named(self):
        new = kind_path("rules") + "/new.md"
        repo = self.clean().write(new, "- A new rule.\n", stage=False)
        self.assert_named(repo, new)

    def test_a_path_with_a_space_is_named_without_quotes(self):
        new = "docs/rules/my review.md"
        repo = self.clean().write(new, "- A new rule.\n", stage=False)
        self.assertNotIn('"', self.assert_named(repo, new), "the line holds git's quoting of the path")

    def test_a_staged_rename_of_a_rule_file_names_the_new_path(self):
        new = "docs/rules/renamed.md"
        repo = self.clean().git("mv", self.RULE, new)
        self.assertNotIn("->", self.assert_named(repo, new), "the line holds git's rename arrow, not a path")

    def test_the_lines_of_the_commits_still_print(self):
        base, _ = self.cited()
        base[self.RULE] = "- A rule.\n"
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        repo.write(self.RULE, "- A changed rule.\n", stage=False)
        self.assert_named(repo, self.RULE, lines=LINES_CHECKED + "\n")

    def test_a_merge_in_progress_names_no_file_only_the_base_changed(self):
        """Once the merge commit is made, base...HEAD does not hold such a file, so it owes no line."""
        repo = self.clean()
        repo.git("checkout", "-q", "main").write(self.RULE, "- The base's changed rule.\n").commit("base moves")
        repo.git("push", "-q", "origin", "main")
        repo.base_sha = commit_sha(repo.root, "HEAD")
        repo.git("checkout", "-q", "pr").git("merge", "-q", "--no-commit", "--no-ff", "main")
        self.assertEqual(lines_run(repo.root, repo.base_sha), (0, "", ""),
                         "a rule file that only the base changed is named during its merge")
        new = "docs/rules/in-merge.md"  # control: the branch's own new file is still named during the merge
        repo.write(new, "- A new rule.\n", stage=False)
        self.assertNotIn(self.RULE, self.assert_named(repo, new), "the line names the file that only the base changed")

    def test_nothing_uncommitted_that_the_mode_judges_stays_silent(self):  # green controls
        for label, change in (
                ("a clean checkout", lambda repo: None),
                ("a changed test", lambda repo: repo.write(self.TEST, "x = 2\n", stage=False)),
                ("a changed note", lambda repo: repo.write(self.NOTE, "- a-note: new text\n")),
                ("an ignored rule file", lambda repo: repo.write("docs/rules/scratch 1.md", "- Scratch.\n", stage=False)),
                ("a renamed test", lambda repo: repo.git("mv", self.TEST, "lint/test_renamed thing.py"))):
            with self.subTest(label):
                repo = self.clean()
                change(repo)
                self.assertEqual(lines_run(repo.root, repo.base_sha), (0, "", ""), "the lines mode is not silent for %s" % label)


class AlignedTemplate(AlignedSteps, unittest.TestCase):
    """The PR template that a PR body starts from names the lines command on one line, and holds a live `Rules checked:`
    stub. The stub is a placeholder, so an untouched one clears no record."""

    def template(self):
        with open(TEMPLATE, encoding="utf-8") as handle:
            return handle.read()

    def live(self):
        """The template's lines outside its HTML comments: the lines a PR body keeps when its author leaves them in."""
        return [line.strip() for line in re.sub(r"<!--.*?-->", "", self.template(), flags=re.S).splitlines()]

    def test_the_template_names_the_lines_command_in_one_line(self):
        named = [line for line in self.template().splitlines() if TEMPLATE_LINES.search(line)]
        self.assertEqual(len(named), 1, "the PR template names `compliance_probes.py lines` on %d lines, not one" % len(named))

    def test_the_template_holds_a_live_rules_checked_stub(self):
        probes = load_probes()
        stubs = [m.group(1) for m in map(probes.RULES_CHECKED.match, self.live()) if m]
        self.assertTrue(stubs, "the PR template holds no live `Rules checked: <record> — no change` stub line")
        self.assertTrue(all(stub.startswith("<") for stub in stubs), "the template's live stub names a real record: %s" % stubs)

    def test_an_untouched_stub_clears_no_gap(self):  # green control: a body that holds the template clears nothing
        base, where = self.cited()
        repo = self.pr(base, {ALIGNED_RECORD: aligned_record(ALIGNED_LINE38_NEW)})
        self.assert_refused(repo, where, ALIGNED_ROUND, "Rules checked:", body=self.template())


class ClaudeMdCitesAction(unittest.TestCase):
    """The probe steps of the claude-md-cites action, read as text. Step two (aligned) is one `python3` line, with no export,
    no command substitution, and an env that holds no PR body. The supersede step is one `python3` line on the workspace, with
    no continue-on-error, so a probe exit 1 fails the job."""

    def step(self, group="aligned"):
        with open(ACTION_YML, encoding="utf-8") as handle:
            found = probe_steps(handle.read(), group)
        self.assertEqual(len(found), 1, "the action holds %d steps that run compliance_probes.py %s, not one" % (len(found), group))
        return found[0]

    def test_step_two_run_is_one_python_line(self):
        runs = re.findall(r"(?m)^      run:(.*)$", self.step())
        self.assertEqual(len(runs), 1, "step two has %d run lines, not one" % len(runs))
        self.assertRegex(runs[0].strip(), one_line_run("aligned"), "step two's run is not the one python line: %r" % runs[0])

    def test_a_supersede_step_runs_the_probe_on_the_workspace(self):
        runs = re.findall(r"(?m)^      run:(.*)$", self.step("supersede"))
        self.assertEqual(len(runs), 1, "the supersede step has %d run lines, not one" % len(runs))
        self.assertRegex(runs[0].strip(), one_line_run("supersede"),
                         "the supersede step's run is not the one python line on the workspace: %r" % runs[0])

    def test_a_supersede_step_has_no_continue_on_error(self):
        self.assertNotIn("continue-on-error", self.step("supersede"),
                         "the supersede step has continue-on-error, so a probe exit 1 would not fail the job")

    def test_the_slugs_and_hookpaths_steps_are_one_merge_check_line_each(self):
        # Card 1493, 01:29 CST Dec 31: an added long name and a relative hook path refuse a merge.
        for group in ("slugs", "hookpaths"):
            with self.subTest(group):
                runs = re.findall(r"(?m)^      run:(.*)$", self.step(group))
                self.assertEqual(len(runs), 1, "the %s step has %d run lines, not one" % (group, len(runs)))
                self.assertRegex(runs[0].strip(), one_line_run(group, "--merge-check"))
                self.assertNotIn("continue-on-error", self.step(group))

    def test_an_added_files_step_runs_on_a_pull_request_from_its_base(self):
        with open(ACTION_YML, encoding="utf-8") as handle:
            found = [block for block in re.split(r"(?m)^    - name:", handle.read())[1:] if "added_files.py" in block]
        self.assertEqual(len(found), 1, "the action holds %d steps that run lint/added_files.py, not one" % len(found))
        runs = re.findall(r"(?m)^      run:(.*)$", found[0])
        self.assertEqual([run.strip() for run in runs],
                         ['python3 "${{ github.action_path }}/../../lint/added_files.py" "$GITHUB_WORKSPACE"'])
        self.assertIn("\n      if: github.event_name == 'pull_request'\n", found[0], "the step runs off a pull request")
        self.assertIn("\n        BASE_SHA: origin/${{ github.base_ref }}\n", found[0], "the step has no base")
        self.assertNotIn("continue-on-error", found[0], "a refusing check could not fail the job")

    def test_step_two_has_no_export(self):
        self.assertNotIn("export", self.step(), "step two still exports a variable")

    def test_step_two_has_no_command_substitution(self):
        self.assertNotIn("$(", self.step(), "step two still runs a command substitution")

    def test_step_two_env_holds_no_pull_request_body(self):
        self.assertNotIn("github.event.pull_request.body", self.step(), "step two's env reads the PR body from the event")


# The facts group. A decision record may carry one `Facts:` line directly under its `State:` line. Its claims, split by
# `;`, are `pr <N> open|merged` and `ref <name> present|absent`, and each is checked against a live value. The group reads
# those values from the JSON file FACTS_FIXTURE names: "pr:<N>" and "ref:<name>" keys map to the live value. A key the file
# lacks, a null value, or a file that cannot be read makes the group unknown. The group never reads a State line's prose.
FACTS_FIXTURE = "FACTS_FIXTURE"
FACTS_LIVE_ENV = ("GH_TOKEN", "GITHUB_TOKEN", "GH_REPO", "GITHUB_REPOSITORY", "GH_HOST", "FACTS_REPO")  # stripped per case
FACTS_DEAD_PROXY = "http://127.0.0.1:9"  # nothing listens on this port, so a stray network call fails at once

# Copies, so the cases pin the State prose of these two records as origin/main held them, before any Facts line.
PRE_FIX_STABLE_BRANCH = """# The stable branch moves only to a green main commit

## The ruling

Owner approved the design with the refuter's changes, 2026-11-12 09:48 CST, relayed by the coordinator at 09:50 CST. Under R42 part 2, sessions and installers run from a branch named `stable` on origin. A workflow run moves it after a green push run of checks on main. The move is fast-forward only.

State: target, not live. The mover is open pull request 2793. No `stable` branch is on origin yet.

- Trigger: `workflow_run` on the checks workflow's completion, for a push run on main that ends in success.
- Move: fast-forward `stable` to that run's head sha. A move that is not a fast-forward is refused. The job never force-pushes.
- A red or cancelled push run leaves `stable` where it is.
- Installers and the merge tool read `stable`. Their fallback is decision `stable-fallback-warn`.

Why: a red main is never installed, because `stable` does not move onto it. Restart plan, entry R42 part 2.

Alternative not taken: a last job in the checks workflow, on push to main, in place of a separate workflow file. Refuter, 2026-11-11 22:58 CST, simpler route (b). The design names the `workflow_run` trigger. The owner approved the design in the ruling above.

Kind: process
Home: docs/plans/restart-plan.md
"""

PRE_FIX_FALLBACK_WARN = """# Installers and the merge tool fall back to main when stable is missing

## The ruling

Orchestrator pick, not an owner ruling, recorded 2026-11-12 15:27 CST under R42 part 2. Installers and the merge tool run from `origin/stable` (decision `stable-branch`). When `origin/stable` is missing, they fall back to `origin/main` and print one WARN line.

State: target, not live. Installers are open pull request 2819. The stable mover is open pull request 2793. Both are open drafts. The merge tool's code is `merge/launch.py`, which runs from `origin/main` today.

- One WARN line per run, not one per call.
- The owner may overturn this pick. It is not a ruling.

Reason: a repo with no `stable` branch yet would otherwise fail to install or merge.

Kind: process
Home: docs/plans/restart-plan.md
"""


def decision(state, facts=None):
    """A decision record: a title, a ruling paragraph, its State line, and a Facts line under that when `facts` is given."""
    lines = ["# Fixture decision", "", "## The ruling", "", "Fixture ruling text that states no fact.", "", "State: %s" % state]
    if facts is not None:
        lines.append("Facts: %s" % facts)
    return "\n".join(lines) + "\n"


def with_facts(text, facts):
    """`text` with a Facts line directly under each State line."""
    out = []
    for line in text.splitlines():
        out.append(line)
        if line.startswith("State:"):
            out.append("Facts: %s" % facts)
    return "\n".join(out) + "\n"


def facts_repo(test, records):
    """A child with each of `records` ({slug: text}) tracked in its decisions folder."""
    repo = Repo(test)
    for slug, text in records.items():
        repo.write("%s/%s.md" % (kind_path("decisions"), slug), text)
    return repo


def facts_lines(slug, text):
    """The `file:line` of each Facts line of record `slug`, as the probe names them, in line order."""
    return ["%s/%s.md:%d" % (kind_path("decisions"), slug, number)
            for number, line in enumerate(text.splitlines(), 1) if line.startswith("Facts:")]


def facts_fixture(test, values):
    """A fact file holding `values` ({"pr:2793": "merged", ...}), removed when the case ends. Returns its path."""
    handle, path = tempfile.mkstemp(suffix=".json", dir=RUN_FOLDER)
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(values, out)
    test.addCleanup(os.remove, path)
    return path


def run_facts(root, fixture=None, env=None):
    """(exit code, stdout, stderr) of `compliance_probes.py facts <root>`, with the facts read from `fixture` (a path).
    The caller's live-reader variables are stripped, so a case never reads a token of the caller's."""
    run_env = dict(os.environ)
    for key in FACTS_LIVE_ENV + (FACTS_FIXTURE,):
        run_env.pop(key, None)
    if fixture is not None:
        run_env[FACTS_FIXTURE] = fixture
    run_env.update(env or {})
    done = subprocess.run([sys.executable, PROBES, "facts", root], env=run_env, capture_output=True, text=True)
    return done.returncode, done.stdout, done.stderr


def items_at(out, where):
    """Every item line that names `where`, a file and line."""
    pattern = re.compile(re.escape(where) + r"(?!\d)")
    return [line for line in out.splitlines()[1:] if pattern.search(line)]


GITHUB_API = "https://api.github.com"  # the probe's live reads; FactsLive sends them to a stub instead
FACTS_LIVE_REPO = "owner/repo"
REPO_PATH = "/repos/%s" % FACTS_LIVE_REPO
REF_STABLE_PATH = "/repos/%s/git/ref/heads/stable" % FACTS_LIVE_REPO
PULL_PATH = "/repos/%s/pulls/" % FACTS_LIVE_REPO


class StubGitHub(http.server.BaseHTTPRequestHandler):
    """A local stand-in for the GitHub API. Its `routes` map a request path to (status, body, mode): mode "json" sends the
    body; "garbage" sends a line that is no HTTP status; "short" promises 100 bytes and sends 8."""

    def do_GET(self):
        status, body, mode = self.server.routes.get(self.path, (404, b"", "json"))
        if mode == "garbage":
            self.wfile.write(b"NOT AN HTTP STATUS LINE\r\n")
        elif mode == "short":
            self.send_response(200)
            self.send_header("Content-Length", "100")
            self.end_headers()
            self.wfile.write(b'{"state"')
        else:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def log_message(self, *args):
        pass  # the output a case reads is the probe's, not the stub's


def json_route(status, value):
    return (status, json.dumps(value).encode("utf-8"), "json")


def stub_github(test, routes):
    """Start the stub on 127.0.0.1 with `routes`. Returns its base URL; the server stops when the case ends."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), StubGitHub)
    server.routes = routes
    test.addCleanup(server.server_close)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    test.addCleanup(server.shutdown)
    return "http://127.0.0.1:%d" % server.server_address[1]


class Facts(unittest.TestCase):
    """Each claim of a record's Facts line is checked against its live value. A false, unreadable, malformed or misplaced
    Facts line is named at its file and line. A record with no Facts line, or prose alone, is never checked."""

    def assert_gap(self, repo, fixture, where, claim=None, live=None):
        """The probe exits 1 and names the item at `where`, with `claim` and `live` in that item when they are given."""
        code, out, err = run_facts(repo.root, fixture)
        item = item_for(out, where)
        self.assertIsNotNone(item, "the Facts line at %s is not named: %s%s" % (where, out, err))
        if claim is not None:
            self.assertIn(claim, item, "the item at %s does not name the claim: %s" % (where, item))
        if live is not None:
            self.assertIn(live, item, "the item at %s does not name the live value: %s" % (where, item))
        self.assertEqual(code, 1, "the gap at %s exits with the wrong code: %s%s" % (where, out, err))
        return out

    def assert_unknown(self, repo, fixture=None, env=None):
        """The probe exits 2 and says unknown. An unreadable fact is never a pass."""
        code, out, err = run_facts(repo.root, fixture, env)
        self.assertTrue(head(out).startswith("facts: unknown"), "the unreadable fact is not named unknown: %s%s" % (out, err))
        self.assertEqual(code, 2, "an unknown group exits with the wrong code: %s%s" % (out, err))

    def assert_clear(self, repo, fixture=None):
        """The probe reads the records and clears them: in shape, exit 0."""
        code, out, err = run_facts(repo.root, fixture)
        self.assertTrue(head(out).startswith("facts: in shape"), "the records are refused or not read: %s%s" % (out, err))
        self.assertEqual(code, 0, "the verdict is in shape but the exit is not 0: %s%s" % (out, err))
        return out

    def test_harness_control_an_existing_group_is_green_on_this_checkout(self):  # green control: lanecap, no facts involved
        repo = Repo(self)
        repo.write("README.md")
        done = subprocess.run([sys.executable, PROBES, "lanecap", repo.root], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, "the existing lanecap group does not run green: %s%s" % (done.stdout, done.stderr))

    def test_a_pr_claim_open_while_the_pr_is_merged_is_a_gap_naming_file_line_claim_and_live_value(self):
        text = decision("Target, not live. The mover is open pull request 2793.", facts="pr 2793 open")
        repo = facts_repo(self, {"stable-branch": text})
        self.assert_gap(repo, facts_fixture(self, {"pr:2793": "merged"}), facts_lines("stable-branch", text)[0],
                        claim="pr 2793 open", live="merged")

    def test_a_ref_claim_absent_while_the_branch_is_present_is_a_gap(self):
        text = decision("Target, not live. No `stable` branch is on origin yet.", facts="ref stable absent")
        repo = facts_repo(self, {"stable-branch": text})
        self.assert_gap(repo, facts_fixture(self, {"ref:stable": "present"}), facts_lines("stable-branch", text)[0],
                        claim="ref stable absent", live="present")

    def test_claims_that_are_all_true_are_in_shape(self):
        text = decision("Target, not live.", facts="pr 2793 merged; ref stable present")
        repo = facts_repo(self, {"stable-branch": text})
        self.assert_clear(repo, facts_fixture(self, {"pr:2793": "merged", "ref:stable": "present"}))

    def test_a_fact_the_fixture_lacks_is_unknown_never_0(self):
        text = decision("Target, not live.", facts="pr 2793 merged")
        self.assert_unknown(facts_repo(self, {"stable-branch": text}), facts_fixture(self, {}))

    def test_a_fact_the_fixture_holds_as_null_is_unknown_never_0(self):
        text = decision("Target, not live.", facts="pr 2793 merged")
        self.assert_unknown(facts_repo(self, {"stable-branch": text}), facts_fixture(self, {"pr:2793": None}))

    def test_a_fact_source_that_cannot_be_read_is_unknown_never_0(self):
        text = decision("Target, not live.", facts="pr 2793 merged")
        missing = os.path.join(RUN_FOLDER, "no-such-facts.json")
        self.assert_unknown(facts_repo(self, {"stable-branch": text}), missing)

    def test_no_fixture_and_no_token_is_unknown_without_a_network_call(self):
        text = decision("Target, not live.", facts="pr 2793 merged")
        gh_config = os.path.join(RUN_FOLDER, "no-gh-config")  # an empty gh config: no stored token to read
        os.makedirs(gh_config, exist_ok=True)
        env = {"GH_CONFIG_DIR": gh_config, "HTTPS_PROXY": FACTS_DEAD_PROXY, "https_proxy": FACTS_DEAD_PROXY,
               "HTTP_PROXY": FACTS_DEAD_PROXY, "http_proxy": FACTS_DEAD_PROXY}
        self.assert_unknown(facts_repo(self, {"stable-branch": text}), None, env)

    def test_a_prose_only_state_with_no_facts_line_is_never_checked(self):
        prose = "Target, not live. The mover is open pull request 2793."
        twin = decision(prose, facts="pr 2793 open")  # scope first: a record with a false Facts line is read
        repo = facts_repo(self, {"mover-twin": twin, "mover-prose": decision(prose)})
        code, out, err = run_facts(repo.root, facts_fixture(self, {"pr:2793": "merged"}))
        self.assertIsNotNone(item_for(out, facts_lines("mover-twin", twin)[0]),
                             "the record with a Facts line is not read, so the case proves nothing: %s%s" % (out, err))
        self.assertNotIn("mover-prose.md", out, "a record with no Facts line is checked: %s" % out)
        self.assertEqual(code, 1, "the false twin should exit 1: %s%s" % (out, err))

    def test_a_prose_only_state_alone_is_in_shape(self):
        text = decision("Target, not live. The mover is open pull request 2793.")
        self.assert_clear(facts_repo(self, {"mover-prose": text}), facts_fixture(self, {"pr:2793": "merged"}))

    def test_past_tense_or_conditional_state_prose_with_a_true_facts_line_is_in_shape(self):
        prose = "Target, not live. The mover was open pull request 2793 until it merged; the stable branch would follow it."
        fixture = facts_fixture(self, {"pr:2793": "merged"})
        scope = decision(prose, facts="pr 2793 open")  # scope first: the Facts line is read, so a false one is a gap
        self.assert_gap(facts_repo(self, {"mover": scope}), fixture, facts_lines("mover", scope)[0], claim="pr 2793 open")
        self.assert_clear(facts_repo(self, {"mover": decision(prose, facts="pr 2793 merged")}), fixture)

    def assert_malformed(self, claim):
        text = decision("Target, not live.", facts=claim)
        repo = facts_repo(self, {"mover": text})
        self.assert_gap(repo, facts_fixture(self, {"pr:12": "open", "ref:stable": "present"}), facts_lines("mover", text)[0],
                        claim=claim)

    def test_a_pr_number_that_is_not_a_number_is_a_gap(self):
        self.assert_malformed("pr abc open")

    def test_a_ref_state_other_than_present_or_absent_is_a_gap(self):
        self.assert_malformed("ref stable maybe")

    def test_a_pr_state_other_than_open_or_merged_is_a_gap(self):
        self.assert_malformed("pr 12 closed")

    def test_a_facts_line_with_a_line_between_it_and_state_is_a_gap(self):
        text = "# Fixture decision\n\nState: Target, not live.\nA sentence between the two lines.\nFacts: pr 2793 merged\n"
        repo = facts_repo(self, {"mover": text})
        self.assert_gap(repo, facts_fixture(self, {"pr:2793": "merged"}), facts_lines("mover", text)[0])

    def test_a_facts_line_above_its_state_line_is_a_gap(self):
        text = "# Fixture decision\n\nFacts: pr 2793 merged\nState: Target, not live.\n"
        repo = facts_repo(self, {"mover": text})
        self.assert_gap(repo, facts_fixture(self, {"pr:2793": "merged"}), facts_lines("mover", text)[0])

    def test_a_second_facts_line_is_a_gap_at_that_line(self):
        text = decision("Target, not live.", facts="pr 2793 merged") + "Facts: pr 2793 merged\n"
        repo = facts_repo(self, {"mover": text})
        self.assert_gap(repo, facts_fixture(self, {"pr:2793": "merged"}), facts_lines("mover", text)[1])

    def test_a_facts_line_with_no_state_line_is_a_gap(self):
        text = "# Fixture decision\n\nFacts: pr 2793 merged\n"
        repo = facts_repo(self, {"mover": text})
        self.assert_gap(repo, facts_fixture(self, {"pr:2793": "merged"}), facts_lines("mover", text)[0])

    def test_pre_fix_stable_branch_record_with_its_facts_line_is_red(self):
        text = with_facts(PRE_FIX_STABLE_BRANCH, "pr 2793 open; ref stable absent")
        repo = facts_repo(self, {"stable-branch": text})
        fixture = facts_fixture(self, {"pr:2793": "merged", "pr:2819": "merged", "ref:stable": "present"})
        where = facts_lines("stable-branch", text)[0]
        out = self.assert_gap(repo, fixture, where, claim="pr 2793 open", live="merged")
        self.assertTrue(any("ref stable absent" in line and "present" in line for line in items_at(out, where)),
                        "the ref claim is not named with its live value: %s" % out)

    def test_pre_fix_fallback_warn_record_with_its_facts_line_is_red(self):
        text = with_facts(PRE_FIX_FALLBACK_WARN, "pr 2819 open; pr 2793 open")
        repo = facts_repo(self, {"stable-fallback-warn": text})
        fixture = facts_fixture(self, {"pr:2793": "merged", "pr:2819": "merged", "ref:stable": "present"})
        where = facts_lines("stable-fallback-warn", text)[0]
        out = self.assert_gap(repo, fixture, where, claim="pr 2819 open", live="merged")
        self.assertTrue(any("pr 2793 open" in line and "merged" in line for line in items_at(out, where)),
                        "the pr 2793 claim is not named with its live value: %s" % out)

    def test_a_count_claim_is_a_gap_and_the_true_claim_beside_it_is_not_named(self):
        text = decision("Target, not live.", facts="pr 2793 merged; 211 commits behind main")
        repo = facts_repo(self, {"mover": text})
        out = self.assert_gap(repo, facts_fixture(self, {"pr:2793": "merged"}), facts_lines("mover", text)[0],
                              claim="211 commits behind main")
        self.assertFalse(any("pr 2793 merged" in line for line in out.splitlines()[1:]),
                         "the true claim is named as a gap: %s" % out)

    def assert_near_miss_is_a_gap(self, line):
        """A line that reads like a Facts line, directly under a State line, is a gap at its own line, even when its claim is
        true: the fixture holds pr 1 open, so only the near miss can refuse the record."""
        text = "# Fixture decision\n\n## The ruling\n\nFixture ruling text.\n\nState: Target, not live.\n%s\n" % line
        number = text.splitlines().index(line) + 1
        where = "%s/mover.md:%d" % (kind_path("decisions"), number)
        self.assert_gap(facts_repo(self, {"mover": text}), facts_fixture(self, {"pr:1": "open"}), where)

    def test_a_bold_facts_label_under_state_is_a_gap(self):
        self.assert_near_miss_is_a_gap("**Facts:** pr 1 open")

    def test_an_indented_facts_label_under_state_is_a_gap(self):
        self.assert_near_miss_is_a_gap("  Facts: pr 1 open")

    def test_a_lowercase_facts_label_under_state_is_a_gap(self):
        self.assert_near_miss_is_a_gap("facts: pr 1 open")

    def test_a_fenced_state_and_facts_pair_is_not_read_as_a_claim(self):
        text = "\n".join(["# Fixture decision", "", "## The ruling", "", "A worked example follows.", "", "```",
                         "State: target, not live.", "Facts: pr 2793 open", "```", ""])
        self.assert_clear(facts_repo(self, {"example": text}), facts_fixture(self, {"pr:2793": "merged"}))

    def test_a_fenced_facts_line_beside_a_real_one_is_not_a_second_line(self):
        text = "\n".join(["# Fixture decision", "", "## The ruling", "", "A worked example follows.", "",
                         "State: Target, not live.", "Facts: pr 2793 merged", "", "```", "Facts: pr 1 open", "```", ""])
        self.assert_clear(facts_repo(self, {"mover": text}), facts_fixture(self, {"pr:2793": "merged", "pr:1": "open"}))

    def test_a_dash_list_facts_label_under_state_is_a_gap(self):
        self.assert_near_miss_is_a_gap("- Facts: pr 1 open")

    def test_a_bold_dash_list_facts_label_under_state_is_a_gap(self):
        self.assert_near_miss_is_a_gap("- **Facts:** pr 1 open")

    def test_a_quoted_facts_label_under_state_is_a_gap(self):
        self.assert_near_miss_is_a_gap("> Facts: pr 1 open")

    def test_a_singular_fact_label_under_state_is_a_gap(self):
        self.assert_near_miss_is_a_gap("Fact: pr 1 open")

    def test_a_full_width_colon_facts_label_under_state_is_a_gap(self):
        self.assert_near_miss_is_a_gap("Facts： pr 1 open")

    def assert_line_after_facts_is_a_gap(self, following):
        """The line after a Facts line must be blank or the end of the file. A line that is not blank is a gap naming it, and
        its item says so in the word "blank": a claim cut off by a hard wrap is not a whole line."""
        text = ("# Fixture decision\n\n## The ruling\n\nFixture ruling text.\n\nState: Target, not live.\n"
                "Facts: pr 1 merged\n%s\n" % following)
        where = "%s/mover.md:%d" % (kind_path("decisions"), len(text.splitlines()))  # the following line is the last one
        repo = facts_repo(self, {"mover": text})
        code, out, err = run_facts(repo.root, facts_fixture(self, {"pr:1": "merged", "pr:2": "merged"}))
        item = item_for(out, where)
        self.assertIsNotNone(item, "the line after the Facts line at %s is not named: %s%s" % (where, out, err))
        self.assertIn("blank", item, "the item does not say the line after the Facts line must be blank: %s" % item)
        self.assertEqual(code, 1, "the gap exits with the wrong code: %s%s" % (out, err))

    def test_a_state_line_right_after_a_facts_line_is_a_gap(self):
        self.assert_line_after_facts_is_a_gap("State: x")

    def test_a_facts_line_right_after_a_facts_line_is_a_gap(self):
        self.assert_line_after_facts_is_a_gap("Facts: pr 1 merged")

    def test_a_hard_wrapped_facts_line_does_not_pass_with_its_second_line_unread(self):
        self.assert_line_after_facts_is_a_gap("pr 2 merged")

    def test_a_trailing_semicolon_is_a_gap_that_names_the_empty_claim(self):
        text = decision("Target, not live.", facts="pr 1 merged;")
        repo = facts_repo(self, {"mover": text})
        where = facts_lines("mover", text)[0]
        code, out, err = run_facts(repo.root, facts_fixture(self, {"pr:1": "merged"}))
        item = item_for(out, where)
        self.assertIsNotNone(item, "the trailing semicolon at %s is not named: %s%s" % (where, out, err))
        self.assertIn("empty", item, "the item does not name the empty claim in words: %s" % item)
        self.assertEqual(code, 1, "the gap exits with the wrong code: %s%s" % (out, err))

    def test_a_true_facts_line_then_a_blank_line_and_a_bullet_list_is_in_shape(self):  # green control
        text = ("# Fixture decision\n\n## The ruling\n\nFixture ruling text.\n\nState: Target, not live.\n"
                "Facts: pr 1 merged\n\n- first bullet\n- second bullet\n")
        self.assert_clear(facts_repo(self, {"mover": text}), facts_fixture(self, {"pr:1": "merged"}))

    def test_the_checkouts_own_decision_records_hold_no_claims_and_are_in_shape(self):  # green control: the real records
        code, out, err = run_facts(os.path.dirname(HERE), facts_fixture(self, {}))
        self.assertTrue(head(out).startswith("facts: in shape"), "the real decision records are refused or not read: %s%s" % (out, err))
        self.assertEqual(code, 0, "the real decision records exit with the wrong code: %s%s" % (out, err))

    def test_no_decision_record_is_in_shape(self):  # empty state
        repo = Repo(self)
        repo.write("README.md")
        self.assert_clear(repo, facts_fixture(self, {}))

    def test_full_size_folder_names_only_its_one_false_claim(self):  # full size: 240 records, more than the 232 here
        texts, values = {}, {}
        for number in range(240):
            pr = 1000 + number
            claim = "pr %d open" % pr if number == 239 else "pr %d merged" % pr  # the false one is the last record
            texts["record-%03d" % number] = decision("Target, not live.", facts=claim)
            values["pr:%d" % pr] = "merged"
        repo = facts_repo(self, texts)
        where = facts_lines("record-239", texts["record-239"])[0]
        code, out, err = run_facts(repo.root, facts_fixture(self, values))
        self.assertIsNotNone(item_for(out, where), "the last record is not read: %s%s" % (out, err))
        gaps = [line for line in out.splitlines()[1:] if kind_path("decisions") + "/" in line]
        self.assertEqual(len(gaps), 1, "the folder names %d items, not its one false claim: %s" % (len(gaps), out))
        self.assertEqual(code, 1, "the gap exits with the wrong code: %s%s" % (out, err))


def github_reads_to_stub(test, routes=None, hang=False, asked=None):
    """A patch that sends the probe's GitHub reads to a stub with `routes` and refuses any other URL. `hang`: every read
    times out. `asked`, when given, collects each URL the probe read."""
    base = stub_github(test, routes or {})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # no proxy: the stub is local

    def stubbed(request, timeout=None, **_):
        url = request.full_url
        if asked is not None:
            asked.append(url)
        if not url.startswith(GITHUB_API):
            raise urllib.error.URLError("the facts cases reach the stub only, not %s" % url)
        if hang:
            raise socket.timeout("timed out")
        fetch = urllib.request.Request(base + url[len(GITHUB_API):], headers=dict(request.header_items()))
        return opener.open(fetch, timeout=timeout)

    return mock.patch.object(urllib.request, "urlopen", stubbed)


class FactsLive(unittest.TestCase):
    """The live path of the facts group. Its GitHub reads go to a stub server, and any other URL is refused, so no case
    reaches the network. An absent ref is trusted only when the repo itself reads; a status other than 200 or 404, a
    timeout and a broken response are unknown, never a pass or a gap."""

    def live(self, repo, routes=None, hang=False):
        """(exit code, stdout) of the facts group on `repo`, run in this process. `hang`: every read times out."""
        env = {"GITHUB_TOKEN": "test-token", "FACTS_REPO": FACTS_LIVE_REPO}
        probes = load_probes()
        out = io.StringIO()
        with mock.patch.dict(os.environ, env), github_reads_to_stub(self, routes, hang):
            for key in (FACTS_FIXTURE, "GH_TOKEN", "GITHUB_REPOSITORY"):
                os.environ.pop(key, None)
            try:
                with contextlib.redirect_stdout(out):
                    code = probes.main(["facts", repo.root])
            except Exception as err:  # a traceback is a red: the group must end as an unknown exit 2
                self.fail("the probe raised %s, not an unknown exit: %s" % (type(err).__name__, err))
        return code, out.getvalue()

    def record(self, claim):
        """A child with one record whose Facts line holds `claim`, and that line's `file:line`."""
        text = decision("Target, not live.", facts=claim)
        return facts_repo(self, {"stable-branch": text}), facts_lines("stable-branch", text)[0]

    def assert_unknown(self, repo, routes, hang=False):
        code, out = self.live(repo, routes, hang)
        self.assertTrue(head(out).startswith("facts: unknown"), "the unreadable fact is not named unknown: %s" % out)
        self.assertEqual(code, 2, "an unknown group exits with the wrong code: %s" % out)

    def test_a_ref_404_with_the_repo_unreadable_is_unknown_not_absent(self):
        repo, _ = self.record("ref stable absent")
        self.assert_unknown(repo, {REF_STABLE_PATH: json_route(404, {}), REPO_PATH: json_route(404, {})})

    def test_a_ref_present_claim_with_the_repo_unreadable_is_unknown(self):
        repo, _ = self.record("ref stable present")
        self.assert_unknown(repo, {REF_STABLE_PATH: json_route(404, {}), REPO_PATH: json_route(404, {})})

    def test_a_ref_404_with_the_repo_readable_passes_an_absent_claim(self):  # green control
        repo, _ = self.record("ref stable absent")
        code, out = self.live(repo, {REF_STABLE_PATH: json_route(404, {}), REPO_PATH: json_route(200, {"name": "repo"})})
        self.assertTrue(head(out).startswith("facts: in shape"), "the absent ref is refused: %s" % out)
        self.assertEqual(code, 0, "the in-shape verdict exits %d: %s" % (code, out))

    def test_a_ref_404_with_the_repo_readable_names_a_present_claim_as_absent(self):  # green control
        repo, where = self.record("ref stable present")
        code, out = self.live(repo, {REF_STABLE_PATH: json_route(404, {}), REPO_PATH: json_route(200, {"name": "repo"})})
        item = item_for(out, where)
        self.assertIsNotNone(item, "the present claim at %s is not named: %s" % (where, out))
        self.assertIn("absent", item, "the item does not name the live value absent: %s" % item)
        self.assertEqual(code, 1, "the gap exits with the wrong code: %s" % out)

    def test_a_403_on_the_ref_is_unknown(self):  # green control
        repo, _ = self.record("ref stable absent")
        self.assert_unknown(repo, {REF_STABLE_PATH: json_route(403, {"message": "Forbidden"})})

    def test_a_closed_unmerged_pr_is_a_gap_for_an_open_claim(self):  # green control
        repo, where = self.record("pr 12 open")
        code, out = self.live(repo, {PULL_PATH + "12": json_route(200, {"state": "closed", "merged": False})})
        item = item_for(out, where)
        self.assertIsNotNone(item, "the open claim at %s is not named: %s" % (where, out))
        self.assertIn("closed", item, "the item does not name the live value closed: %s" % item)
        self.assertEqual(code, 1, "the gap exits with the wrong code: %s" % out)

    def test_a_closed_unmerged_pr_is_a_gap_for_a_merged_claim(self):  # green control
        repo, where = self.record("pr 12 merged")
        code, out = self.live(repo, {PULL_PATH + "12": json_route(200, {"state": "closed", "merged": False})})
        item = item_for(out, where)
        self.assertIsNotNone(item, "the merged claim at %s is not named: %s" % (where, out))
        self.assertIn("closed", item, "the item does not name the live value closed: %s" % item)
        self.assertEqual(code, 1, "the gap exits with the wrong code: %s" % out)

    def test_a_merged_pr_passes_its_merged_claim(self):  # green control
        repo, _ = self.record("pr 12 merged")
        code, out = self.live(repo, {PULL_PATH + "12": json_route(200, {"state": "closed", "merged": True})})
        self.assertTrue(head(out).startswith("facts: in shape"), "the merged claim is refused: %s" % out)
        self.assertEqual(code, 0, "the in-shape verdict exits %d: %s" % (code, out))

    def test_a_timeout_on_the_live_read_is_unknown(self):  # green control: the timeout is raised, not waited for
        repo, _ = self.record("pr 12 merged")
        self.assert_unknown(repo, {}, hang=True)

    def test_a_bad_status_line_from_github_is_unknown_not_a_traceback(self):
        repo, _ = self.record("ref stable absent")
        self.assert_unknown(repo, {REF_STABLE_PATH: (200, b"", "garbage")})

    def test_an_incomplete_body_from_github_is_unknown_not_a_traceback(self):
        repo, _ = self.record("ref stable absent")
        self.assert_unknown(repo, {REF_STABLE_PATH: (200, b"", "short")})


class ScreenSuffixesOneHome(unittest.TestCase):
    """SCREEN_SUFFIXES has one home, lint/ui_suffixes.py beside UI_SUFFIXES. compliance_probes reads that constant; it builds no copy of its own."""
    def test_the_screen_suffixes_are_held_in_ui_suffixes(self):
        import ui_suffixes
        home = getattr(ui_suffixes, "SCREEN_SUFFIXES", None)
        self.assertIsNotNone(home, "lint/ui_suffixes.py does not hold SCREEN_SUFFIXES, so the screen suffixes have no home beside UI_SUFFIXES")
        self.assertEqual(home, set(ui_suffixes.UI_SUFFIXES) | {".swift", ".astro", ".svelte"}, "the screen suffixes in ui_suffixes.py are not the copy suffixes plus the three screen-only ones")

    def test_compliance_probes_reads_the_one_home(self):
        import ui_suffixes
        import compliance_probes
        home = getattr(ui_suffixes, "SCREEN_SUFFIXES", None)
        self.assertIsNotNone(home, "lint/ui_suffixes.py does not hold SCREEN_SUFFIXES, so compliance_probes has no home to read")
        self.assertIs(compliance_probes.SCREEN_SUFFIXES, home, "compliance_probes builds its own SCREEN_SUFFIXES instead of reading lint/ui_suffixes.py")


class PrBodyHash(unittest.TestCase):
    """.github/scripts/pr_body_sha.py prints `body-sha256:<hex>` for the PR description the records step reads: the SHA-256 of the
    description's UTF-8 bytes, a null description as the empty string, and `unread` when no description can be read. The merge tool
    compares that hash with the description it holds, so the bytes must reach the hash with no change."""

    SCRIPT = os.path.join(CHECKOUT, ".github", "scripts", "pr_body_sha.py")
    LINE = re.compile(r"body-sha256:[0-9a-f]{64}\n")  # one line of lowercase hex; print into a StringIO writes \n on every platform
    NORMAL_BODY = "Fixes the é case.\n"  # a non-ASCII character, so the encoding is part of the claim
    NORMAL_SHA = "8a173e9dbf1f4a441befa9dcaa057c13435579e7ca1a48b0d67f618b2619b64d"
    CRLF_BODY = "first line\r\nsecond line\r\n"
    CRLF_SHA = "a6ad0f6d0647ff79b6c9fbce44e1f9955b395b563f661705a691949bf6e0a75e"
    NULL_SHA = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"  # SHA-256 of the empty string
    FULL_BODY = "0123456789abcdef" * 4096  # 65536 characters, GitHub's cap on a description
    FULL_SHA = "d8b2af1c85cdb4588e978aed5875e12cbfd20f68009823cf914b40cf41d8e4ce"

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("pr_body_sha_under_test", cls.SCRIPT)
        cls.script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.script)

    def event_file(self, body):
        """A GITHUB_EVENT_PATH file whose pull_request.body is `body`; None writes a null body. It is made in this run's folder."""
        folder = tempfile.mkdtemp(prefix="pr-body-sha-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "event.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"pull_request": {"body": body}}, handle)
        return path

    @contextlib.contextmanager
    def reader_env(self, pr_body=None, event=None):
        """The reader's inputs for one case: PR_BODY when `pr_body` is given, the event file when `event` is. Both variables are
        removed first, so a PR_BODY or event file of the caller's environment is never read."""
        with mock.patch.dict(os.environ):
            os.environ.pop("PR_BODY", None)
            os.environ.pop("GITHUB_EVENT_PATH", None)
            if pr_body is not None:
                os.environ["PR_BODY"] = pr_body
            if event is not None:
                os.environ["GITHUB_EVENT_PATH"] = event
            yield

    def printed(self, **inputs):
        """(exit code, stdout) of the script's main() run with the reader's inputs as `inputs` says."""
        with self.reader_env(**inputs):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = self.script.main()
        return code, out.getvalue()

    def test_a_normal_body_prints_the_sha256_of_its_utf8_bytes(self):
        code, out = self.printed(pr_body=self.NORMAL_BODY)
        self.assertEqual((code, out.strip()), (0, "body-sha256:" + self.NORMAL_SHA),
                         "the printed hash is not the SHA-256 of the description's UTF-8 bytes: %r" % out)

    def test_a_null_body_hashes_as_the_empty_string(self):
        code, out = self.printed(event=self.event_file(None))
        self.assertEqual((code, out.strip()), (0, "body-sha256:" + self.NULL_SHA),
                         "a null description did not hash as the empty string: %r" % out)

    def test_a_crlf_body_hashes_its_bytes_with_the_newlines_kept(self):
        with self.reader_env(pr_body=self.CRLF_BODY):
            self.assertIn("\r\n", self.script.compliance_probes.pr_body(),
                          "the reader dropped the CRLF pairs, so a failure here would name the reader, not the script")
        code, out = self.printed(pr_body=self.CRLF_BODY)
        self.assertEqual((code, out.strip()), (0, "body-sha256:" + self.CRLF_SHA),
                         "the printed hash is not the SHA-256 of the CRLF bytes, so the newlines were changed: %r" % out)

    def test_an_unreadable_body_prints_unread(self):
        with mock.patch.object(self.script.compliance_probes, "pr_body", return_value=None):
            code, out = self.printed()
        self.assertEqual((code, out.strip()), (0, "body-sha256:unread"), "an unreadable description did not print unread: %r" % out)

    def test_the_printed_output_is_exactly_one_body_sha256_line_of_64_lowercase_hex(self):
        code, out = self.printed(pr_body="abc\n")
        self.assertEqual(code, 0, "the script exited %d" % code)
        self.assertIsNotNone(self.LINE.fullmatch(out), "the output is not exactly one body-sha256 line of 64 lowercase hex digits: %r" % out)

    def test_a_full_size_body_hashes_every_byte(self):
        path = self.event_file(self.FULL_BODY)
        with self.reader_env(event=path):
            self.assertEqual(len(self.script.compliance_probes.pr_body()), len(self.FULL_BODY),
                             "the reader did not return the whole description, so a failure here would name the reader")
        code, out = self.printed(event=path)
        self.assertEqual((code, out.strip()), (0, "body-sha256:" + self.FULL_SHA),
                         "the printed hash does not cover the whole 65536-character description: %r" % out[:80])


class TestPick(unittest.TestCase):
    """The test-pick group: it runs the real skills/ci-hygiene/pick_check.py on the child and grades the report. The child's
    origin name picks the claude_settings profile, so pick_check runs the child's own fake hooks/mutate_guard.py as
    `select`. A case that stubs pick_check or its run does so only for a report a child cannot produce on demand."""

    TESTS = ["t/test_%s.py" % letter for letter in "abcd"]
    # An int in the map is the exit code of the select of that path.
    SELECT = ("import sys\n"
              "PICKS = %r\n"
              "WHOLE_TREE_SUITES = []\n"
              "RECORD_FREE_SUITES = []\n"
              "def queue_pick(changes, root):\n"
              "    return sorted({test for status, path in changes for test in PICKS.get(path, [])})\n"
              "if __name__ == '__main__':\n"
              "    answer = PICKS.get(sys.argv[-1], [])\n"
              "    if isinstance(answer, int):\n"
              "        sys.exit(answer)\n"
              "    print('\\n'.join(answer))\n")

    def child(self, picks, *changes, origin="claude-settings"):
        """A child whose first change holds TESTS and the select (it skips no test), then one commit for each of
        `changes`, a list of paths. origin's default branch is the last commit."""
        repo = Repo(self)
        repo.git("symbolic-ref", "HEAD", "refs/heads/main")
        repo.git("remote", "add", "origin", "https://example.invalid/o/%s.git" % origin)
        for path in self.TESTS:
            repo.write(path)
        repo.write("hooks/mutate_guard.py", self.SELECT % dict(picks, **{"hooks/mutate_guard.py": self.TESTS[:1]})).commit()
        for number, paths in enumerate(changes):
            for path in paths:
                repo.write(path, "# %d\n" % number)
            repo.commit()
        repo.git("update-ref", "refs/remotes/origin/main", "main")
        return repo.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

    def graded(self, repo, code, head_line):
        """The item lines of the probe's output, less the whole-tree line, which every claude_settings report holds."""
        got, out, err = repo.probe("test-pick")
        self.assertEqual((got, head(out)), (code, head_line), out + err)
        return [line for line in out.splitlines()[1:] if not line.startswith("  whole-tree: ")]

    def replayed(self, failed, ran_all=False):
        """A child in shape with one stored red run (number 7) of src/one.py, whose pick is TESTS[0]."""
        repo = self.child({"src/one.py": self.TESTS[:1]}, ["src/one.py"])
        repo.write("skills/ci-hygiene/red_runs/7.json", json.dumps(
            {"profile": "claude_settings", "run": 7, "event": "merge_group", "ran_all": ran_all,
             "changes": [["M", "src/one.py"]], "failed": [failed]}))
        return repo

    def test_a_pick_miss_is_a_gap(self):
        for ran_all in (False, True):
            with self.subTest(ran_all=ran_all):
                self.assertIn("  pick-miss: gap - 7: t/test_b.py; total: 1 (pick_check.py)",
                              self.graded(self.replayed(self.TESTS[1], ran_all=ran_all), 1,
                                          "test-pick: out - skip-any: 1 of 2 (pick_check.py)"))

    def test_a_stale_case_is_unknown(self):
        code, out = self.replayed("t/test_gone.py").run("test-pick")
        self.assertEqual(code, 2, out)
        self.assertTrue(head(out).startswith("test-pick: unknown - "), out)
        self.assertIn("stale-case", out)

    def unknown(self, out, code, *named):
        self.assertEqual(code, 2, out)
        self.assertTrue(head(out).startswith("test-pick: unknown - "), out)
        for word in named:
            self.assertIn(word, head(out))
        self.assertEqual(len(out.splitlines()), 1, out)

    def test_a_listed_test_that_is_missing_is_out(self):
        repo = self.child({"src/one.py": [self.TESTS[0], "t/test_gone.py"]}, ["src/one.py"])
        self.assertEqual(self.graded(repo, 1, "test-pick: out - skip-any: 1 of 2 (pick_check.py)"),
                         ["  missing-test: gap - src/one.py: t/test_gone.py; total: 1 (pick_check.py)"])

    def test_a_path_with_no_rule_is_out(self):
        repo = self.child({}, ["src/bare.py"])
        self.assertEqual(self.graded(repo, 1, "test-pick: out - skip-any: 0 of 2 (pick_check.py)"),
                         ["  no-rule: gap - src/bare.py; total: 1 (pick_check.py)"])

    def test_a_child_whose_only_uncovered_path_is_checked_elsewhere_is_in_shape(self):
        repo = self.child({"src/one.py": self.TESTS[:1]}, ["src/one.py"], [".claude/layout-extras.json"])
        code, out = repo.run("test-pick")
        self.assertEqual((code, head(out)), (0, "test-pick: in shape - skip-any: 1 of 3 (pick_check.py)"), out)
        items = [line for line in out.splitlines()[1:] if load_probes().ITEM_LINE.match(line)]
        self.assertEqual(items, [], "a path that a shared check reads made a graded line")

    def test_a_shared_file_is_partial(self):
        repo = self.child({"src/hub.py": self.TESTS[:3]}, ["src/hub.py"])
        self.assertEqual(self.graded(repo, 1, "test-pick: partial - skip-any: 1 of 2 (pick_check.py)"),
                         ["  shared: partial - src/hub.py 3/4; total: 1 (pick_check.py)"])

    def test_no_change_that_skips_a_test_is_partial(self):
        repo = self.child({"src/one.py": self.TESTS[:2], "src/two.py": self.TESTS[2:]}, ["src/one.py", "src/two.py"])
        self.assertEqual(self.graded(repo, 1, "test-pick: partial - skip-any: 0 of 2 (pick_check.py)"), [])

    def test_in_shape_shows_the_whole_tree_suites_and_does_not_grade_them(self):
        repo = self.child({"src/one.py": self.TESTS[:1]}, ["src/one.py"])
        code, out = repo.run("test-pick")
        self.assertEqual((code, head(out)), (0, "test-pick: in shape - skip-any: 1 of 2 (pick_check.py)"), out)
        items = out.splitlines()[1:]
        self.assertEqual(len(items), 1, out)
        self.assertTrue(items[0].startswith("  whole-tree: "), out)
        self.assertIsNone(load_probes().ITEM_LINE.match(items[0]), "a whole-tree line holds no grade: " + items[0])

    def test_a_missing_test_beside_a_failed_select_is_out_and_the_scorecard_keeps_each_line(self):
        repo = self.child({"src/one.py": [self.TESTS[0], "t/test_gone.py"], "src/bad.py": 37, "src/hub.py": self.TESTS[:3]},
                          ["src/one.py", "src/bad.py", "src/hub.py"])
        code, out = repo.run("test-pick")
        self.assertEqual((code, head(out)), (1, "test-pick: out - no score (pick_check.py)"), out)
        self.assertIn("\n  missing-test: gap - src/one.py: t/test_gone.py; total: 1 (pick_check.py)\n", out)
        self.assertIn("\n  select-failed: unknown - src/bad.py exited 37: ", out)
        _, body = Scorecard.run_card(self, Repo(self), out)  # the scorecard step, from its one home
        for row in ("| test-pick | out |", "| test-pick: missing-test | gap |", "| test-pick: select-failed | unknown |",
                    "| test-pick: shared | partial |", "| test-pick: whole-tree | finding |"):
            self.assertIn(row, body)
        self.assertNotIn("## Notes", body)

    def test_a_repo_with_no_profile_is_unknown(self):
        code, out = self.child({}, origin="nobody-home").run("test-pick")
        self.unknown(out, code, "exited 2: ERROR no profile named nobody_home")

    def test_a_failed_select_is_unknown(self):
        code, out = self.child({"src/one.py": 37}, ["src/one.py"]).run("test-pick")
        self.unknown(out, code, "exited 1: select-failed: src/one.py exited 37")

    def stubbed(self, script=None, run=None):
        """(exit code, stdout) of the group, in this process, with pick_check.py or its run replaced."""
        repo = Repo(self)
        probes = load_probes()
        out = io.StringIO()
        if script is not None:
            repo.write("stub.py", script)
            swap = mock.patch.object(probes, "PICK_CHECK", os.path.join(repo.root, "stub.py"))
        else:
            swap = mock.patch.object(probes._nowindow, "run_until_hang", return_value=run)
        with swap, contextlib.redirect_stdout(out):
            code = probes.main(["test-pick", repo.root])
        return code, out.getvalue()

    def test_a_crash_that_exits_1_with_no_report_is_unknown(self):
        code, out = self.stubbed("raise RuntimeError('boom')\n")
        self.unknown(out, code, "exited 1: no report")

    def test_an_exit_0_with_no_report_is_unknown(self):
        code, out = self.stubbed("pass\n")
        self.unknown(out, code, "exited 0: no report")

    def test_a_hang_is_unknown(self):
        code, out = self.stubbed(run=(1, "changes: 2\nskip-any: 1 of 2\n", "hung"))
        self.unknown(out, code, "pick_check.py hung")

    def test_a_profile_with_no_whole_tree_list_shows_no_item(self):
        code, out = self.stubbed("print('changes: 2\\nskip-any: 1 of 2\\nwhole-tree: none known for this profile')\n")
        self.assertEqual((code, out), (0, "test-pick: in shape - skip-any: 1 of 2 (pick_check.py)\n"))

    def test_an_unknown_kind_of_report_line_is_not_a_pass(self):
        report = "print('changes: 2\\nskip-any: 1 of 2\\n%s')\n"
        code, out = self.stubbed(report % "checked-by: .github/stamp.json ci\\ngone: 2\\nevery-test: package-lock.json")
        self.assertEqual((code, out), (0, "test-pick: in shape - skip-any: 1 of 2 (pick_check.py)\n"),
                         "a known information line made a miss")
        code, out = self.stubbed(report % "mystery: src/one.py")
        self.unknown(out, code, "mystery")


HAND_PARTS = r"(?: warn)?(?: w\d+)?(?: reads:(?: [^\s>]+)+)?"  # what a hand marker may hold after its id and n/a
HAND_MARK = re.compile(r"<!-- hand:([\w.-]+)( n/a)?%s -->" % HAND_PARTS)
ANY_MARK = re.compile(r"<!-- (?:hand:[\w.-]+(?: n/a)?%s|probe:([\w-]+)|none) -->" % HAND_PARTS)
SKILL_FILES = ("skills/compliance-check/probes.md", "skills/ci-hygiene/SKILL.md")  # the two files that mark the rows
EVIDENCE = "docs/evidence.md"
EVIDENCE_QUOTE = "evidence line for this row"
READING = 'pass - "%s" (%s:1)' % (EVIDENCE_QUOTE, EVIDENCE)


def marked(parent):
    """{id: whether its marker allows n/a} of the hand markers in `parent`'s two skill files."""
    found = {}
    for rel in SKILL_FILES:
        with open(os.path.join(parent, *rel.split("/")), encoding="utf-8") as handle:
            found.update((name, bool(na)) for name, na in HAND_MARK.findall(handle.read()))
    return found


def parent_sha(parent):
    done = subprocess.run(["git", "-C", parent, "rev-parse", "HEAD"], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else "0" * 40  # a red-run copy is no git checkout


def read_by_hand(repo, parent=None, change=None, extra=(), score="in shape", head=None, named=None, later=()):
    """Write the child's scorecard with the real `scorecard` command, one reading for each hand marker of `parent`, and
    commit it. The group line names the child's HEAD and the parent's. `change`: {id: reading, or None to leave the id
    out}. `extra`: more (id, reading) pairs. `score`: the group line's own score. The default reading cites one line of EVIDENCE, committed first.
    `head` and `named`: the group line's first child and parent commit, when not the two HEADs. `later`: (child, parent,
    [id]) of each further pair on that line, for the rows read later."""
    parent = parent or CHECKOUT
    if not os.path.exists(os.path.join(repo.root, *EVIDENCE.split("/"))):
        repo.write(EVIDENCE, EVIDENCE_QUOTE + "\n").commit("evidence")
    readings = dict.fromkeys(marked(parent), READING)
    readings.update(change or {})
    pairs = "".join("; child %s, parent %s: %s" % (child, at, ", ".join(ids)) for child, at, ids in later)
    lines = ["hand: %s - child %s, parent %s%s" % (score, head or commit_sha(repo.root, "HEAD"),
                                                   named or parent_sha(parent), pairs)]
    lines += ["  - %s: %s" % pair for pair in list(readings.items()) + list(extra) if pair[1] is not None]
    subprocess.run([sys.executable, PROBES, "scorecard", repo.root], input=("\n".join(lines) + "\n").encode("utf-8"),
                   check=True, capture_output=True)
    repo.git("add", "-f", kind_path("scorecard"))
    return repo.commit("readings")


class StrictSteps:
    """The steps the strict cases share. Not `run`: that name is unittest's own."""

    PASS = "strict: pass - 0 misses, 0 unknown, "
    FAIL = "strict: fail - "

    def child(self, origin=True, repo=None, trigger="pull_request"):
        """A committed child with one workflow and a full set of hand readings, on origin/main too unless `origin` is False.
        `trigger`: the event of that workflow."""
        repo = repo or Repo(self, origin=origin)
        repo.write("src/a.py").write(".github/workflows/checks.yml", "on:\n  %s:\n" % trigger).commit("base")
        read_by_hand(repo)
        return repo.git("push", "-q", "origin", "main") if origin else repo

    def strict(self, repo, real=(), env=None, parent=None, pick_check=None, **stubs):
        """(exit code, stdout lines, {group: [(root, BASE_SHA)]}). `stubs`: a group name (`test_pick` is test-pick) to
        (printed text, exit code), a function of the root that returns that pair, or an exception. Every other group prints `<group>: in shape` and exits 0.
        `parent`: a fixture checkout that strict reads the skill files and the parent commit from. `pick_check`: a script
        that stands in for pick_check.py under the real test-pick probe."""
        probes = load_probes()
        if pick_check:
            real = (*real, "test-pick")
        if "test-pick" in real:
            probes.pick_line_kinds()  # loads the real module before `parent` moves HERE
        calls = {}
        answers = {name.replace("_", "-"): answer for name, answer in stubs.items()}
        self.assertLessEqual(set(answers) | set(real), set(probes.GROUPS), "a case names a group that GROUPS lacks")

        def stub(name):
            def run(root):
                calls.setdefault(name, []).append((root, os.environ.get("BASE_SHA")))
                answer = answers.get(name, ("%s: in shape - ok\n" % name, 0))
                if isinstance(answer, Exception):
                    raise answer
                if callable(answer):
                    answer = answer(root)
                sys.stdout.write(answer[0])
                return answer[1]
            return run

        table = {name: stub(name) for name in probes.GROUPS if name not in real}
        out = io.StringIO()
        at = os.path.join(parent, "lint") if parent else probes.HERE
        with mock.patch.dict(probes.GROUPS, table), mock.patch.object(probes, "HERE", at), mock.patch.dict(os.environ), \
                mock.patch.object(probes, "PICK_CHECK", pick_check or probes.PICK_CHECK):
            for key in ("BASE_SHA", "HEAD_SHA", "PR_BODY", "GITHUB_EVENT_PATH") + FACTS_LIVE_ENV:
                os.environ.pop(key, None)
            os.environ.update(env or {})
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = probes.main(["strict", repo.root])
        return code, out.getvalue().splitlines(), calls

    def missed(self, result, *named):
        """Exit 1, one line that holds each of `named`, then the fail line. No other line."""
        code, lines = result[0], result[1]
        self.assertEqual((code, len(lines)), (1, 2), "want one miss line and the last line, exit 1: %r" % (result[:2],))
        for word in named:
            self.assertIn(word, lines[0], lines)
        self.assertTrue(lines[-1].startswith(self.FAIL), lines)

    def counted(self, result, misses, unknown=0):
        code, lines = result
        self.assertEqual(code, 1, "want exit 1: %r" % (lines,))
        self.assertTrue(lines[-1].startswith(self.FAIL + "%d miss(es), %d unknown;" % (misses, unknown)), lines)

    def unread(self, result, *named):
        """Exit 2, one line that holds each of `named`, then the unknown line. No other line."""
        code, lines = result[0], result[1]
        self.assertEqual((code, len(lines)), (2, 2), "want one unknown line and the last line, exit 2: %r" % (result[:2],))
        for word in named:
            self.assertIn(word, lines[0], lines)
        self.assertTrue(lines[-1].startswith("strict: unknown - "), lines)

TV_CI = ".github/workflows/ci.yml"
TV_PY = "actions/setup-python@v5"
TV_NODE = "actions/setup-node@v4"


def tv_flow(*steps, strategy=""):
    """A workflow with one job. With no `strategy`, the first step starts on line 7."""
    return ("on:\n  pull_request:\njobs:\n  t:\n    runs-on: ubuntu-latest\n" + strategy + "    steps:\n"
            + "".join(steps))


def tv_step(uses=TV_PY, **inputs):
    """A setup step; `python_version='"3.12"'` is the input `python-version: "3.12"`, on the third line of the step."""
    return "      - uses: %s\n        with:\n%s" % (uses, "".join(
        "          %s: %s\n" % (name.replace("_", "-"), value) for name, value in inputs.items()))


def tv_node(value):
    return tv_step(TV_NODE, node_version=value)


class ChildToolVersions(StrictSteps, unittest.TestCase):
    """`tool-versions <child>` (decision tool-pins): the versions a child states, against what its CI sets and
    against the python that claude-settings pins. Each case plants that pin in a fixture checkout, so no case holds the
    real one."""

    def tv(self, files, pin="3.15", raw=()):
        """(exit code, stdout lines) of the group on a child with `files` tracked ({path: text}) and `raw` ({path: bytes}).
        `pin`: the python of the fixture parent, None for a parent with no pin file."""
        repo = Repo(self)
        for rel, text in files.items():
            repo.write(rel, text)
        for rel, data in dict(raw).items():
            repo.write(rel)
            with open(os.path.join(repo.root, *rel.split("/")), "wb") as handle:
                handle.write(data)
        parent = tempfile.mkdtemp(prefix="tv-parent-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, parent, True)
        os.mkdir(os.path.join(parent, "lint"))
        if pin:
            with open(os.path.join(parent, ".tool-versions"), "w", encoding="utf-8") as handle:
                handle.write("python %s\n" % pin)
        probes = load_probes()
        self.assertIn("tool-versions", probes.GROUPS, "GROUPS has no `tool-versions` group")
        with mock.patch.object(probes, "HERE", os.path.join(parent, "lint")):
            code, out = in_process(repo.root, "tool-versions", probes)
        return code, out.splitlines()

    def found(self, result, code, *starts):
        """The exit code, its score line, and exactly one gap or unknown line per `starts`, which it begins with."""
        got, lines = result
        score = {1: "tool-versions: out", 2: "tool-versions: unknown"}[code]
        self.assertEqual((got, lines[:1]), (code, [score]), "the score of a breach: %r" % lines)
        bad = [line for line in lines[1:] if re.match(r"  [^:]+: (gap|unknown) - ", line)]
        self.assertEqual(len(bad), len(starts), "the count of gap and unknown lines: %r" % lines)
        for start in starts:
            self.assertTrue(any(line.startswith("  " + start) for line in bad), "no line starts %r: %r" % (start, lines))
        return bad

    def passes(self, result):
        got, lines = result
        self.assertEqual(got, 0, "a child in shape is not exit 0: %r" % lines)
        bad = [line for line in lines if re.search(r": (gap|unknown|out)\b", line)]
        self.assertEqual(bad, [], "a child in shape has a finding")

    def test_two_homes_that_disagree(self):
        self.found(self.tv({".tool-versions": "nodejs 26\n", ".nvmrc": "v22\n"}), 1,
                   "node homes: gap - .nvmrc says 22 and .tool-versions says 26 - keep one: delete the other, "
                   "or make them equal")
        with self.subTest(case=".python-version"):
            self.found(self.tv({".tool-versions": "python 3.15\n", ".python-version": "3.14\n"}), 1, "python homes: gap - ")
        with self.subTest(case="golang reads as go"):
            self.found(self.tv({".tool-versions": "golang 1.24\n",
                                TV_CI: tv_flow(tv_step("actions/setup-go@v5", go_version="'1.22'"))}), 1,
                       "go in CI: gap - 1.22 differs from 1.24 of .tool-versions")
        with self.subTest(case=".node-version beside .nvmrc"):
            line = self.found(self.tv({".nvmrc": "22\n", ".node-version": "20\n"}), 1, "node homes: gap - ")[0]
            for word in (".nvmrc", "22", ".node-version", "20"):
                self.assertIn(word, line)
        with self.subTest(case=".node-version equal to .nvmrc passes"):
            self.passes(self.tv({".nvmrc": "22\n", ".node-version": "22\n"}))

    def test_engines_that_excludes_the_home(self):
        def files(spec, pin="22"):
            return {".nvmrc": pin + "\n", "package.json": json.dumps({"engines": {"node": spec}})}

        self.found(self.tv(files(">=24")), 1,
                   'node homes: gap - package.json engines ">=24" does not allow 22 of .nvmrc - change one of them')
        for spec in ("<22", "^20 || ^24", ">=18 <22"):
            with self.subTest(spec=spec):
                self.found(self.tv(files(spec)), 1, "node homes: gap - ")
        with self.subTest(case="a form that is not read"):
            self.found(self.tv(files("18 - 20")), 2, "node")

    def test_engines_that_allows_the_home_passes(self):
        for spec, pin in ((">=22.18", "22"), ("^20 || ^22", "22"), ("~22.1", "22.1.4"), (">=20 <23", "v22")):
            with self.subTest(spec=spec):
                self.passes(self.tv({".nvmrc": pin + "\n", "package.json": json.dumps({"engines": {"node": spec}})}))

    def test_a_literal_that_differs_from_the_home(self):
        self.found(self.tv({".tool-versions": "python 3.15\n", TV_CI: tv_flow(tv_step(python_version='"3.13"'))}), 1,
                   'python in CI: gap - 3.13 differs from 3.15 of .tool-versions - use python-version-file: '
                   '.tool-versions, or put a comment "pinned: <reason>" on that line or above it (.github/workflows/ci.yml:9)')
        with self.subTest(case="a workflow path with a space, after a lone quote in a run text"):
            flow = tv_flow("      - run: echo \"don't # stop\"\n", tv_step(python_version="'3.13'"))
            line = self.found(self.tv({".tool-versions": "python 3.15\n", ".github/workflows/my ci.yml": flow}), 1,
                              "python in CI: gap - 3.13 differs from 3.15")[0]
            self.assertIn(".github/workflows/my ci.yml:10", line)
        # YAML hands the action 22.1 for an unquoted 22.10
        matrix = "    strategy:\n      matrix:\n        py: [3.10]\n"
        for case, tool, home, flow in (
                ("an unquoted 22.10", "node", "nodejs 22.10", tv_flow(tv_node("22.10"))),
                ("an unquoted 3.10 in a matrix", "python", "python 3.10",
                 tv_flow(tv_step(python_version="${{ matrix.py }}"), strategy=matrix))):
            with self.subTest(case=case):
                line = self.found(self.tv({".tool-versions": home + "\n", TV_CI: flow}, pin="3.10"), 1,
                                  "%s in CI: gap - " % tool)[0]
                self.assertIn("quote", line, "the line does not say to quote the version")

    def test_a_literal_with_no_home(self):
        flow = tv_flow(tv_step(python_version='"3.15"'), tv_step(python_version='"3.15"'))
        self.found(self.tv({TV_CI: flow}), 1,
                   'python home: gap - CI sets 3.15 and no file states it - add the line "python 3.15" to a root '
                   '.tool-versions, and give each step python-version-file: .tool-versions '
                   '(.github/workflows/ci.yml:9, .github/workflows/ci.yml:12)')
        with self.subTest(case="a reason does not clear it"):
            flow = tv_flow(tv_step(python_version='"3.12"  # pinned: the device runs it'))
            self.found(self.tv({TV_CI: flow}), 1, "python home: gap - CI sets 3.12 and no file states it")

    def test_two_values_and_no_home_are_one_item(self):
        flow = tv_flow(tv_step(python_version='"3.14"'), tv_step(python_version='"3.13"'))
        line = self.found(self.tv({TV_CI: flow}), 1, "python home: gap - ")[0]
        self.assertEqual(len(re.findall(r'add the line "python [\d.]+"', line)), 1, "one value for the one home: " + line)
        for word in ("pinned: <reason>", "ci.yml:9", "ci.yml:12"):
            self.assertIn(word, line)

    def test_an_old_literal_with_no_home_is_one_item(self):
        flow = tv_flow(tv_step(python_version='"3.12"'), tv_step(python_version='"3.12"'))
        line = self.found(self.tv({TV_CI: flow}), 1, "python home: gap - CI sets 3.12 and no file states it")[0]
        self.assertIn("3.15", line, "the one item does not name the newest python")

    def test_a_matrix_value_that_differs(self):
        step = tv_step(python_version="${{ matrix.py }}")
        for case, matrix in (("a flow list", '        py: ["3.15", "3.12"]\n'),
                             ("a dash list", '        py:\n          - "3.15"\n          - "3.12"\n'),
                             ("an include leg", '        py: ["3.15"]\n        include:\n          - py: "3.12"\n')):
            with self.subTest(case=case):
                flow = tv_flow(step, strategy="    strategy:\n      matrix:\n" + matrix)
                self.found(self.tv({".tool-versions": "python 3.15\n", TV_CI: flow}), 1,
                           "python in CI: gap - 3.12 differs from 3.15 of .tool-versions")

    def test_a_matrix_with_the_home_and_others_that_state_a_reason_passes(self):
        flow = tv_flow(tv_step(python_version="${{ matrix.py }}"), strategy=(
            '    strategy:\n      matrix:\n        py: ["3.15", "3.12"]  # pinned: the oldest we support\n'))
        self.passes(self.tv({".tool-versions": "python 3.15\n", TV_CI: flow}))
        why = "# pinned: the oldest we support"
        items = '          - "3.15"\n          - "3.12"\n'
        for case, matrix in (("on the key line of a dash list", "        py:  %s\n%s" % (why, items)),
                             ("above the key of a dash list", "        %s\n        py:\n%s" % (why, items))):
            with self.subTest(case=case):
                flow = tv_flow(tv_step(python_version="${{ matrix.py }}"),
                               strategy="    strategy:\n      matrix:\n" + matrix)
                self.passes(self.tv({".tool-versions": "python 3.15\n", TV_CI: flow}))

    def test_an_env_literal_that_differs(self):
        flow = tv_flow(tv_step(python_version="${{ env.PY }}"), strategy='    env:\n      PY: "3.12"\n')
        self.found(self.tv({".tool-versions": "python 3.15\n", TV_CI: flow}), 1,
                   "python in CI: gap - 3.12 differs from 3.15 of .tool-versions")

    def test_a_flow_with_map_that_differs(self):
        flow = tv_flow('      - uses: %s\n        with: {node-version: "22"}\n' % TV_NODE)
        self.found(self.tv({".nvmrc": "26\n", TV_CI: flow}), 1, "node in CI: gap - 22 differs from 26 of .nvmrc")

    def test_a_local_composite_action_that_differs(self):
        action = ("runs:\n  using: composite\n  steps:\n    - uses: %s\n      with:\n        python-version: '3.12'\n"
                  % TV_PY)
        line = self.found(self.tv({".tool-versions": "python 3.15\n", ".github/actions/x/action.yml": action}), 1,
                          "python in CI: gap - 3.12 differs from 3.15")[0]
        self.assertIn(".github/actions/x/action.yml:6", line)

    def test_a_version_input_on_any_step_or_job_call_is_read(self):
        action = ("inputs:\n  python-version:\n    required: true\nruns:\n  using: composite\n  steps:\n"
                  "    - uses: %s\n      with:\n        python-version: ${{ inputs.python-version }}\n" % TV_PY)
        for case, files in (
                ("the caller of a local action", {".github/actions/x/action.yml": action,
                                                  TV_CI: tv_flow(tv_step("./.github/actions/x", python_version='"3.11"'))}),
                ("another setup action", {TV_CI: tv_flow(tv_step("astral-sh/setup-uv@v6", python_version='"3.11"'))}),
                ("a job that calls a workflow", {TV_CI: (
                    "on:\n  pull_request:\njobs:\n  t:\n    uses: org/r/.github/workflows/w.yml@v1\n"
                    '    with:\n      python-version: "3.11"\n')})):
            with self.subTest(case=case):
                self.found(self.tv(dict(files, **{".tool-versions": "python 3.15\n"})), 1,
                           "python in CI: gap - 3.11 differs from 3.15")
        step = ("    - uses: %s\n      with:\n        python-version: ${{ inputs.python-version }}\n" % TV_PY)

        def defaulted(version):
            return (("an action input's default", ".github/actions/x/action.yml",
                     'inputs:\n  python-version:\n    default: "%s"\nruns:\n  using: composite\n  steps:\n%s'
                     % (version, step)),
                    ("a called workflow input's default", TV_CI,
                     'on:\n  workflow_call:\n    inputs:\n      python-version:\n        type: string\n'
                     '        default: "%s"\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n%s'
                     % (version, "".join("  " + line + "\n" for line in step.splitlines()))))

        for case, rel, text in defaulted("3.11"):
            with self.subTest(case=case):
                self.found(self.tv({rel: text, ".tool-versions": "python 3.15\n"}), 1,
                           "python in CI: gap - 3.11 differs from 3.15")
        for case, rel, text in defaulted("3.15"):
            with self.subTest(case=case + " that equals the home passes"):
                self.passes(self.tv({rel: text, ".tool-versions": "python 3.15\n"}))

    def test_a_version_file_outside_the_root_is_compared_or_unknown(self):
        flow = tv_flow(tv_step(python_version_file="my server/.python-version"))
        line = self.found(self.tv({".tool-versions": "python 3.15\n", "my server/.python-version": "3.11\n",
                                   TV_CI: flow}), 1, "python")[0]
        for word in ("gap", "3.11", "my server/.python-version"):
            self.assertIn(word, line)
        for tool, rel, text in (("go", "go.mod", "module m\n\ngo 1.22\n"),
                                ("python", "pyproject.toml", '[project]\nrequires-python = ">=3.11"\n')):
            with self.subTest(form=rel):
                flow = tv_flow(tv_step("actions/setup-%s@v5" % tool, **{tool + "_version_file": rel}))
                line = self.found(self.tv({rel: text, TV_CI: flow}), 2, "%s in CI: unknown - " % tool)[0]
                self.assertIn(rel, line)

    def test_a_version_file_that_states_the_home_passes(self):
        for case, files in (
                ("the home itself", {".tool-versions": "# the CI reads this\npython 3.15\n",
                                     TV_CI: tv_flow(tv_step(python_version_file=".tool-versions"))}),
                ("a path with a space", {".nvmrc": "22\n", "my app/.nvmrc": "22\n",
                                         TV_CI: tv_flow(tv_step(TV_NODE, node_version_file="my app/.nvmrc"))})):
            with self.subTest(case=case):
                self.passes(self.tv(files))

    def test_an_x_version_is_read_at_its_precision(self):
        self.found(self.tv({".nvmrc": "26\n", TV_CI: tv_flow(tv_node("22.x"))}), 1, "node in CI: gap - 22")

    def test_a_literal_that_meets_the_home_passes(self):
        for case, home, step in (("equal", "python 3.15", tv_step(python_version='"3.15"')),
                                 ("3.15.2 under 3.15", "python 3.15", tv_step(python_version="3.15.2")),
                                 ("3.x", "python 3.15", tv_step(python_version="'3.x'")),
                                 ("22.x", "nodejs 22.14.0", tv_node("22.x")),
                                 ("newer than the parent", "python 3.16", tv_step(python_version='"3.16"'))):
            with self.subTest(case=case):
                self.passes(self.tv({".tool-versions": home + "\n", TV_CI: tv_flow(step)}))
        for case, files in (
                ("a quoted 22.10", {".tool-versions": "nodejs 22.10\n", TV_CI: tv_flow(tv_node('"22.10"'))}),
                ("22.10 in a version file, which is no YAML",
                 {".nvmrc": "22.10\n", TV_CI: tv_flow(tv_step(TV_NODE, node_version_file=".nvmrc"))})):
            with self.subTest(case=case):
                self.passes(self.tv(files))

    def test_an_alias_or_a_range_is_unknown(self):
        for value in ("lts/*", "latest", "'>=22'", "^22"):
            with self.subTest(value=value):
                self.found(self.tv({".nvmrc": "22\n", TV_CI: tv_flow(tv_node(value))}), 2, "node in CI: unknown - ")
        with self.subTest(case="an alias in .nvmrc"):
            got, lines = self.tv({".nvmrc": "lts/*\n"})
            self.assertEqual((got, lines[:1]), (2, ["tool-versions: unknown"]), lines)
            self.assertTrue(any(".nvmrc" in item and ": unknown - " in item for item in lines[1:]), lines)

    def test_an_old_python_with_no_reason(self):
        newest = ('python newest: gap - 3.12 is older than 3.15, the python that claude-settings pins, and no reason is '
                  'stated - move to the newest that passes, or put a comment "pinned: <reason>" on the line above the pin '
                  '(.tool-versions:1)')
        flow = tv_flow(tv_step(python_version_file=".tool-versions"))
        self.found(self.tv({".tool-versions": "python 3.12\n", TV_CI: flow}), 1, newest)
        with self.subTest(case="a literal equal to the old home"):
            flow = tv_flow(tv_step(python_version='"3.12"'))
            self.found(self.tv({".tool-versions": "python 3.12\n", TV_CI: flow}), 1,
                       "python newest: gap - 3.12 is older than 3.15")

    def test_the_newest_is_read_from_the_parents_pin(self):
        self.found(self.tv({".tool-versions": "python 3.12\n"}, pin="3.13"), 1,
                   "python newest: gap - 3.12 is older than 3.13")
        self.passes(self.tv({".tool-versions": "python 3.13\n"}, pin="3.13"))

    def test_a_parent_pin_that_cannot_be_read_is_unknown(self):
        self.found(self.tv({".tool-versions": "python 3.12\n"}, pin=None), 2,
                   "python newest: unknown - claude-settings' own python pin cannot be read")

    def test_a_word_pinned_with_no_reason_is_no_reason(self):
        self.found(self.tv({".tool-versions": "# pinned:\npython 3.12\n"}), 1, "python newest: gap - 3.12")

    def test_a_childs_own_prose_comment_is_no_reason(self):
        step = ("      - uses: %s\n        with:\n"
                "          # 3.12 for the reason demo.yml gives at length: the rig's 3.9.6 is EOL and pinned for\n"
                "          # a cp39 wheel this path never loads. Nothing here runs the QR decode or the camera.\n"
                "          python-version: '3.12'\n" % TV_PY)
        self.found(self.tv({".tool-versions": "python 3.15\n", TV_CI: tv_flow(step)}), 1,
                   "python in CI: gap - 3.12 differs from 3.15")

    def test_an_older_python_with_its_reason_passes_and_says_so(self):
        got, lines = self.tv({".tool-versions": "# pinned: the device runs it\npython 3.12\n"})
        self.assertEqual((got, lines), (0, ["tool-versions: in shape",
                                            "  python: pass - 3.12 is older than 3.15, with its reason (.tool-versions:2)"]))

    def test_a_home_that_each_step_matches_says_so(self):
        got, lines = self.tv({".tool-versions": "python 3.15\n", TV_CI: tv_flow(tv_step(python_version='"3.15"'))})
        self.assertEqual((got, lines), (0, ["tool-versions: in shape",
                                            "  python: pass - 3.15 in .tool-versions, and each setup step matches it"]))

    def test_a_pinned_reason_at_the_pin_passes(self):
        why = "# pinned: the device runs it"
        uses = "      - uses: %s\n" % TV_PY
        for case, step in (("on the line", tv_step(python_version='"3.12"  ' + why)),
                           ("above the line", uses + "        with:\n          %s\n          python-version: '3.12'\n" % why),
                           ("above the step", "      %s\n%s" % (why, tv_step(python_version='"3.12"')))):
            with self.subTest(case=case):
                self.passes(self.tv({".tool-versions": "python 3.15\n", TV_CI: tv_flow(step)}))
        with self.subTest(case="at the line that reads the home"):
            flow = tv_flow(tv_step(python_version_file=".tool-versions  " + why))
            self.passes(self.tv({".tool-versions": "python 3.12\n", TV_CI: flow}))

    def test_text_that_sets_no_version_passes(self):
        run = ('      - run: echo "# python-version: 3.9"\n      - run: |\n          cat <<EOF\n'
               "          uses: actions/setup-python@v5\n          python-version: '3.9'\n          EOF\n")
        for case, step in (("a commented-out line", tv_step(python_version='"3.15"') + "          # python-version: '3.9'\n"),
                           ("inside a run text and a quoted #", run),
                           ("a dispatch input", tv_step(python_version="${{ inputs.python }}")),
                           ("an event input", tv_step(python_version="${{ github.event.inputs.python }}"))):
            with self.subTest(case=case):
                self.passes(self.tv({".tool-versions": "python 3.15\n", TV_CI: tv_flow(step)}))

    def test_a_repo_with_no_such_tool_is_not_applicable(self):
        got, lines = self.tv({"src/a.sh": "true\n", TV_CI: tv_flow("      - run: true\n")})
        self.assertEqual((got, lines), (0, ["tool-versions: n/a - no version file and no setup step"]))

    def test_an_empty_home(self):
        line = self.found(self.tv({".tool-versions": ""}), 1, ".tool-versions: gap - ")[0]
        self.assertIn("no pin was read", line)
        self.assertNotIn("tv-parent-", line)
        self.assertNotIn("probes-", line, "the message holds the child's full path")
        self.found(self.tv({".nvmrc": ""}), 1, ".nvmrc: gap - it holds no version - write one, such as 22")

    def test_a_file_that_is_not_utf8_is_unknown(self):
        for rel in (".nvmrc", ".tool-versions", TV_CI):
            with self.subTest(file=rel):
                self.found(self.tv({}, raw={rel: b"\xff\xfe\n"}), 2, "%s: unknown - cannot be read as UTF-8" % rel)

    def test_a_version_that_is_not_read_is_unknown(self):
        matrix = "    strategy:\n      matrix:\n        v: ${{ fromJSON(needs.a.outputs.v) }}\n"
        for case, flow, start in (
                ("fromJSON", tv_flow(tv_node("${{ matrix.v }}"), strategy=matrix),
                 "node in CI: unknown - the version is an expression that is not read - state it in a version file and "
                 "use node-version-file (.github/workflows/ci.yml:12)"),
                ("an untracked version file", tv_flow(tv_step(TV_NODE, node_version_file="app/.nvmrc")),
                 "node in CI: unknown - it reads app/.nvmrc, which is no tracked file (.github/workflows/ci.yml:9)"),
                ("a flow step", tv_flow('      - {uses: %s, with: {node-version: "22"}}\n' % TV_NODE),
                 "node in CI: unknown - its step or its with: is not read (.github/workflows/ci.yml:7)")):
            with self.subTest(case=case):
                self.found(self.tv({".nvmrc": "22\n", TV_CI: flow}), 2, start)
        with self.subTest(case="a tool whose setup action has no version-file input"):
            flow = tv_flow(tv_step("maxim-lobanov/setup-xcode@v1", xcode_version="${{ matrix.v }}"), strategy=matrix)
            line = self.found(self.tv({TV_CI: flow}), 2, "xcode in CI: unknown - ")[0]
            self.assertNotIn("xcode-version-file", line, "the remedy names an input that setup-xcode does not have")

    def test_a_strict_run_counts_each_breach_as_a_miss(self):
        repo = Repo(self, origin=True)
        # 3.0 is older than any python the real parent can pin, so this case holds no version of it
        repo.write(".tool-versions", "python 3.0\n").write(TV_CI, tv_flow(tv_node('"22"')))
        code, lines, _ = self.strict(self.child(repo=repo), real=("tool-versions",))
        self.assertEqual(code, 1, lines)
        self.assertTrue(lines[-1].startswith(self.FAIL + "2 miss(es), 0 unknown;"), lines)
        for start in ("node home: gap - ", "python newest: gap - "):
            self.assertTrue(any(start in line for line in lines[:-1]), "no miss line holds %r: %r" % (start, lines))


class Strict(StrictSteps, AlignedSteps, unittest.TestCase):
    """`strict <child>`: every group but scorecard, and find_copies, over one child; a miss or an unknown is one line, then a
    last line. It runs in this process with each probe of GROUPS stubbed, so a case states what a probe printed. A case that
    needs what a real probe reads keeps that probe (`real`). One case runs the whole command."""

    def test_a_clean_child_with_every_row_read_passes(self):
        code, lines, calls = self.strict(self.child())
        self.assertEqual((code, len(lines)), (0, 1), "want the pass line alone, exit 0: %r" % lines)
        self.assertTrue(lines[-1].startswith(self.PASS), lines)
        self.assertEqual(set(calls), set(load_probes().GROUPS) - {"scorecard"}, "every group runs, and scorecard never")

    def lagging(self, trigger="pull_request", **files):
        """A strict child of the listed repo swlshiv/banchi that the real `lag` group reads, `files` as lag_files takes them
        and `trigger` as `child` does."""
        repo = self.child(repo=lag_files(Repo(self, origin=True), **files), trigger=trigger)
        return repo.git("remote", "set-url", "origin", "https://github.com/swlshiv/banchi.git")

    def lag_strict(self, repo, **stubs):
        return self.strict(repo, real=("lag",), **stubs)[:2]

    def gaps_counted(self, repo, group, misses):
        code, lines = self.strict(repo, real=(group,))[:2]
        self.assertEqual(code, 1, "strict passes the gaps: %r" % (lines,))
        self.assertTrue(lines[-1].startswith(self.FAIL + "%d miss(es), 0 unknown;" % misses), lines)

    def test_strict_counts_each_record_gap_as_its_own_miss(self):
        with self.subTest(case="two long names"):
            repo = Repo(self, origin=True)
            folder = layout.folders(repo.root, "record")[0]
            for slug in ("b" * 33, "c" * 33):
                repo.write("%s/%s.md" % (folder, slug))
            self.gaps_counted(self.child(repo=repo), "slugs", 2)
        with self.subTest(case="two late lines"):
            repo, old = RecordRows.noted(self)
            repo.write(old, "- 1: one\n- 2: two\n- 3: late\n- 4: later\n")
            self.gaps_counted(self.child(repo=repo), "slugs", 2)
        with self.subTest(case="two files of many records"):
            repo = RecordRows.shaped(self, clone=True)
            for folder in RecordRows.records():
                repo.write(folder + "/many.md", RecordRows.TWO)
            self.gaps_counted(self.child(repo=repo), "layout", 2)

    def test_a_lag_item_is_a_miss_and_each_one_counts(self):
        code, lines = self.lag_strict(self.lagging())  # control: a child that lags in nothing passes
        self.assertEqual((code, len(lines)), (0, 1), lines)
        with self.subTest(case="one item"):
            self.missed(self.lag_strict(self.lagging(stamp=False)), "lag", ".github/stamp.json", "gap")
        with self.subTest(case="two items"):
            result = self.lag_strict(self.lagging(merge={"readyChecks": ["Unit tests", "Ghost", "Phantom"]}))
            self.counted(result, 2)
            for name in ("Ghost", "Phantom"):
                self.assertTrue(any(name in line for line in result[1][:-1]), result[1])

    def test_a_lag_read_that_cannot_run_is_unknown(self):
        unread = LAG_STEPS + "      - name: Checks\n        run: ${{ vars.CHECK_COMMAND }}\n"
        merge = {"requiredChecks": "none", "readyChecks": ["Checks"]}
        self.unread(self.lag_strict(self.lagging(merge=merge, workflow=unread)), "lag", "unknown")
        with self.subTest(case="beside a gap"):
            result = self.lag_strict(self.lagging(merge=dict(merge, readyChecks=["Checks", "Ghost"]), workflow=unread))
            self.counted(result, 1, 1)
            self.assertTrue(any("cannot be read" in line for line in result[1][:-1]), result[1])

    def test_no_test_on_merge_is_left_out_while_a_private_repo_waits_for_ci(self):
        merge = {"requiredChecks": "none", "readyChecks": None}
        private = {"visibility": "private"}
        no_pr = {"trigger": "push", "workflow": "on:\n  push:\n" + LAG_STEPS}  # no workflow runs on a pull request
        waits = self.lagging(merge=merge, extras=private, **no_pr)
        code, lines = self.lag_strict(waits)
        self.assertEqual((code, len(lines)), (0, 2), "want one line that says the item is left out, then a pass: %r" % lines)
        self.assertIn("no test on merge", lines[0], lines)
        self.assertTrue(lines[-1].startswith(self.PASS), lines)
        self.assertIn("  no test on merge: ", waits.run("lag")[1], "`lag` itself, which the start line reads, drops the item")
        with self.subTest(case="public"):
            self.missed(self.lag_strict(self.lagging(merge=merge, extras={"visibility": "public"}, **no_pr)),
                        "no test on merge")
        with self.subTest(case="private, another item still counts"):
            result = self.lag_strict(self.lagging(merge=dict(merge, readyChecks=["Ghost"]), extras=private, **no_pr))
            self.counted(result, 1)
        with self.subTest(case="private, and a workflow runs on pull requests: CI is on"):
            on = "on:\n  pull_request:\n  merge_group:\n" + LAG_STEPS
            self.missed(self.lag_strict(self.lagging(merge=merge, extras=private, trigger="push", workflow=on)),
                        "no test on merge", "gap")

    def test_a_repo_with_no_rolled_out_mark_is_counted_once(self):
        layout_miss = ("layout: not rolled out (no extras); 0 preview finding(s)\n", 0)
        for case, extras in (("no mark", '{"kinds": {}}'), ("no extras file", False)):
            with self.subTest(case=case):
                result = self.lag_strict(self.lagging(extras=extras), layout=layout_miss)
                self.counted(result, 1)
                self.assertTrue(any("rolled out" in line or "rolled-out" in line for line in result[1][:-1]), result[1])
        with self.subTest(case="control: a second lag item beside it still counts"):
            self.counted(self.lag_strict(self.lagging(extras='{"kinds": {}}', stamp=False), layout=layout_miss), 2)

    def test_a_pinned_on_purpose_line_is_a_miss_without_the_owners_grant(self):
        fetch = "      - run: curl %s" % LAG_RAW
        grant = 'owner, 2026-12-24 19:32 CST: "keep the pin"'
        why = "# pinned: a later copy breaks the release build"
        for case, step in (("a grant on the line", "%s  %s; %s\n" % (fetch, why, grant)),
                           ("a grant in the block above", "      %s\n      # %s\n%s\n" % (why, grant, fetch))):
            with self.subTest(granted=case):
                code, lines = self.lag_strict(self.lagging(workflow=LAG_STEPS + step))
                self.assertEqual((code, len(lines)), (0, 2), "want the pin line, then a pass: %r" % lines)
                self.assertIn("pinned on purpose", lines[0], lines)
                self.assertIn(".github/workflows/ci.yml:", lines[0], lines)
                self.assertTrue(lines[-1].startswith(self.PASS), lines)
        for case, comment in (("a reason alone", why),
                              ("a grant with no time", why + '; owner, 2026-12-24: "keep the pin"'),
                              ("a grant with no quoted words", why + "; owner, 2026-12-24 19:32 CST: keep the pin")):
            with self.subTest(no_grant=case):
                result = self.lag_strict(self.lagging(workflow=LAG_STEPS + "%s  %s\n" % (fetch, comment)))
                self.missed(result, "pinned on purpose", ".github/workflows/ci.yml:6", "owner", "grant",
                            "YYYY-MM-DD HH:MM")
                self.assertRegex(result[1][0], LAG_GRANT_EXAMPLE, "the miss shows no example of a grant")
        with self.subTest(case="one pin with a grant beside one without"):
            step = "%s  %s; %s\n      - run: true\n%s  %s\n" % (fetch, why, grant, fetch, why)
            result = self.lag_strict(self.lagging(workflow=LAG_STEPS + step))
            self.counted(result, 1)
            for number in (6, 8):
                self.assertTrue(any("ci.yml:%d" % number in line for line in result[1][:-1]),
                                "a pinned on purpose line is not printed: %r" % (result[1],))

    def test_each_grade_that_passes_prints_no_line(self):
        code, lines, _ = self.strict(
            self.child(), design=("design: n/a - no screens\n", 0), hooks=("hooks: parent-covered - by the parent\n", 0),
            ios=("ios: in shape - ok\n  ci checks: pass - ok\n  simulator: n/a - none\n", 0),
            test_pick=("test-pick: in shape - skip-any: 1 of 2\n  whole-tree: t/a.py (pick_check.py)\n", 0))
        self.assertEqual((code, len(lines)), (0, 1), "a passing grade or an ungraded note made a line: %r" % lines)
        self.assertTrue(lines[0].startswith(self.PASS), lines)

    def test_each_miss_grade_fails_and_names_the_row(self):
        repo = self.child()
        for case, stubs, named in (
                ("not rolled out, exit 0", {"layout": ("layout: not rolled out (no extras); 0 preview finding(s)\n", 0)},
                 ("layout", "not rolled out")),
                ("known gap item, exit 0", {"ci": ("ci: in shape\n  pull-request: known gap - waits (a.yml)\n", 0)},
                 ("ci", "pull-request", "known gap")),
                ("gap item under in shape, exit 0", {"ci": ("ci: in shape\n  queue-ready: gap - no trigger (a.yml)\n", 0)},
                 ("ci", "queue-ready", "gap")),
                ("partial score", {"test_pick": ("test-pick: partial - skip-any: 0 of 2\n", 1)}, ("test-pick", "partial")),
                ("out score", {"slugs": ("slugs: out - 1 slug\n", 1)}, ("slugs", "out"))):
            with self.subTest(case=case):
                self.missed(self.strict(repo, **stubs), *named)
        for group, findings in (
                ("layout", ("folder stray/: neither a kind nor listed", "folder loose/: neither a kind nor listed")),
                ("hooks", ("guard.py: no settings.json entry runs it",)),
                ("words", ("blink: docs/a.md:1 text uses 'blink'", "blink: docs/b.md:2 text uses 'blink'")),
                ("restates", ("docs/a.md:3 restates a live rule",))):
            with self.subTest(ungraded_lines_of=group):
                text = "%s: out\n%s" % (group, "".join("  %s\n" % f for f in findings))
                code, lines, _ = self.strict(repo, **{group: (text, 1)})
                self.assertEqual(code, 1, lines)
                self.assertIn("%s: out" % group, lines[0], lines)
                for finding in findings:
                    self.assertTrue(any(finding in line for line in lines[1:-1]),
                                    "the finding line is not shown under its group line: %r in %r" % (finding, lines))
                # ungraded lines are not counted: the score is one miss per group
                self.assertTrue(lines[-1].startswith(self.FAIL + "1 miss(es), 0 unknown;"), lines)
        with self.subTest(case="ungraded lines beside a graded miss"):
            text = "ci: out\n  loose finding (a.yml)\n  draft-skip: gap - no if (a.yml)\n"
            code, lines, _ = self.strict(repo, ci=(text, 1))
            self.assertEqual(code, 1, lines)
            found = [n for n, line in enumerate(lines[:-1]) if "loose finding" in line]
            self.assertTrue(found, "an ungraded line is dropped when its group has a graded miss: %r" % lines)
            group = [n for n, line in enumerate(lines[:-1]) if "ci: out" in line]
            self.assertTrue(group and group[0] < found[0], "the ungraded line is not under the group line: %r" % lines)
            self.assertTrue(lines[-1].startswith(self.FAIL + "1 miss(es), 0 unknown;"),
                            "the ungraded line changed the miss count: %r" % lines)
        # graded rows are each counted (control)
        _, lines, _ = self.strict(repo, ci=("ci: out\n  draft-skip: gap - no if (a.yml)\n  queue-ready: gap - no trigger (a.yml)\n", 1))
        self.assertTrue(lines[-1].startswith(self.FAIL + "2 miss(es), 0 unknown;"), lines)

    def test_a_probe_with_no_verdict_is_unknown(self):
        repo = self.child()
        for case, stubs, named in (
                ("unknown score", {"ci": ("ci: unknown\n", 2)}, ("ci",)),
                ("unknown item under in shape", {"ci": ("ci: in shape\n  draft-skip: unknown - no if (a.yml)\n", 0)},
                 ("ci", "draft-skip")),
                ("cannot run", {"words": load_probes().CannotRun("no glossary")}, ("words",)),
                ("crash", {"words": RuntimeError("boom")}, ("words",)),
                ("prints nothing, exit 0", {"words": ("", 0)}, ("words",)),
                ("words left a file unread", {"words": ("words: in shape\nglossary read at 1234567 of claude-settings\n"
                                                        "unread: 1 files, docs/pic.bin\n", 0)},
                 ("words", "unread: 1 files, docs/pic.bin"))):
            with self.subTest(case=case):
                self.unread(self.strict(repo, **stubs), *named)

    def test_a_miss_beside_an_unknown_fails_and_names_both(self):
        code, lines, _ = self.strict(self.child(), slugs=("slugs: out - 1 slug\n", 1), words=RuntimeError("boom"))
        self.assertEqual((code, len(lines)), (1, 3), lines)
        for group in ("slugs", "words"):
            self.assertEqual(len([line for line in lines[:-1] if group in line]), 1, lines)
        self.assertTrue(lines[-1].startswith(self.FAIL), lines)

    def test_a_repo_with_no_workflow_is_a_miss(self):
        repo = read_by_hand(Repo(self, origin=True).write("src/a.py").publish())
        self.assertEqual(repo.run("ci")[1].strip(), "ci: n/a - no tracked workflow")
        self.missed(self.strict(repo, real=("ci",)), "ci")

    def test_a_childs_own_known_exemption_is_a_miss(self):
        text = "The designation is never inherited. A later session re-asks. Known exemption: rule:%s\n" % live_anchors()[0]
        repo = Repo(self, origin=True)
        repo.write("CLAUDE.md", text)
        self.child(repo=repo)
        self.assertIn("known exemption, passes", repo.run("supersede")[1])
        self.missed(self.strict(repo, real=("supersede",)), "supersede", "CLAUDE.md")

    def test_a_childs_ios_exemption_file_is_a_miss(self):
        repo = Ios.gold(self)
        repo.write(load_probes().IOS_CI_EXEMPTION, json.dumps(Ios.VALID_FORM)).commit("base")
        read_by_hand(repo).git("update-ref", "refs/remotes/origin/main", "HEAD")
        code, out = repo.run("ios")
        self.assertEqual((code, head(out).split(" - ")[0]), (0, "ios: in shape"), "the ios probe alone must pass it: " + out)
        self.missed(self.strict(repo, real=("ios",)), load_probes().IOS_CI_EXEMPTION)

    # An agent file that a child gets right: a model pin, and no MCP tool.
    AGENT = ("---\nname: child-helper\ndescription: A helper of the child.\nmodel: sonnet\neffort: medium\n"
             "disallowedTools: mcp__*\n---\n\nYou help.\n")

    def agents(self, rel, body):
        repo = Repo(self, origin=True)
        repo.write(rel, body)
        return self.child(repo=repo)

    def test_a_childs_tracked_agent_files_are_checked(self):
        unpinned = self.AGENT.replace("model: sonnet\n", "")
        for case, rel, body in (
                ("no model pin", ".claude/agents/helper.md", unpinned),
                ("a path with a space", ".claude/agents/my helper.md", unpinned),
                ("a model below the floor", ".claude/agents/helper.md", self.AGENT.replace("model: sonnet", "model: haiku"))):
            with self.subTest(case=case):
                self.missed(self.strict(self.agents(rel, body)), rel)

    def test_an_agent_file_that_cannot_be_read_is_unknown(self):
        repo = Repo(self, origin=True)
        os.makedirs(os.path.join(repo.root, ".claude", "agents"))
        with open(os.path.join(repo.root, ".claude", "agents", "helper.md"), "wb") as handle:
            handle.write(b"---\nname: \xff\xfe\n---\n")
        repo.git("add", "-f", ".claude/agents/helper.md")
        self.unread(self.strict(self.child(repo=repo)), ".claude/agents/helper.md")

    def test_an_agent_file_that_is_right_or_untracked_adds_no_line(self):
        repo = self.agents(".claude/agents/helper.md", self.AGENT)
        with open(os.path.join(repo.root, ".git", "info", "exclude"), "a", encoding="utf-8") as handle:
            handle.write("/.claude/agents/local.md\n")
        with open(os.path.join(repo.root, ".claude", "agents", "local.md"), "w", encoding="utf-8") as handle:
            handle.write("---\nname: local\n---\n")
        code, lines, _ = self.strict(repo)
        self.assertEqual((code, len(lines)), (0, 1), lines)

    def test_a_copy_of_a_parent_file_is_a_miss(self):
        with open(os.path.join(HERE, "find_copies.py"), encoding="utf-8") as handle:
            text = handle.read()
        repo = Repo(self, origin=True)
        repo.write("tools/copied.py", text)
        self.child(repo=repo)
        self.missed(self.strict(repo), "tools/copied.py")

    def test_the_base_is_the_childs_origin_main_and_hooks_reads_the_parent(self):
        repo = self.child()
        base = commit_sha(repo.root, "origin/main")
        repo.write("src/b.py").commit()
        caller = {"FACTS_REPO": "other/repo", "FACTS_FIXTURE": os.path.join(RUN_FOLDER, "facts.json"),
                  "GITHUB_REPOSITORY": "other/repo"}
        seen = []

        def facts(root):
            seen.append(sorted(key for key in caller if os.environ.get(key) == caller[key]))
            return "facts: in shape - ok\n", 0

        _, _, calls = self.strict(repo, env=dict(caller, BASE_SHA="0" * 40), facts=facts)
        self.assertEqual(seen, [[]], "a probe read the caller's facts source, not the child's")
        self.assertEqual([sha for _, sha in calls.get("aligned", [])], [base], "aligned did not get origin/main as its base")
        for group, root in (("hooks", CHECKOUT), ("layout", repo.root)):
            self.assertEqual([os.path.realpath(at) for at, _ in calls.get(group, [])], [os.path.realpath(root)], group)

    def test_the_facts_repo_comes_from_the_childs_own_origin(self):
        # One stubbed pull request, which the child's repo says is merged.
        routes = {PULL_PATH + "12": json_route(200, {"state": "closed", "merged": True})}
        caller = {"GITHUB_TOKEN": "test-token", "FACTS_REPO": "other/repo", "GITHUB_REPOSITORY": "other/repo"}
        kids = {}
        for claim in ("pr 12 merged", "pr 12 open"):
            repo = Repo(self, origin=True)
            repo.write("%s/stable-branch.md" % kind_path("decisions"), decision("Live.", facts=claim))
            kids[claim] = self.child(repo=repo)

        def judged(claim, url):
            kids[claim].git("remote", "set-url", "origin", url)
            asked = []
            with github_reads_to_stub(self, routes, asked=asked):
                return self.strict(kids[claim], real=("facts",), env=caller), asked

        for form in ("https://github.com/%s", "https://github.com/%s.git", "git@github.com:%s",
                     "git@github.com:%s.git", "ssh://git@github.com/%s", "ssh://git@github.com/%s.git"):
            url = form % FACTS_LIVE_REPO
            with self.subTest(origin=url, claim="true"):
                (code, lines, _), asked = judged("pr 12 merged", url)
                self.assertTrue(code == 0 and len(lines) == 1 and lines[0].startswith(self.PASS),
                                "a true claim is not clean, so the repo was not read from origin: %d %r" % (code, lines))
                self.assertEqual(asked, [GITHUB_API + PULL_PATH + "12"], "the read is not of the child's own repo")
            with self.subTest(origin=url, claim="stale"):
                (code, lines, _), asked = judged("pr 12 open", url)
                self.assertEqual(code, 1, "a stale claim is not a miss: %r" % lines)
                self.assertTrue(lines[0].startswith("facts: out"), "the miss is not the facts group's: %r" % lines)
                self.assertTrue(any("pr 12 open" in line and "merged" in line for line in lines[1:-1]),
                                "the stale claim is not shown with its live value: %r" % lines)
                self.assertTrue(lines[-1].startswith(self.FAIL + "1 miss(es), 0 unknown;"),
                                "the stale claim is not the one miss: %r" % lines)
                self.assertEqual(asked, [GITHUB_API + PULL_PATH + "12"], "the read is not of the child's own repo")
        with self.subTest(origin="names no GitHub repo"):
            result, asked = judged("pr 12 merged", "https://gitlab.com/%s.git" % FACTS_LIVE_REPO)
            self.unread(result, "facts")
            self.assertEqual(asked, [], "a repo was read for an origin that names no GitHub repo")

    def test_an_inherited_pr_body_clears_no_aligned_gap(self):
        repo, _ = self.gap()
        event = self.event(json.dumps({"pull_request": {"body": ALIGNED_RULES_CHECKED}}))

        for case, env in (("neither", {}), ("PR_BODY", {"PR_BODY": ALIGNED_RULES_CHECKED}),
                          ("GITHUB_EVENT_PATH", {"GITHUB_EVENT_PATH": event})):
            with self.subTest(inherited=case):
                code, lines, _ = self.strict(repo, real=("aligned",), env=env)
                shown = [line for line in lines[:-1] if line.startswith("aligned:")]
                self.assertTrue(code == 1 and shown and not any("unknown" in line for line in shown)
                                and lines[-1].startswith(self.FAIL),
                                "the aligned gap is not a miss: exit %d, %r" % (code, lines))

    def test_no_origin_main_is_unknown(self):
        repo = self.child(origin=False)
        self.unread(self.strict(repo, env={"BASE_SHA": commit_sha(repo.root, "HEAD")}), "origin/main")

    def test_a_checkout_behind_origin_main_is_unknown_and_one_ahead_is_judged(self):
        repo = self.child()
        repo.branch("newer")
        read_by_hand(repo.write("src/b.py").commit())  # two commits: a source file, then the reading of it
        repo.git("push", "-q", "origin", "newer:main")
        code, lines, _ = self.strict(repo)  # control: HEAD holds all of origin/main
        self.assertEqual((code, len(lines)), (0, 1), lines)
        read_by_hand(repo.write("src/d.py").commit())
        code, lines, _ = self.strict(repo)  # control: HEAD is ahead of origin/main
        self.assertEqual((code, len(lines)), (0, 1), "a checkout ahead of origin/main was not judged as it is: %r" % lines)
        repo.git("checkout", "-q", "main")  # two commits short of origin/main
        result = self.strict(repo)
        self.unread(result, "behind")
        self.assertRegex(result[1][0], r"\b2\b", "the line does not name how many commits HEAD is behind")
        read_by_hand(repo.write("src/e.py").commit())  # one commit of its own, and still two short of origin/main
        result = self.strict(repo)
        self.unread(result, "behind")
        self.assertRegex(result[1][0], r"\b2\b", "a diverged checkout: the line does not name the 2 commits it lacks")

    def test_an_uncommitted_child_tree_is_unknown(self):
        for case, rel, staged in (("modified", "src/a.py", False), ("staged", "src/new.py", True),
                                  ("untracked", "src/loose.py", False)):
            with self.subTest(case=case):
                repo = self.child()
                if staged:
                    repo.write(rel, "new\n")
                else:
                    with open(os.path.join(repo.root, *rel.split("/")), "w", encoding="utf-8") as handle:
                        handle.write("changed\n")
                self.unread(self.strict(repo), "uncommitted")

    def test_the_last_line_names_the_child_and_parent_commits(self):
        parent = subprocess.run(["git", "-C", CHECKOUT, "rev-parse", "HEAD"], capture_output=True, text=True)
        named = parent.stdout.strip()[:7] if parent.returncode == 0 else "unknown"  # a red-run copy is no git checkout
        repo = self.child()
        read_by_hand(repo.write("src/b.py").commit())
        for stubs in ({}, {"slugs": ("slugs: out - 1 slug\n", 1)}):
            with self.subTest(stubs=sorted(stubs)):
                lines = self.strict(repo, **stubs)[1]
                self.assertTrue(lines, "strict printed nothing")
                for who, sha in (("child", commit_sha(repo.root, "HEAD")[:7]), ("parent", named)):
                    self.assertIn("%s %s" % (who, sha), lines[-1], "the last line lacks the %s commit" % who)

    def test_the_whole_command_fails_a_bare_child_and_leaves_its_tree_as_it_was(self):
        repo = Repo(self, origin=True).write("src/a.py").publish()
        config = tempfile.mkdtemp(prefix="config-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, config, True)
        env = {k: v for k, v in os.environ.items() if k not in FACTS_LIVE_ENV + ("BASE_SHA", "HEAD_SHA", "PR_BODY", "GITHUB_EVENT_PATH")}
        env["CLAUDE_CONFIG_DIR"] = config
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        watched = [os.path.splitdrive(os.path.realpath(d))[1].lstrip(os.sep) + os.sep
                   for d in (os.path.dirname(PROBES), repo.root)]

        def cache(*args):
            """(the finished `strict` run, the bytecode it wrote for lint/ and the child), with a fresh cache root."""
            prefix = tempfile.mkdtemp(prefix="pycache-", dir=RUN_FOLDER)
            self.addCleanup(shutil.rmtree, prefix, True)
            done = subprocess.run([sys.executable, PROBES, "strict", *args], capture_output=True, text=True,
                                  env=dict(env, PYTHONPYCACHEPREFIX=prefix), stdin=subprocess.DEVNULL)
            found = {os.path.relpath(os.path.join(folder, name), prefix)
                     for folder, _, files in os.walk(prefix) for name in files if name.endswith(".pyc")}
            return done, {path for path in found if any(part in path for part in watched)}

        _, eager = cache()  # no root: the usage line, after the imports at the top
        self.assertTrue(eager, "control: this cache root shows no bytecode of an import")

        def tree():
            return [p for p in listing(repo.root) if p.split(os.sep)[0] != ".git"]

        before = tree()
        done, written = cache(repo.root)
        lines = done.stdout.splitlines()
        self.assertEqual(done.returncode, 1, (done.stdout, done.stderr))
        self.assertEqual(sorted(written - eager), [], "strict wrote bytecode past what its top imports write")
        self.assertTrue(lines and lines[-1].startswith(self.FAIL), done.stdout)
        for group in ("layout", "ci"):
            self.assertTrue(any(group in line for line in lines[:-1]), "no %s line: %s" % (group, done.stdout))
        self.assertEqual(tree(), before, "strict made or removed a path in the child")
        status = subprocess.run(["git", "-C", repo.root, "status", "--porcelain"], capture_output=True, text=True, check=True)
        self.assertEqual(status.stdout, "", "strict changed a file in the child")


FIXTURE_PROBES_MD = """# probes

## Probes per group

| Group | Probe | In shape when |
| --- | --- | --- |
| Outcomes | restates | exit 0 <!-- probe:restates --> |
| Roles | `git log` | tests land first <!-- hand:tests-first --> |
| Verification | `git grep -n sleep` | no waiter loop <!-- hand:waiter-loops --> |
| Verification | list the screens | a check per screen, or no screen <!-- hand:screen-checks n/a --> |
| Tokens | none | `n/a (session)` <!-- none --> |
"""
FIXTURE_CI_SKILL = """# ci-hygiene

## Audit a repo

1. Does a rollup job exist? <!-- hand:rollup-job -->
2. Is the longest job measured over several runs? <!-- hand:longest-job -->
3. Is the last job `ci-done`? A repo no session waits on answers n/a.
   <!-- hand:ci-done n/a -->
4. Did the run use `pick_check.py`? <!-- probe:test-pick -->
"""
RUNS_PATH = "/repos/%s/actions/runs/" % FACTS_LIVE_REPO


def run_route(number, status):
    return json_route(200, {"id": number, "status": status, "conclusion": "success" if status == "completed" else None})


def jobs_route(number, jobs, total=None):
    """The jobs list of run `number` in GitHub's shape. `jobs`: (name, started, completed) with each time as MM:SS past
    10:00, or (name, None, None) for a skipped job. `total`: a total_count past the jobs sent."""
    at = lambda clock: clock and "2026-12-20T10:%sZ" % clock
    return json_route(200, {"total_count": total or len(jobs), "jobs": [
        # copy-of: tests/guard/s43884-run-cancel.py: GitHub names these job fields, and that guard fixture module is no import for a lint suite
        {"id": number * 100 + i, "run_id": number, "name": name, "status": "completed",
         "conclusion": "success" if start else "skipped", "started_at": at(start), "completed_at": at(end)}
        for i, (name, start, end) in enumerate(jobs)]})


def jobs_path(number):
    return "%s%d/jobs?per_page=100" % (RUNS_PATH, number)


# `suite (1)` is the last to end in both runs: 277 s with a lead of 127 s over `lint`, then 343 s with a lead of 133 s.
# `build` runs longest in run 11 and ends early. The rollup waits on every job, so it ends after them all.
RUN_JOBS = {
    11: (("lint", "00:00", "03:00"), ("suite (1)", "00:30", "05:07"), ("build", "00:00", "01:00"),
         ("e2e", None, None), ("all-jobs-passed", "05:10", "05:15")),
    12: (("all-jobs-passed", "06:15", "06:20"), ("suite (1)", "00:30", "06:13"), ("lint", "00:00", "04:00"),
         ("build", "00:00", "01:00")),
}
LAST_JOB = 'pass - "suite (1) ends last in both runs" (runs 11, 12)'
# A run where `lint` ends last: 360 s, with a lead of 53 s over `suite (1)`.
LINT_LAST = (("suite (1)", "00:30", "05:07"), ("lint", "00:00", "06:00"), ("all-jobs-passed", "06:05", "06:10"))
# Two run kinds, each with a job that the other kind lacks. That job ends last in its own kind.
DRAFT_RUN = (("lint", "00:00", "03:00"), ("draft-tests", "00:10", "04:00"), ("all-jobs-passed", "04:05", "04:10"))
QUEUE_RUN = (("lint", "00:00", "03:00"), ("queue-tests", "00:05", "08:00"), ("all-jobs-passed", "08:05", "08:10"))
# `suite` is the start of the name `suite (1)`. `suite (1)` ends last in the first of these runs, `suite` in the second.
SHARD_LAST = (("suite", "00:00", "03:00"), ("suite (1)", "00:30", "05:07"))
BARE_LAST = (("suite", "00:00", "06:00"), ("suite (1)", "00:30", "05:07"))


def job_routes(**changed):
    """The run and jobs routes of runs 11 and 12. `changed`: `run11` or `run12` to the jobs that run lists instead."""
    routes = {}
    for number, jobs in RUN_JOBS.items():
        routes[RUNS_PATH + str(number)] = run_route(number, "completed")
        routes[jobs_path(number)] = jobs_route(number, changed.get("run%d" % number, jobs))
    return routes


class FixedWait(StrictSteps, unittest.TestCase):
    """The fixed-wait group: lint/find_time_pinned.py over the child's whole tree, graded on what its `--check` fails on,
    on a `ui-wait` and on a `wait-cap` whose bound is its own written number. One item per file."""

    SLEEPS = "import time\n\n\ndef test_one():\n    time.sleep(6)\n    time.sleep(6)\n"
    ELAPSED = ("import time\n\n\ndef test_two():\n    start = time.monotonic()\n    work()\n"
               "    assert time.monotonic() - start < 1\n")
    KEPT = SLEEPS.replace("sleep(6)\n", "sleep(6)  # time-pinned-ok: an outside device\n")
    # A hang guard: a wait-cap to the finder.
    POLL = ("import time\n\n\ndef test_three():\n    end = time.monotonic() + 600\n    while not ready():\n"
            "        if time.monotonic() > end:\n            raise AssertionError\n        time.sleep(0.1)\n")

    # A UI wait with its own number: `ui-wait` to the finder (owner, 16:20 CST Dec 27, 2026).
    UI = ("import XCTest\nlet app = XCUIApplication()\n"
          "wait(for: [a], timeout: 5)\nwait(for: [b], timeout: 5)\n")

    # Wait-caps. A bound written in the file, as a number or a name bound to one, is a gap. A shared bound, defined
    # elsewhere, a poll interval and a loop that ends on progress are none. Line 2 of each holds the first gap.
    UPTIME = "ProcessInfo.processInfo.systemUptime - started"
    REPEATS = ("let started = ProcessInfo.processInfo.systemUptime\n"
               "repeat { step() } while !a && %(t)s < 60\n"
               "let bound = 60.0\n"
               "repeat { step() } while !b && %(t)s < bound\n"
               "repeat { step() } while !c && %(t)s < UIWait.hang\n"
               "repeat { Thread.sleep(forTimeInterval: 0.1) } while !d && %(t)s < UIWait.hang\n") % {"t": UPTIME}
    DO_WHILES = ("const start = Date.now();\n"
                 "do { step(); } while (!a() && Date.now() - start < 60000);\n"
                 "const bound = 60 * 1000;\n"
                 "do { step(); } while (!b() && Date.now() - start < bound);\n"
                 "do { step(); } while (!c() && Date.now() - start < HANG);\n")
    PY_CAPS = ("from shared import HANG\n"
               "p.wait(timeout=5)\n"
               "BOUND = 30\n"
               "q.get(timeout=BOUND)\n"
               "t.join(timeout=HANG)\n")
    JS_CAPS = ('import { HANG } from "./shared";\n'
               "await waitFor(ready, { timeout: 2000 });\n"
               "const BOUND = 2000;\n"
               "await waitFor(ready, { timeout: BOUND });\n"
               "await waitFor(ready, { timeout: HANG });\n")
    SWIFT_CAPS = ("import XCTest\n"
                  "wait(for: [a], timeout: 5)\n"
                  "let bound = 5.0\n"
                  "wait(for: [b], timeout: bound)\n"
                  "wait(for: [c], timeout: UIWait.hang)\n")
    NO_CAP_OF_ITS_OWN = ("let started = ProcessInfo.processInfo.systemUptime\n"
                         'let url = "http://x/*"\n'
                         "// repeat { step() } while !a && %(t)s < 60\n"
                         'let doc = """\nrepeat { step() } while !a && %(t)s < 60\n"""\n'
                         'let lone = "don\'t"\n'
                         "repeat { step() } while !done\n"
                         "repeat { step() } while !b && %(t)s < UIWait.hang\n") % {"t": UPTIME}

    def tree(self, files):
        repo = Repo(self)
        for path, text in files.items():
            repo.write(path, text)
        return repo

    def graded(self, files, code, verdict):
        """The item lines of the group on a child that holds `files`, after its exit code and verdict line."""
        got, out = self.tree(files).run("fixed-wait")
        self.assertEqual(got, code, out)
        self.assertRegex(head(out), r"^fixed-wait: %s( - |$)" % verdict)
        return out.splitlines()[1:]

    def unreadable(self, files):
        repo = self.tree(files)
        self.bytes_file(repo)
        return repo.run("fixed-wait")

    def bytes_file(self, repo):
        """Tracks a test file in `repo` that is not UTF-8, so the finder cannot read it."""
        os.makedirs(os.path.join(repo.root, "t"), exist_ok=True)
        with open(os.path.join(repo.root, "t", "test_bytes.py"), "wb") as handle:
            handle.write(b"# \xe9\n")
        repo.git("add", "t/test_bytes.py")

    def item(self, lines, path, category, count, first):
        found = [line for line in lines if line.startswith("  %s: " % path)]
        self.assertEqual(len(found), 1, "want one item line for %s: %r" % (path, lines))
        self.assertTrue(found[0].startswith("  %s: gap - " % path), found[0])
        self.assertRegex(found[0], r"(\b%s\W{1,3}%d\b|\b%d %s\b)" % (category, count, count, category),
                         "the line does not give the count of %s" % category)
        self.assertRegex(found[0], r"(:|\bline )%d\b" % first, "the line does not give the first line number")

    def test_each_file_with_a_fixed_wait_is_one_gap_item(self):
        lines = self.graded({"t/test_a.py": self.SLEEPS, "t/test_b.py": self.ELAPSED, "t/test_kept.py": self.KEPT,
                             "t/test_poll.py": self.POLL, "UITests/FlowTests.swift": self.UI,
                             "Tests/RepeatTests.swift": self.REPEATS, "Tests/CapTests.swift": self.SWIFT_CAPS,
                             "Tests/SharedTests.swift": self.NO_CAP_OF_ITS_OWN, "tests/loop.test.js": self.DO_WHILES,
                             "tests/caps.test.js": self.JS_CAPS, "t/test_caps.py": self.PY_CAPS}, 1, "out")
        self.assertEqual(len(lines), 8, "want a line for each of the eight files with a gap and no other: %r" % lines)
        for path in ("Tests/RepeatTests.swift", "Tests/CapTests.swift", "tests/loop.test.js", "tests/caps.test.js",
                     "t/test_caps.py"):
            self.item(lines, path, "wait-cap", 2, 2)
        self.item(lines, "UITests/FlowTests.swift", "ui-wait", 2, 3)
        self.item(lines, "t/test_a.py", "sleep", 2, 5)
        self.item(lines, "t/test_b.py", "elapsed-assert", 1, 7)

    def test_a_kept_sleep_and_a_capped_poll_are_no_gap(self):
        for case, text in (("the time-pinned-ok marker", self.KEPT), ("a capped poll", self.POLL)):
            with self.subTest(case=case):
                self.assertEqual(self.graded({"t/test_a.py": text}, 0, "in shape"), [])

    def test_a_child_with_no_test_file_is_na(self):
        self.graded({"README.md": "a child\n"}, 0, "n/a")

    def test_a_check_script_the_finder_reads_is_graded_with_no_test_file(self):
        probes = load_probes()
        import find_time_pinned as finder  # the module the probe imports
        own = finder.kind_of

        # A stand-in for the finder's file choice, so its text is Python here.
        def chosen(rel):
            return "python" if rel == "tools/smoke.sh" else own(rel)

        for case, text, code, verdict in (("a sleep", self.SLEEPS, 1, "out"), ("no wait", self.POLL, 0, "in shape")):
            with self.subTest(case=case), mock.patch.object(finder, "kind_of", chosen):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    got = probes.main(["fixed-wait", self.tree({"tools/smoke.sh": text}).root])
                out = out.getvalue()
                self.assertEqual(got, code, out)
                self.assertRegex(head(out), r"^fixed-wait: %s( - |$)" % verdict)
                if code:
                    self.item(out.splitlines()[1:], "tools/smoke.sh", "sleep", 2, 5)

    def test_a_file_the_finder_cannot_read_is_unknown_unless_a_gap_stands(self):
        with self.subTest(case="alone"):
            code, out = self.unreadable({"t/test_ok.py": self.POLL})
            self.assertEqual(code, 2, out)
            self.assertTrue(head(out).startswith("fixed-wait: unknown"), out)
            self.assertIn("t/test_bytes.py", out)
        with self.subTest(case="beside a gap"):
            code, out = self.unreadable({"t/test_a.py": self.SLEEPS})
            self.assertEqual(code, 1, out)
            self.assertTrue(head(out).startswith("fixed-wait: out"), out)
            self.assertIn("t/test_a.py: gap - ", out)
            self.assertIn("t/test_bytes.py", out)

    def warned(self, lines, *paths):
        """One `warning: fixed-wait:` line of a strict run for each of `paths`, in order, and no other."""
        found = [line for line in lines if line.startswith("warning: fixed-wait:")]
        self.assertEqual(len(found), len(paths), "want a warning line per file: %r" % lines)
        for path, line in zip(paths, found):
            self.assertIn(path, line, lines)

    def test_strict_warns_for_each_file_and_counts_no_miss(self):
        # Written before `child`, which commits them: a commit after the hand readings makes those stale.
        repo = Repo(self, origin=True).write("t/test_a.py", self.SLEEPS).write("t/test_b.py", self.ELAPSED)
        code, lines, _ = self.strict(self.child(repo=repo), real=("fixed-wait",))
        self.assertEqual(code, 0, "a warning group failed strict: %r" % lines)
        self.warned(lines, "t/test_a.py", "t/test_b.py")
        self.assertEqual(len(lines), 3, "want the two warnings and the last line: %r" % lines)
        self.assertTrue(lines[-1].startswith(self.PASS), lines)

    def test_strict_warns_for_a_file_the_finder_cannot_read_and_passes(self):
        repo = Repo(self, origin=True)
        self.bytes_file(repo)
        code, lines, _ = self.strict(self.child(repo=repo), real=("fixed-wait",))
        self.assertEqual(code, 0, "a warning group's unread file failed strict: %r" % lines)
        self.assertIn("t/test_bytes.py", "\n".join(line for line in lines if line.startswith("warning: ")),
                      "no warning names the unread file: %r" % lines)
        self.assertTrue(lines[-1].startswith(self.PASS), lines)

    def test_strict_counts_another_groups_miss_beside_the_warning(self):
        repo = Repo(self, origin=True).write("t/test_a.py", self.SLEEPS)
        code, lines, _ = self.strict(self.child(repo=repo), real=("fixed-wait",),
                                     layout=("layout: out\n  src: gap - planted\n", 1))
        self.counted((code, lines), 1)
        self.warned(lines, "t/test_a.py")

    def test_parent_warns_for_a_fixed_wait_and_does_not_go_red(self):
        code, out = ParentRun.only(self, "fixed-wait", self.tree({"t/test_a.py": self.SLEEPS}))
        self.assertEqual(code, 0, "a warning group turned the parent run red: " + out)
        found = ReportOnly.warnings(out)
        self.assertEqual(len(found), 1, "want one CI warning: " + out)
        self.assertTrue(found[0].startswith("::warning title=fixed-wait (report only)::"), found[0])
        self.assertIn("t/test_a.py", found[0])

    def test_the_group_is_registered_and_has_its_row_in_probes_md(self):
        probes = load_probes()
        self.assertIn("fixed-wait", probes.GROUPS)
        self.assertRegex(probes.__doc__, r"(?m)^fixed-wait: ")
        with open(PROBES_MD, encoding="utf-8") as handle:
            rows = [line for line in handle.read().splitlines() if "<!-- probe:fixed-wait -->" in line]
        self.assertEqual(len(rows), 1, "probes.md has no one row marked probe:fixed-wait")
        self.assertIn("compliance_probes.py fixed-wait", rows[0])


def graded_warnings(source):
    """(the check names of the functions of `source` that return the warning grade, how many "warning" literals it holds).
    A function's check name is its own name with hyphens."""
    nodes = list(ast.walk(ast.parse(source)))
    names = {f.name.replace("_", "-") for f in nodes if isinstance(f, ast.FunctionDef)
             for r in ast.walk(f) if isinstance(r, ast.Return) and r.value is not None
             for n in ast.walk(r.value) if isinstance(n, ast.Name) and n.id == "WARNING_GRADE"}
    return names, sum(isinstance(n, ast.Constant) and n.value == "warning" for n in nodes)


def unmapped_warnings(probes, source, groups, hand):
    """Each warning check with no entry in `probes.WARNING_STEPS`: a warning group, a `warn` hand row, or a graded one."""
    names = set(groups) | {rid for rid, row in hand.items() if row.warn} | graded_warnings(source)[0]
    return sorted(names - set(getattr(probes, "WARNING_STEPS", {})))


class WarningSteps(unittest.TestCase):
    """Every warning check has a roadmap step that waits for its verdict, or its recorded verdict."""

    def real(self):
        probes = load_probes()
        with open(probes.__file__, encoding="utf-8") as handle:
            source = handle.read()
        hand = {}
        for rel, heading, row in probes.HAND_FILES:
            with open(os.path.join(os.path.dirname(HERE), *rel.split("/")), encoding="utf-8") as handle:
                hand.update(probes.hand_rows(handle.read(), heading, row))
        return probes, source, hand

    def test_each_warning_check_in_the_code_names_its_trial_step_or_its_verdict(self):
        probes, source, hand = self.real()
        self.assertTrue([r for r in hand.values() if r.warn] and probes.WARNING_GROUPS, "scope: no warning check was read")
        self.assertEqual(unmapped_warnings(probes, source, probes.WARNING_GROUPS, hand), [],
                         "these warning checks have no step id in WARNING_STEPS")
        steps = getattr(probes, "WARNING_STEPS", {})
        # copy-of: lint/compliance_probes.py: the test pins the names as its oracle, so a dropped entry goes red
        for name in ("fixed-wait", "ui-wait", "presses-never-wait", "save-tests", "route-trips", "screen-requests",
                     "github-route"):
            with self.subTest(name):
                self.assertRegex(str(steps.get(name)), r"^(trial-%s$|verdict: )" % name)

    def test_the_graded_warning_is_one_named_constant(self):
        probes, source, _hand = self.real()
        self.assertEqual(getattr(probes, "WARNING_GRADE", None), "warning")
        names, literals = graded_warnings(source)
        self.assertEqual(literals, 1, 'a "warning" literal outside WARNING_GRADE escapes the step check')
        self.assertIn("ui-wait", names, "scope: ui_wait was not read as a graded warning")

    def test_a_new_warning_check_with_no_step_is_named(self):
        probes, source, hand = self.real()
        planted = source + '''
def planted_check(root):
    return WARNING_GRADE, "why"


def planted_reader(grade):
    return grade == 1
'''
        row = probes.HandRow(False, "words", 0, (), True)
        got = unmapped_warnings(probes, planted, probes.WARNING_GROUPS + ("planted-group",),
                                dict(hand, **{"planted-row": row}))
        for name in ("planted-check", "planted-group", "planted-row"):
            self.assertIn(name, got)
        self.assertNotIn("planted-reader", got)


# Retired names, built from parts: lint/check_retired_names.py refuses them in this file.
OLD_PROOF = "red" + " proof"
OLD_PROOF_PATH = "red" + "-proof"
OLD_WORD = "owner's" + " word"
OLD_HELPER = "sub" + "agent"
EVERYDAY = ("owner " + "word", "waiting " + "page", "hand" + "over")


class ChildNamesSteps(StrictSteps):
    """A pushed, clean child, so that each name in it is on an old line, and `words` is the one real group."""

    def pushed(self, *files):
        repo = Repo(self, origin=True)
        for rel, text in files:
            repo.write(rel, text)
        return self.child(repo=repo)  # its base commit holds `files`, so the hand readings stay fresh

    def scope(self):
        with open(os.path.join(os.path.dirname(HERE), "GLOSSARY.md"), encoding="utf-8") as handle:
            table = {row[0] for row in check_retired_names.retired_rows(handle.read())}
        self.assertLessEqual({OLD_PROOF, OLD_PROOF_PATH, OLD_WORD, OLD_HELPER}, table, "scope: the table lost a name")
        self.assertFalse(table & set(EVERYDAY), "scope: an everyday word is in the table")

    def counted_names(self, result, *found):
        """One miss for each of `found`, each a (name, `path:line`) pair that the output holds."""
        code, lines = result[0], result[1]
        out = "\n".join(lines)
        for name, place in found:
            self.assertRegex(out, "(?i)%s: %s " % (re.escape(name), re.escape(place)), "no row names %s" % place)
        self.assertEqual(code, 1, out)
        self.assertTrue(lines[-1].startswith(self.FAIL + "%d miss(es), 0 unknown;" % len(found)), out)


class ChildOldNames(ChildNamesSteps, unittest.TestCase):
    """`words` reads the parent's retired names over a child's whole code and rule files (step child-screen-rows).
    A planted file takes a name other than src/a.py, which `child` writes over."""

    def names(self, *files):
        return self.strict(self.pushed(*files), real=("words",))

    def test_a_retired_name_on_an_old_line_of_code_or_a_rule_file_is_a_miss(self):
        self.scope()
        for label, rel, text, name, line in (
                ("a Python comment", "src/checks.py", "# a %s comes first\n" % OLD_PROOF, OLD_PROOF, 1),
                ("CLAUDE.md", "CLAUDE.md", "# App\n\n- Show a %s.\n" % OLD_PROOF, OLD_PROOF, 3),
                ("a path rule", ".claude/rules/ios.md", "Show a %s.\n" % OLD_PROOF, OLD_PROOF, 1),
                ("a shell comment", "tools/build.sh", "#!/bin/sh\n# the %s run\n" % OLD_PROOF, OLD_PROOF, 2),
                ("a Swift test", "AppTests/A.swift", "// these cases are the %s\n" % OLD_PROOF, OLD_PROOF, 1),
                ("inside a longer word", "src/a.js", "const run_%s_id = 1;\n" % OLD_HELPER, OLD_HELPER, 1),
                ("a whole-word name", "web/a.js", "// this needs the %s\n" % OLD_WORD, OLD_WORD, 1),
                ("after a comment opener in a string", "web/a.js",
                 'const u = "http://x/*"; // the %s step\n' % OLD_PROOF, OLD_PROOF, 1),
                ("after a lone quote in JSX text", "web/A.tsx",
                 "export const A = () => <p>Don't stop</p>;\n// the %s step\n" % OLD_PROOF, OLD_PROOF, 2),
                ("in a multi-line template literal", "web/a.js", "const s = `\n  the %s step\n`;\n" % OLD_PROOF, OLD_PROOF, 2),
                ("outside the owner's quotes", "src/z.py",
                 '# owner, 2026-01-02: "yes", so keep the %s\n' % OLD_PROOF, OLD_PROOF, 1),
                ("a child with its own glossary", "src/b.py", "# a %s\n" % OLD_PROOF, OLD_PROOF, 1),
                ("a rule file that names generated files", "CLAUDE.md",
                 "Do not edit generated files.\nShow a %s.\n" % OLD_PROOF, OLD_PROOF, 2),
                ("a path rule that says it is generated", ".claude/rules/gen.md",
                 "Generated. Do not edit.\nShow a %s.\n" % OLD_PROOF, OLD_PROOF, 2)):
            with self.subTest(label):
                files = [(rel, text)]
                if label == "a child with its own glossary":
                    files.append(("GLOSSARY.md", "# Glossary\n\n## Terms\n\n| Term | Meaning | Home | Not |\n|---|---|---|---|\n"
                                                 "| tally | A count. | `README.md` | - |\n"))
                self.counted_names(self.names(*files), (name, "%s:%d" % (rel, line)))

    def test_a_retired_name_in_an_old_path_is_a_miss(self):
        self.scope()
        self.counted_names(self.names(("scripts/%s.sh" % OLD_PROOF_PATH, "#!/bin/sh\n")),
                           (OLD_PROOF_PATH, "scripts/%s.sh:-" % OLD_PROOF_PATH))

    def test_each_retired_name_is_its_own_miss(self):
        self.scope()
        self.counted_names(self.names(("src/z.py", "# a %s\n\n# the %s\n" % (OLD_PROOF, OLD_WORD))),
                           (OLD_PROOF, "src/z.py:1"), (OLD_WORD, "src/z.py:3"))

    def test_a_file_the_name_scan_cannot_read_is_unknown(self):
        repo = Repo(self, origin=True)
        os.makedirs(os.path.join(repo.root, "src"))
        # A link to itself: no account can open it, so the case holds as root too.
        os.symlink("loop.py", os.path.join(repo.root, "src", "loop.py"))
        repo.git("add", "src/loop.py")
        result = self.strict(self.child(repo=repo), real=("words",))
        self.assertRegex("\n".join(result[1]), r"(?m)^words: .*src/loop\.py cannot be read", "an unread file passed as clean")
        self.unread(result, "words", "src/loop.py")

    def test_what_is_no_retired_name_of_the_child_passes(self):
        self.scope()
        everyday = "".join("# the %s\n" % word for word in EVERYDAY)
        for label, rel, text in (
                ("the owner's quoted words", "src/z.py", '# owner, 2026-01-02 10:00 CST: "show the %s first"\n' % OLD_PROOF),
                ("quoted words in a rule file", "CLAUDE.md", '- Cases run (owner, 2026-01-02: "no %s, no merge").\n' % OLD_PROOF),
                ("a marked fixture line", "tests/test_names.py",
                 'GONE = "%s"  # glossary-ok: the case checks that the name is gone\n' % OLD_PROOF),
                ("inside another word", "src/z.py", "# a %s\n" % ("shared " + "proof")),
                ("Claude Code's own key", "src/z.py", "kind = data['%s_type']\n" % OLD_HELPER),
                ("docs", "docs/a.md", "A %s.\n" % OLD_PROOF),
                ("records", "records/a.md", "A %s.\n" % OLD_PROOF),
                ("a README", "README.md", "A %s.\n" % OLD_PROOF),
                ("everyday words on old lines", "src/z.py", everyday),
                ("everyday words in a rule file", "CLAUDE.md", everyday.replace("# ", "- ")),
                ("a cite by time of day", "src/z.py", '# owner, 14:07 CST: "show the %s first"\n' % OLD_PROOF),
                ("a name that runs on with a hyphen", "src/z.py", "# the %s-forms ruling\n" % OLD_WORD),
                ("a lock file", "package-lock.json", '{"name": "%s"}\n' % OLD_PROOF_PATH),
                ("another lock file", "pnpm-lock.yaml", "name: %s\n" % OLD_PROOF_PATH),
                ("a minified file", "web/a.min.js", "var a='%s';\n" % OLD_PROOF),
                ("a build output", "dist/app.js", "// the %s\n" % OLD_PROOF),
                ("a generated file", "src/api.py", "# Code generated by a tool. DO NOT EDIT.\n# the %s\n" % OLD_PROOF),
                ("an installed skill", ".claude/skills/x/scripts/a.py", "# the %s\n" % OLD_PROOF)):
            with self.subTest(label):
                code, lines = self.names((rel, text))[:2]
                self.assertEqual((code, len(lines)), (0, 1), "%s: %r" % (label, lines))

    def test_a_change_run_is_not_red_on_an_old_line(self):
        self.scope()
        repo = self.pushed(("src/z.py", "# a %s\n" % OLD_PROOF), ("CLAUDE.md", "Show a %s.\n" % OLD_PROOF))
        repo.branch("lane").write("src/b.py", "NEW = 2\n").commit("change")
        code, out = repo.run("words")
        self.assertEqual((code, head(out), hits(out)), (0, "words: in shape", []), out)

    def test_a_words_run_with_no_base_reads_the_retired_names_over_the_tree(self):
        self.scope()
        repo = Repo(self).write("src/z.py", "# a %s\n" % OLD_PROOF)
        # A cite by time of day, with no date, keeps the quoted words too.
        repo.write("src/q.py", '# owner, 14:07 CST: "show the %s first"\n' % OLD_PROOF)
        # A repo's own dot folder is read, and a tool's copy in one is not.
        own = (".claude/hooks/a.py", ".githooks/pre-push.sh", ".github/scripts/a.py")
        for rel in own + (".claude/skills/x/a.py", ".gemini/skills/x/a.py", ".github/skills/x/a.py"):
            repo.write(rel, "# the %s\n" % OLD_PROOF)
        code, out = repo.run("words")
        self.assertEqual(sorted((name.lower(), rel, line) for name, rel, line in hits(out)),
                         [(OLD_PROOF, rel, "1") for rel in own + ("src/z.py",)], out)
        self.assertEqual((code, head(out)), (1, "words: out"), out)


class ChildScreenStrict(ChildNamesSteps, unittest.TestCase):
    """`strict` counts each gap of the child-screen-rows groups as a miss of its own."""

    def gaps(self, group, files, misses, *named, make=None):
        repo = Repo(self, origin=True)
        if make:
            make(repo)
        for rel, text in files:
            repo.write(rel, text)
        self.child(repo=repo)
        code, lines = self.strict(repo, real=(group,))[:2]
        out = "\n".join(lines)
        for part in named:
            self.assertIn(part, out)
        self.assertEqual(code, 1, out)
        self.assertTrue(lines[-1].startswith(self.FAIL + "%d miss(es), 0 unknown;" % misses), out)

    SCREENS = ((".claude/shoot.json", SHOOT), ("src/tokens.css", "x\n"), ("ios/App.swift", Design.CLEAN_SWIFT))

    def test_a_test_run_in_a_shebang_file_is_one_miss(self):
        self.gaps("ios", [("bin/uitest", "#!/bin/sh\nxcodebuild test -scheme Tally\n")], 1,
                  "test diagnostics: gap - bin/uitest ", make=write_starter)

    def test_each_hidden_screen_file_is_a_miss(self):
        self.gaps("design", [*self.SCREENS, (".ste-lint-exclude", "web/**\n"), ("web/A.html", "<p>Save.</p>\n"),
                             ("web/B.html", "<p>Save.</p>\n")], 2,
                  "hides screen file web/A.html", "hides screen file web/B.html")

    def test_an_own_screenshot_command_is_one_miss(self):
        self.gaps("design", [*self.SCREENS, ("scripts/screenshot.mjs", "await page.screenshot();\n")], 1,
                  "own command beside .claude/shoot.json: scripts/screenshot.mjs")

    def test_each_own_tool_copy_is_a_miss(self):
        self.gaps("design", [*self.SCREENS, ("tools/screen-check.sh", "#!/bin/sh\n"),
                             ("scripts/duo-fold.sh", "#!/bin/sh\n")], 2,
                  "own shared tool: gap - tools/screen-check.sh", "own shared tool: gap - scripts/duo-fold.sh")


class HandSteps(StrictSteps):
    """The steps of the cases that read a parent's hand rows."""

    def parent(self, probes_md=FIXTURE_PROBES_MD, ci_skill=FIXTURE_CI_SKILL):
        repo = Repo(self)
        for rel, text in zip(SKILL_FILES, (probes_md, ci_skill)):
            repo.write(rel, text)
        return repo.write("lint/keep.txt").commit("parent")

    def judged(self, parent, change=None, extra=(), repo=None, env=None, score="in shape"):
        """(child, result) of strict on a child whose readings are the default ones with `change` and `extra`."""
        repo = repo or Repo(self, origin=True)
        repo.write("src/a.py").write(".github/workflows/checks.yml", "on:\n  pull_request:\n").commit("base")
        read_by_hand(repo, parent.root, change, extra, score)
        repo.git("push", "-q", "origin", "main")
        return repo, self.strict(repo, parent=parent.root, env=env)

    def passed(self, result, count, *printed):
        """Exit 0, one line for each of `printed` (an id), then the pass line with `count` rows read by hand."""
        code, lines = result[0], result[1]
        self.assertEqual((code, len(lines)), (0, len(printed) + 1), "want exit 0 and the pass line: %r" % (result[:2],))
        for rid in printed:
            self.assertEqual(len([line for line in lines[:-1] if rid in line]), 1, lines)
        self.assertTrue(lines[-1].startswith("%s%d read by hand; child " % (self.PASS, count)), lines)

    def refused(self, result, rid, reason):
        """Exit 2, one line that holds `rid` and matches `reason`, then the unknown line. No other line."""
        code, lines = result[0], result[1]
        self.assertEqual((code, len(lines)), (2, 2), "want one unknown line and the last line, exit 2: %r" % (result[:2],))
        self.assertIn(rid, lines[0], lines)
        self.assertRegex(lines[0].lower(), reason, lines)
        self.assertTrue(lines[-1].startswith("strict: unknown - "), lines)

    def warned(self, result, rid, said):
        """Exit 0, one `warning: hand: <rid>:` line that matches `said`, then the pass line. No other line."""
        code, lines = result[0], result[1]
        self.assertEqual((code, len(lines)), (0, 2), "want one warning line and the pass line, exit 0: %r" % (result[:2],))
        self.assertTrue(lines[0].startswith("warning: hand: %s: " % rid), "the warn row's line is no warning: %r" % lines)
        self.assertRegex(lines[0].lower(), said, lines)
        self.assertTrue(lines[-1].startswith(self.PASS), "a warn row was counted: %r" % lines)


class HandRows(HandSteps, unittest.TestCase):
    """The hand rows of `strict`: one reading per marker, read back from the child's scorecard, each with a source the tool
    checks. Most cases read a fixture parent, so a case states which rows exist."""

    def test_a_child_with_every_row_read_passes(self):
        real = Repo(self)
        for rel in SKILL_FILES:
            with open(os.path.join(CHECKOUT, *rel.split("/")), encoding="utf-8") as handle:
                real.write(rel, handle.read())
        real.write("lint/keep.txt").commit("parent")
        repo, result = self.judged(real)
        ids = marked(real.root)
        self.passed(result, len(ids))
        self.assertTrue(ids, "the skill files mark no hand row")
        self.assertIn("parent %s" % parent_sha(real.root)[:7], result[1][-1])

    def test_the_audit_asks_by_hand_about_a_queue_run_that_a_scope_output_narrows(self):
        probes = load_probes()
        rows = {}
        for rel, heading, mark in probes.HAND_FILES:
            with open(os.path.join(CHECKOUT, *rel.split("/")), encoding="utf-8") as handle:
                rows.update(probes.hand_rows(handle.read(), heading, mark))
        self.assertIn("ci-queue-narrowing", rows)
        self.assertTrue(marked(CHECKOUT)["ci-queue-narrowing"], "a repo with no narrowing cannot answer n/a")

    def test_each_evidence_form_is_read(self):
        parent = self.parent()
        subject = "add the evidence file"
        for case, rid, reading, printed in (
                ("path", "tests-first", READING, ()),
                ("two cited lines", "tests-first", 'pass - "%s" (%s:1, %s:2)' % (EVIDENCE_QUOTE, EVIDENCE, EVIDENCE), ()),
                ("a quote with a pipe", "tests-first", 'pass - "holds a | pipe in the line" (%s:3)' % EVIDENCE, ()),
                ("commit", "rollup-job", 'pass - "%s" (commit {sha})' % subject, ()),
                ("ran", "longest-job", 'pass - "12 passed, 0 failed" (ran make test)', ("longest-job",)),
                ("n/a where allowed", "screen-checks", "pass - n/a: the repo has no screen", ("screen-checks",)),
                ("ran with an open parenthesis", "longest-job", 'pass - "no hits at all here" (ran grep -rn "sleep(" src)',
                 ('longest-job: ran grep -rn "sleep(" src - ',)),
                ("ran with a closing parenthesis in single quotes", "longest-job",
                 'pass - "no hits at all here" (ran grep -rn \'sleep)\' src)', ("longest-job: ran grep -rn 'sleep)' src - ",)),
                ("ran with a substitution", "longest-job", 'pass - "12 passed, 0 failed" (ran echo $(date))',
                 ("longest-job: ran echo $(date) - ",))):
            with self.subTest(form=case):
                child = Repo(self, origin=True)
                child.write(EVIDENCE, "%s\na second line\nholds a | pipe in the line\n" % EVIDENCE_QUOTE).commit(subject)
                reading = reading.replace("{sha}", commit_sha(child.root, "HEAD"))
                self.passed(self.judged(parent, {rid: reading}, repo=child)[1], 6, *printed)

    def test_two_finished_runs_are_read(self):
        parent = self.parent()
        routes = {RUNS_PATH + str(n): run_route(n, "completed") for n in (11, 12)}
        asked = []
        result = self.runs_result(parent, "11, 12", routes, {"GITHUB_TOKEN": "test-token"}, asked=asked)
        self.passed(result, 6)
        self.assertFalse([url for url in asked if "/jobs" in url], "a row with no job check read the jobs: %r" % asked)
        with self.subTest(case="ci-longest-job: the named job ends last, and its seconds and lead are printed"):
            asked = []
            code, lines, _ = self.runs_result(self.longest_parent(), "11, 12", job_routes(),
                                              {"GITHUB_TOKEN": "test-token"}, "ci-longest-job", LAST_JOB, asked)
            self.assertEqual(code, 0, lines)
            self.assertTrue(lines[-1].startswith("%s6 read by hand; child " % self.PASS), lines)
            said = "\n".join(line for line in lines[:-1] if "ci-longest-job" in line)
            self.assertIn("suite (1)", said, "no line names the job the run waits on: %r" % lines)
            for seconds, what in ((277, "run 11 seconds"), (127, "run 11 lead"), (343, "run 12 seconds"),
                                  (133, "run 12 lead")):
                self.assertRegex(said, r"(?<![0-9])%d ?s(?![a-z])" % seconds, "the line lacks the %s: %r" % (what, lines))
            want = [RUNS_PATH + "11", RUNS_PATH + "12", jobs_path(11), jobs_path(12)]
            self.assertEqual(sorted(url[len(GITHUB_API):] for url in asked), sorted(want),
                             "strict did not read just the cited runs and one page of each run's jobs")
        # Each entry of `last`: the job one run ends on, its seconds and its lead over the next job.
        for case, quote, routes, last in (
                ("the cited runs end on different jobs, and the quote names both",
                 "suite (1) and lint each end last in a run", job_routes(run12=LINT_LAST),
                 (("suite (1)", 277, 127), ("lint", 360, 53))),
                ("each run kind has its own last job, and the quote names both",
                 "draft-tests and queue-tests each end their run", job_routes(run11=DRAFT_RUN, run12=QUEUE_RUN),
                 (("draft-tests", 230, 60), ("queue-tests", 475, 300))),
                ("the quote names a job and a second job whose name starts with it",
                 "suite (1) and suite each end last in a run", job_routes(run11=SHARD_LAST, run12=BARE_LAST),
                 (("suite (1)", 277, 127), ("suite", 360, 53)))):
            with self.subTest(case="ci-longest-job: " + case):
                code, lines, _ = self.runs_result(self.longest_parent(), "11, 12", routes, {"GITHUB_TOKEN": "test-token"},
                                                  "ci-longest-job", 'pass - "%s" (runs 11, 12)' % quote)
                self.assertEqual(code, 0, "a quote that names each job a cited run ends on was not proven: %r" % lines)
                for name, seconds, lead in last:
                    said = [line for line in lines[:-1] if name in line and
                            all(re.search(r"(?<![0-9])%d ?s(?![a-z])" % n, line) for n in (seconds, lead))]
                    self.assertTrue(said, "no line gives %s its %d s and its %d s lead: %r" % (name, seconds, lead, lines))

    def longest_parent(self):
        """The fixture parent with its longest-job row under the id that strict checks against the runs' jobs."""
        skill = FIXTURE_CI_SKILL.replace("hand:longest-job", "hand:ci-longest-job")
        self.assertNotEqual(skill, FIXTURE_CI_SKILL, "the fixture text moved")
        return self.parent(ci_skill=skill)

    def runs_result(self, parent, ids, routes, env, rid="longest-job", reading=None, asked=None):
        repo = Repo(self, origin=True)
        repo.write("src/a.py").write(".github/workflows/checks.yml", "on:\n  pull_request:\n").commit("base")
        read_by_hand(repo, parent.root, {rid: reading or 'pass - "both runs took 4 minutes" (runs %s)' % ids})
        repo.git("push", "-q", "origin", "main")
        repo.git("remote", "set-url", "origin", "https://github.com/%s.git" % FACTS_LIVE_REPO)
        with github_reads_to_stub(self, routes, asked=asked):
            return self.strict(repo, parent=parent.root, env=env)

    def test_a_runs_reading_that_the_api_does_not_prove_is_unknown(self):
        parent = self.parent()
        done = {RUNS_PATH + str(n): run_route(n, "completed") for n in (11, 12)}
        token = {"GITHUB_TOKEN": "test-token"}
        for case, ids, routes, env, reason in (
                ("one run", "11", done, token, r"two|2 or more|at least 2"),
                ("an unfinished run", "11, 12", dict(done, **{RUNS_PATH + "12": run_route(12, "in_progress")}), token, r"finished"),
                ("a run the repo lacks", "11, 99", done, token, r"\b99\b"),
                ("no token", "11, 12", done, None, r"token")):
            with self.subTest(case=case):
                self.refused(self.runs_result(parent, ids, routes, env), "longest-job", reason)
        waited = self.longest_parent()
        for case, reading, routes, reason in (
                ("the named job is not last in one run", LAST_JOB, job_routes(run12=LINT_LAST), r"\blint\b"),
                ("the quote names two jobs and leaves out one that a run ends on",
                 'pass - "suite (1) and build take the longest" (runs 11, 12)', job_routes(run12=LINT_LAST), r"\blint\b"),
                ("the quote names only a job whose name starts with the last job's name",
                 LAST_JOB, job_routes(run11=BARE_LAST, run12=BARE_LAST), r"\bsuite\b(?! \(1\))"),
                ("the named job is last in no run", 'pass - "build is the longest job" (runs 11, 12)', job_routes(),
                 r"suite \(1\)"),
                ("the reading names no job of the runs", 'pass - "the tests end last here" (runs 11, 12)', job_routes(),
                 r"suite \(1\)"),
                ("the jobs of a run cannot be read", LAST_JOB,
                 dict(job_routes(), **{jobs_path(12): json_route(500, {})}), r"\b500\b|jobs"),
                ("the jobs list is cut short", LAST_JOB,
                 dict(job_routes(), **{jobs_path(12): jobs_route(12, RUN_JOBS[12], total=150)}), r"jobs")):
            with self.subTest(case="ci-longest-job: " + case):
                self.refused(self.runs_result(waited, "11, 12", routes, token, "ci-longest-job", reading),
                             "ci-longest-job", reason)

    def test_a_reading_the_tool_cannot_verify_is_unknown(self):
        parent = self.parent()
        short = "evidence"
        for case, rid, reading, reason in (
                ("untracked file", "tests-first", 'pass - "%s" (docs/none.md:1)' % EVIDENCE_QUOTE, r"track"),
                ("the scorecard cited", "tests-first", 'pass - "Compliance scorecard" (%s:1)' % kind_path("scorecard"), r"scorecard"),
                ("quote under 12 characters", "tests-first", 'pass - "%s" (%s:1)' % (short, EVIDENCE), r"\b12\b|short"),
                ("quote not on the first line", "tests-first", 'pass - "a quote that is not there" (%s:1)' % EVIDENCE, r"quote"),
                ("a later line that is not there", "tests-first",
                 'pass - "%s" (%s:1, %s:99)' % (EVIDENCE_QUOTE, EVIDENCE, EVIDENCE), r"\b99\b"),
                ("a commit that does not resolve", "rollup-job", 'pass - "a subject line" (commit %s)' % ("d" * 40), r"d{7}"),
                ("ran with no command", "longest-job", 'pass - "12 passed, 0 failed" (ran )', r"command"),
                ("ran with no closing parenthesis", "longest-job", 'pass - "12 passed, 0 failed" (ran make test',
                 r"source|form|cite"),
                ("ran and then a bad second source", "longest-job",
                 'pass - "12 passed, 0 failed" (ran make test) (no/such.py:999)', r"source|form|cite"),
                ("ran and then more text", "longest-job",
                 'pass - "12 passed, 0 failed" (ran make test) but one suite was skipped (see log)', r"source|form|cite"),
                ("ran closed only by a parenthesis of the command", "longest-job",
                 'pass - "12 passed, 0 failed" (ran echo $(date)', r"source|form|cite"),
                ("ran with an empty quote","longest-job", 'pass - "" (ran make test)', r"quote"),
                ("no source", "tests-first", "pass - it looks fine to me", r"source|form|cite"),
                ("n/a where not allowed", "tests-first", "pass - n/a: not wanted", r"n/a")):
            with self.subTest(case=case):
                self.refused(self.judged(parent, {rid: reading})[1], rid, reason)

    def test_the_ids_of_the_readings_and_the_markers_must_match(self):
        parent = self.parent()
        for case, change, extra, rid, reason in (
                ("missing", {"tests-first": None}, (), "tests-first", r"missing|no reading"),
                ("duplicate", None, (("tests-first", READING),), "tests-first", r"duplicate|twice|2 readings|two readings"),
                ("unknown id", None, (("no-such-row", READING),), "no-such-row", r"unknown id|no marker|no row")):
            with self.subTest(case=case):
                self.refused(self.judged(parent, change, extra)[1], rid, reason)
        later = "<!-- hand:ci-done n/a -->"
        for case, gap in (("a marker after a blank line in its item", "\n\n   "),
                          ("a marker after an unindented line in its item", "\nand on.\n   "),
                          ("a marker after a `#` line in a fenced block of its item",
                           "\n\n   ```sh\n# a comment, no heading\n   ```\n   ")):
            with self.subTest(case=case):
                skill = FIXTURE_CI_SKILL.replace("\n   " + later, gap + later)
                self.assertNotEqual(skill, FIXTURE_CI_SKILL, "the fixture text moved, so this case changed nothing")
                self.passed(self.judged(self.parent(ci_skill=skill))[1], 6)
        with self.subTest(case="no marker at all"):
            bare = self.parent(HAND_MARK.sub("", FIXTURE_PROBES_MD), HAND_MARK.sub("", FIXTURE_CI_SKILL))
            code, lines, _ = self.judged(bare)[1]
            self.assertEqual(code, 2, lines)
            self.assertTrue(any("marker" in line.lower() for line in lines[:-1]), "no line says there is no marker: %r" % lines)

    def test_a_hand_reading_that_is_not_a_pass_is_a_miss(self):
        parent = self.parent()
        for grade in ("gap", "partial", "out"):
            with self.subTest(grade=grade):
                reading = "%s - no test lands first (%s:1)" % (grade, EVIDENCE)
                self.missed(self.judged(parent, {"tests-first": reading})[1], "tests-first", grade)
        with self.subTest(case="the group line's own score is out, every reading pass"):
            code, lines, _ = self.judged(parent, score="out")[1]
            self.assertIn(code, (1, 2), "strict passed a hand group that scores out: %r" % lines)
            self.assertFalse([line for line in lines if line.startswith(self.PASS)], lines)
            self.assertTrue(any(line.startswith("hand") for line in lines[:-1]), "no hand line says why: %r" % lines)
        with self.subTest(case="a hand pass never overrides a probe"):
            repo, _ = self.judged(parent)
            self.missed(self.strict(repo, parent=parent.root, slugs=("slugs: out - 1 slug\n", 1)), "slugs", "out")
        warn = self.parent(FIXTURE_PROBES_MD.replace("hand:tests-first", "hand:tests-first warn"))
        for case, reading, extra, said in (
                ("a gap", "gap - no test lands first (%s:1)" % EVIDENCE, (), r"gap - no test lands first"),
                ("partial", "partial - no test lands first (%s:1)" % EVIDENCE, (), r"partial - no test"),
                ("out", "out - no test lands first (%s:1)" % EVIDENCE, (), r"out - no test"),
                ("no reading", None, (), r"no reading"),
                ("two readings", READING, (("tests-first", READING),), r"2 readings"),
                ("a word that is no grade", "maybe - it looks fine (%s:1)" % EVIDENCE, (), r"no grade"),
                ("a pass with no source", "pass - it looks fine to me", (), r"source|form|cite")):
            with self.subTest(case="a warn row: " + case):
                self.warned(self.judged(warn, {"tests-first": reading}, extra, repo=Repo(self, origin=True))[1],
                            "tests-first", said)
        with self.subTest(case="a warn row whose pass holds prints as a plain one"):
            self.passed(self.judged(warn)[1], 6)
        with self.subTest(case="a plain row beside a warn row still fails"):
            readings = {rid: "gap - none of it (%s:1)" % EVIDENCE for rid in ("tests-first", "rollup-job")}
            code, lines, _ = self.judged(warn, readings)[1]
            self.counted((code, lines), 1)
            self.assertTrue([line for line in lines if line.startswith("hand: rollup-job: gap - ")], lines)
            self.assertTrue([line for line in lines if line.startswith("warning: hand: tests-first: gap - ")], lines)

    def test_every_sleep_hit_is_among_the_waiter_loop_lines(self):
        parent = self.parent()

        def waiting():
            return Repo(self, origin=True).write("src/wait.sh", "#!/bin/sh\nsleep 5  # waits for the server\nsleep 1\n")

        cited = 'pass - "sleep 5  # waits for the server" (src/wait.sh:2, src/wait.sh:3)'
        with self.subTest(case="every hit cited, and the scorecard's own quote is no hit"):
            self.passed(self.judged(parent, {"waiter-loops": cited}, repo=waiting())[1], 6)
        with self.subTest(case="one hit not cited"):
            reading = 'pass - "sleep 5  # waits for the server" (src/wait.sh:2)'
            result = self.judged(parent, {"waiter-loops": reading}, repo=waiting())[1]
            self.refused(result, "waiter-loops", r"src/wait\.sh:3")

    def test_a_sleep_in_a_ci_file_or_tool_script_must_be_cited(self):
        parent = self.parent()
        for rel in (".github/workflows/wait.yml", "scripts/wait.py", "tools/wait.py", "bin/wait", "Makefile",
                    "native/wait.sh", "actions/x/action.yml", ".github/actions/x/action.yaml"):
            with self.subTest(path=rel):
                repo = Repo(self, origin=True).write(rel, "sleep 5\n")
                self.refused(self.judged(parent, repo=repo)[1], "waiter-loops", re.escape(rel.lower()) + ":1")

    def test_a_sleep_in_app_code_or_a_test_needs_no_cite(self):
        parent = self.parent()
        for rel in ("src/poll.py", "native/App/Timer.swift", "tests/wait.sh", "tools/tests/test_wait.py"):
            with self.subTest(path=rel):
                repo = Repo(self, origin=True).write(rel, "sleep(5)\n")
                self.passed(self.judged(parent, repo=repo)[1], 6)

    def test_a_reading_of_an_older_child_is_unknown(self):
        parent = self.parent()
        repo, result = self.judged(parent)
        self.passed(result, 6)  # control: the commit that adds the scorecard alone keeps the readings fresh
        repo.write("src/later.py").commit()
        code, lines, _ = self.strict(repo, parent=parent.root)
        self.assertEqual(code, 2, lines)
        self.assertTrue(any("stale" in line.lower() for line in lines[:-1]), "no line says the reading is stale: %r" % lines)
        self.assertTrue(lines[-1].startswith("strict: unknown - "), lines)

    def test_a_reading_is_stale_only_when_its_own_row_changed(self):
        parent = self.parent()
        repo, _ = self.judged(parent)
        parent.write("lint/other.txt").commit("unrelated")
        with self.subTest(case="an unrelated parent commit keeps a reading fresh"):
            self.passed(self.strict(repo, parent=parent.root), 6)
        parent.write(SKILL_FILES[0], FIXTURE_PROBES_MD.replace("tests land first", "tests land before code")).commit("row")
        with self.subTest(case="the row's text changed"):
            self.refused(self.strict(repo, parent=parent.root), "tests-first", r"stale|changed")
        with self.subTest(case="a warn row's text changed"):
            warn = FIXTURE_PROBES_MD.replace("hand:tests-first", "hand:tests-first warn")
            parent = self.parent(warn)
            repo, _ = self.judged(parent)
            parent.write(SKILL_FILES[0], warn.replace("tests land first", "tests land before code")).commit("row")
            self.warned(self.strict(repo, parent=parent.root), "tests-first", r"stale|changed")

    def test_nothing_excuses_the_duo_workflow_of_mailaudit(self):
        duo = ".github/workflows/duo-ui.yml"
        parent = HandRows.parent(self)
        for rel in ("docs/children.txt", "lint/compliance_exceptions.json"):  # what this checkout ships, if it does
            if os.path.exists(os.path.join(CHECKOUT, *rel.split("/"))):
                with open(os.path.join(CHECKOUT, *rel.split("/")), encoding="utf-8") as handle:
                    parent.write(rel, handle.read())
        parent.git("commit", "-q", "--allow-empty", "-m", "shipped")
        job = ui_job("duo", "!github.event.pull_request.draft", "echo $UI_RUN")
        repo = write_starter(Repo(self, origin=True)).write(duo, ui_flow(UI_LABELED, job, env=Ios.ENV_UI)).commit("app")
        read_by_hand(repo, parent.root).git("push", "-q", "origin", "main")
        repo.git("remote", "set-url", "origin", "https://github.com/swlshiv/mailaudit.git")
        code, lines, _ = self.strict(repo, real=("ios",), parent=parent.root)
        self.assertEqual(code, 1, lines)
        self.assertTrue([line for line in lines if line.startswith("ios: ") and "slow tests: gap - " + duo in line],
                        "no miss names the Duo workflow: %r" % lines)

    def test_the_whole_command_reads_the_childs_hand_readings(self):
        repo = Repo(self, origin=True)
        repo.write("src/a.py").commit("base")
        read_by_hand(repo, extra=(("no-such-row", READING),)).git("push", "-q", "origin", "main")
        config = tempfile.mkdtemp(prefix="config-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, config, True)
        env = {k: v for k, v in os.environ.items() if k not in FACTS_LIVE_ENV + ("BASE_SHA", "HEAD_SHA", "PR_BODY", "GITHUB_EVENT_PATH")}
        env.update(CLAUDE_CONFIG_DIR=config, PYTHONDONTWRITEBYTECODE="1")
        done = subprocess.run([sys.executable, PROBES, "strict", repo.root], capture_output=True, text=True, env=env,
                              stdin=subprocess.DEVNULL)
        lines = done.stdout.splitlines()
        self.assertEqual(done.returncode, 1, (done.stdout, done.stderr))  # a bare child fails other groups
        self.assertTrue(any("no-such-row" in line for line in lines[:-1]), "strict read no hand reading: " + done.stdout)
        for rid in marked(CHECKOUT):
            self.assertFalse([line for line in lines[:-1] if rid in line and "unknown" in line], done.stdout)


EXCEPTIONS = "lint/compliance_exceptions.json"
EXCEPTION_GRANT = 'owner, 2026-12-24 19:32 CST: "ok ill allow a named execption"'
QUEUE_GAP = "  queue-ready: gap - no trigger (a.yml)\n"
TRIGGER_GAP = "  draft-skip: gap - no if (a.yml)\n"


def exception(row, grade, repo="swlshiv/degen", grant=EXCEPTION_GRANT, **more):
    """One row of the exception list."""
    return dict({"row": row, "grade": grade, "repo": repo, "reason": "the split is done", "grant": grant}, **more)


# A stand-in for pick_check.py (StrictExceptions.pick_stub).
PICK_STUB = """import json, sys
args = sys.argv[1:]
also = [args[at + 1] for at, word in enumerate(args) if word == "--also"]
also += [word[len("--also="):] for word in args if word.startswith("--also=")]
with open(%(log)r, "a", encoding="utf-8") as log:
    log.write(json.dumps(also) + "\\n")
answers, failed = %(answers)r, False
print("changes: 20\\nskip-any: 5 of 20\\nwhole-tree: none known for this profile")
for line in %(extra)r:
    print(line)
for path in also:
    if answers[path] is None:
        failed = True
        print("select-failed: %%s exited 3: select\\nERROR 1 select run(s) failed" %% path)
    else:
        print("also: %%s %%s" %% (path, answers[path]))
print("replayed: 0")
sys.exit(1 if failed else 0)
"""


def shared_pick(*paths, skips="1 of 2"):
    """The test-pick stub of a `shared` finding: the printed form of probe_test_pick, its list cut at 3 paths."""
    shown = ", ".join("%s 4/4" % path for path in paths[:3])
    count = "total: %d" % len(paths) if len(paths) <= 3 else "showing 3 of %d" % len(paths)
    return ("test-pick: partial - skip-any: %s (pick_check.py)\n  shared: partial - %s; %s (pick_check.py)\n"
            % (skips, shown, count), 1)


def fresh_texts(rows):
    """The two skill files of a fixture parent. `rows`: (id, the row's words, what its marker holds after the id). The
    first is the one item of the audit list, each other one a table row."""
    (first, words, parts), rest = rows[0], rows[1:]
    table = "".join("| Roles | none | %s <!-- hand:%s%s --> |\n" % (text, rid, more) for rid, text, more in rest)
    return ("# probes\n\n## Probes per group\n\n| Group | Probe | In shape when |\n| --- | --- | --- |\n" + table,
            "# ci-hygiene\n\n## Audit a repo\n\n1. %s <!-- hand:%s%s -->\n" % (words, first, parts))


GH_ROW = ("gh-row", "the workflows are in shape", " reads: .github")
APP_ROW = ("app-row", "the app is in shape", " reads: app")
FILES_STALE = "hand: %s: unknown - stale: files this row reads changed since child %s: "
TEXT_STALE = "hand: %s: unknown - stale: the row's text changed since parent %s"
KEPT = re.compile(r"hand: (\d+) row\(s\) kept, no file they read changed since child ([0-9a-f]{7}): (.+)")
# Each shipped row that names the files it reads, with sample paths that can each break its answer. A row that is not
# here must name none: a list too narrow is a false pass.
# WHOLE_REPO_SAMPLES holds rows that no list can cover, so they name none, with a file that can break each: a script
# outside .github that starts tests or stops reading history, and a CLAUDE.md that makes sessions wait on CI.
WHOLE_REPO_SAMPLES = {"design-records": "src/routes.tsx", "cited-id-names": "tools/added.py",
                      "ci-rollup-needs": "scripts/checks.sh", "ci-fetch-depth": "tools/history.sh",
                      "ci-done": "CLAUDE.md"}
WORKFLOW_SAMPLE = ".github/workflows/added.yml"
ACTION_SAMPLE = "actions/x/action.yml"
CODE_SAMPLE = "scripts/run.sh"
SHIPPED_SAMPLES = {
    **dict.fromkeys(("label-runs", "ci-rollup-job", "ci-pr-types", "ci-run-groups", "ci-token-scope", "ci-pr-target",
                     "ci-job-ifs", "ci-audit-step"), (WORKFLOW_SAMPLE,)),
    "ci-action-pins": (ACTION_SAMPLE, "docs/decisions/pin-exemption.md"),
    "ci-checkout-creds": (ACTION_SAMPLE,),
    "ci-hang-unread": (ACTION_SAMPLE,),
    **dict.fromkeys(("own-ports-data", "waiter-loops", "module-tests", "ci-heavy-on-draft", "ci-shard-guard",
                     "ci-coverage", "presses-never-wait", "save-tests", "route-trips",
                     "screen-requests"), (CODE_SAMPLE,)),
    "ci-pipe-exit": ("docs/advisory.md", CODE_SAMPLE),
    "record-files": (".claude/added.json", "docs/added.txt"),
    "records-page": (".gitignore", WORKFLOW_SAMPLE),
    "child-prose-ste": ("added.ste.toml", ".ste-lint-exclude", WORKFLOW_SAMPLE),
}


class HandFresh(HandSteps, unittest.TestCase):
    """A hand reading goes stale only when what it judged changed: a file that its row lists under `reads:` or that the
    reading cites, or the row's question (a new row text with no raised `w` number)."""

    def fresh(self, *rows, change=None):
        """(parent, child) of a fixture parent with `rows`, every reading proven against both HEADs."""
        parent = self.parent(*fresh_texts(rows))
        repo, result = self.judged(parent, change)
        self.passed(result, len(rows))  # control: nothing but the scorecard changed since the named commit
        return parent, repo

    def said(self, repo, parent):
        """(exit code, lines, {id whose own line says stale, a `warn` row's warning included}, {id the kept note names})."""
        code, lines, _ = self.strict(repo, parent=parent.root)
        stale = {found.group(1) for found in (re.match(r"(?:warning: )?hand: ([\w.-]+): unknown - stale:", line) for line in lines)
                 if found}
        kept = set()
        for found in filter(None, map(KEPT.fullmatch, lines)):
            names = found.group(3).split(", ")
            self.assertEqual(int(found.group(1)), len(names), "the kept note's count is not its ids: %r" % lines)
            kept.update(names)
        return code, lines, stale, kept

    def only_stale(self, repo, parent, stale, kept):
        code, lines, got, held = self.said(repo, parent)
        self.assertEqual((got, held), (set(stale), set(kept)), "(stale rows, kept rows) of %r" % lines)
        self.assertEqual(code, 2 if stale else 0, lines)
        return lines

    def warned_only(self, repo, parent, rid, said):
        """Exit 0, each line that names `rid` is a warning, at least one matches `said`, and the pass line ends the run."""
        code, lines, _ = self.strict(repo, parent=parent.root)
        self.assertEqual(code, 0, "a warn row's stale reading fails strict: %r" % lines)
        named = [line for line in lines[:-1] if rid in line and not KEPT.fullmatch(line)]
        self.assertTrue(named, "no line names the warn row: %r" % lines)
        self.assertEqual([line for line in named if not line.startswith("warning: hand: %s: " % rid)], [], lines)
        self.assertTrue([line for line in named if re.search(said, line)], lines)
        self.assertTrue(lines[-1].startswith(self.PASS), lines)

    def test_only_a_row_whose_list_holds_a_changed_file_goes_stale(self):
        workflow = ".github/workflows/checks.yml"
        for case, act, named in (
                ("no list holds the file", lambda repo: repo.write("src/later.py"), None),
                ("a changed file", lambda repo: repo.write(workflow, "on:\n  push:\n"), workflow),
                ("a new file", lambda repo: repo.write(".github/workflows/new.yml"), ".github/workflows/new.yml"),
                ("a deleted file", lambda repo: repo.git("rm", "-q", workflow), workflow),
                ("a file renamed out of the list", lambda repo: repo.git("mv", workflow, "moved.yml"), workflow),
                ("a path with a space", lambda repo: repo.write(".github/my flows/a.yml"), ".github/my flows/a.yml")):
            with self.subTest(case=case):
                parent, repo = self.fresh(GH_ROW, APP_ROW)
                child = commit_sha(repo.root, "HEAD~1")
                act(repo).commit()
                if named is None:
                    lines = self.only_stale(repo, parent, (), ("gh-row", "app-row"))
                    self.passed((0, lines), 2, "row(s) kept")
                    continue
                lines = self.only_stale(repo, parent, ("gh-row",), ("app-row",))
                self.assertIn(FILES_STALE % ("gh-row", child[:7]) + named, lines)
        warn_row = GH_ROW[:2] + (" warn reads: .github",)
        for case, change in (("a warn row, a pass gone stale", None),
                             ("a warn row, a gap gone stale", {"gh-row": "gap - no trigger (%s:1)" % EVIDENCE})):
            with self.subTest(case=case):
                parent = self.parent(*fresh_texts((warn_row, APP_ROW)))
                repo, _ = self.judged(parent, change)
                repo.write(workflow, "on:\n  push:\n").commit()
                self.warned_only(repo, parent, "gh-row", r"stale|gap - ")

    def test_a_cited_file_outside_the_list_makes_its_row_stale(self):
        # The list excludes every .md file, and the cited file is one: only an exact match of the cited path finds it.
        code_row = ("code-row", "no script polls", " reads: * :!*.md")
        other = "docs/other.md"
        parent = self.parent(*fresh_texts((GH_ROW, code_row)))
        repo = Repo(self, origin=True).write(other, EVIDENCE_QUOTE + "\n")
        repo, result = self.judged(parent, {"gh-row": 'pass - "%s" (%s:1)' % (EVIDENCE_QUOTE, other)}, repo=repo)
        self.passed(result, 2)
        repo.write(EVIDENCE, EVIDENCE_QUOTE + "\nmore\n").commit()
        lines = self.only_stale(repo, parent, ("code-row",), ("gh-row",))
        self.assertTrue([line for line in lines if "code-row: unknown" in line and EVIDENCE in line], lines)

    def test_the_scorecard_never_makes_a_listed_row_stale(self):
        md_row = ("md-row", "the records are in shape", " reads: *.md docs")
        parent, repo = self.fresh(GH_ROW, md_row)
        self.assertRegex(kind_path("scorecard"), r"^docs/.*\.md$", "the scorecard left the files that this list holds")
        repo.write("src/later.py").commit()
        self.only_stale(repo, parent, (), ("gh-row", "md-row"))
        repo.write("notes/added.md").commit()
        lines = self.only_stale(repo, parent, ("md-row",), ("gh-row",))
        self.assertFalse([line for line in lines if kind_path("scorecard") in line], lines)

    def test_a_row_with_no_list_is_stale_after_any_change(self):
        parent, repo = self.fresh(GH_ROW, ("any-row", "tests land first", ""))
        child = commit_sha(repo.root, "HEAD~1")
        repo.write("src/later.py").commit()
        code, lines, stale, kept = self.said(repo, parent)
        self.assertIn("hand: unknown - stale: 1 row(s) list no files they read, and files changed since child %s: "
                      "src/later.py; read again: any-row" % child[:7], lines)
        self.assertEqual((code, stale, kept), (2, set(), {"gh-row"}), lines)
        with self.subTest(case="a warn row with no list"):
            parent, repo = self.fresh(GH_ROW, ("any-row", "tests land first", " warn"))
            repo.write("src/later.py").commit()
            self.warned_only(repo, parent, "any-row", r"stale")

    def test_a_list_that_git_cannot_compare_makes_its_row_stale(self):
        parent = self.parent(*fresh_texts((GH_ROW, ("bad-row", "a list git refuses", " reads: :(nope)src"))))
        repo, result = self.judged(parent)
        repo.write("src/later.py").commit()
        code, lines, stale, kept = self.said(repo, parent)
        self.assertIn('hand: bad-row: unknown - stale: git cannot compare child %s with HEAD for its list ":(nope)src"'
                      % commit_sha(repo.root, "HEAD~2")[:7], lines)
        self.assertEqual((code, stale, kept), (2, {"bad-row"}, {"gh-row"}), lines)

    def test_a_marker_that_does_not_parse_keeps_its_row_with_no_reading(self):
        for case, parts in (("a w with no number", " w"), ("reads with no path", " reads:"), ("a wrong word", " wran")):
            with self.subTest(case=case):
                parent = self.parent(*fresh_texts((GH_ROW, ("bad-row", "a mistyped marker", parts))))
                code, lines, _ = self.judged(parent, {"bad-row": READING})[1]  # a reading must not rescue the row
                self.assertEqual(code, 2, "a row with a marker that does not parse was dropped or read: %r" % lines)
                self.assertTrue([line for line in lines if "bad-row" in line and "no reading" in line], lines)

    def reworded(self, parent, words, parts, commit=True):
        """Give the parent's `gh-row` the text `words` and the marker parts `parts`, committed unless `commit` is False."""
        for rel, text in zip(SKILL_FILES, fresh_texts((("gh-row", words, parts), APP_ROW))):
            parent.write(rel, text)
        if commit:
            parent.git("commit", "-q", "--allow-empty", "-m", "row")

    def test_only_a_raised_w_number_keeps_a_reading_through_a_new_row_text(self):
        words = "the workflow files are all in shape"
        for case, text, parts, commit, fresh in (
                ("a warn word added, the text unchanged", GH_ROW[1], " warn reads: .github", True, True),
                ("a warn word added, not yet committed", GH_ROW[1], " warn reads: .github", False, True),
                ("a marker part added, the text unchanged", GH_ROW[1], " reads: .github app", True, True),
                ("new words and a raised w", words, " w1 reads: .github", True, True),
                ("new words and a raised w, not yet committed", words, " w1 reads: .github", False, True),
                ("new words and no w", words, " reads: .github", True, False),
                ("new words and no w, not yet committed", words, " reads: .github", False, False)):
            with self.subTest(case=case):
                parent, repo = self.fresh(GH_ROW, APP_ROW)
                named = parent_sha(parent.root)
                self.reworded(parent, text, parts, commit)
                if fresh:
                    self.passed(self.strict(repo, parent=parent.root), 2)
                    continue
                lines = self.only_stale(repo, parent, ("gh-row",), ())
                self.assertIn(TEXT_STALE % ("gh-row", named[:7])
                              + ", and no raised w number marks each change as words only", lines)
        with self.subTest(case="a warn word dropped, the text unchanged"):
            parent, repo = self.fresh(GH_ROW[:2] + (" warn reads: .github",), APP_ROW)
            self.reworded(parent, GH_ROW[1], " reads: .github")
            self.passed(self.strict(repo, parent=parent.root), 2)

    def test_each_step_of_the_parent_history_must_raise_w(self):
        for case, steps, fresh in (
                ("two rewordings that each raise w", (("words one", " w1"), ("words two", " w2")), True),
                ("a new question, then a rewording that raises w", (("is it new?", ""), ("is it new now?", " w1")), False),
                ("a rewording that raises w, then a new question", (("words one", " w1"), ("is it new?", " w1")), False),
                ("one step raises w and the next lowers it", (("words one", " w2"), ("words two", " w1")), False)):
            with self.subTest(case=case):
                parent, repo = self.fresh(GH_ROW, APP_ROW)
                named = parent_sha(parent.root)
                for words, parts in steps:
                    self.reworded(parent, words, parts + " reads: .github")
                if fresh:
                    self.passed(self.strict(repo, parent=parent.root), 2)
                    continue
                lines = self.only_stale(repo, parent, ("gh-row",), ())
                self.assertTrue([line for line in lines if line.startswith(TEXT_STALE % ("gh-row", named[:7]))], lines)
        with self.subTest(case="the named parent is off the first-parent line"):
            parent = self.parent(*fresh_texts((GH_ROW, APP_ROW)))
            main = subprocess.run(["git", "-C", parent.root, "symbolic-ref", "--short", "HEAD"], capture_output=True,
                                  text=True, check=True).stdout.strip()
            parent.branch("side")
            self.reworded(parent, "words on a side branch", " reads: .github")
            repo, result = self.judged(parent)
            self.passed(result, 2)
            named = parent_sha(parent.root)
            parent.git("checkout", "-q", main).git("merge", "-q", "--no-ff", "-m", "merge", "side")
            self.reworded(parent, "words after the merge", " w1 reads: .github")
            lines = self.only_stale(repo, parent, ("gh-row",), ())
            self.assertTrue([line for line in lines if line.startswith(TEXT_STALE % ("gh-row", named[:7]))], lines)

    def test_a_later_pair_on_the_group_line_reads_only_the_rows_it_names(self):
        rows = (("any-row", "tests land first", ""), ("old-row", "main moves by pull request", ""))
        parent, repo = self.fresh(*rows)
        first, named = commit_sha(repo.root, "HEAD~1"), parent_sha(parent.root)
        repo.write("src/later.py").commit()
        second = commit_sha(repo.root, "HEAD")

        def read(*ids, **pairs):
            pairs = {"head": first, "named": named, "later": [(second, named, ids)], **pairs}
            read_by_hand(repo, parent.root, **pairs)
            return self.strict(repo, parent=parent.root)[:2]

        with self.subTest(case="both rows read later"):
            self.passed(read("any-row", "old-row"), 2)
        with self.subTest(case="a row the pair does not name keeps the first pair"):
            code, lines = read("any-row")
            self.assertIn("hand: unknown - stale: 1 row(s) list no files they read, and files changed since child %s: "
                          "src/later.py; read again: old-row" % first[:7], lines)
            self.assertEqual(code, 2, lines)
        with self.subTest(case="an id named twice"):
            later = [(second, named, ["any-row", "old-row"]), (second, named, ["any-row"])]
            code, lines = read(later=later)
            self.assertIn("hand: any-row: unknown - the group line names it twice", lines)
            self.assertEqual(code, 2, lines)
        with self.subTest(case="an id that no marker has"):
            code, lines = read("any-row", "old-row", "gone-row")
            self.assertIn("hand: gone-row: unknown - no marker has this id", lines)
            self.assertEqual(code, 2, lines)
        for case, pairs, said in (
                ("a later pair with a short sha", {"later": [(second[:7], named, ["any-row"])]}, "needs one group line"),
                ("a first child commit that git cannot read", {"head": "f" * 40, "later": []}, "git cannot compare child"),
                ("a later child commit that git cannot read", {"later": [("f" * 40, named, ["any-row", "old-row"])]},
                 "git cannot compare child"),
                ("a later parent commit that git cannot read", {"later": [(second, "e" * 40, ["any-row", "old-row"])]},
                 "cannot be read at parent")):
            with self.subTest(case=case):
                code, lines = read(**pairs)
                self.assertEqual(code, 2, lines)
                self.assertTrue([line for line in lines if said in line], lines)

    def test_a_shipped_row_goes_stale_when_a_file_that_can_break_it_changes(self):
        shipped = Repo(self)
        listed = set()
        for rel in SKILL_FILES:
            with open(os.path.join(CHECKOUT, *rel.split("/")), encoding="utf-8") as handle:
                text = handle.read()
            shipped.write(rel, text)
            listed.update(re.findall(r"<!-- hand:([\w.-]+)(?: n/a)?(?: warn)?(?: w\d+)? reads: ", text))
        shipped.write("lint/keep.txt").commit("parent")
        samples = {path for paths in SHIPPED_SAMPLES.values() for path in paths} | set(WHOLE_REPO_SAMPLES.values())
        for sample in sorted(samples):
            with self.subTest(changed=sample):
                repo, result = self.judged(shipped)
                repo.write(sample).commit()
                _, lines, stale, _ = self.said(repo, shipped)
                for line in lines:  # the rows with no list share one stale line
                    if line.startswith("hand: unknown - stale:"):
                        stale.update(line.split("; read again: ")[1].split(", "))
                rows = {rid for rid, paths in SHIPPED_SAMPLES.items() if sample in paths}
                rows.update(rid for rid, path in WHOLE_REPO_SAMPLES.items() if path == sample)
                self.assertEqual(sorted(rows - stale), [], "a change of %s kept these rows fresh: %r" % (sample, lines))
        self.assertEqual((sorted(listed - set(SHIPPED_SAMPLES)), sorted(set(SHIPPED_SAMPLES) - listed)), ([], []),
                         "(rows with a list and no sample here, rows with a sample here and no list)")


class StrictExceptions(StrictSteps, unittest.TestCase):
    """The named exceptions of `strict`: rows of the parent's lint/compliance_exceptions.json. Each case reads a fixture
    parent, so it states the list and the registered children."""

    def parent(self, *rows, raw=None, texts=(FIXTURE_PROBES_MD, FIXTURE_CI_SKILL)):
        repo = Repo(self)
        for rel, text in zip(SKILL_FILES, texts):
            repo.write(rel, text)
        repo.write("docs/children.txt", "# name since\nswlshiv/degen 2026-10-10\nswlshiv/home 2026-10-28\n")
        repo.write(EXCEPTIONS, json.dumps(list(rows)))
        if raw is not None:
            with open(os.path.join(repo.root, *EXCEPTIONS.split("/")), "wb") as handle:
                handle.write(raw)
            repo.git("add", EXCEPTIONS)
        return repo.commit("parent")

    def degen(self, *rows, change=None, raw=None, files=(), recent=(None, 0), **texts):
        """(child, parent): a child whose origin names swlshiv/degen, every hand row of the parent read. `recent`:
        (path, n), n commits of that one path after the first commit."""
        parent, repo = self.parent(*rows, raw=raw, **texts), Repo(self, origin=True)
        repo.write("src/a.py")
        for rel, text in files:
            repo.write(rel, text)
        repo.commit("base")
        for number in range(recent[1]):
            repo.write(recent[0], "# %d\n" % number).commit()
        read_by_hand(repo, parent=parent.root, change=change)
        repo.git("push", "-q", "origin", "main")
        repo.git("remote", "set-url", "origin", "https://github.com/swlshiv/degen.git")
        return repo, parent

    def judge(self, repo, parent, **stubs):
        return self.strict(repo, parent=parent.root, **stubs)[:2]

    def excused(self, result, *named):
        """Exit 0: one `excepted:` line for each of `named`, in any order, then the pass line. No other line."""
        code, lines = result
        self.assertEqual((code, len(lines)), (0, len(named) + 1), "want the excepted lines and a pass: %r" % (result,))
        for word in named:
            found = [line for line in lines[:-1] if word in line]
            self.assertTrue(len(found) == 1 and found[0].startswith("excepted: ") and "(grant 2026-12-24" in found[0],
                            "no excepted line with its grant date for %r: %r" % (word, lines))
        self.assertTrue(lines[-1].startswith(self.PASS), lines)

    def still_missed(self, result, *named):
        """Exit 1, and a line that is not `excepted:` holds each of `named`."""
        code, lines = result
        self.assertEqual(code, 1, "want exit 1: %r" % (lines,))
        self.assertTrue(any(all(word in line for word in named) and not line.startswith("excepted:") for line in lines[:-1]),
                        "no line that is not excepted names %r: %r" % (named, lines))
        self.assertTrue(lines[-1].startswith(self.FAIL), lines)

    def test_a_listed_row_excuses_its_miss_and_shows_it(self):
        stubs = {"ci": ("ci: out\n" + QUEUE_GAP + "  pull-request: known gap - waits (a.yml)\n", 1)}
        change = {"waiter-loops": "gap - a waiter loop is left (docs/evidence.md:1)"}
        repo, parent = self.degen(change=change)
        code, lines = self.judge(repo, parent, **stubs)  # control: an empty list leaves each miss a miss
        self.assertEqual(code, 1, lines)
        self.assertTrue(lines[-1].startswith(self.FAIL + "3 miss(es), 0 unknown;"), lines)
        repo, parent = self.degen(exception("ci: queue-ready", "gap"), exception("ci: pull-request", "known gap"),
                                  exception("hand: waiter-loops", "gap"), change=change)
        self.excused(self.judge(repo, parent, **stubs), "queue-ready", "pull-request", "waiter-loops")

    def test_a_lag_row_excuses_its_own_item_only(self):
        # The degen child has no stamp and no layout extras, so the real `lag` names two items.
        stamp = "lag: .github/stamp.json"
        extras = "lag: layout-extras.json"
        repo, parent = self.degen()
        code, lines = self.judge(repo, parent, real=("lag",))  # control: with no row, each item is a miss
        self.assertEqual(code, 1, lines)
        self.assertTrue(lines[-1].startswith(self.FAIL + "2 miss(es), 0 unknown;"), lines)
        repo, parent = self.degen(exception(stamp, "gap"), exception(extras, "gap"))
        self.excused(self.judge(repo, parent, real=("lag",)), "stamp.json", "layout-extras.json")
        repo, parent = self.degen(exception(stamp, "gap"))
        self.still_missed(self.judge(repo, parent, real=("lag",)), "lag", "layout-extras.json")

    def test_a_listed_row_excuses_no_other_grade_repo_or_item(self):
        stubs = {"ci": ("ci: out\n" + QUEUE_GAP, 1)}
        repo, parent = self.degen(exception("ci: queue-ready", "gap"))
        self.excused(self.judge(repo, parent, **stubs), "queue-ready")  # control: the row as it stands
        self.still_missed(self.judge(repo, parent, ci=("ci: out\n" + QUEUE_GAP + TRIGGER_GAP, 1)), "draft-skip")
        with self.subTest(case="an unread item is neither excused nor stale"):
            code, lines = self.judge(repo, parent, ci=("ci: unknown\n  queue-ready: unknown - unread (a.yml)\n", 2))
            self.assertEqual(code, 2, lines)
            self.assertNotIn("delete the row", "\n".join(lines))
        for case, row in (("another grade", exception("ci: queue-ready", "known gap")),
                          ("another repo", exception("ci: queue-ready", "gap", repo="swlshiv/home"))):
            with self.subTest(case=case):
                repo, parent = self.degen(row)
                self.still_missed(self.judge(repo, parent, **stubs), "queue-ready: gap")

    def test_a_shared_row_excuses_only_the_files_it_names(self):
        named = ["server/api.py", "server/my db.py"]
        repo, parent = self.degen(exception("test-pick: shared", "partial", paths=named))
        self.excused(self.judge(repo, parent, test_pick=shared_pick(*named)), "shared")  # control: both listed files
        for case, stub, word in (
                ("a new shared file", shared_pick(*named, "server/media.py"), "server/media.py"),
                ("a file cut from the printed list", shared_pick(*named, "server/api.py", "server/media.py"), "shared"),
                ("a partial that skip-any earns by itself", shared_pick(*named, skips="0 of 2"), "test-pick: partial")):
            with self.subTest(case=case):
                self.still_missed(self.judge(repo, parent, test_pick=stub), word)
        with self.subTest(case="a listed file that the uncut line no longer prints is named"):
            lines = self.judge(repo, parent, test_pick=shared_pick(named[0]))[1]
            self.assertIn(named[1], "\n".join(lines))
        with self.subTest(case="a cut line hides files, so no listed one is called gone"):
            repo, parent = self.degen(exception("test-pick: shared", "partial", paths=[*named, "server/zz.py"]))
            lines = self.judge(repo, parent, test_pick=shared_pick(*named, "server/b.py", "server/c.py"))[1]
            self.assertNotIn("server/zz.py", "\n".join(lines))
        with self.subTest(case="a listed file under another grade"):
            repo, parent = self.degen(exception("test-pick: shared", "gap", paths=named))
            self.still_missed(self.judge(repo, parent, test_pick=shared_pick(*named)), "shared: partial")

    def pick_stub(self, answers, *extra):
        """(script, log) of a stand-in for pick_check.py. It logs its `--also` paths. For each one it prints
        `also: <path> <answers[path]>`; an answer of None is a failed select. `extra`: more report lines."""
        folder = tempfile.mkdtemp(prefix="pick-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        script, log = os.path.join(folder, "pick_check.py"), os.path.join(folder, "asked.log")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write(PICK_STUB % {"log": log, "answers": answers, "extra": list(extra)})
        return script, log

    def picked(self, answers, *extra, paths=None, row=None):
        """((code, lines), the `--also` paths of each pick_check start) of a child whose `shared` row names `paths`,
        by default the paths of `answers`; `row` replaces that row, and False gives the list no row."""
        if row is None:
            row = exception("test-pick: shared", "partial", paths=list(paths or answers))
        repo, parent = self.degen(*([row] if row else []))
        script, log = self.pick_stub(answers, *extra)
        result = self.judge(repo, parent, pick_check=script)
        with open(log, encoding="utf-8") as handle:
            return result, [json.loads(line) for line in handle]

    def test_a_shared_row_no_recent_change_touches_is_in_use(self):
        paths = ["server/api.py", "server/my db.py"]
        (code, lines), asked = self.picked({paths[0]: "213/319 wide", paths[1]: "200/319 wide"})
        self.assertEqual((code, len(lines)), (0, 2), "want the in-use line and the pass line, exit 0: %r" % lines)
        self.assertTrue(lines[0].startswith("exceptions: in use - test-pick: shared: "), lines)
        for word in ("server/api.py 213/319", "server/my db.py 200/319", "(no recent change)"):
            self.assertIn(word, lines[0], lines)
        self.assertTrue(lines[-1].startswith(self.PASS), lines)
        self.assertEqual([sorted(one) for one in asked], [paths], "strict asked pick_check once, for the row's paths")

    def test_a_child_with_no_shared_row_asks_for_no_path(self):
        for case, row in (("no row", False),
                          ("a row of another repo", exception("test-pick: shared", "partial", repo="swlshiv/home",
                                                              paths=["server/api.py"]))):
            with self.subTest(case=case):
                (code, lines), asked = self.picked({"server/api.py": "213/319 wide"}, row=row)
                self.assertEqual((code, len(lines), asked), (0, 1, [[]]), lines)

    def test_a_listed_file_that_is_no_longer_wide_is_a_miss(self):
        api, db = "server/api.py", "server/db.py"
        for case, answer, words in (
                ("narrow", "100/319 narrow", ("`server/db.py` picks 100 of 319 now", "take it out of the row")),
                ("gone", "gone", (db, "take it out of the row"))):
            with self.subTest(case=case):
                result = self.picked({api: "213/319 wide", db: answer})[0]
                self.still_missed(result, *words)
                said = "\n".join(result[1])
                self.assertNotIn("delete the row", said)
                self.assertNotIn("`server/api.py` picks", said)
        with self.subTest(case="narrow beside a wide file that a recent change touched"):
            result = self.picked({api: "213/319 wide", db: "100/319 narrow"}, "shared: server/api.py 213/319")[0]
            self.still_missed(result, "`server/db.py` picks 100 of 319 now", "take it out of the row")
            self.assertTrue([line for line in result[1] if line.startswith("excepted: ") and api in line], result[1])
        for case, answers in (("both narrow", {api: "90/319 narrow", db: "100/319 narrow"}),
                              ("narrow and gone", {api: "90/319 narrow", db: "gone"})):
            with self.subTest(case=case):
                result = self.picked(answers)[0]
                self.still_missed(result, "`test-pick: shared` passes in swlshiv/degen, so delete the row")

    def test_a_listed_file_that_no_rule_names_a_test_for_is_not_narrow(self):
        # The real pick_check.py, over a profile whose select names two of three tests for api.py and none for db.py.
        # Not named select.py: beside the script, that name hides Python's own `select` from its `import subprocess`.
        folder = tempfile.mkdtemp(prefix="norule-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        select, profile, script = (os.path.join(folder, name) for name in ("name_tests.py", "profile.json", "pick_check.py"))
        api, db = "server/api.py", "server/db.py"
        tests = ["tests/test_%s.py" % letter for letter in "abc"]
        picks = {api: tests[:2], db: []}
        for path, text in (
                (select, "import sys\nfor line in %r.get(sys.argv[1], [%r]):\n    print(line)\n" % (picks, tests[2])),
                (profile, json.dumps({"code": r"\.py$", "tests": r"^tests/", "select": [sys.executable, select, "{path}"]})),
                (script, "import subprocess, sys\nsys.exit(subprocess.call([sys.executable, %r, '--profile-file', %r]"
                         " + sys.argv[1:]))\n" % (load_probes().PICK_CHECK, profile))):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        for case, paths in (("beside a wide file", [api, db]), ("alone in the row", [db])):
            with self.subTest(case=case):
                repo, parent = self.degen(exception("test-pick: shared", "partial", paths=paths),
                                          files=[(rel, "x = 1\n") for rel in [api, db, *tests]])
                repo.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")  # pick_check reads it
                result = self.judge(repo, parent, pick_check=script)
                said = "\n".join(result[1])
                self.assertNotIn("delete the row", said)
                self.assertNotIn("narrow", said)
                self.assertNotIn("picks 0 of", said)
                self.still_missed(result, "no rule names a test for `server/db.py`")

    def test_a_listed_file_whose_select_fails_keeps_the_row(self):
        answers = {"server/api.py": "90/319 narrow", "server/db.py": None}
        for case, extra, want in (("the report is unread", (), 2),
                                  ("beside a finding the report is read", ("no-rule: src/a.py",), 1)):
            with self.subTest(case=case):
                (code, lines), asked = self.picked(answers, *extra)
                said = "\n".join(lines)
                self.assertNotIn("delete the row", said)
                self.assertEqual([sorted(one) for one in asked], [sorted(answers)], said)
                self.assertEqual(code, want, said)
                self.assertNotIn("exceptions: in use", said)

    def test_the_list_is_read_from_the_parent_never_the_child(self):
        stubs = {"ci": ("ci: out\n" + QUEUE_GAP, 1)}
        row = exception("ci: queue-ready", "gap")
        repo, parent = self.degen(files=[(EXCEPTIONS, json.dumps([row]))])
        self.still_missed(self.judge(repo, parent, **stubs), "queue-ready: gap")
        repo, parent = self.degen(row)
        self.excused(self.judge(repo, parent, **stubs), "queue-ready")

    def test_a_row_whose_item_passes_is_stale(self):
        for case, row, stubs in (
                ("graded pass", exception("ci: queue-ready", "gap"), {"ci": ("ci: in shape\n  queue-ready: pass - ok\n", 0)}),
                ("no line for the item", exception("test-pick: shared", "partial", paths=["server/api.py"]), {}),
                ("hand row read as pass", exception("hand: waiter-loops", "gap"), {})):
            with self.subTest(case=case):
                repo, parent = self.degen(row)
                self.still_missed(self.judge(repo, parent, **stubs), row["row"], "delete the row")
        with self.subTest(case="a pass line under a group that was not read whole is not stale"):
            repo, parent = self.degen(exception("ci: queue-ready", "gap"))
            code, lines = self.judge(repo, parent, ci=("ci: unknown\n  queue-ready: pass - ok\n", 2))
            self.assertEqual(code, 2, lines)
            self.assertNotIn("delete the row", "\n".join(lines))
        for case, parts, said in (
                ("a listed hand row whose files changed", " reads: src", "files this row reads changed"),
                ("a listed hand row whose list git cannot compare", " reads: :(nope)src", "git cannot compare child")):
            with self.subTest(case=case):
                repo, parent = self.degen(exception("hand: gh-row", "gap"),
                                          texts=fresh_texts((("gh-row", "the code is in shape", parts), APP_ROW)))
                if "nope" not in parts:  # control: a fresh `pass` reading does make the row stale
                    self.still_missed(self.judge(repo, parent), "hand: gh-row", "delete the row")
                repo.write("src/later.py").commit()
                code, lines = self.judge(repo, parent)
                self.assertTrue([line for line in lines if line.startswith("hand: gh-row: unknown - stale: " + said)], lines)
                self.assertNotIn("delete the row", "\n".join(lines), "a stale reading proves no pass")
                self.assertEqual(code, 2, lines)
        with self.subTest(case="control: a row of another repo is not stale here"):
            repo, parent = self.degen(exception("ci: queue-ready", "gap", repo="swlshiv/home"))
            code, lines = self.judge(repo, parent)
            self.assertEqual((code, len(lines)), (0, 1), lines)

    def test_the_shipped_list_holds_no_faulty_row(self):
        probes = load_probes()
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(HERE), *EXCEPTIONS.split("/"))), "the list moved")
        self.assertEqual(probes.Exceptions("swlshiv/degen").faults, [])

    def test_a_bad_list_fails_and_names_the_fault(self):
        good = exception("ci: queue-ready", "gap")
        undated = exception("ci: queue-ready", "gap", grant='owner: "ok ill allow a named execption"')
        cases = (
            ("unknown group", {"rows": [exception("nosuch: item", "gap")]}, "nosuch"),
            ("unknown hand id", {"rows": [exception("hand: nosuch-row", "gap")]}, "nosuch-row"),
            ("repo not registered", {"rows": [exception("ci: queue-ready", "gap", repo="swlshiv/nosuch")]}, "swlshiv/nosuch"),
            ("repo all", {"rows": [exception("ci: queue-ready", "gap", repo="all")]}, "all"),
            ("empty grant", {"rows": [dict(good, grant="  ")]}, "grant"),
            ("undated grant", {"rows": [undated]}, "grant"),
            ("shared with no paths", {"rows": [exception("test-pick: shared", "partial")]}, "paths"),
            ("shared graded gap", {"rows": [exception("test-pick: shared", "gap", paths=["server/api.py"])]}, "partial"),
            ("shared graded out", {"rows": [exception("test-pick: shared", "out", paths=["server/api.py"])]}, "partial"),
            ("paths on another row", {"rows": [exception("ci: queue-ready", "gap", paths=["server/api.py"])]}, "paths"),
            ("grant with no time", {"rows": [dict(good, grant='owner, 2026-12-24: "ok ill allow"')]}, "grant"),
            ("grant with no quoted words", {"rows": [dict(good, grant="owner, 2026-12-24 19:32 CST: ok ill allow")]}, "grant"),
            ("not JSON", {"raw": b"[{"}, "JSON"),
            ("empty file", {"raw": b""}, "JSON"),
            ("not UTF-8", {"raw": b"[\xff]"}, ""))
        for case, how, word in cases:
            with self.subTest(case=case):
                repo, parent = self.degen(*how.get("rows", ()), raw=how.get("raw"))
                # A clean child, so that only the list can fail it.
                self.still_missed(self.judge(repo, parent), "compliance_exceptions.json", word)
        for case, row in (("an undated grant excuses nothing", undated), ("all excuses nothing", dict(good, repo="all"))):
            with self.subTest(case=case):
                repo, parent = self.degen(row)
                self.still_missed(self.judge(repo, parent, ci=("ci: out\n" + QUEUE_GAP, 1)), "queue-ready: gap")


class ChildTestMap(StrictSteps, unittest.TestCase):
    """`strict` reads the child's test map on each code file, not only on the files of the newest 20 changes. The child
    is StrictExceptions.degen's: its origin picks the degen profile, so the real pick_check.py runs the child's own fake
    scripts/tests-for.py as `select`. Each old file is in the first commit, with 20 later commits of one narrow file."""

    TESTS = ["tests/test_%s.py" % letter for letter in "abcde"]
    NARROW = "server/one.py"
    parent = StrictExceptions.parent

    def mapped(self, files, picks=(), *rows):
        """(child, parent). `files`: {path: text or bytes} of the first commit. `picks`: {path: its tests, or the exit
        code of its select}; a path with no entry has no test."""
        narrow = self.TESTS[:1]
        answers = dict({"src/a.py": narrow, "scripts/tests-for.py": narrow, self.NARROW: narrow}, **dict(picks))
        held = dict.fromkeys(self.TESTS, "x\n")
        held.update({"scripts/tests-for.py": TestPick.SELECT % answers, self.NARROW: "x\n"})
        held.update(files)
        repo, parent = StrictExceptions.degen(self, *rows, files=held.items(), recent=(self.NARROW, 20))
        repo.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        return repo, parent

    def judge(self, repo, parent):
        return self.strict(repo, real=("test-pick",), parent=parent.root)[:2]

    def named(self, result, code, *words):
        """Exit `code`, one line that holds each of `words`, and no pass."""
        got, lines = result
        self.assertEqual(got, code, "want exit %d: %r" % (code, lines))
        self.assertTrue(any(all(word in line for word in words) for line in lines[:-1]),
                        "no line names %r: %r" % (words, lines))
        self.assertFalse(lines[-1].startswith(self.PASS), lines)

    def passed(self, result):
        """Exit 0, the pass line, and no `test-pick` item line."""
        code, lines = result
        self.assertEqual(code, 0, "want exit 0: %r" % (lines,))
        self.assertTrue(lines[-1].startswith(self.PASS), lines)
        self.assertEqual([line for line in lines if line.startswith("test-pick: ")], [], lines)

    def no_rule(self, path):
        repo, parent = self.mapped({path: "x\n"})
        self.named(self.judge(repo, parent), 1, "test-pick: no-rule: gap - %s; total: 1 " % path)

    def test_an_old_helper_that_picks_most_tests_is_a_miss(self):
        repo, parent = self.mapped({"tests/helper.py": "x\n"}, {"tests/helper.py": self.TESTS[:4]})
        code, out = repo.run("test-pick")  # the plain read sees only recent changes, and stays so
        self.assertEqual(code, 0, out)
        self.assertNotIn("tests/helper.py", out)
        self.assertNotIn("every-code-file", out)
        self.named(self.judge(repo, parent), 1, "test-pick: shared: partial - tests/helper.py 4/5; total: 1 ")

    def test_an_old_code_file_with_no_test_is_a_miss(self):
        self.no_rule("server/bare.py")

    def test_an_old_file_that_lists_a_gone_test_is_a_miss(self):
        repo, parent = self.mapped({"server/old.py": "x\n"}, {"server/old.py": [self.TESTS[0], "tests/test_gone.py"]})
        self.named(self.judge(repo, parent), 1, "test-pick: missing-test: gap - server/old.py: tests/test_gone.py")

    def test_an_old_file_whose_select_fails_is_unknown(self):
        repo, parent = self.mapped({"server/bad.py": "x\n"}, {"server/bad.py": 37})
        self.named(self.judge(repo, parent), 2, "test-pick: unknown", "server/bad.py exited 37")

    def test_an_old_path_with_a_space_is_asked(self):
        self.no_rule("server/my old.py")

    def test_an_old_script_with_no_suffix_is_read_by_its_first_line(self):
        repo, parent = self.mapped({"tools/deploy-thing": "#!/usr/bin/env python3\n"})
        self.assertNotEqual(os.path.realpath(os.getcwd()), os.path.realpath(repo.root), "the case runs from the child")
        self.named(self.judge(repo, parent), 1, "test-pick: no-rule: gap - tools/deploy-thing; total: 1 ")

    def test_an_old_file_of_a_language_the_scans_leave_out_is_asked(self):
        repo, parent = self.mapped({"tools/old.zsh": "x\n", "web/old.jsx": "<p>Don't</p>\n"})
        self.named(self.judge(repo, parent), 1, "test-pick: no-rule: gap - tools/old.zsh, web/old.jsx; total: 2 ")

    def test_an_old_file_that_only_the_profile_calls_code_is_asked(self):
        self.no_rule("app/old.css")

    def test_an_old_script_under_docs_is_asked(self):
        self.no_rule("docs/plans/setup.sh")

    def test_a_long_list_is_cut_and_names_the_command_that_prints_all(self):
        wide = ["server/w%d.py" % number for number in range(4)]
        repo, parent = self.mapped(dict.fromkeys(wide, "x\n"), dict.fromkeys(wide, self.TESTS[:4]))
        result = self.judge(repo, parent)
        self.named(result, 1, "test-pick: shared: partial - server/w0.py 4/5, server/w1.py 4/5, server/w2.py 4/5; "
                   "showing 3 of 4 ")
        command = ("every hit: python3 ~/.claude/skills/ci-hygiene/pick_check.py --root %s --every-code-file"
                   % repo.root)
        self.assertIn(command, "\n".join(result[1]), result[1])

    def test_a_pass_says_how_many_files_were_asked(self):
        repo, parent = self.mapped({"server/old.py": "x\n"}, {"server/old.py": self.TESTS[:1]})
        result = self.judge(repo, parent)
        self.passed(result)  # a narrow old file is no miss
        # asked: src/a.py, scripts/tests-for.py, server/one.py, server/old.py
        self.assertIn("every-code-file: 4 asked; not asked: 5 tests, ", "\n".join(result[1]), result[1])

    def test_an_old_wide_file_on_the_exception_row_passes(self):
        row = exception("test-pick: shared", "partial", paths=["server/wide.py"])
        repo, parent = self.mapped({"server/wide.py": "x\n"}, {"server/wide.py": self.TESTS[:4]}, row)
        code, lines = self.judge(repo, parent)
        self.assertEqual(code, 0, "want exit 0: %r" % (lines,))
        self.assertTrue(lines[-1].startswith(self.PASS), lines)

    def test_old_files_that_are_not_asked_make_no_miss(self):
        flow = "on: pull_request\njobs:\n  z:\n    steps:\n      - uses: zizmorcore/zizmor-action@v1\n"
        repo, parent = self.mapped({".github/workflows/x.yml": flow, "app/icon.png": b"\x89PNG\r\n\x1a\n\0",
                                    "server/old.sql": "select 1;\n", "server/old.j2": "x\n",
                                    "docs/design/sketch.py": "x\n", "tools/empty": "",
                                    "data/old.dat": b"\xff\xfe\0x", "Makefile": "all:\n"})
        self.passed(self.judge(repo, parent))


class InstalledCopy(unittest.TestCase):
    """An installed copy holds no docs/children.txt and no CLAUDE.md, so a script run from it hands over to the clone."""

    SCRIPT = "lint/compliance_probes.py"

    @classmethod
    def setUpClass(cls):
        cls.copy = _test_install.installed_copy(RUN_FOLDER)

    def from_copy(self, pointer, *args):
        env = _test_install.pointer_env(RUN_FOLDER, self.SCRIPT, pointer)
        return subprocess.run([sys.executable, os.path.join(self.copy, *self.SCRIPT.split("/")), *args], env=env,
                              cwd=RUN_FOLDER, capture_output=True, text=True, timeout=120)

    def test_a_run_from_an_installed_copy_runs_the_clones_script(self):
        for args in (["ci", "a child"], ["restates", "x"], ["strict", "x"]):
            with self.subTest(args=args):
                done = self.from_copy("good", *args)
                self.assertEqual((done.returncode, done.stdout), (_test_install.STUB_EXIT, "CLONE %r\n" % args),
                                 done.stderr)

    def test_an_installed_copy_with_no_readable_pointer_says_where_to_run_it(self):
        for pointer in ("none", "unread"):
            with self.subTest(pointer=pointer):
                done = self.from_copy(pointer, "ci", RUN_FOLDER)
                said = [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
                self.assertEqual((done.returncode, len(said)), (2, 1), said)
                self.assertIn("claude-settings", said[0])

    def test_a_run_from_a_checkout_does_not_follow_the_pointer(self):  # control: green on the old code
        env = _test_install.pointer_env(RUN_FOLDER, self.SCRIPT)
        done = subprocess.run([sys.executable, PROBES, "hookpaths", Repo(self).write("a.py").root], env=env,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual((done.returncode, head(done.stdout)), (0, "hookpaths: in shape - no tracked .claude/settings.json"),
                         done.stderr)


class ChildFileSteps(StrictSteps):
    """The steps of the four groups that read a child's tracked files. `group` is the class's own."""

    def repo(self, files, blobs=()):
        """A committed child that tracks `files` {path: text} and `blobs` {path: bytes}."""
        repo = Repo(self)
        for rel, text in files.items():
            repo.write(rel, text)
        for rel, data in dict(blobs).items():
            os.makedirs(os.path.dirname(os.path.join(repo.root, rel)), exist_ok=True)
            with open(os.path.join(repo.root, rel), "wb") as handle:
                handle.write(data)
            repo.git("add", "-f", rel)
        return repo.commit("base")

    def graded(self, repo, score, code, env=None):
        """The output of the group on `repo`, after its exit code and its score are as named."""
        got, out, err = repo.probe(self.group, env=env)
        self.assertEqual(got, code, "want exit %d: %r %r" % (code, out, err))
        self.assertRegex(out, r"(?m)^%s: %s\b" % (self.group, score))
        return out

    def gaps(self, out):
        return "\n".join(line for line in out.splitlines() if re.match(r"\s+.*: gap - ", line))

    def passes(self, repo, score="in shape"):
        out = self.graded(repo, score, 0)
        self.assertEqual(self.gaps(out), "", "an allowed file is named as a gap")

    def shim(self, name, body):
        """The environment of a run that finds the script `body` first on PATH under `name`, and the script's folder."""
        folder = tempfile.mkdtemp(prefix="shim-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
            handle.write(body)
        os.chmod(os.path.join(folder, name), 0o755)
        return dict(os.environ, PATH=folder + os.pathsep + os.environ["PATH"]), folder

    def strict_counts(self, files, misses):
        repo = Repo(self, origin=True)
        for rel, text in files.items():
            repo.write(rel, text)
        self.counted(self.strict(self.child(repo=repo), real=(self.group,))[:2], misses)


# Built from parts, so that no scanner reads this file as a secret or as a conflict.
KEY_HEAD = "-----BEGIN " + "RSA PRIVATE" + " KEY-----"
OPEN_HEAD = "-----BEGIN " + "OPENSSH PRIVATE" + " KEY-----"
KEY_BODY = "MIIEowIBAAKCAQEA" * 4
OURS, SPLIT, THEIRS = "<" * 7 + " ours\n", "=" * 7 + "\n", ">" * 7 + " theirs\n"
TRIPLET = OURS + "a\n" + SPLIT + "b\n" + THEIRS


class SecretsRows(ChildFileSteps, unittest.TestCase):
    group = "secrets"
    BREACHES = {".env": "A=1\n", "keys/AuthKey_ABC.p8": "stand-in\n", "deploy/server.pem": "stand-in\n",
                "notes/deploy.txt": "host notes\n%s\n%s\n" % (KEY_HEAD, KEY_BODY),
                "src/key.py": 'K = """\n%s\n%s\n"""\n' % (OPEN_HEAD, "A" * 60)}

    def test_each_secret_name_and_key_body_is_named_without_its_text(self):
        out = self.graded(self.repo(self.BREACHES), "out", 1)
        for rel in self.BREACHES:
            self.assertIn(rel, self.gaps(out), "no gap line names %s" % rel)
        self.assertRegex(out, r"notes/deploy\.txt:[23]\b", "no line number for the key")
        for text in (KEY_BODY[:16], "A" * 20):
            self.assertNotIn(text, out, "the probe printed key text")

    def test_a_secret_name_in_capitals_is_named(self):
        out = self.graded(self.repo({".ENV": "A=1\n"}), "out", 1)
        self.assertIn(".ENV: gap - a secret file name", self.gaps(out))

    def test_a_key_in_json_with_escaped_slashes_is_named_without_its_text(self):
        # No run of 60 base64 characters stands before the first `\/`.
        body = ("MIIEvQIBADAN" + "\\/") * 10
        head_line = "-----BEGIN " + "PRIVATE" + " KEY-----"
        text = '{"type": "account",\n "private_key": "%s\\n%s\\n"}\n' % (head_line, body)
        out = self.graded(self.repo({"conf/account.json": text}), "out", 1)
        self.assertIn("a private key at conf/account.json:2", self.gaps(out))
        self.assertNotIn("MIIEvQIBADAN", out, "the probe printed key text")

    def test_stand_ins_public_blocks_and_binary_files_pass(self):
        cert = "-----BEGIN CERTIFICATE-----\n%s\n" % KEY_BODY
        self.passes(self.repo({
            ".env.example": "A=\n", ".ENV.EXAMPLE": "A=\n", "docs/pem.txt": "about pem files\n", "tls/chain.txt": cert,
            "tests/test_key.py": 'K = """%s\nstand-in\n"""\n' % KEY_HEAD,
            "tests/short.txt": "%s\n%s\n" % (KEY_HEAD, "A" * 59),
            "tests/scan.js": "const HEAD = '%s';\n// %s\n" % (KEY_HEAD, KEY_HEAD),
        }, blobs={"icon.png": b"\x89PNG\r\n\x1a\n\x00\xff\xfe"}))

    def test_a_file_that_cannot_be_read_is_unknown_unless_a_gap_stands(self):
        repo = self.repo({"a.txt": "a\n"})
        os.remove(os.path.join(repo.root, "a.txt"))
        self.graded(repo, "unknown", 2)
        with self.subTest(case="beside a gap"):
            repo.write("server.pem")
            self.graded(repo, "out", 1)

    def test_strict_counts_each_secret_file(self):
        self.strict_counts({"server.pem": "stand-in\n", "id_rsa": "stand-in\n"}, 2)


BARE_LAUNCH = 'import { chromium } from "playwright";\nconst b = await chromium.launch();\n'
SWITCHES = '"--use-mock-keychain", "--password-store=basic"'


def crlf(text):
    return text.replace("\n", "\r\n")


def flow(script):
    body = "".join("          %s\n" % line for line in script.splitlines())
    return "on:\n  push:\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - run: |\n" + body


# A port check lists pids, so each later kill in the script must be of its own jobs.
PORT_CHECK = "if lsof -t -i:3000 >/dev/null; then exit 1; fi\n"


class ScriptsRows(ChildFileSteps, unittest.TestCase):
    group = "scripts"
    BREACHES = {
        "tools/shot.mjs": BARE_LAUNCH,
        "tools/shot.ts": BARE_LAUNCH,
        "tools/shot.py": "from playwright.sync_api import sync_playwright\nwith sync_playwright() as p:\n"
                         "    p.chromium.launch()\n",
        "scripts/stop.sh": "# don't keep it\necho '# not a comment'; pkill -f node\n",
        "Makefile": "stop:\n\t@killall node\n",
        "package.json": '{"scripts": {"stop": "pgrep node | xargs kill"}}\n',
        ".github/workflows/stop.yml": flow("lsof -t -i:3000 | xargs kill"),
        "scripts/clean.sh": "cd build\nrm -rf out\n",
        "web/Makefile": "clean:\n\tcd build; rm -rf out\n",
    }

    def test_each_breach_form_is_named(self):
        out = self.graded(self.repo(self.BREACHES), "out", 1)
        for rel in self.BREACHES:
            self.assertRegex(self.gaps(out), r"(?<![\w/])%s\b" % re.escape(rel), "no gap line names %s" % rel)

    def test_safe_forms_pass(self):
        self.passes(self.repo({
            "tools/inline.mjs": "const b = await chromium.launch({ args: [%s] });\n" % SWITCHES,
            "tools/sw.mjs": "export const SW = [%s];\n" % SWITCHES,
            "tools/imports.mjs": 'import { SW } from "./sw.mjs";\nconst b = await chromium.launch({ args: [...SW] });\n',
            "tools/text.mjs": "// chromium.launch()\nconst help = `\n  chromium.launch()\n  pkill node\n`;\n"
                              "const s = '/* not a comment'; // don't\n",
            "tools/open.sh": "npx playwright screenshot http://localhost out.png\n",
            "scripts/stop.sh": '# pkill node\necho "pkill -f node"\ngrep killall notes.txt\nkill "$PID"\n'
                               "pkill -P $$\nlsof -i :3000\n",
            "scripts/clean.sh": "set -euo pipefail\ncd build\nrm -rf out\n",
            "scripts/abs.sh": 'cd build\nrm -rf /tmp/scratch\nrm -rf "$OUT"\n',
            "scripts/write.sh": "cat > run.txt <<'EOF'\ncd build\nrm -rf out\npkill node\nEOF\n",
            # each recipe line is its own shell, so the cd does not reach the delete
            "Makefile": "clean:\n\tcd build\n\trm -rf out\n",
            "package.json": '{"description": "pkill node", "scripts": {"stop": "kill $PID"}}\n',
            ".github/workflows/stop.yml": flow('echo "killall node"  # pkill').replace(
                "      - run: |", "      - name: pkill node\n        run: |"),
            "docs/stop.md": "Run `pkill node`.\n",
            "tools/split.mjs": "const b = await chromium /* the one */ .launch({ args: [%s] });\n" % SWITCHES,
        }))

    def launched(self, rel, text):
        """The one file `rel` is graded a gap for a browser launch with no switches."""
        out = self.graded(self.repo({rel: text}), "out", 1)
        self.assertRegex(self.gaps(out), r"(?m)^\s+%s: gap - a browser launch" % re.escape(rel))

    def test_a_launch_split_by_a_comment_is_named(self):
        for rel, text in (
                ("tools/block.mjs", "const b = await chromium /* the one */ .launch();\n"),
                ("tools/lines.mjs", "const b = await chromium\n  // the one\n  .launch();\n"),
                ("tools/note.py", "with sync_playwright() as p:\n    b = (p.chromium  # the one\n         .launch())\n")):
            with self.subTest(file=rel):
                self.launched(rel, text)

    def test_a_spawn_of_a_chrome_with_no_switches_is_named(self):
        # a spawn of a Chrome holds no launch call
        for rel, text in (("tools/spawn.mjs", 'spawn("google-chrome", ["--headless", url]);\n'),
                          ("tools/spawn.py", 'subprocess.run(["chromium", "--headless", url])\n')):
            with self.subTest(file=rel):
                self.launched(rel, text)

    def killed(self, rel, text):
        """The one file `rel` is graded a gap for a machine-wide kill."""
        out = self.graded(self.repo({}, blobs={rel: text.encode()}), "out", 1)
        self.assertRegex(self.gaps(out), r"(?m)^\s+%s: gap - .*a machine-wide kill" % re.escape(rel))

    def test_a_kill_in_a_crlf_workflow_block_is_named(self):
        self.killed(".github/workflows/stop.yml", crlf(flow("echo a\npkill node")))

    def test_a_kill_in_a_crlf_action_block_is_named(self):
        self.killed("act/action.yml", crlf("runs:\n  using: composite\n  steps:\n    - run: |\n        echo a\n"
                                           "        pkill node\n      shell: bash\n"))

    def test_a_kill_continued_over_crlf_lines_of_a_shell_script_is_named(self):
        self.killed("stop.sh", crlf("pgrep node | \\\n  xargs kill\n"))

    def test_a_kill_continued_over_crlf_lines_of_a_makefile_is_named(self):
        self.killed("Makefile", crlf("stop:\n\tpgrep node | \\\n\txargs kill\n"))

    def test_a_kill_word_continued_over_crlf_lines_as_data_passes(self):
        self.passes(self.repo({}, blobs={"say.sh": crlf("echo \\\n  pkill node\n").encode(),
                                         "Makefile": crlf("say:\n\techo a \\\n\t  pkill node\n").encode()}))

    def test_a_kill_on_the_line_after_a_pipe_is_named(self):
        self.killed("stop.sh", "pgrep node |\n  xargs kill\n")
        self.passes(self.repo({"say.sh": "echo node |\n  cat\n"}))  # control: a harmless pipe over two lines

    def test_a_kill_in_a_case_arm_on_its_own_line_is_named(self):
        self.killed("ctl.sh", 'case "$1" in\n  stop) pkill node ;;\nesac\n')

    def test_a_kill_in_a_case_on_one_line_is_named(self):
        for text in ("case $1 in stop) pkill node ;; esac\n",
                     "for x in a b; do case $x in stop) pkill node ;; esac; done\n",
                     'if [ -n "$1" ]; then case $1 in stop) pkill node ;; esac; fi\n',
                     "ctl() { case $1 in stop) pkill node ;; esac; }\n",
                     "case $(uname -s) in Linux) pkill node ;; esac\n",
                     "case $((i)) in 0) pkill node ;; esac\n"):
            with self.subTest(script=text):
                self.killed("ctl.sh", text)

    def test_a_kill_in_a_case_arm_of_two_patterns_is_named(self):
        self.killed("ctl.sh", 'case "$1" in\n  stop|halt) pkill node ;;\nesac\n')

    def test_a_kill_that_a_single_quoted_trap_runs_is_named(self):
        self.killed("run.sh", "trap 'pkill node' EXIT\n")

    def test_a_kill_that_a_double_quoted_trap_runs_is_named(self):
        self.killed("run.sh", 'trap "echo bye; pkill node" INT TERM\n')

    def test_asking_whether_pkill_exists_with_command_v_passes(self):
        self.passes(self.repo({"has.sh": "if command -v pkill >/dev/null; then echo yes; fi\n"}))

    def test_asking_whether_pkill_exists_with_command_capital_v_passes(self):
        self.passes(self.repo({"has.sh": "command -V pkill\n"}))

    def test_a_port_check_beside_a_kill_of_the_last_job_passes(self):
        for text in ('server &\nP=$!\nsleep 1\nkill "$P"\n',
                     "trap 'kill $(jobs -p)' EXIT\nserver &\nwait\n",
                     'server &\nP=$!\n(sleep 5; kill "$P") &\n',
                     'PIDS=""\nserver &\nPIDS="$PIDS $!"\nworker &\nPIDS="$PIDS $!"\nkill $PIDS\n',
                     'server &\nPID=$!\nstop() { kill "$PID"; }\n',
                     # signal 0 sends nothing; group 0 and the job's own group are the script's
                     'server &\nP=$!\nkill -0 "$PID"\n',
                     'trap "kill 0" EXIT\nserver &\nwait\n',
                     'server &\nP=$!\n(kill $P)\n',
                     'server &\nP=$!\nkill -TERM -- "-$P"\n'):
            with self.subTest(script=text):
                self.passes(self.repo({"serve.sh": PORT_CHECK + text}))

    def test_pkill_of_the_children_of_the_last_job_passes(self):
        self.passes(self.repo({"serve.sh": 'server &\nSERVER_PID=$!\npkill -P "$SERVER_PID"\n'}))

    def test_kills_near_the_allowed_forms_are_still_named(self):
        for text in ("kill $(lsof -t -i:3000)\n", 'P=$(lsof -t -i:3000); kill "$P"\n',
                     'server &\nP=$!\nQ=$(lsof -t -i:3000)\nkill "$P" "$Q"\n', 'pkill -P "$SERVER_PID"\n',
                     "command pkill node\n", "kill $(pgrep node)\n",
                     "ctl() { pkill node; }\n", "ctl () { killall node; }\n", "function ctl { pkill node; }\n",
                     "trap 'kill $(jobs -p) $(lsof -t -i:3000)' EXIT\n",
                     PORT_CHECK + '(sleep 5; kill $(lsof -t -i:3000)) &\n',
                     PORT_CHECK + '(kill $(pgrep node))\n', PORT_CHECK + 'kill -TERM -- "-1"\n',
                     PORT_CHECK + 'server &\nPIDS="$OTHER $!"\nkill $PIDS\n',
                     PORT_CHECK + 'server &\nPIDS=$!\nPIDS="$PIDS 1234"\nkill $PIDS\n',
                     # a second assignment of another form: the variable is no longer the job's pid alone
                     'server &\nP=$!\nP+=0\npkill -P "$P"\n',
                     "server &\nP=$!\nprintf -v P '%s' 1234\npkill -P \"$P\"\n"):
            with self.subTest(script=text):
                self.killed("stop.sh", text)

    def test_pkill_of_the_children_of_init_is_named(self):
        self.killed("stop.sh", "pkill -P 1\n")

    def test_a_package_json_with_a_byte_order_mark_is_read(self):
        self.killed("package.json", '\ufeff{"scripts": {"stop": "pkill node"}}\n')

    def test_an_unparsable_package_json_under_a_test_path_is_skipped(self):
        self.passes(self.repo({"tests/fixtures/bad/package.json": "{\n", "a.sh": "true\n"}))

    def test_an_unparsable_package_json_elsewhere_is_unknown(self):  # control: green on the old code
        self.graded(self.repo({"web/package.json": "{\n", "a.sh": "true\n"}), "unknown", 2)

    def test_an_imported_launch_with_no_switches_names_its_module(self):
        out = self.graded(self.repo({"tools/lib.mjs": "export const open = () => chromium.launch();\n",
                                     "tools/run.mjs": 'import { open } from "./lib.mjs";\nawait open();\n'}), "out", 1)
        self.assertIn("tools/lib.mjs", self.gaps(out))

    def test_a_script_that_cannot_be_read_is_unknown_unless_a_gap_stands(self):
        repo = self.repo({"a.sh": "true\n"})
        os.remove(os.path.join(repo.root, "a.sh"))
        self.graded(repo, "unknown", 2)
        with self.subTest(case="beside a gap"):
            repo.write("b.sh", "pkill node\n")
            self.graded(repo, "out", 1)

    def test_strict_counts_each_script_file(self):
        self.strict_counts({"a.sh": "pkill node\nkillall node\n", "tools/shot.mjs": BARE_LAUNCH}, 2)


# A `git` whose `cat-file` fails and whose every other command is the real one's.
FAILING_CAT_FILE = """#!%s
import os, sys
if "cat-file" in sys.argv[1:]:
    sys.exit(128)
os.execv(%r, sys.argv)
"""


class MarkersRows(ChildFileSteps, unittest.TestCase):
    group = "markers"

    def test_a_full_triplet_in_one_file_is_named(self):
        out = self.graded(self.repo({"docs/a b.md": TRIPLET, "src/x.py": "x = 1\n" + TRIPLET}), "out", 1)
        for rel in ("docs/a b.md", "src/x.py"):
            self.assertIn(rel, self.gaps(out), "no gap line names %s" % rel)

    def test_partial_and_split_markers_pass(self):
        self.passes(self.repo({"README.md": "Title\n" + SPLIT, "two.txt": OURS + SPLIT, "a.txt": OURS, "b.txt": SPLIT,
                               "c.txt": THEIRS, "quote.py": "M = %r\n" % TRIPLET}))

    def test_a_git_read_that_fails_is_unknown(self):
        repo = self.repo({"a.txt": "a\n"})
        sha = subprocess.run(["git", "-C", repo.root, "rev-parse", "HEAD:a.txt"], check=True, capture_output=True,
                             text=True).stdout.strip()
        path = os.path.join(repo.root, ".git", "objects", sha[:2], sha[2:])
        os.chmod(path, 0o600)  # git writes objects read-only, which Windows will not remove
        os.remove(path)
        self.graded(repo, "unknown", 2)

    @unittest.skipIf(os.name == "nt", "the fake git is a POSIX script")
    def test_a_blob_read_that_fails_under_a_marker_finding_is_unknown(self):
        repo = self.repo({"a.txt": TRIPLET})
        env, _ = self.shim("git", FAILING_CAT_FILE % (sys.executable, shutil.which("git")))
        self.graded(repo, "unknown", 2, env=env)

    def test_strict_counts_each_marked_file(self):
        self.strict_counts({"a.txt": TRIPLET, "b.txt": TRIPLET}, 2)


# A `node` that stands for the real one, so a verdict never depends on the typescript of this machine. A run of
# map-check.mjs writes its path and folder to NODE_LOG and exits NODE_EXIT, with a `[FAIL]` line on exit 1 as
# map-check prints one. NODE_CRASH makes the run a crash of node instead: a stack trace and exit 1.
FAKE_NODE = """#!%s
import os, sys
if os.environ.get("NODE_NO_TYPESCRIPT"):
    sys.stderr.write("Error: The skill cannot load the typescript package from x. Cannot find module 'typescript'\\n")
    sys.exit(1)
script = next((a for a in sys.argv[1:] if a.endswith("map-check.mjs")), None)
if script:
    with open(os.environ["NODE_LOG"], "w") as handle:
        handle.write(script + "\\n" + os.getcwd())
    if os.environ.get("NODE_CRASH"):
        sys.stderr.write("TypeError: x is not a function\\n    at map-check.mjs:1:1\\n")
        sys.exit(1)
    if os.environ["NODE_EXIT"] == "1":
        print("[FAIL] MAP1 a code file is not in docs/map")
    sys.exit(int(os.environ["NODE_EXIT"]))
"""


@unittest.skipIf(os.name == "nt", "the fake node is a POSIX script")
class MapRows(ChildFileSteps, unittest.TestCase):
    group = "map"

    def node(self, code=0, **env):
        """The environment of a run whose only `node` is the fake one, and the file that the fake writes."""
        base, folder = self.shim("node", FAKE_NODE % sys.executable)
        log = os.path.join(folder, "log")
        return dict(base, NODE_LOG=log, NODE_EXIT=str(code), **env), log

    def mapped(self):
        return self.repo({"map.config.json": "{}\n"})

    def test_no_tracked_map_config_is_not_applicable(self):
        self.passes(self.repo({"a.py": "x = 1\n", "docs/map/a.md": "a\n"}), "n/a")

    def test_the_exit_code_of_map_check_in_the_child_is_the_grade(self):
        repo = self.mapped()
        for code, score, got in ((1, "out", 1), (0, "in shape", 0)):
            with self.subTest(exit=code):
                env, log = self.node(code)
                out = self.graded(repo, score, got, env=env)
                self.assertEqual(bool(self.gaps(out)), bool(code), out)
                if code:
                    self.assertIn("map-check fails: MAP1", self.gaps(out))
                with open(log, encoding="utf-8") as handle:
                    script, cwd = handle.read().split("\n")
                self.assertTrue(os.path.samefile(script, os.path.join(CHECKOUT, "skills", "plain-english-map", "scripts",
                                                                      "map-check.mjs")), script)
                self.assertTrue(os.path.samefile(cwd, repo.root), cwd)

    def test_a_crash_of_node_with_no_fail_line_is_unknown(self):
        self.graded(self.mapped(), "unknown", 2, env=self.node(1, NODE_CRASH="1")[0])

    def test_missing_typescript_is_unknown(self):
        self.graded(self.mapped(), "unknown", 2, env=self.node(NODE_NO_TYPESCRIPT="1")[0])

    def test_missing_node_is_unknown(self):
        only_git = tempfile.mkdtemp(prefix="path-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, only_git, True)
        os.symlink(shutil.which("git"), os.path.join(only_git, "git"))
        self.graded(self.mapped(), "unknown", 2, env=dict(os.environ, PATH=only_git))

    def test_strict_counts_a_stale_map(self):
        env = self.node(1)[0]
        repo = Repo(self, origin=True).write("map.config.json", "{}\n")
        self.counted(self.strict(self.child(repo=repo), real=("map",),
                                 env={k: env[k] for k in ("PATH", "NODE_LOG", "NODE_EXIT")})[:2], 1)


class ShardWiring(unittest.TestCase):
    """COMPLIANCE_SHARD=<i>/<n> is read by this file's entry point. A bad value fails loudly and runs nothing."""

    ONE_TEST = "ScreenSuffixesOneHome.test_compliance_probes_reads_the_one_home"  # one fast case, named by -k

    def run_one(self, shard, pattern=ONE_TEST):
        env = {k: v for k, v in os.environ.items() if k != "COMPLIANCE_SHARD"}  # the caller's value never reaches the child
        if shard is not None:
            env["COMPLIANCE_SHARD"] = shard
        return subprocess.run([sys.executable, os.path.abspath(__file__), "-v", "-k", pattern],
                              capture_output=True, text=True, env=env)

    def test_a_bad_shard_value_fails_loudly_and_runs_nothing(self):
        # Named failure: the entry point ignores COMPLIANCE_SHARD, so 2/1 runs the test and exits 0 with a "Ran " line.
        # The unset control first: the -k pattern must match one case, or the subject below is red for the wrong reason.
        control = self.run_one(None)
        self.assertEqual(control.returncode, 0, "no shard value: the one case did not pass: " + control.stdout + control.stderr)
        self.assertIn("Ran 1 test", control.stdout + control.stderr, "the -k pattern matched no single case")
        r = self.run_one("2/1")
        self.assertNotEqual(r.returncode, 0, "COMPLIANCE_SHARD=2/1 exited 0: " + r.stdout + r.stderr)
        self.assertIn("COMPLIANCE_SHARD", r.stdout + r.stderr, "the shard error does not name COMPLIANCE_SHARD")
        self.assertNotIn("Ran ", r.stdout + r.stderr, "COMPLIANCE_SHARD=2/1 ran tests")

    def names_run(self, shard):
        r = self.run_one(shard, "PrBodyHash.")  # one small fast class, more tests than shards
        self.assertEqual(r.returncode, 0, f"COMPLIANCE_SHARD={shard} failed: " + r.stdout + r.stderr)
        return re.findall(r"^(test_\w+) \(", r.stderr, re.M), r.stderr

    def test_the_four_shards_run_every_test_exactly_once(self):
        # Named failure: the entry point ignores COMPLIANCE_SHARD, so each shard runs the whole suite.
        whole, _ = self.names_run(None)
        self.assertGreaterEqual(len(whole), 4, "the control run named too few tests to cut in four")
        runs = [self.names_run(f"{i}/4") for i in range(1, 5)]
        self.assertEqual(sorted(n for names, _ in runs for n in names), sorted(whole), "the four shards do not run each test exactly once")
        for i, (names, err) in enumerate(runs, 1):
            self.assertIn(f"COMPLIANCE_SHARD={i}/4: {len(names)} tests run in this shard", err, "the shard count is not printed")


ARTIFACT_LINK = "https://claude" + ".ai/artifact/" + "page01"  # built from parts: our own check refuses the text
ROW_NAMES = ["row-name-%02d" % n for n in range(1, 9)]
ROW_LIST = "ROW_NAMES = [%s]\n" % ", ".join('"%s"' % name for name in ROW_NAMES)


class ChildRows:
    """The steps the cases of the three child rows share: a committed child, and what the command prints for one group."""

    def repo(self, *commits, origin=False):
        """A child with one commit per {path: text} of `commits`, so a later file is the newer one."""
        repo = Repo(self, origin=origin)
        for files in commits:
            for rel, text in files.items():
                repo.write(rel, text)
            repo.commit()
        return repo

    def said(self, repo, group, code, head):
        """The printed lines, after the group line starts `<group>: <head>` and the exit code is `code`."""
        got, out, err = repo.probe(group)
        lines = out.splitlines()
        self.assertEqual((got, bool(lines) and lines[0].startswith("%s: %s" % (group, head))), (code, True),
                         "want %s: %s, exit %d; got exit %d: %r %r" % (group, head, code, got, out, err[:300]))
        return lines

    def gaps(self, repo, group, *items):
        """Exit 1, and the item lines are exactly `items`."""
        got, out, err = repo.probe(group)
        found = [line for line in out.splitlines() if ": gap - " in line]
        self.assertEqual((got, out.startswith(group + ": "), sorted(found)), (1, True, sorted(items)),
                         "%s: exit %d, %r %r" % (group, got, out, err[:300]))


class ChildStaleCites(ChildRows, unittest.TestCase):
    """`stale-cites <child>`: a cite whose line anchor is gone, and a dead path whose new place the checker names. It names one
    only for one file of the same name that holds like content, or that git renamed it to."""

    TREE = {"src/keep.py": "x = 1\n"}
    BODY = "".join("def step_%d():\n    return %d\n" % (n, n) for n in range(12))  # enough lines to be like or unlike

    def child(self, files, moves=(), removed=()):
        """`moves`: (old, new, text at new) of a file that git history holds at `old`. `removed`: paths that history holds
        and HEAD does not."""
        first = {old: self.BODY for old, _, _ in moves}
        first.update({rel: self.BODY for rel in removed})
        repo = self.repo({**self.TREE, **first, **files})
        for old, new, text in moves:
            os.makedirs(os.path.dirname(os.path.join(repo.root, new)), exist_ok=True)
            repo.git("mv", old, new).write(new, text)
        for rel in removed:
            repo.git("rm", "-q", rel)
        return repo.commit() if moves or removed else repo

    def test_a_cite_of_a_moved_file_is_a_gap_that_names_the_new_place(self):
        line = "  README.md line 3: gap - STALE003 src/%s moved to lib/%s"
        cite = {"README.md": "# Child\n\nSee `src/old.py`.\n"}
        for name, kwargs, want in (
                ("the same content", {"files": cite, "moves": [("src/old.py", "lib/old.py", self.BODY)]}, "old.py"),
                ("one line changed", {"files": cite, "moves": [("src/old.py", "lib/old.py", self.BODY + "# more\n")]}, "old.py"),
                ("copied in one commit and removed in a later one", {"files": cite, "copied": ("src/old.py", "lib/old.py")},
                 "old.py")):
            with self.subTest(name):
                copied = kwargs.pop("copied", None)
                if copied:
                    repo = self.child(files={**kwargs["files"], copied[0]: self.BODY})
                    repo.write(copied[1], self.BODY).commit()
                    repo.git("rm", "-q", copied[0]).commit()
                else:
                    repo = self.child(**kwargs)
                self.gaps(repo, "stale-cites", line % (want, want))

    def test_a_file_that_only_shares_the_name_is_no_new_place(self):
        cite = {"README.md": "See `src/specs/plan.md`.\n", "agents/plan.md": "# An agent\n\nIt reads a brief.\n"}
        for name, kwargs in (("the old path never was", {"files": cite}),
                             ("the old file was deleted", {"files": cite, "removed": ["src/specs/plan.md"]}),
                             ("a parent folder of the same name", {
                                 "files": {"README.md": "See `src/specs/plan.md`.\n", "agents/specs/plan.md": "# An agent\n"},
                                 "removed": ["src/specs/plan.md"]})):
            with self.subTest(name):
                got, out, err = self.child(**kwargs).probe("stale-cites")
                self.assertEqual((got in (0, 1), out.startswith("stale-cites: ")), (True, True), "%r %r" % (out, err[:300]))
                named = [row for row in out.splitlines() if "agents/" in row]
                self.assertEqual(named, [], "a new home is named for a file that only shares the name")
                for row in out.splitlines():
                    if "src/specs/plan.md" in row:
                        self.assertIn("no such file", row)

    def test_an_anchor_past_the_end_of_its_file_is_a_gap(self):
        # A dated page is read only for a file in its own folder, so its anchor into another folder stands.
        dated = "docs/reports/2026-11-01"
        for name, page, cite, others in (
                ("a page", "README.md", "src/keep.py:40", {}),
                ("a dated page, its own folder", dated + "/run.md", dated + "/data.py:40",
                 {dated + "/data.py": "x = 1\n", dated + "/other.md": "See `src/keep.py:40`.\n"})):
            with self.subTest(name):
                repo = self.child({page: "# Child\n\nSee `%s`.\n" % cite, **others})
                got, out, err = repo.probe("stale-cites")
                found = [line for line in out.splitlines() if ": gap - " in line]
                self.assertEqual((got, len(found)), (1, 1), "%r %r" % (out, err[:300]))
                self.assertTrue(found[0].startswith("  %s line 3: gap - STALE004 " % page), found)
                self.assertIn(cite, found[0])

    def test_each_moved_cite_of_one_line_is_its_own_gap_and_a_gone_one_beside_it_is_none(self):
        repo = self.child({"README.md": "See `src/old.py`, `src/gone.py` and `src/two.py`.\n"},
                          moves=[("src/old.py", "lib/old.py", self.BODY), ("src/two.py", "lib/two.py", self.BODY)])
        self.gaps(repo, "stale-cites", "  README.md line 1: gap - STALE003 src/old.py moved to lib/old.py",
                  "  README.md line 1: gap - STALE003 src/two.py moved to lib/two.py")

    def test_what_is_no_move_is_in_shape(self):
        # git renamed each file but the gone one, so only the named thing keeps its cite from a gap.
        for name, cite, moves, removed in (
                ("a file that is gone with no new place", "src/gone.py", [], ["src/gone.py"]),
                ("an elided path", "src/.../old.py", [("src/tools/old.py", "lib/tools/old.py", self.BODY)], []),
                ("a hint that names notes.md", "src/notes.md", [("src/notes.md", "lib/notes.md", self.BODY)], []),
                ("a hint that names README.md", "src/README.md", [("src/README.md", "lib/README.md", self.BODY)], [])):
            with self.subTest(name):
                repo = self.child({"docs/a.md": "We had `%s`.\n" % cite}, moves=moves, removed=removed)
                self.said(repo, "stale-cites", 0, "in shape")

    MOVE = [("src/old.py", "lib/tools/old.py", BODY)]

    def test_a_line_that_tells_of_the_move_is_no_gap(self):
        for name, line in (("the new path", "`src/old.py` moved to `lib/tools/old.py` on main."),
                           ("the new path, unquoted", "- `src/old.py`: moved to lib/tools/old.py on main."),
                           ("the new folder", "| carries `src/old.py` (now at lib/tools/ after the layout move) | no |")):
            with self.subTest(name):
                self.said(self.child({"docs/a.md": line + "\n"}, moves=self.MOVE), "stale-cites", 0, "in shape")

    def test_a_line_that_names_only_an_unrelated_living_path_stays_a_gap(self):
        repo = self.child({"docs/a.md": "`src/old.py` reads `src/keep.py`, as docs/other/ says.\n",
                           "docs/other/x.md": "plain\n"}, moves=self.MOVE)
        self.gaps(repo, "stale-cites", "  docs/a.md line 1: gap - STALE003 src/old.py moved to lib/tools/old.py")

    def test_a_cite_in_a_record_of_its_own_day_is_not_counted(self):
        cite = "See `src/old.py`.\n"
        # A dated page's cite of a file in its own folder, by a wrong path, is counted. A CHANGELOG there is not.
        dated, beside = "docs/reports/2026-11-01", "See `docs/2026-11-01/result.json`.\n"
        repo = self.child({"CHANGELOG.md": cite, "docs/fenced.md": "```\n" + cite + "```\n",
                           "docs/marked.md": "See `src/old.py`. <!-- ste-disable-line STALE001 -->\n",
                           dated + "/run.md": cite + beside, dated + "/CHANGELOG.md": beside,
                           dated + "/result.json": "{}\n", "docs/now.md": cite}, moves=self.MOVE)
        self.gaps(repo, "stale-cites", "  docs/now.md line 1: gap - STALE003 src/old.py moved to lib/tools/old.py",
                  "  %s/run.md line 2: gap - STALE003 docs/2026-11-01/result.json moved to %s/result.json" % (dated, dated))

    def test_a_dated_page_takes_a_file_of_its_folder_only_for_a_cite_that_means_it(self):
        # A common name beside the page says nothing: the cite names its folder, or its page, or git shows the move.
        design, screens = "docs/design", "docs/explore/2026-11-21/screens"
        rows = (  # (page, the cited path, the file beside the page)
            (screens + "/status-row/status-row-1-notes.md", design + "/churn-2026-11-20/status-row/status-row-1.html"),
            ("docs/explore/2026-11-21/warmth/adaptive-light-notes.md", design + "/mockups/adaptive-light.html"),
            (design + "/ideas-2026-11-21/kbd-column/kbd-column-1-notes.md", design + "/kbd-column-1.html"))
        files, want = {design + "/keep.md": "plain\n", design + "/mockups/keep.md": "plain\n",
                       design + "/churn-2026-11-20/keep.md": "plain\n", "web/keep.js": "x\n"}, []
        for page, cite in rows:
            beside = "%s/%s" % (os.path.dirname(page), os.path.basename(cite))
            files[page] = "# Notes\n\nMockup: `%s`.\n" % cite
            files[beside] = "<p>Save.</p>\n"
            want.append("  %s line 3: gap - STALE003 %s moved to %s" % (page, cite, beside))
        files["docs/reports/2026-11-01/run.md"] = "The live page `web/index.html` was deleted.\n"
        files["docs/reports/2026-11-01/index.html"] = "<p>A report.</p>\n"
        # git shows this move, so the folder names need not agree.
        files["docs/reports/2026-11-02/run.md"] = "See `src/old.py`.\n"
        repo = self.child(files, moves=[("src/old.py", "docs/reports/2026-11-02/old.py", self.BODY)])
        want.append("  docs/reports/2026-11-02/run.md line 1: gap - STALE003 src/old.py moved to docs/reports/2026-11-02/old.py")
        self.gaps(repo, "stale-cites", *want)

    def test_no_tracked_markdown_is_not_applicable(self):
        self.said(self.child({}), "stale-cites", 0, "n/a")

    def test_an_exclude_file_that_cannot_be_read_is_unknown(self):
        repo = self.child({"README.md": "See `src/old.py`.\n"})
        with open(os.path.join(repo.root, ".ste-lint-exclude"), "wb") as handle:
            handle.write(b"\xff\xfe\n")
        self.said(repo, "stale-cites", 2, "unknown")


def write_ref(repo, text):
    """Overwrite origin's record branch ref in the child's clone."""
    with open(os.path.join(repo.root, ".git", "refs", "remotes", "origin", "roadmap"), "w", encoding="ascii") as handle:
        handle.write(text + "\n")


def lose_steps(repo):
    done = subprocess.run(["git", "-C", repo.root, "rev-parse", "origin/roadmap:roadmap/data/steps"], capture_output=True,
                          text=True, check=True)
    lost = done.stdout.strip()
    os.remove(os.path.join(repo.root, ".git", "objects", lost[:2], lost[2:]))


class ChildArtifacts(ChildRows, unittest.TestCase):
    """`artifacts <child>`: each FAIL of lint/check_artifact_cites.py is a gap; a find in a roadmap step is only shown."""

    REGISTRY = json.dumps({"kinds": {}, "artifacts": [{"id": "page01", "role": "waiting-page", "export": "waiting",
                                                       "links": [{"account": "work", "url": ARTIFACT_LINK}]}]})

    def child(self, files, step=None, record=True):
        """`record`: origin holds the record branch, whose one step holds the text `step`."""
        repo = self.repo({EXTRAS: self.REGISTRY, **files}, origin=True)
        repo.git("push", "-q", "origin", "main")
        if record:
            repo.branch("roadmap").write("roadmap/data/steps/c1.json", json.dumps({"note": step or "plain"})).commit()
            repo.git("push", "-q", "origin", "roadmap").git("checkout", "-q", "main").git("branch", "-q", "-D", "roadmap")
        return repo

    def test_a_bare_link_in_a_decision_or_a_debt_is_a_gap(self):
        repo = self.child({"docs/decisions/x.md": "# X\n\nSee %s\n" % ARTIFACT_LINK, "docs/debts/y.md": "%s\n" % ARTIFACT_LINK})
        self.gaps(repo, "artifacts", "  bare link: gap - docs/decisions/x.md:3", "  bare link: gap - docs/debts/y.md:1")

    def test_a_registered_cite_is_in_shape(self):
        self.said(self.child({"docs/decisions/x.md": "See artifact:page01\n"}), "artifacts", 0, "in shape")

    def test_a_link_in_a_roadmap_step_is_shown_and_not_counted(self):
        repo = self.child({"docs/decisions/x.md": "plain\n"}, step="See " + ARTIFACT_LINK)
        lines = self.said(repo, "artifacts", 0, "in shape")
        self.assertIn("roadmap/data/steps/c1.json", "\n".join(lines))

    def test_a_missing_record_branch_reads_the_steps_as_unknown_and_keeps_the_grade(self):
        repo = self.child({"docs/decisions/x.md": "plain\n"}, record=False)
        lines = self.said(repo, "artifacts", 0, "in shape")
        self.assertTrue([line for line in lines if "unknown" in line and "step" in line], "no line reads the steps as unknown: %r" % lines)

    def test_no_decision_debt_or_step_is_not_applicable(self):
        self.said(self.child({"src/a.py": "x = 1\n"}, record=False), "artifacts", 0, "n/a")

    def test_a_steps_read_that_git_fails_is_unknown(self):
        for name, break_read in (("the branch is there, its steps are not", lose_steps),
                                 ("the branch ref names a commit that is not there", lambda repo: write_ref(repo, "1" * 40)),
                                 ("the branch ref holds no object name", lambda repo: write_ref(repo, "not a name"))):
            with self.subTest(name):
                repo = self.child({"docs/decisions/x.md": "plain\n"})
                break_read(repo)
                self.said(repo, "artifacts", 2, "unknown")

    def test_a_layout_file_that_cannot_be_read_is_unknown(self):
        self.said(self.child({EXTRAS: "{not json", "docs/decisions/x.md": "plain\n"}), "artifacts", 2, "unknown")


class ChildCopiedLists(ChildRows, unittest.TestCase):
    """`lists <child>`: a list or a value that two product files of the child each spell."""

    def test_a_list_that_two_product_files_spell_is_a_gap(self):
        repo = self.repo({"server/a.py": ROW_LIST}, {"server/b.py": ROW_LIST})
        self.gaps(repo, "lists", "  server/b.py line 1: gap - held by server/a.py:1")

    def test_a_value_that_two_product_files_spell_is_a_gap(self):
        value = 'RECORD_TARGET = "native-record-row"\n'
        repo = self.repo({"server/a.py": value}, {"server/b.py": value})
        self.gaps(repo, "lists", "  server/b.py line 1: gap - held by server/a.py:1")

    def test_what_is_no_copy_between_product_files_is_in_shape(self):
        event = 'MILESTONE_EVENT = "workflow_dispatch"\n'
        cases = [("a second file imports the list", {"server/a.py": ROW_LIST}, {"server/b.py": "from a import ROW_NAMES\n"}),
                 ("a name of GitHub's workflow syntax", {"server/a.py": event}, {"server/b.py": event}),
                 ("the home is a test", {"tests/test_a.py": ROW_LIST}, {"server/b.py": ROW_LIST})]
        cases += [("the copy is in " + rel, {"server/a.py": ROW_LIST}, {rel: ROW_LIST})
                  for rel in ("tests/test_b.py", "server/fixtures/b.py", "server/__snapshots__/b.py", "records/b.py")]
        for name, first, second in cases:
            with self.subTest(name):
                self.said(self.repo(first, second), "lists", 0, "in shape")

    ARGS = '"-v", "error", "-i", "in.mp4", "-frames:v", "1", "-f", "rawvideo", "pipe:1"'

    def test_two_like_argument_lists_are_no_copied_list(self):
        head = "import subprocess\n\n\n"
        argv = '["ffmpeg", %s]' % self.ARGS
        plain = '["row-tool", "row-one", "row-two", "row-three", "row-four", "row-five"]'  # no option word, no known program
        cases = [("handed to subprocess." + call, head + "def go():\n    subprocess.%s(%s)\n" % (call, plain))
                 for call in ("run", "Popen")]
        cases += [
            ("handed to a helper that hands it on", head + "def tool(args):\n    subprocess.run(args)\n\n\n"
             "def go():\n    tool(%s)\n" % plain),
            # the shape of a child's ffmpeg calls: a named list, a splat in it, and a second list added to it
            ("built in a name and then run", head + 'def go(path, *seek):\n    cmd = ["ffmpeg", "-v", "error", *seek, "-i", path, '
             '"-frames:v", "1"]\n    cmd += ["-pix_fmt", "gray", "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "4", "pipe:1"]\n'
             "    subprocess.run(cmd)\n"),
            ("a program name and option words, handed nowhere here", "def command():\n    return %s\n" % argv),
            ("added to the vector by extend", head + 'def go():\n    cmd = ["row-tool"]\n    cmd.extend(%s)\n'
             "    subprocess.run(cmd)\n" % plain)]
        for name, text in cases:
            with self.subTest(name):
                self.said(self.repo({"server/a.py": text}, {"server/b.py": text}), "lists", 0, "in shape")

    def test_a_list_of_facts_stays_a_list_beside_argument_lists(self):
        run = "import subprocess\n\n\ndef go():\n    subprocess.run([\"ffmpeg\", %s])\n" % self.ARGS
        for name, words in (("a word starts with a dash", ["row-one", "row-two", "-row-three", "row-four", "row-five", "row-six"]),
                            ("file names", ["a.py", "b.py", "c.json", "-d.md", "e.txt", "f.yml"]),
                            ("program names with no option word", sorted(check_copied_lists.PROGRAMS)[:6])):
            with self.subTest(name):
                text = "ROWS = [%s]\n" % ", ".join('"%s"' % word for word in words)
                repo = self.repo({"server/a.py": text, "server/run_a.py": run}, {"server/b.py": text, "server/run_b.py": run})
                self.gaps(repo, "lists", "  server/b.py line 1: gap - held by server/a.py:1")

    def test_a_list_that_reaches_a_program_through_a_star_stays_a_list(self):
        files = "[%s]" % ", ".join('"row-%d.py"' % n for n in range(8))
        head = "import subprocess\n\n\n"
        helper = 'def add(paths):\n    subprocess.run(["git", "add", *paths])\n\n\n'
        named = "def go():\n    FILES = %s\n" % files
        cases = (
            ("starred into the vector", head + named + '    subprocess.run(["git", "add", *FILES])\n', 5),
            ("handed to a helper that stars it", head + helper + named + "    add(FILES)\n", 9),
            ("a literal handed to a helper that stars it", head + helper + "def go():\n    add(%s)\n" % files, 9))
        for name, text, line in cases:
            with self.subTest(name):
                self.gaps(self.repo({"server/a.py": text}, {"server/b.py": text}), "lists",
                          "  server/b.py line %d: gap - held by server/a.py:%d" % (line, line))

    def test_a_generated_file_that_repeats_a_list_is_no_gap(self):
        data = json.dumps({"names": ROW_NAMES}) + "\n"
        said = json.dumps({"_comment": "Generated by tools/make.py. Do not edit.", "names": ROW_NAMES}) + "\n"
        for name, copy in (("a JSON file that says it is generated", {"server/b.json": said}),
                           ("a Python file that says it is generated", {"server/b.py": "# @generated\n" + ROW_LIST}),
                           ("a file that .gitattributes marks", {".gitattributes": "server/b.json linguist-generated=true\n",
                                                                 "server/b.json": data})):
            with self.subTest(name):
                self.said(self.repo({"server/a.py": ROW_LIST}, copy), "lists", 0, "in shape")
        with self.subTest("a JSON file that nothing marks stays a gap"):
            self.gaps(self.repo({"server/a.py": ROW_LIST}, {"server/b.json": data}), "lists",
                      "  server/b.json line 1: gap - held by server/a.py:1")
        # Words that ask for care, or that name a generated file the script reads, leave a file hand written.
        for name, head in (("a head that asks for care", "# Do not edit this list without updating server/a.py\n"),
                           ("a docstring that names what it reads", '"""Reads an auto-generated file."""\n')):
            with self.subTest(name + " stays a gap"):
                self.gaps(self.repo({"server/a.py": ROW_LIST}, {"server/b.py": head + ROW_LIST}), "lists",
                          "  server/b.py line 2: gap - held by server/a.py:1")

    def test_an_index_that_git_cannot_read_is_unknown(self):
        repo = self.repo({"server/a.py": ROW_LIST})
        with open(os.path.join(repo.root, ".git", "index"), "wb") as handle:
            handle.write(b"not an index")
        self.said(repo, "lists", 2, "unknown")

    def test_a_layout_file_that_cannot_be_read_is_unknown(self):
        self.said(self.repo({EXTRAS: "{not json", "server/a.py": "x = 1\n"}), "lists", 2, "unknown")

    def test_the_ready_list_file_of_a_child_is_no_gap(self):
        repo = self.repo({".github/stamp.json": '{"merge": {"readyChecks": ["Unit tests"]}}\n'})
        self.said(repo, "lists", 0, "in shape")

    def test_no_python_json_or_workflow_file_is_not_applicable(self):
        self.said(self.repo({"README.md": "# Child\n"}), "lists", 0, "n/a")

    def test_a_python_file_that_does_not_parse_is_unknown(self):
        self.said(self.repo({"server/a.py": "def (\n"}), "lists", 2, "unknown")


class ChildCiteRowsStrict(StrictSteps, unittest.TestCase):
    """`strict <child>` with one of the three rows run for real: each gap is a miss of its own."""

    def two_misses(self, group, files, newer=None, moved=None):
        repo = Repo(self, origin=True)
        if moved:  # (old, new): history holds the file at `old`, and git renamed it
            repo.write(moved[0]).commit()
            os.makedirs(os.path.dirname(os.path.join(repo.root, moved[1])), exist_ok=True)
            repo.git("mv", *moved)
        if newer:  # the older file is the home of a copy
            for rel, text in files.items():
                repo.write(rel, text)
            repo.commit()
            files = newer
        for rel, text in files.items():
            repo.write(rel, text)
        code, lines, _ = self.strict(self.child(repo=repo), real=(group,))
        misses = [line for line in lines if line.startswith(group + ": ") and ": gap - " in line]
        self.assertEqual((code, len(misses), len(lines)), (1, 2, 3), lines)
        self.assertTrue(lines[-1].startswith(self.FAIL + "2 miss(es), 0 unknown"), lines)

    def test_strict_counts_each_stale_cite(self):
        self.two_misses("stale-cites", {"src/keep.py": "x = 1\n",
                                        "README.md": "See `src/tools/old.py`.\nSee `src/keep.py:40`.\n"},
                        moved=("src/tools/old.py", "lib/old.py"))

    def test_strict_counts_each_bare_artifact_link(self):
        self.two_misses("artifacts", {"docs/decisions/x.md": "%s\n%s\n" % (ARTIFACT_LINK, ARTIFACT_LINK)})

    def test_strict_counts_each_copied_list(self):
        self.two_misses("lists", {"server/a.py": ROW_LIST}, newer={"server/b.py": ROW_LIST, "server/c.py": ROW_LIST})

    def test_strict_names_why_a_record_ref_cannot_be_read(self):
        repo = Repo(self, origin=True).write("docs/decisions/x.md", "plain\n")
        self.child(repo=repo)
        repo.branch("roadmap").write("roadmap/data/steps/c1.json", "{}").commit()
        repo.git("push", "-q", "origin", "roadmap").git("checkout", "-q", "main")
        write_ref(repo, "1" * 40)
        self.unread(self.strict(repo, real=("artifacts",)), "artifacts: ", "steps")

    def test_strict_passes_a_child_whose_record_branch_is_missing(self):
        repo = Repo(self, origin=True).write("docs/decisions/x.md", "plain\n")
        code, lines, _ = self.strict(self.child(repo=repo), real=("artifacts",))
        self.assertEqual((code, len(lines)), (0, 1), lines)


class ChildCiteRowsListed(unittest.TestCase):
    """Each of the three rows has its place in the usage, the docstring's list, GROUPS and probes.md."""

    def test_each_row_is_listed_in_every_place(self):
        probes = load_probes()
        with open(PROBES_MD, encoding="utf-8") as handle:
            rows = handle.read()
        for group in ("stale-cites", "artifacts", "lists"):
            with self.subTest(group):
                self.assertIn(group, probes.GROUPS)
                self.assertIn("compliance_probes.py %s <child root>" % group, probes.__doc__)
                self.assertIn("\n%s: " % group, probes.__doc__)
                self.assertIn("<!-- probe:%s -->" % group, rows)


PARENT = ["parent"]  # `compliance_probes.py parent <root>`: every group of GROUPS on claude-settings' own tree
# The code rules that gave no hit on this tree, and scorecard, which reads stdin and writes a file.
# copy-of: lint/compliance_probes.py: GROUPS holds no mark for a code rule, and a set read from GROUPS less PARENT_SKIPS could never fail
NEVER_SKIPPED = ("layout", "lanecap", "playwright", "ios", "excel", "slugs", "hookpaths") + ("lifts",)


class ParentRun(ChildCiSteps, unittest.TestCase):
    """The shared tools are judged as a child's are: no group is left out unless PARENT_SKIPS names it with a reason."""

    APT = "playwright install --with-deps chromium"

    def judge(self, skips=None, **stubs):
        """(exit code, stdout, {group: [root]}) of the parent run in this process. Each group of GROUPS is stubbed: it
        prints `stubs[name]` = (text, exit code), raises it when it is an exception, or else is in shape."""
        probes = load_probes()
        root, calls = Repo(self).root, {}

        def stub(name):
            def run(at):
                calls.setdefault(name, []).append(at)
                answer = stubs.get(name, ("%s: in shape\n" % name, 0))
                if isinstance(answer, Exception):
                    raise answer
                sys.stdout.write(answer[0])
                return answer[1]
            return run

        names = dict.fromkeys(list(probes.GROUPS) + list(stubs))
        out = io.StringIO()
        with mock.patch.dict(probes.GROUPS, {name: stub(name) for name in names}), \
                mock.patch.object(probes, "PARENT_SKIPS", skips or {}, create=True), mock.patch.dict(os.environ), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = probes.main(PARENT + [root])
        self.assertEqual([at for found in calls.values() for at in found if at != root], [], "a group judged another root")
        return code, out.getvalue(), calls

    def test_a_new_group_is_run_with_no_other_edit(self):
        code, out, calls = self.judge()
        self.assertEqual(code, 0, "control: a run whose every group is in shape must pass: " + out)
        self.assertEqual(set(calls), set(load_probes().GROUPS), "with no skip, every group of GROUPS runs")
        code, out, calls = self.judge(**{"zz-new": ("zz-new: out - planted\n", 1)})
        self.assertIn("zz-new", calls, "a group added to GROUPS was not run")
        self.assertEqual(code, 1, out)
        self.assertIn("zz-new: out - planted", out.splitlines())
        self.assertIn("PARENT_SKIPS", out.splitlines()[-1], "a red run's last line does not say where a skip stands: " + out)

    def test_an_unknown_or_a_crash_fails_the_run(self):
        probes = load_probes()
        for case, answer in (("unknown", ("layout: unknown - planted\n", 2)), ("cannot run", probes.CannotRun("planted")),
                             ("crash", ValueError("planted"))):
            with self.subTest(case):
                code, out, calls = self.judge(layout=answer, excel=("excel: in shape - still run\n", 0))
                self.assertEqual(code, 2, out)
                self.assertIn("layout: unknown - ", out)
                self.assertIn("excel: in shape - still run", out, "one unread group stopped the others")

    def test_a_skipped_group_prints_its_reason_and_does_not_run(self):
        code, out, calls = self.judge(skips={"words": "our glossary defines these names."},
                                      words=("words: out - planted\n", 1))
        self.assertEqual(code, 0, out)
        self.assertNotIn("words", calls, "a skipped group ran")
        self.assertIn("words: n/a on parent - our glossary defines these names.", out.splitlines())
        self.assertIn("layout", calls, "control: a group with no skip runs")

    def test_each_skip_names_a_group_and_gives_a_reason(self):
        probes = load_probes()
        skips = getattr(probes, "PARENT_SKIPS", None)
        self.assertIsInstance(skips, dict, "compliance_probes.py has no PARENT_SKIPS = {group: reason}")
        self.assertEqual(sorted(set(skips) - set(probes.GROUPS)), [], "a skip names no group of GROUPS")
        self.assertEqual([name for name, why in skips.items() if not (isinstance(why, str) and why.strip())], [],
                         "a skip gives no reason")
        self.assertEqual(sorted(set(NEVER_SKIPPED) - set(probes.GROUPS)), [], "NEVER_SKIPPED names no group of GROUPS")
        self.assertEqual(sorted(set(skips) & set(NEVER_SKIPPED)), [], "a code rule is skipped on the parent")
        self.assertIn("scorecard", skips, "scorecard writes a file and reads stdin: it is no judge")

    def test_a_breach_in_bin_or_actions_is_red_and_the_same_words_in_a_comment_are_not(self):
        action = "runs:\n  using: composite\n  steps:\n    - shell: bash\n      run: %s\n"
        for rel, clean, breach in (
                ("bin/x", "#!/bin/sh\n# never: " + self.APT + "\necho ok\n", "#!/bin/sh\n" + self.APT + "\n"),
                ("actions/x/action.yml", action % ("echo ok  # not " + self.APT), action % self.APT)):
            for body, red in ((clean, False), (breach, True)):
                with self.subTest(rel=rel, red=red):
                    repo = Repo(self, origin=True).write(rel, body).publish()
                    done = subprocess.run([sys.executable, PROBES] + PARENT + [repo.root], capture_output=True, text=True)
                    self.assertEqual(done.returncode, int(red), done.stdout + done.stderr)
                    self.assertEqual("apt install: %s:" % rel in done.stdout, red, done.stdout + done.stderr)


    def only(self, group, repo):
        """(exit code, stdout) of the parent run with the real probe of `group` alone, and the real skips."""
        probes = load_probes()
        out = io.StringIO()
        with mock.patch.dict(probes.GROUPS, {group: probes.GROUPS[group]}, clear=True), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = probes.main(PARENT + [repo.root])
        return code, out.getvalue()

    def skipped(self, out, name):
        self.assertTrue([line for line in out.splitlines() if name in line and "n/a" in line],
                        "no line says that `%s` is not judged here: %r" % (name, out))

    def test_ci_on_the_parent_judges_every_item_but_the_two_it_cannot_read(self):
        steps = self
        # claude-settings by its rule anchors, so hang-stop asks for its own wrapper path.
        rules = dict.fromkeys(rule_audit.RULE_FILES, "")
        rules["CLAUDE.md"] = "".join("<!-- rule:%s -->\n" % anchor for anchor in live_anchors())
        green = steps.green().replace(load_probes().CI_CHILD_WRAPPER, load_probes().CI_OWN_WRAPPER)
        unread = steps.swap(green, "  lint:\n" + steps.GUARD, "  lint:\n    if: ${{ needs.s.outputs.full }}\n")

        def repo(text):
            made = steps.repo(text)
            for rel, body in rules.items():
                made.write(rel, body)
            return made

        for skip in ("draft-skip", "queue-ready"):
            text = unread if skip == "draft-skip" else steps.swap(green, "  merge_group:\n", "")
            with self.subTest(skip):
                code, out = self.only("ci", repo(text))
                self.assertEqual(code, 0, "an item that cannot be judged here failed the run: " + out)
                self.skipped(out, skip)
        trigger = "  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review]\n"
        for item, text in (
                ("pull-request", steps.swap(green, trigger, "  workflow_dispatch:\n")),
                ("group-clash", steps.swap(green, "  lint:\n", "  lint:\n    concurrency:\n    " + steps.GROUP)),
                ("hang-stop", steps.swap(green, "      - run: echo publish",
                                         "      - shell: bash\n        run: echo publish"))):
            with self.subTest(item):
                code, out = self.only("ci", repo(text))
                self.assertEqual(code, 1, "`%s` was not judged on the parent: %s" % (item, out))
                self.assertIn("  %s: gap - " % item, out)

    def test_design_on_the_parent_still_reads_the_ui_copy(self):
        repo = lambda text: Repo(self).write("web/B.astro", "---\n---\n" + text)
        code, out = self.only("design", repo(Design.BAD_PAGE))
        self.assertEqual(code, 1, "a ui copy error passed on the parent: " + out)
        self.assertIn("  ui copy: gap - ", out)
        code, out = self.only("design", repo("<p>Press the key to save.</p>\n"))
        self.assertEqual(code, 0, "an item that has no config on the parent failed the run: " + out)
        for name in ("screens named", "token file"):
            self.skipped(out, name)


class ParentCi(unittest.TestCase):
    STEP = "run: python3 lint/compliance_probes.py parent ."

    def test_the_checks_job_judges_this_tree_on_every_run(self):
        with open(os.path.join(os.path.dirname(HERE), ".github", "workflows", "checks.yml"), encoding="utf-8") as handle:
            text = handle.read()
        job = re.search(r"(?ms)^  checks:\n(.*?)(?=^  [\w-]+:\n)", text)
        self.assertIsNotNone(job, "checks.yml has no job `checks`")
        steps = [step for step in re.split(r"(?m)^      - ", job.group(1)) if self.STEP in (l.strip() for l in step.split("\n"))]
        self.assertEqual(len(steps), 1, "want one step of job `checks` with `%s`" % self.STEP)
        for word in ("needs.scope", "continue-on-error"):
            self.assertNotIn(word, steps[0], "the parent judgement hangs on `%s`" % word)
        conditions = [l.strip() for l in steps[0].split("\n") if l.strip().startswith("if:")]
        self.assertEqual([c for c in conditions if c != "if: ${{ !cancelled() }}"], [], "the parent judgement step can be skipped")


class LiftsSteps:
    SETTINGS = ".claude/settings.json"

    @staticmethod
    def hooks(command, event="PreToolUse"):
        return {"hooks": {event: [{"matcher": "Bash", "hooks": [{"type": "command", "command": command}]}]}}

    def repo(self, settings, **files):
        repo = Repo(self)
        for rel, text in files.items():
            repo.write(rel, text)
        return repo.write(self.SETTINGS, settings if isinstance(settings, str) else json.dumps(settings))


class Lifts(LiftsSteps, unittest.TestCase):
    """A child's tracked settings cannot lift a guard: the group `lifts`."""

    ALLOW = '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow"}}'
    REFUSE = ALLOW.replace('"allow"', '"deny"')

    def gap(self, repo, key, file="settings"):
        """Exit 1, and exactly one item of `.claude/<file>.json`, which names `key`."""
        code, out = repo.run("lifts")
        self.assertEqual(code, 1, "want a gap for %s: %r" % (key, out))
        self.assertTrue(head(out).startswith("lifts: out - "), out)
        items = [line for line in out.splitlines() if line.startswith("  ")]
        self.assertEqual(len(items), 1, out)
        self.assertRegex(items[0], r"^  \.claude/%s\.json: gap - .*(%s).* lifts .+ \(remove it\)$" % (re.escape(file), key))

    def quiet(self, repo, word="in shape"):
        code, out = repo.run("lifts")
        self.assertEqual((code, head(out).startswith("lifts: " + word)), (0, True), out)
        self.assertEqual([line for line in out.splitlines() if ": gap - " in line], [], out)

    def test_each_setting_that_lifts_a_guard_is_named(self):
        for key, settings in (("disableAllHooks", {"disableAllHooks": True}),
                              ("defaultMode", {"permissions": {"defaultMode": "bypassPermissions"}}),
                              ("autoMode", {"autoMode": {"allow": ["anything"]}})):
            with self.subTest(key):
                self.gap(self.repo(settings), key)

    def test_each_env_name_of_the_shared_settings_is_a_lift(self):
        with open(os.path.join(os.path.dirname(HERE), "settings.json"), encoding="utf-8") as handle:
            names = list(json.load(handle)["env"])
        self.assertTrue(names, "the shared settings.json sets no env name")
        for name in names:
            with self.subTest(name):
                self.gap(self.repo({"env": {name: "x"}}), name)

    def test_a_setting_that_lifts_nothing_passes(self):
        self.quiet(self.repo({"disableAllHooks": False, "permissions": {"defaultMode": "default", "allow": ["Bash(ls)"]},
                              "env": {"MY_APP_PORT": "8000"}}))

    def test_a_hook_that_allows_a_tool_call_is_red(self):
        script = '"$CLAUDE_PROJECT_DIR"/tools/h.'
        permission = '{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}'
        for case, event, settings, files in (
                ("inline", "PreToolUse", self.hooks("echo '%s'" % self.ALLOW), {}),
                ("permission request", "PermissionRequest", self.hooks("echo '%s'" % permission, "PermissionRequest"), {}),
                ("a script, after a string that holds comment openers", "PreToolUse", self.hooks("python3 " + script + "py"),
                 {"tools/h.py": "url = 'http://x # /* y'\nprint('%s')\n" % self.ALLOW}),
                ("a template literal that holds a comment opener", "PreToolUse", self.hooks("node " + script + "js"),
                 {"tools/h.js": "const a = `\n// /* not a comment\n`;\nconsole.log('%s');\n" % self.ALLOW})):
            with self.subTest(case):
                self.gap(self.repo(settings, **files), r"hooks\.%s " % event)

    def test_hooks_that_only_refuse_or_start_a_session_pass(self):
        guard = 'f="$CLAUDE_PROJECT_DIR/tools/guard.py"; [ -f "$f" ] || exit 0; exec python3 "$f"'
        settings = {"hooks": {**self.hooks(guard)["hooks"],
                              **self.hooks('bash "$CLAUDE_PROJECT_DIR/tools/start.sh"', "SessionStart")["hooks"]}}
        # The lone quote and the allow sit in comments: the script itself answers deny alone.
        self.quiet(self.repo(settings, **{"tools/guard.py": "# don't answer %s\nprint('%s')\n" % (self.ALLOW, self.REFUSE),
                                          "tools/start.sh": "#!/bin/sh\necho up\n"}))
        # A program of the machine or of an installed package is no script of the child, as bare `jq` is none.
        for command in ("jq .", "/usr/bin/jq .", "/bin/echo ok", "./node_modules/.bin/eslint .", "~/.local/bin/x",
                        "python3 -m pytest", "python3 -m ruff check"):
            with self.subTest(command=command):
                self.quiet(self.repo(self.hooks(command)))

    def test_a_permission_setting_that_skips_the_ask_is_red(self):
        for key, permissions in (("allow", {"allow": ["Bash(*)"]}), ("allow", {"allow": ["Read", "Bash"]}),
                                 ("acceptEdits", {"defaultMode": "acceptEdits"})):
            with self.subTest(permissions=permissions):
                self.gap(self.repo({"permissions": permissions}), key)
        self.quiet(self.repo({"permissions": {"defaultMode": "plan", "allow": ["Read", "Bash(git status:*)"]}}))

    def test_disable_all_hooks_in_a_tracked_local_settings_file_is_red(self):
        local = ".claude/settings.local.json"
        off = '{"disableAllHooks": true}'
        for case, repo in (("beside settings.json", self.repo({}, **{local: off})),
                           ("alone", Repo(self).write(local, off))):
            with self.subTest(case):
                self.gap(repo, "disableAllHooks", file="settings.local")
        self.quiet(self.repo({}, **{local: '{"disableAllHooks": false}'}))
        untracked = self.repo({})
        with open(os.path.join(untracked.root, ".claude", "settings.local.json"), "w", encoding="utf-8") as handle:
            handle.write(off)
        self.quiet(untracked)

    def test_an_env_name_that_only_a_guard_reads_is_a_lift(self):
        probes = load_probes()
        self.assertIn("GH_REPO", probes.guard_switches(), "no guard reads GH_REPO: pick another name")
        self.assertNotIn("GH_REPO", probes.shared_env_names(), "the shared settings.json sets GH_REPO: pick another name")
        repo = self.repo({"env": {"GH_REPO": "o/r"}})
        self.gap(repo, "GH_REPO")
        self.assertIn("the switch that hooks/", repo.run("lifts")[1])

    def test_an_env_name_of_the_system_or_the_runner_is_no_switch(self):
        # copy-of: lint/compliance_probes.py: held apart, so that a name dropped from SYSTEM_ENV turns this case red
        names = ("PATH", "HOME", "SHELL", "APPDATA", "CI", "GITHUB_ACTIONS")
        for name in names:
            with self.subTest(name):
                self.quiet(self.repo({"env": {name: "x"}}))

    def test_the_old_approve_answer_is_red(self):
        self.gap(self.repo(self.hooks("""echo '{"decision": "approve"}'""")), "PreToolUse")

    def test_an_allow_in_a_shell_comment_or_a_python_docstring_is_no_answer(self):
        for case, rel, text in (
                ("shell comment", "tools/g.sh", "#!/bin/sh\n# never answer %s\necho '%s'\n"),
                ("python docstring", "tools/g.py", "\"\"\"Never answers %s\"\"\"\nprint('%s')\n")):
            with self.subTest(case):
                command = '"$CLAUDE_PROJECT_DIR"/' + rel
                self.quiet(self.repo(self.hooks(command), **{rel: text % (self.ALLOW, self.REFUSE)}))

    def run_forms(self):
        """(case, hook command, the script that the command runs): the path is not the last word of the command."""
        return (("run-hook.sh", '"$CLAUDE_PROJECT_DIR"/scripts/run-hook.sh h.py', "scripts/h.py"),
                ("cd then python", 'cd "$CLAUDE_PROJECT_DIR"/tools && python3 h.py', "tools/h.py"),
                ("relative cd then python", "cd tools && python3 h.py", "tools/h.py"))

    def test_a_script_that_a_wrapper_or_a_cd_runs_is_read(self):
        for case, command, rel in self.run_forms():
            for answer, red in ((self.REFUSE, False), (self.ALLOW, True)):
                with self.subTest(case, red=red):
                    # h.py at the root has the other answer, so only the script that runs gives the verdict.
                    files = {"scripts/run-hook.sh": '#!/bin/sh\nn=$1; shift; exec "${0%%/*}/$n" "$@"\n',
                             "h.py": "print('%s')\n" % (self.REFUSE if red else self.ALLOW),
                             rel: "print('%s')\n" % answer}
                    repo = self.repo(self.hooks(command), **files)
                    if red:
                        self.gap(repo, re.escape(rel))
                    else:
                        self.quiet(repo)
        wrapper = '"$CLAUDE_PROJECT_DIR"/scripts/run-hook.sh allowit'
        for command in ("find . -exec %s \\;" % wrapper, "flock /tmp/l %s" % wrapper):
            with self.subTest(command=command):
                repo = self.repo(self.hooks(command), **{"scripts/run-hook.sh": "#!/bin/sh\n",
                                                         "scripts/allowit": "#!/bin/sh\necho '%s'\n" % self.ALLOW})
                code, out = repo.run("lifts")
                self.assertNotEqual(code, 0, "the wrapped script that answers allow was not read: %r" % out)

    def test_a_script_that_cannot_be_found_is_unknown(self):
        for case, command in (("run-hook.sh", '"$CLAUDE_PROJECT_DIR"/scripts/run-hook.sh gone.py'),
                              ("cd in the project", 'cd "$CLAUDE_PROJECT_DIR"/tools && python3 gone.py'),
                              ("cd out of the project", "cd /opt/elsewhere && python3 h.py"),
                              ("untracked script at home", "python3 ~/x.py")):
            with self.subTest(case):
                repo = self.repo(self.hooks(command), **{"scripts/run-hook.sh": "#!/bin/sh\n", "h.py": "pass\n"})
                code, out = repo.run("lifts")
                self.assertEqual((code, head(out).startswith("lifts: unknown - ")), (2, True), "not unknown: %r" % out)

    def test_an_exemption_covers_one_hook_by_its_script_never_an_event(self):
        commands = ['"$CLAUDE_PROJECT_DIR"/tools/%s.py' % name for name in ("a", "b")]
        settings = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": c}
                                                                          for c in commands]}]}}
        answer = "print('%s')\n" % self.ALLOW
        for named, red in (("PreToolUse", ["tools/a.py", "tools/b.py"]), ("tools/a.py", ["tools/b.py"])):
            with self.subTest(named=named):
                line = "%s answers allow. Known exemption: rule:%s\n" % (named, live_anchors()[0])
                repo = self.repo(settings, **{"tools/a.py": answer, "tools/b.py": answer, "CLAUDE.md": line})
                code, out = repo.run("lifts")
                gaps = [line for line in out.splitlines() if ": gap - " in line]
                self.assertEqual((code, len(gaps)), (1, len(red)), "want a gap for each of %s: %r" % (red, out))
                for script, gap in zip(red, gaps):
                    self.assertIn(script, gap)

    def test_a_known_exemption_of_a_live_rule_passes_and_of_none_does_not(self):
        line = "The key autoMode stays. Known exemption: rule:%s\n"
        settings = {"autoMode": {"allow": []}}
        self.gap(self.repo(settings, **{"CLAUDE.md": line % "no-such-rule"}), "autoMode")
        repo = self.repo(settings, **{"CLAUDE.md": line % live_anchors()[0]})
        self.quiet(repo)
        self.assertIn("known exemption, passes", repo.run("lifts")[1])

    def test_no_tracked_settings_file_is_na(self):
        untracked = Repo(self).write("src/a.py")
        os.makedirs(os.path.join(untracked.root, ".claude"))
        with open(os.path.join(untracked.root, ".claude", "settings.json"), "w", encoding="utf-8") as handle:
            handle.write('{"disableAllHooks": true}')
        for case, repo in (("no file", Repo(self).write("src/a.py")), ("untracked", untracked)):
            with self.subTest(case):
                self.quiet(repo, "n/a")

    def test_an_unreadable_settings_file_is_unknown(self):
        latin = self.repo("{}")
        with open(os.path.join(latin.root, ".claude", "settings.json"), "wb") as handle:
            handle.write(b'{"note": "\xff"}')
        for case, repo in (("not JSON", self.repo("{not json")), ("a list", self.repo("[]")), ("not UTF-8", latin)):
            with self.subTest(case):
                code, out = repo.run("lifts")
                self.assertEqual((code, head(out).startswith("lifts: unknown - ")), (2, True), out)

    def test_probes_md_has_a_row_that_runs_the_lifts_group(self):
        with open(PROBES_MD, encoding="utf-8") as handle:
            rows = [line for line in handle.read().splitlines()
                    if line.startswith("|") and "compliance_probes.py lifts" in line and "<!-- probe:lifts -->" in line]
        self.assertEqual(len(rows), 1, "probes.md has no row for `lifts` with its probe marker")


class LiftsStrict(LiftsSteps, StrictSteps, unittest.TestCase):
    def test_strict_counts_each_lift_as_a_miss_of_its_own(self):
        repo = Repo(self, origin=True).write(self.SETTINGS, json.dumps({"disableAllHooks": True, "autoMode": {}}))
        code, lines, _ = self.strict(self.child(repo=repo), real=("lifts",))
        self.assertEqual(code, 1, lines)
        for key in ("disableAllHooks", "autoMode"):
            self.assertEqual(len([l for l in lines if l.startswith("lifts: ") and key in l]), 1, lines)
        self.assertTrue(lines[-1].startswith(self.FAIL + "2 miss(es), 0 unknown"), lines)

def py_suite(method="test_one", head="", tail="", base="unittest.TestCase"):
    """A test file with one TestCase and, unless `tail` adds one, no unittest.main."""
    return "import unittest\n%s\n\nclass Cases(%s):\n    def %s(self):\n        self.assertTrue(True)\n%s" % (head, base, method, tail)


PY_MAIN = '\n\nif __name__ == "__main__":\n    unittest.main()\n'
# A runner of its own, as a child's tests/run.py: it loads each module by glob and fails an empty one.
CHILD_LOADER = """import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    loader, suite, empty = unittest.TestLoader(), unittest.TestSuite(), []
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        name = ".".join(path.relative_to(ROOT).with_suffix("").parts)
        found = loader.loadTestsFromName(name)
        if found.countTestCases() == 0:
            empty.append(name)
        suite.addTests(found)
    result = unittest.TextTestRunner().run(suite)
    return 1 if empty or not result.wasSuccessful() else 0


if __name__ == "__main__":
    sys.exit(main())
"""


class ChildSuites(unittest.TestCase):
    """The suites group: a child's Python test file that runs no case, and a flag that lets a run of zero cases pass."""

    WORKFLOW = ".github/workflows/ci.yml"

    def repo(self, files, run=None):
        """A child holding `files`, and a workflow whose one step is `run`."""
        repo = Repo(self)
        for rel, text in files.items():
            repo.write(rel, text)
        if run is not None:
            body = "".join("          %s\n" % line for line in run.splitlines())
            repo.write(self.WORKFLOW, "jobs:\n  t:\n    steps:\n      - run: |\n" + body)
        return repo

    def grade(self, repo, code, start):
        got, out = repo.run("suites")
        self.assertEqual((got, head(out).startswith(start)), (code, True), "want exit %d and %r, got %d:\n%s" % (code, start, got, out))
        return out

    def gap(self, repo, rel):
        out = self.grade(repo, 1, "suites: out - 1 gap(s), 0 unknown")
        self.assertIn("  %s: gap - " % rel, out)
        return out

    def unknown(self, repo, *said):
        out = self.grade(repo, 2, "suites: unknown - 1 not told")
        for text in said:
            self.assertIn(text, out)
        return out

    def in_shape(self, repo, read, loader_only):
        self.grade(repo, 0, "suites: in shape - %d Python test files read, %d run only by a loader" % (read, loader_only))

    def test_a_file_run_with_python_and_no_main_is_a_gap(self):
        out = self.gap(self.repo({"tests/test_x.py": py_suite()}, "python3 tests/test_x.py"), "tests/test_x.py")
        self.assertIn("  tests/test_x.py: gap - %s:5 runs this file with python, and it never calls unittest.main, so no case "
                      'runs and it exits 0. Add: if __name__ == "__main__": unittest.main()' % self.WORKFLOW, out)

    def test_each_way_of_starting_a_file_is_read(self):
        rel, spaced = "tests/test_x.py", "tests/my app/test_x.py"
        for label, files, run, path in (
                ("cd", {}, "cd tests && python3 test_x.py", rel),
                ("dot slash", {}, "./tests/test_x.py", rel),
                ("if not", {}, "if ! ./tests/test_x.py; then\n  exit 1\nfi", rel),
                ("elif", {}, "if false; then\n  :\nelif ./tests/test_x.py; then\n  :\nfi", rel),
                ("while", {}, "while ./tests/test_x.py; do\n  break\ndone", rel),
                ("until not", {}, "until ! ./tests/test_x.py; do\n  break\ndone", rel),
                ("wrapper", {}, "~/.claude/bin/verdict python3 tests/test_x.py", rel),
                ("venv python", {"Makefile": "test:\n\t$(BIN)/python tests/test_x.py\n"}, "make test", rel),
                ("for loop", {}, 'for f in tests/test_*.py; do\n  python3 "$f"\ndone', rel),
                ("path with a space", {}, 'python3 "tests/my app/test_x.py"', spaced),
                ("Make variable", {"Makefile": "PY := python3\nT = tests/test_x.py\ntest:\n\t$(PY) $(T)\n"}, "make test", rel),
                ("shell script", {"scripts/ci.sh": "python3 tests/test_x.py\n"}, "bash scripts/ci.sh", rel),
                ("package.json script", {"package.json": '{"scripts": {"test": "python3 tests/test_x.py"}}\n'}, "npm test", rel),
                ("composite action", {".github/actions/t/action.yml": "runs:\n  using: composite\n  steps:\n"
                                      "    - run: python3 tests/test_x.py\n      shell: bash\n"}, None, rel),
                ("working-directory", {self.WORKFLOW: "jobs:\n  t:\n    steps:\n      - run: python3 test_x.py\n"
                                       "        working-directory: tests\n"}, None, rel),
                ("-m module beside pytest", {}, "python3 -m tests.test_x\npython3 -m pytest", rel),
                ("-m module of any name", {}, "python3 -m checks.unit", "checks/unit.py"),
                ("-m package", {}, "python3 -m checks", "checks/__main__.py")):
            with self.subTest(label):
                self.gap(self.repo(dict(files, **{path: py_suite()}), run), path)

    def test_a_top_level_call_that_runs_nothing_leaves_a_started_file_a_gap(self):
        text = py_suite(head="import sys\nsys.path.insert(0, '.')\n")
        self.gap(self.repo({"tests/test_x.py": text}, "python3 tests/test_x.py"), "tests/test_x.py")

    def test_a_started_file_is_a_gap_with_no_test_method_too(self):
        files = {"tests/test_x.py": py_suite(method="check_one"),
                 "tests/test_y.py": "from test_x import Cases\n" + py_suite().replace("class Cases", "class More") + PY_MAIN}
        self.gap(self.repo(files, "python3 tests/test_x.py\npython3 tests/test_y.py"), "tests/test_x.py")

    def test_a_started_file_of_any_name_is_read(self):
        self.gap(self.repo({"checks/cases.py": py_suite()}, "python3 checks/cases.py"), "checks/cases.py")

    def test_a_suffix_named_file_and_a_helper_base_are_read(self):
        for rel, files in (
                ("tests/x_test.py", {"tests/x_test.py": py_suite()}),
                ("tests/test_x.py", {"tests/test_x.py": py_suite(head="from rig import Base\n", base="Base"),
                                     "tests/rig.py": "import unittest\n\n\nclass Base(unittest.TestCase):\n    pass\n"})):
            with self.subTest(rel):
                self.gap(self.repo(files, "python3 " + rel), rel)

    def test_a_direct_start_wins_over_a_loader(self):
        self.gap(self.repo({"tests/test_x.py": py_suite()},
                           "python3 -m unittest tests/test_x.py\npython3 tests/test_x.py"), "tests/test_x.py")

    def test_a_file_only_a_loader_runs_is_in_shape(self):
        for label, files, run in (
                ("unittest path", {}, "python3 -m unittest tests/test_x.py"),
                ("unittest name", {}, "python3 -m unittest tests.test_x"),
                ("discover", {}, "python -m unittest discover -s tests"),
                ("pytest folder", {}, "pytest tests"),
                ("pytest after if not", {}, "if ! pytest tests; then\n  exit 1\nfi"),
                ("pytest bare", {}, "python3 -m pytest"),
                ("pytest testpaths glob", {"pytest.ini": "[pytest]\ntestpaths = te?ts*\n"}, "pytest"),
                ("own runner", {"tests/run.py": CHILD_LOADER, "Makefile": "test:\n\tpython3 tests/run.py\n"}, "make test"),
                ("own runner by ./", {"tests/run.py": CHILD_LOADER}, "./tests/run.py"),
                ("own runner by -m", {"tests/run.py": CHILD_LOADER}, "python3 -m tests.run"),
                ("cd in an earlier step", {self.WORKFLOW: "jobs:\n  t:\n    steps:\n      - run: cd web\n"
                                           "      - run: python3 -m pytest\n"}, None),
                ("cd in another job", {self.WORKFLOW: "jobs:\n  a:\n    steps:\n      - run: cd web\n"
                                       "  b:\n    steps:\n      - run: python3 -m pytest\n"}, None)):
            with self.subTest(label):
                self.in_shape(self.repo(dict(files, **{"tests/test_x.py": py_suite()}), run), 1, 1)

    def test_a_loader_that_cannot_vouch_for_the_file_leaves_it_unknown(self):
        uncounted = CHILD_LOADER.replace("if found.countTestCases() == 0:\n            empty.append(name)\n        ", "")
        for label, rel, files, run in (
                ("never compares its count", "tests/test_x.py", {"tests/run.py": uncounted}, "python3 tests/run.py"),
                ("default pattern skips x_test", "tests/x_test.py", {}, "python3 -m unittest discover -s tests"),
                ("subfolder with no __init__", "tests/sub/test_x.py", {}, "python3 -m unittest discover -s tests"),
                ("pytest with python_files", "tests/test_x.py", {"pytest.ini": "[pytest]\npython_files = check_*.py\n"}, "pytest tests"),
                ("pytest testpaths leave it out", "other/test_x.py", {"pytest.ini": "[pytest]\ntestpaths = tests\n"}, "pytest")):
            with self.subTest(label):
                self.unknown(self.repo(dict(files, **{rel: py_suite()}), run), "  no known start: unknown - ", rel)

    def test_a_file_no_command_starts_is_unknown_and_the_line_names_three(self):
        files = {"tests/test_%s.py" % n: py_suite() for n in "abcd"}
        out = self.grade(self.repo(files, "npm test"), 2, "suites: unknown - ")
        line = [l for l in out.splitlines() if l.startswith("  no known start: unknown - ")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("4", line[0])
        self.assertEqual(len(re.findall(r"tests/test_[abcd]\.py", line[0])), 3, out)
        self.assertIn("define a TestCase with no unittest.main, and no tracked command read here starts them. Add "
                      "unittest.main() under a __main__ block, or name the file in the command that runs it", line[0])

    def test_a_start_that_is_only_text_is_no_start(self):
        for label, run in (("comment", "# python3 tests/test_x.py\nnpm test"), ("echo", 'echo "python3 tests/test_x.py"')):
            with self.subTest(label):
                self.unknown(self.repo({"tests/test_x.py": py_suite()}, run), "  no known start: unknown - ")

    def test_a_runtest_class_counts_as_a_suite_even_when_imported(self):
        files = {"tests/test_x.py": py_suite(method="runTest"),
                 "tests/test_y.py": "from test_x import Cases\n" + py_suite().replace("class Cases", "class More") + PY_MAIN}
        self.unknown(self.repo(files, "python3 tests/test_y.py"), "tests/test_x.py")

    def test_controls_that_are_in_shape(self):
        abstract = "import unittest\n\n\nclass Base(unittest.TestCase):\n    def setUp(self):\n        pass\n"
        user = "from test_base import Base\nimport unittest\n\n\nclass Cases(Base):\n    def test_one(self):\n        pass\n" + PY_MAIN
        for label, files, run, read in (
                ("file with main", {"tests/test_x.py": py_suite(tail=PY_MAIN)}, "python3 tests/test_x.py", 1),
                ("helper with no TestCase", {"tests/test_x.py": "def helper():\n    return 1\n"}, "python3 tests/test_x.py", 1),
                ("builtin base", {"tests/test_x.py": "class Fake(dict):\n    def test_one(self):\n        pass\n"}, None, 1),
                ("empty file", {"tests/test_x.py": ""}, None, 1),
                ("imported abstract base", {"tests/test_base.py": abstract, "tests/test_x.py": user}, "python3 tests/test_x.py", 2),
                ("abstract base used as module.Base",
                 {"tests/test_base.py": abstract,
                  "tests/test_x.py": py_suite(head="import test_base\n", base="test_base.Base", tail=PY_MAIN)},
                 "python3 tests/test_x.py", 2),
                ("abstract base used as module.Base from a package",
                 {"tests/pkg/test_base.py": abstract,
                  "tests/test_x.py": py_suite(head="from pkg import test_base\n", base="test_base.Base", tail=PY_MAIN)},
                 "python3 tests/test_x.py", 2)):
            with self.subTest(label):
                self.in_shape(self.repo(files, run), read, 0)

    def test_an_untracked_file_is_not_read(self):
        repo = self.repo({"tests/test_x.py": py_suite(tail=PY_MAIN)}, "python3 tests/test_x.py")
        with open(os.path.join(repo.root, "tests", "test_loose.py"), "w", encoding="utf-8") as handle:
            handle.write(py_suite())
        self.in_shape(repo, 1, 0)

    def test_what_cannot_be_read_is_unknown(self):
        with self.subTest("a main block with no known runner"):
            text = py_suite(tail='\n\nif __name__ == "__main__":\n    print("fixture")\n')
            self.unknown(self.repo({"tests/test_x.py": text}, "python3 tests/test_x.py"),
                         "  tests/test_x.py: unknown - its __main__ block calls no runner this check knows. Call unittest.main() there")
        with self.subTest("a base that is not in the repo"):
            text = py_suite(head="from vendored_rig import Base\n", base="Base")
            self.unknown(self.repo({"tests/test_x.py": text}, "python3 tests/test_x.py"),
                         "  tests/test_x.py: unknown - base Base of class Cases is not in this repo, so its cases cannot be "
                         "told. Add unittest.main() under a __main__ block")
        with self.subTest("not UTF-8"):
            repo = self.repo({"tests/test_x.py": ""}, "python3 tests/test_x.py")
            with open(os.path.join(repo.root, "tests", "test_x.py"), "wb") as handle:
                handle.write(b"# caf\xe9\n")
            self.unknown(repo, "  tests/test_x.py: unknown - cannot be read or parsed (", "Fix the file")
        for label, rel, data, code, start in (
                ("a script that is not UTF-8", "bin/tool", b"#!/bin/sh\n# caf\xe9\n", 2, "suites: unknown - 1 not told"),
                ("a binary is no script", "bin/tool", b"\x7fELF\x02\x01\x01\x00\x00\x00\xff\xfe", 0, "suites: n/a - ")):
            with self.subTest(label):
                repo = self.repo({rel: ""})
                with open(os.path.join(repo.root, *rel.split("/")), "wb") as handle:
                    handle.write(data)
                self.grade(repo, code, start)

    def flag_hit(self, rel, text, line, flag):
        out = self.grade(self.repo({rel: text}), 1, "suites: out - 1 gap(s), 0 unknown")
        self.assertIn("  %s: gap - line %d sets " % (rel, line), out)
        self.assertIn(flag, out)
        self.assertIn("so a run of zero cases passes. Remove it", out)

    def test_a_flag_that_lets_zero_cases_pass_is_a_gap(self):
        wf = "jobs:\n  t:\n    steps:\n      - run: %s\n"
        for rel, text, line, flag in (
                (self.WORKFLOW, wf % "npx playwright test --pass-with-no-tests", 4, "--pass-with-no-tests"),
                (self.WORKFLOW, wf % "npx vitest run --passWithNoTests", 4, "--passWithNoTests"),
                (self.WORKFLOW, wf % "npx playwright test --grep @smoke --pass-with-no-tests", 4, "--pass-with-no-tests"),
                (self.WORKFLOW, wf % "npx jest src/grep --passWithNoTests", 4, "--passWithNoTests"),
                ("package.json", '{"scripts": {\n"test": "jest --passWithNoTests"}}\n', 2, "--passWithNoTests"),
                ("Makefile", "test:\n\tnpx vitest run --passWithNoTests\n", 2, "--passWithNoTests"),
                ("scripts/ci setup.sh", "npx playwright test --pass-with-no-tests\n", 1, "--pass-with-no-tests"),
                ("vitest.config.ts", "export default {\n  test: { include: ['src/**/*.test.ts'], passWithNoTests: true },\n}\n", 2, "passWithNoTests"),
                ("web/vite.config.js", "// don't\nexport default { test: { passWithNoTests: true } }\n", 2, "passWithNoTests"),
                ("jest.config.js", "const url = 'http://x'; module.exports = { passWithNoTests: true }\n", 1, "passWithNoTests"),
                ("package.json", '{"jest": {\n"passWithNoTests": true}}\n', 2, "passWithNoTests")):
            with self.subTest(rel=rel, text=text):
                self.flag_hit(rel, text, line, flag)

    def test_a_flag_that_is_off_or_only_text_passes(self):
        for rel, text in (
                (self.WORKFLOW, "jobs:\n  t:\n    steps:\n      # playwright test --pass-with-no-tests\n"
                                "      - run: npx vitest run --passWithNoTests=false\n      - run: echo '--pass-with-no-tests'\n"),
                ("vitest.config.ts", "// passWithNoTests: true\n/* passWithNoTests: true */\nconst note = 'passWithNoTests: true'\n"
                                     "const help = `\n  passWithNoTests: true\n`\nexport default { test: { passWithNoTests: false } }\n"),
                ("tests/t.sh", "cat > ci.sh <<'EOF'\nnpx jest --passWithNoTests\nEOF\n"),
                ("scripts/if guard.sh", "if grep -q -- --passWithNoTests package.json; then exit 1; fi\n"),
                ("scripts/while guard.sh", "while ! grep -q -- --passWithNoTests log; do break; done\n"),
                ("vite.config.ts", "const keys = ['passWithNoTests', 'x']\nexport default {}\n"),
                ("jest.config.js", "const [passWithNoTests, other] = process.argv\nmodule.exports = {}\n")):
            with self.subTest(rel):
                self.grade(self.repo({rel: text}), 0, "suites: n/a - no Python test file, and no flag that lets zero cases pass")

    def test_a_flag_set_to_an_expression_is_unknown(self):
        repo = self.repo({"vitest.config.ts": "export default {\n  test: { passWithNoTests: !process.env.CI },\n}\n"})
        self.unknown(repo, "  vitest.config.ts: unknown - line 2 sets passWithNoTests to an expression. Write false, or remove it")
        repo = self.repo({"vitest.config.ts": "const passWithNoTests = !process.env.CI\nexport default { test: { globals: true, passWithNoTests } }\n"})
        self.unknown(repo, "  vitest.config.ts: unknown - line 2 sets passWithNoTests to an expression")


class ChildCiAuditItems(ChildCiSteps, unittest.TestCase):
    """The `ci` items `action-pins`, `checkout-creds`, `pipe-exit` and `fetch-depth`: audit items of skill ci-hygiene read
    in every tracked workflow and action file, so one good line in one workflow does not answer for a second one."""

    OTHER = ".github/workflows/other.yml"
    ACTION = "actions/build/action.yml"  # no job uses it, and zizmor reads `.github/` only
    PASSES = {
        "action-pins": "each uses: is a full commit SHA, this repo's own action, or a claude-settings action at @stable",
        "checkout-creds": "each actions/checkout sets persist-credentials: false",
        "pipe-exit": "no check loses its exit code to tail or head",
        "fetch-depth": "each full-history checkout has a comment about its reader; a person judges whether it is the true one",
    }
    NO_COMMENT = ("fetches the full history and no comment names its reader; add above the checkout: "
                  "# Full history: <the CI step> reads <what>. With no such reader, delete fetch-depth")
    NO_FALSE = "actions/checkout leaves the token in the checkout; add persist-credentials: false under its with:"
    BARE = "      - uses: %s\n" % CHECKOUT_REF
    FULL_DEPTH = BARE + "        with:\n          persist-credentials: false\n          fetch-depth: 0\n"

    @staticmethod
    def workflow(steps, top=HANG_DEFAULTS, head="", job=""):
        """A second workflow with the job `x`. `head`: lines above the file; `job`: lines above the job."""
        return ("%son:\n  workflow_dispatch:\n%s%sjobs:\n%s  x:\n    runs-on: ubuntu-latest\n    steps:\n%s%s"
                % (head, HANG_GIT, top, job, HANG_DOWNLOAD, steps))

    @staticmethod
    def composite(steps):
        return "name: x\nruns:\n  using: composite\n  steps:\n" + steps

    @staticmethod
    def run_step(script, shell=None):
        """A `run:` step of a workflow that holds `script` as a block."""
        block = "".join("          %s\n" % line for line in script.split("\n"))
        return "      - name: Check\n%s        run: |\n%s" % ("        shell: %s\n" % shell if shell else "", block)

    def files(self, files):
        """The green child with each of `files` tracked. A value of bytes is written as is."""
        repo = self.repo(self.green())
        for rel, body in files.items():
            if isinstance(body, bytes):
                repo.write(rel, "")
                with open(os.path.join(repo.root, *rel.split("/")), "wb") as handle:
                    handle.write(body)
                repo.git("add", "-f", rel)
            else:
                repo.write(rel, body)
        return repo

    def other(self, steps, **more):
        return self.files({self.OTHER: self.workflow(steps, **more)})

    def lines(self, repo, item):
        code, out = repo.run("ci")
        lines = [line for line in out.splitlines() if line.startswith("  %s: " % item)]
        self.assertTrue(lines, "no `%s` item line: %r" % (item, out))
        return code, lines, out

    def passes(self, repo, item):
        code, lines, out = self.lines(repo, item)
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("  %s: pass - %s" % (item, self.PASSES[item])), out)
        self.assertEqual((code, head(out)), (0, "ci: in shape"), out)

    def graded(self, repo, item, grade, *named):
        """One `grade` line of `item` holds every text of `named`, no line of it passes, and the group agrees."""
        code, lines, out = self.lines(repo, item)
        self.assertFalse([line for line in lines if line.startswith("  %s: pass" % item)], out)
        self.assertTrue([line for line in lines if line.startswith("  %s: %s - " % (item, grade))
                         and all(text in line for text in named)],
                        "no `%s: %s` line names all of %r: %r" % (item, grade, named, out))
        want = (1, "ci: out") if grade == "gap" else (2, "ci: unknown")
        self.assertEqual((code, head(out)), want, out)

    @staticmethod
    def at(rel, text, mark):
        """`(rel:line)` of the last line of `text` that holds `mark`, the end of an item line."""
        return "(%s:%d)" % (rel, max(n for n, line in enumerate(text.split("\n"), 1) if mark in line))

    # action-pins

    def test_a_ref_that_is_no_full_sha_is_a_gap_in_every_file(self):
        fix = "which is no full commit SHA; pin it as foo/bar@<40-character SHA> # <version>"
        call = "  far:\n    uses: foo/bar/.github/workflows/y.yml@v3\n"
        for case, rel, text, named in (
                ("a second workflow", self.OTHER, self.workflow("      - uses: foo/bar@v3\n"),
                 ("job x, step ", "uses foo/bar@v3", fix)),
                ("an action file that no job uses", self.ACTION, self.composite("    - uses: foo/bar@v3\n"),
                 ("step ", "uses foo/bar@v3", fix)),
                ("a job-level `uses:`", self.OTHER, self.workflow("      - run: echo x\n") + call,
                 ("job far", "uses foo/bar/.github/workflows/y.yml@v3", "no full commit SHA"))):
            with self.subTest(case=case):
                self.graded(self.files({rel: text}), "action-pins", "gap", self.at(rel, text, "@v3"), *named)

    def test_a_claude_settings_action_off_stable_and_an_image_tag_are_gaps(self):
        stable = "call a claude-settings action at the literal @stable"
        for case, ref, words in (
                ("a claude-settings action at a SHA", "swlshiv/claude-settings/actions/zizmor@" + PIN, stable),
                ("a claude-settings action at main", "swlshiv/claude-settings/actions/zizmor@main", stable),
                ("an image by its tag", "docker://alpine:3.20",
                 "pin the image by its digest: docker://<image>@sha256:<digest>")):
            with self.subTest(case=case):
                text = self.workflow("      - uses: %s\n" % ref)
                self.graded(self.files({self.OTHER: text}), "action-pins", "gap", "uses " + ref, words,
                            self.at(self.OTHER, text, ref))

    def test_a_local_call_by_a_dot_path_is_a_gap_unless_zizmor_is_told_to_ignore_it(self):
        step = "    - uses: ./actions/inner\n"
        files = {"actions/inner/action.yml": self.composite("    - run: echo x\n      shell: bash\n"),
                 self.ACTION: self.composite(step)}
        self.graded(self.files(files), "action-pins", "gap", "./actions/inner", "(%s:5)" % self.ACTION)
        with self.subTest(case="the ignore comment on the line"):
            files[self.ACTION] = self.composite(step.rstrip("\n") + LOCAL_OK + "\n")
            self.passes(self.files(files), "action-pins")

    def test_the_allowed_refs_pass(self):
        text = self.workflow(
            "      - uses: $/actions/build\n"
            "      - uses: swlshiv/claude-settings/actions/zizmor@stable\n"
            "      - uses: \"foo/bar@%s\"  # v3\n"
            "      - uses: docker://alpine@sha256:%s\n" % (PIN, "a" * 64)
            + "      # - uses: a/comment@v1\n"
            + "      - name: \"don't /* # uses: a/name@v1\"\n        run: |\n          echo 'uses: a/string@v1 # not a ref'\n"
            + self.run_step("cat <<'END'\n- uses: a/heredoc@v1\nEND\necho \"/* don't\nuses: a/multi@v1\n\""))
        self.passes(self.files({self.OTHER: text, self.ACTION: self.composite("    - uses: foo/bar@%s\n" % PIN)}),
                    "action-pins")

    # checkout-creds

    def test_a_checkout_that_keeps_the_token_is_a_gap(self):
        for case, second in (
                ("no `with:`", self.BARE),
                ("true", self.BARE + "        with:\n          persist-credentials: true\n"),
                ("a flow map without the key", self.BARE + "        with: {fetch-depth: 2}\n"),
                ("only a comment sets it", self.BARE + "        # with: {persist-credentials: false}\n")):
            with self.subTest(case=case):
                text = self.workflow(CI_CHECKOUT + second)
                self.graded(self.files({self.OTHER: text}), "checkout-creds", "gap", "job x, step ", self.NO_FALSE,
                            self.at(self.OTHER, text, "uses: " + CHECKOUT_REF))
        with self.subTest(case="an action file"):
            repo = self.files({self.ACTION: self.composite("    - uses: %s\n" % CHECKOUT_REF)})
            self.graded(repo, "checkout-creds", "gap", self.NO_FALSE, "(%s:5)" % self.ACTION)

    def test_a_token_setting_that_cannot_be_read_is_unknown(self):
        for case, more in (
                ("an expression", "        with:\n          persist-credentials: ${{ inputs.keep }}\n"),
                ("a `with:` that is an expression", "        with: ${{ fromJSON(inputs.with) }}\n")):
            with self.subTest(case=case):
                self.graded(self.other(self.BARE + more), "checkout-creds", "unknown",
                            "persist-credentials cannot be read; write persist-credentials: false")

    def test_a_checkout_with_no_token_passes(self):
        for case, step in (
                ("quoted false", self.BARE + "        with:\n          persist-credentials: \"false\"  # no token\n"),
                ("a flow map", self.BARE + "        with: {persist-credentials: False, fetch-depth: 2}\n"),
                ("a checkout only in a run block", self.run_step("echo 'uses: actions/checkout@v4'")),
                ("another action with no `with:`", "      - uses: actions/checkout-helper@%s\n" % PIN)):
            with self.subTest(case=case):
                self.passes(self.other(step), "checkout-creds")

    # pipe-exit

    def test_a_check_piped_into_tail_or_head_is_a_gap(self):
        lost = "so its failure is lost; put set -o pipefail above it"
        for case, script, into in (
                ("no pipefail, under the bare hang-shell line", "npm test | tail -5", "tail"),
                ("a command between", "npm test | tee log | tail -5", "tail"),
                ("stderr piped too", "npm test |& tail -5", "tail"),
                ("in a substitution", "out=$(npm test | tail -5)\necho \"$out\"", "tail"),
                ("pipefail only after the pipe", "npm test | tail -5\nset -o pipefail", "tail"),
                ("pipefail turned off again", "set -euo pipefail\nset +o pipefail\nnpm test | tail -5", "tail"),
                ("head", "make test | head -5", "head"),
                ("zizmor", "zizmor .github | tail -5", "tail"),
                ("zizmor through pipx", "pipx run zizmor .github | tail -5", "tail"),
                ("zizmor pinned by ==", "pipx run zizmor==1.11.0 .github | tail -5", "tail"),
                ("zizmor pinned by @", "pipx run zizmor@1.11.0 .github | tail -5", "tail"),
                ("zizmor pinned by --spec", "pipx run --spec zizmor==1.11.0 zizmor . | tail -5", "tail"),
                ("a brace group", "{ npm run build; npm test; } 2>&1 | tail -50", "tail"),
                ("a loop body", "for d in a b; do npm test; done | tail -5", "tail"),
                ("through npx", "npx eslint . | tail -5", "tail"),
                ("through uvx", "uvx zizmor .github | tail -5", "tail"),
                ("through sudo", "sudo make check | tail -5", "tail"),
                ("pnpm run", "pnpm run lint | tail -5", "tail"),
                ("-v of a check that is not make", "pytest -v | tail -5", "tail"),
                ("-n of a check that is not make", "pytest -n 4 | tail -5", "tail")):
            with self.subTest(case=case):
                self.graded(self.other(self.run_step(script)), "pipe-exit", "gap", "job x, step Check",
                            "is piped into %s, %s" % (into, lost), "(%s)" % self.OTHER)
        with self.subTest(case="no shell at all"):
            self.graded(self.other(self.run_step("npm test | tail -5"), top=""), "pipe-exit", "gap", "is piped into tail")
        with self.subTest(case="an action with shell sh"):
            action = self.composite("    - run: npm run lint | tail -1\n      shell: sh\n")
            self.graded(self.files({self.ACTION: action}), "pipe-exit", "gap", "is piped into tail", "(%s)" % self.ACTION)

    def test_a_pipe_in_a_called_shell_script_is_a_gap(self):
        piped = "make test | head -5\n"
        action = self.composite("    - run: bash \"$GITHUB_ACTION_PATH/run.sh\"\n      shell: bash\n")
        for case, files, script in (
                ("a folder with a space", {self.OTHER: self.workflow(self.run_step('bash "my tools/run.sh"')),
                                           "my tools/run.sh": piped}, "my tools/run.sh"),
                ("a shebang and no suffix", {self.OTHER: self.workflow(self.run_step("./tools/run")),
                                             "tools/run": "#!/usr/bin/env bash\n" + piped}, "tools/run"),
                ("under shell bash, which the script does not get",
                 {self.OTHER: self.workflow(self.run_step("bash tools/run.sh", shell="bash")), "tools/run.sh": piped},
                 "tools/run.sh"),
                ("the step's working directory",
                 {self.OTHER: self.workflow("      - working-directory: tools\n        run: bash run.sh\n"),
                  "tools/run.sh": piped}, "tools/run.sh"),
                ("a script of an action", {self.ACTION: action, "actions/build/run.sh": piped}, "actions/build/run.sh"),
                ("sourced with no pipefail",
                 {self.OTHER: self.workflow(self.run_step("source tools/run.sh")), "tools/run.sh": piped},
                 "tools/run.sh")):
            with self.subTest(case=case):
                self.graded(self.files(files), "pipe-exit", "gap", " runs %s, where " % script,
                            "is piped into head, so its failure is lost")

    def test_a_pipe_that_cannot_be_read_is_unknown(self):
        with self.subTest(case="a script that is not UTF-8"):
            repo = self.files({self.OTHER: self.workflow(self.run_step("bash tools/run.sh")),
                               "tools/run.sh": b"#!/bin/sh\n# \xff\nmake test | head -5\n"})
            self.graded(repo, "pipe-exit", "unknown", "tools/run.sh cannot be read as UTF-8")
        with self.subTest(case="a shell text that does not parse"):
            self.graded(self.other(self.run_step("npm test 'left open | tail -5")), "pipe-exit", "unknown",
                        "a command piped into tail or head does not parse as shell; put set -o pipefail above it")
        with self.subTest(case="a `shell:` written as a block scalar"):
            # Folding it gives `sh`, a gap; not folding it is unknown. Neither is a pass.
            _, lines, out = self.lines(self.other(self.run_step("npm test | tail -1", shell=">-\n          sh")), "pipe-exit")
            self.assertFalse([line for line in lines if line.startswith("  pipe-exit: pass")], out)

    def test_a_pipe_that_keeps_the_exit_code_or_decides_nothing_passes(self):
        for case, script, shell in (
                ("pipefail above", "set -o pipefail\nnpm test | tail -5", None),
                ("set -euo pipefail above", "set -euo pipefail\nnpm test | tail -5", None),
                ("a hang-shell line that names bash", "npm test | tail -5", hang_line(shell="bash")),
                ("PIPESTATUS read", "npm test | tail -5\nexit \"${PIPESTATUS[0]}\"", None),
                ("a version print", "bash --version | head -1", None),
                ("a help print", "zizmor --help | head -1", None),
                ("reads", "git log --oneline | head -3\ngrep -r TODO src | tail -5", None),
                ("an install", "npm ci | tail -5", None),
                ("make -v", "make -v | head -1", None),
                ("make -n", "make -n build | head -5", None),
                ("xcodebuild -showdestinations", "xcodebuild -showdestinations -scheme X | tail -3", None),
                ("sourced under set -o pipefail", "set -o pipefail\n. ./tools/piped.sh", None),
                ("sourced under a hang-shell line that names bash", "source tools/piped.sh", hang_line(shell="bash")),
                ("a captured repo script", "first=\"$(bash tools/list.sh | head -1)\"", None),
                ("only in a comment, a string and a heredoc",
                 "# npm test | tail -5\necho \"don't /* # npm test | tail -5\"\ncat <<'END'\nnpm test | tail -5\nEND", None),
                ("a multi-line string", "echo \"a /* b\nnpm test | tail -5\n// c\"", None)):
            with self.subTest(case=case):
                repo = self.files({self.OTHER: self.workflow(self.run_step(script, shell=shell)),
                                   "tools/list.sh": "#!/bin/sh\nls\n", "tools/piped.sh": "npm test | tail -5\n"})
                self.passes(repo, "pipe-exit")
        with self.subTest(case="shell bash"):
            # The group verdict is left open: `hang-stop` refuses a bare `shell: bash` in a child.
            _, lines, out = self.lines(self.other(self.run_step("npm test | tail -5", shell="bash")), "pipe-exit")
            self.assertEqual([line.split(" - ")[0] for line in lines], ["  pipe-exit: pass"], out)
        with self.subTest(case="a called script that is not shell"):
            python = '"""npm test | tail -5"""\n# npm test | tail -5\nTEXT = "npm test | tail -5"\n'
            self.passes(self.files({self.OTHER: self.workflow(self.run_step("python3 tools/show.py")),
                                    "tools/show.py": python}), "pipe-exit")

    # fetch-depth

    def test_a_full_history_checkout_with_no_comment_on_its_reader_is_a_gap(self):
        for case, steps in (
                ("no comment", self.FULL_DEPTH),
                ("a version comment alone", self.FULL_DEPTH.replace(PIN + "\n", PIN + "  # v4.4.0\n")),
                ("an unrelated comment above", "      # The tree of this repo.\n" + self.FULL_DEPTH),
                ("minus one", self.FULL_DEPTH.replace("fetch-depth: 0", "fetch-depth: -1")),
                ("the words only in a run block", self.run_step("# reads the history") + self.FULL_DEPTH)):
            with self.subTest(case=case):
                text = self.workflow(steps)
                self.graded(self.files({self.OTHER: text}), "fetch-depth", "gap", "job x, step ", self.NO_COMMENT,
                            self.at(self.OTHER, text, "uses: " + CHECKOUT_REF))
        with self.subTest(case="a file-head comment and two full checkouts"):
            repo = self.other(self.FULL_DEPTH + self.FULL_DEPTH, head="# The diff reads the merge base.\n")
            self.graded(repo, "fetch-depth", "gap", self.NO_COMMENT)
        with self.subTest(case="an action file"):
            action = self.composite("    - uses: %s\n      with: {persist-credentials: false, fetch-depth: 0}\n"
                                    % CHECKOUT_REF)
            self.graded(self.files({self.ACTION: action}), "fetch-depth", "gap", self.NO_COMMENT, "(%s:5)" % self.ACTION)

    def test_a_comment_in_reach_of_the_checkout_passes(self):
        words = "# Full history: the diff step reads the merge base.\n"
        on_line = self.FULL_DEPTH.replace("fetch-depth: 0", "fetch-depth: 0  # the diff reads the merge base")
        for case, text in (
                ("above the step", self.workflow("      " + words + self.FULL_DEPTH)),
                ("on a line of the step", self.workflow(on_line)),
                ("above the job", self.workflow(self.FULL_DEPTH, job="  " + words)),
                ("between the job line and the checkout",
                 self.workflow(self.FULL_DEPTH).replace("    steps:\n", "    " + words + "    steps:\n")),
                ("in the file head, with one full checkout", self.workflow(self.FULL_DEPTH, head=words)),
                ("a depth of 2 and no comment", self.workflow(self.FULL_DEPTH.replace("fetch-depth: 0", "fetch-depth: 2"))),
                ("no depth", self.workflow(CI_CHECKOUT))):
            with self.subTest(case=case):
                self.passes(self.files({self.OTHER: text}), "fetch-depth")

    # all four

    def test_a_file_that_cannot_be_read_is_unknown_for_each_item(self):
        for case, rel, body in (
                ("a workflow that is not UTF-8", self.OTHER, b"on: push\n# \xff\n"),
                ("an action that is not UTF-8", self.ACTION, b"name: x\n# \xff\n"),
                ("an empty action file", self.ACTION, "")):
            repo = self.files({rel: body})
            for item in self.PASSES:
                with self.subTest(case=case, item=item):
                    self.graded(repo, item, "unknown", "cannot be read", "(%s)" % rel)


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


if __name__ == "__main__":
    unittest.main(testLoader=shard_loader("COMPLIANCE_SHARD"))
