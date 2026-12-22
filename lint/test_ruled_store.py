#!/usr/bin/env python3
"""Cases for lint/ruled_store.py, the one store of owner rulings not yet on main. Standard library only.

    python3 lint/test_ruled_store.py

The store is roadmap/rulings/<id>.json on origin/roadmap. Each case builds a real git repo under this run's folder
(lint/_test_temp.py) with the store helpers defined below, which point the refs with git plumbing, then call
the module's functions or runs its CLI. RULED_STORE_UNDER_TEST overrides the module path, as a mutant run needs.
hooks/test_session_start.py and hooks/test_question_form.py import this file as `fixture` for the same helpers.
"""
import ast
import contextlib
import errno
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import stat
import string
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from datetime import datetime
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import capped_tree  # noqa: E402  one home of a fixture tree whose stdout cap is the fixture's (testing/capped_tree.py)
import test_nowindow  # noqa: E402  the one walker of the repo's Python files (hooks/test_nowindow.py repo_python_files)
import check_red_run  # noqa: E402  the one reader of a commit range's messages (lint/check_red_run.py commits)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "testing"))
import silent_child as stand_in  # noqa: E402  a silent, idle child that a hang stop must end (testing/silent_child.py)

# The store helpers. A store is the folder roadmap/rulings on origin/roadmap, one JSON file per ruling. The helpers
# point refs with git plumbing only (hash-object, update-index on a temp index, write-tree, commit-tree, update-ref),
# so no checkout moves and no branch changes. The caller owns the folder it passes as `scratch` for the temp index.
VCS = "g" + "it"  # assembled, as hooks/test_session_start.py assembles its own git name
IDENT = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
STORE_REF = "refs/remotes/origin/roadmap"
MAIN_REF = "refs/remotes/origin/main"
RULINGS_DIR = "roadmap/rulings"
AT = "2026-11-12T14:15:00-06:00"
TEST_SUPERSEDES = [{"kind": "test", "ref": "lint/test_ruled_store.py::test_case"}]
# A git start must not read the outer repo: a hook or CI step may set these to point at its own checkout.
STRIPPED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_NAMESPACE")
ENV = {key: value for key, value in os.environ.items() if key not in STRIPPED}


def remove_loose_object(path):
    """Removes the loose object at `path`. git writes loose objects read-only, and Windows will not delete one otherwise."""
    os.chmod(path, stat.S_IWRITE)
    os.remove(path)


def git(repo, *args, text=None, env=None):
    """stdout of one git start in `repo`. A failure raises: a fixture that cannot be built is an error, not a case result."""
    # Bytes, not text mode: Windows text mode writes each LF as CRLF, and a blob or tree entry would keep the CR.
    # A bytes value goes in as it is, so a case can store a file that is not UTF-8.
    data = text if isinstance(text, bytes) or text is None else text.encode("utf-8")
    answer = _nowindow.run([VCS, "-C", repo, *IDENT, *args], input=data,
                           capture_output=True, env=env or ENV, timeout=60)
    if answer.returncode != 0:
        raise RuntimeError("fixture: %s %s failed: %s"
                           % (VCS, " ".join(args), answer.stderr.decode("utf-8", "replace").strip()))
    return answer.stdout.decode("utf-8").strip()


def init_repo(path):
    """A new repo at `path`. The folder is made when it is missing."""
    os.makedirs(path, exist_ok=True)
    git(path, "init", "-q")
    return path


def git_time(iso):
    """Git's own form of an ISO time with a zone: unix seconds and +0000. Git reads it as the same instant."""
    return "%d +0000" % int(datetime.fromisoformat(iso).timestamp())


def point_ref(repo, ref, files, scratch, parents=(), when=None, message=None, gitlinks=None, author=None):
    """Points `ref` at a new commit whose whole tree is `files` ({path: text}). `parents` (shas) make the commit a child
    of those, the first one its first parent; `when` (an ISO time with a zone) sets its committer date; `author` (an ISO
    time with a zone) sets its author date, which `git log --format=%aI` reads; `message` sets
    its message, which a trailer can ride on. `gitlinks` ({path: sha}) adds a submodule entry (mode 160000) at each path,
    whose commit need not be in the repo. Returns it."""
    index = os.path.join(scratch, "index-" + ref.replace("/", "_"))
    if os.path.exists(index):
        os.remove(index)
    env = dict(ENV, GIT_INDEX_FILE=index)
    for path, text in sorted(files.items()):
        blob = git(repo, "hash-object", "-w", "--stdin", text=text, env=env)
        git(repo, "update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, path), env=env)
    for path, sha in sorted((gitlinks or {}).items()):
        git(repo, "update-index", "--add", "--cacheinfo", "160000,%s,%s" % (sha, path), env=env)
    tree = git(repo, "write-tree", env=env)
    args = ["commit-tree", tree, "-m", message or "fixture for " + ref]
    for parent in parents:
        args += ["-p", parent]
    commit_env = dict(env)
    if when:
        commit_env["GIT_COMMITTER_DATE"] = git_time(when)
    if author:
        commit_env["GIT_AUTHOR_DATE"] = git_time(author)
    commit = git(repo, *args, env=commit_env)
    git(repo, "update-ref", ref, commit, env=env)
    return commit


def ruling_files(entries):
    """{path: text} for a store: each id maps to roadmap/rulings/<id>.json. A dict is written as JSON; a str is
    written as it is, which is how a case makes a malformed file."""
    return {"%s/%s.json" % (RULINGS_DIR, rid): body if isinstance(body, str) else json.dumps(body, indent=2)
            for rid, body in entries.items()}


def entry(rid, **over):
    """A valid ruling entry for `rid`: open, dated AT, with one test ref under supersedes. A key set to None is left out."""
    body = {"id": rid, "at": AT, "ruling": "Owner: keep the store to one place.",
            "quote": "keep it in one place", "source": "page item 1", "status": "open",
            "supersedes": [dict(ref) for ref in TEST_SUPERSEDES]}
    body.update(over)
    return {key: value for key, value in body.items() if value is not None}


# The cases name the helpers as fixture.<name>. A hook test that imports this file gets the same names as its module.
fixture = sys.modules[__name__]

MODULE = os.path.abspath(os.environ.get("RULED_STORE_UNDER_TEST") or os.path.join(HERE, "ruled_store.py"))
_RUN = []  # this run's folder, made on first use so that importing this file starts nothing


def run_folder():
    """This run's temp folder (test-temp-standard), made on the first call."""
    if not _RUN:
        _RUN.append(_test_temp.run_folder())
    return _RUN[0]


def visible_repo(name, visibility):
    """A repo folder under this run's temp folder whose layout extras file holds `visibility`, the key that
    lint/layout.py reads."""
    root = os.path.join(run_folder(), name)
    os.makedirs(os.path.join(root, ".claude"), exist_ok=True)
    with open(os.path.join(root, ".claude", "layout-extras.json"), "w", encoding="utf-8") as handle:
        json.dump({"kinds": {}, "visibility": visibility}, handle)
    return root


HEADER = "rulings not on main: %d open (%d with no supersedes read yet), newest first"
DST_CDT = "2026-11-01T01:30:00-05:00"  # 06:30 UTC, the first 01:30 before the clocks go back
DST_CST = "2026-11-01T01:10:00-06:00"  # 07:10 UTC, after the change: later, though its text sorts first
RULING_LAND = "Rule one: keep the apps."
# The ruling-ref rule's cutoff, as the owner's grant gives it (11:33 CST): a store file committed at or after it is
# checked. The cases spell the instant out, so they do not need the module to define a constant of that name.
RULING_CUTOFF = "2026-11-15T11:33:00-06:00"
BEFORE_CUTOFF = "2026-11-15T11:32:59-06:00"
AFTER_CUTOFF = "2026-11-15T12:00:00-06:00"
TARGET_LATER = "2026-11-15T13:00:00-06:00"
EARLIER = "2026-11-10T09:00:00-06:00"  # a commit well before the cutoff
BRANCH_COMMIT = "2026-11-15T10:30:00-06:00"  # a branch commit, dated before the cutoff, merged after it
BACK_DATED_TIP = "2026-11-15T11:00:00-06:00"  # a commit on top of a later-dated one, dated before the cutoff
MERGED_AT = "2026-11-15T12:05:00-06:00"  # the merge that brings the branch commit onto the store ref
MAIN_LINE_O1 = "2026-11-12T10:00:00-06:00"  # the main-line commit that adds o1, before the cutoff
SIDE_S1 = "2026-11-16T09:00:00-06:00"  # the side-branch commit that adds s1, after the cutoff
MERGE_NOV16 = "2026-11-16T10:00:00-06:00"  # the merge of the side branch into the store ref
NOV16_AT = "2026-11-16T08:00:00-06:00"  # s1's own at, after the cutoff
RENAMED_1230 = "2026-11-15T12:30:00-06:00"  # a pure rename of a file, after the cutoff and after its add
CAUSE_NO_RULING = "names no ruling in the store"
CAUSE_NOT_EARLIER = "names a ruling not earlier than it"
CAUSE_BAD_REF = "ruling ref is empty or not a string"


def load_module():
    spec = importlib.util.spec_from_file_location("ruled_store", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ruled_store = load_module()


def ids(entries):
    return [entry["id"] for entry in entries]


def names(text, key):
    """True when `key` appears in `text` as a whole word, so "at" does not match "that"."""
    return re.search(r"\b%s\b" % re.escape(key), text) is not None


def entry_lines(lines):
    """The entry lines of a session block: every line between the header and the command line."""
    return lines[1:-1]


def git_start_stub(refuses, answer):
    """(refused, stub): stub stands in for ruled_store._nowindow.run, the one call every git start of ruled_store makes.
    A start that `refuses(argv)` is true for is appended to refused and answered by `answer(argv)`: a result to return, or
    an exception to raise. Every other start, input= included, goes to the real run, captured here before any patch."""
    real = ruled_store._nowindow.run
    refused = []

    def stub(argv, *args, **kwargs):
        if not refuses(argv):
            return real(argv, *args, **kwargs)
        refused.append(list(argv))
        result = answer(argv)
        if isinstance(result, BaseException):
            raise result
        return result

    return refused, stub


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="ruled_store_", dir=run_folder())
        self.addCleanup(shutil.rmtree, self.root, True)

    def make_repo(self, name, store=None, main=None, when=None, record_branch=None, gitlinks=None):
        """A repo under this case's folder. `store` and `main` are {path: text} trees, pointed at origin/roadmap
        and origin/main. A tree left as None gives a repo with no such ref. `when` dates the store commit.
        `record_branch` writes the layout extras key of that name, the fork record branch lint/layout.py reads.
        `gitlinks` ({path: sha}) adds submodule entries to the store tree (see point_ref)."""
        repo = fixture.init_repo(os.path.join(self.root, name))
        if record_branch is not None:
            os.makedirs(os.path.join(repo, ".claude"), exist_ok=True)
            with open(os.path.join(repo, ".claude", "layout-extras.json"), "w", encoding="utf-8") as handle:
                json.dump({"kinds": {}, "record-branch": record_branch}, handle)
        if store is not None:
            fixture.point_ref(repo, fixture.STORE_REF, store, self.root, when=when, gitlinks=gitlinks)
        if main is not None:
            fixture.point_ref(repo, fixture.MAIN_REF, main, self.root)
        return repo

    def store_history(self, name, steps):
        """A store on origin/roadmap with one commit per (when, entries) step, oldest first. Each commit's tree holds
        every entry written so far, so a step changes a file only when it writes that entry with new text."""
        repo = self.make_repo(name)
        files, parent = {}, None
        for when, entries in steps:
            files.update(fixture.ruling_files(entries))
            parent = fixture.point_ref(repo, fixture.STORE_REF, dict(files), self.root,
                                       parents=(parent,) if parent else (), when=when)
        return repo


class RuledEntriesTests(RepoCase):
    def test_entries_come_back_in_time_order_not_text_order(self):
        repo = self.make_repo("order", store=fixture.ruling_files({
            "late": fixture.entry("late"),
            "cdt": fixture.entry("cdt", at=DST_CDT),
            "cst": fixture.entry("cst", at=DST_CST),
        }))
        got = ids(ruled_store.ruled_entries(repo))
        self.assertEqual(got, ["cdt", "cst", "late"], "entries not in time order: %r" % got)

    def test_a_store_on_origin_roadmap_is_read(self):
        repo = self.make_repo("read", store=fixture.ruling_files({"r1": fixture.entry("r1")}))
        self.assertEqual(ids(ruled_store.ruled_entries(repo)), ["r1"])

    def test_a_missing_origin_roadmap_returns_nothing(self):
        repo = self.make_repo("no-ref", main={"README.md": "main\n"})
        self.assertEqual(ruled_store.ruled_entries(repo), [], "a repo with no origin/roadmap did not read as []")

    def test_a_local_roadmap_branch_alone_is_not_read(self):
        repo = self.make_repo("local-only")
        fixture.point_ref(repo, "refs/heads/roadmap", fixture.ruling_files({"r1": fixture.entry("r1")}), self.root)
        self.assertEqual(ruled_store.ruled_entries(repo), [], "the local roadmap branch was read as the store")

    def test_a_roadmap_with_no_rulings_folder_returns_nothing(self):
        repo = self.make_repo("no-folder", store={"roadmap/README.md": "No rulings yet.\n"})
        self.assertEqual(ruled_store.ruled_entries(repo), [], "a roadmap with no rulings folder did not read as []")

    def test_a_malformed_file_is_skipped_and_its_valid_neighbour_is_returned(self):
        repo = self.make_repo("malformed", store=fixture.ruling_files({
            "good": fixture.entry("good"),
            "broken": "{not json",
        }))
        self.assertEqual(ids(ruled_store.ruled_entries(repo)), ["good"],
                         "the malformed file was not skipped beside its valid neighbour")

    def test_a_git_call_that_fails_returns_nothing_and_never_raises(self):
        good = self.make_repo("good", store=fixture.ruling_files({"r1": fixture.entry("r1")}))
        self.assertEqual(ids(ruled_store.ruled_entries(good)), ["r1"], "control: the store reads before the failures")
        plain = os.path.join(self.root, "plain")
        os.makedirs(plain)
        for label, where in (("not a git repo", plain), ("missing folder", os.path.join(self.root, "missing"))):
            with self.subTest(case=label):
                self.assertEqual(ruled_store.ruled_entries(where), [], "%s: the read did not return []" % label)
        with self.subTest(case="git not on PATH"), mock.patch.dict(os.environ, {"PATH": plain}):
            self.assertEqual(ruled_store.ruled_entries(good), [], "git not on PATH: the read did not return []")


class OpenEntriesTests(RepoCase):
    def test_closed_status_is_closed_and_an_open_entry_stays_open(self):
        repo = self.make_repo("status", store={
            **fixture.ruling_files({
                "open": fixture.entry("open"),
                "shut": fixture.entry("shut", status="closed"),
                "shut-done": fixture.entry("shut-done", status="closed", steps=["step-one"]),
                "shut-todo": fixture.entry("shut-todo", status="closed", steps=["step-open"]),
            }),
            **step_file("step-one", "done"),
            **step_file("step-open", "todo"),
        })
        got = ids(ruled_store.open_entries(ruled_store.ruled_entries(repo), repo))
        self.assertEqual(got, ["open"], "open_entries returned %r, want only the open entry" % got)

    def test_an_entry_whose_every_step_is_done_is_not_open(self):
        repo = self.make_repo("all-done", store={
            **fixture.ruling_files({"stepped": fixture.entry("stepped", steps=["step-one", "step-two"])}),
            **step_file("step-one", "done"),
            **step_file("step-two", "done"),
        })
        got = ids(ruled_store.open_entries(ruled_store.ruled_entries(repo), repo))
        self.assertEqual(got, [], "open_entries kept an entry whose every step is done: %r" % got)

    def test_an_entry_with_one_step_done_and_one_todo_stays_open(self):
        repo = self.make_repo("mixed", store={
            **fixture.ruling_files({"mixed": fixture.entry("mixed", steps=["step-one", "step-open"])}),
            **step_file("step-one", "done"),
            **step_file("step-open", "todo"),
        })
        got = ids(ruled_store.open_entries(ruled_store.ruled_entries(repo), repo))
        self.assertEqual(got, ["mixed"], "open_entries dropped an entry with a step still to do: %r" % got)

    def test_an_entry_with_no_steps_stays_open(self):
        repo = self.make_repo("no-steps", store=fixture.ruling_files({
            "bare": fixture.entry("bare"),
            "empty": fixture.entry("empty", steps=[]),
        }))
        got = sorted(ids(ruled_store.open_entries(ruled_store.ruled_entries(repo), repo)))
        self.assertEqual(got, ["bare", "empty"], "open_entries dropped an entry that names no step: %r" % got)

    def test_lands_in_text_on_origin_main_closes_the_entry_with_whitespace_normalised(self):
        repo = self.make_repo(
            "landed",
            store=fixture.ruling_files({
                "landed": fixture.entry("landed", lands_in={"path": "docs/rules.md", "contains": RULING_LAND}),
                "pending": fixture.entry("pending", lands_in={"path": "docs/rules.md",
                                                              "contains": "Rule two: keep the apps."}),
            }),
            main={"docs/rules.md": "Rule one:\n   keep\tthe apps.\n"},
        )
        got = ids(ruled_store.open_entries(ruled_store.ruled_entries(repo), repo))
        self.assertEqual(got, ["pending"], "open_entries returned %r, want only the entry whose text is not on main"
                         % got)

    def test_text_only_in_the_checkout_does_not_close_the_entry(self):
        repo = self.make_repo(
            "checkout-only",
            store=fixture.ruling_files({
                "landed": fixture.entry("landed", lands_in={"path": "docs/rules.md", "contains": RULING_LAND}),
            }),
            main={"docs/rules.md": "Nothing here yet.\n"},
        )
        os.makedirs(os.path.join(repo, "docs"))
        with open(os.path.join(repo, "docs", "rules.md"), "w", encoding="utf-8") as handle:
            handle.write(RULING_LAND + "\n")
        got = ids(ruled_store.open_entries(ruled_store.ruled_entries(repo), repo))
        self.assertEqual(got, ["landed"], "the checkout's copy of the text closed the entry: %r" % got)

    def test_lands_in_path_missing_from_origin_main_leaves_the_entry_open(self):
        repo = self.make_repo(
            "wrong-path",
            store=fixture.ruling_files({
                "elsewhere": fixture.entry("elsewhere", lands_in={"path": "docs/other.md", "contains": RULING_LAND}),
            }),
            main={"docs/rules.md": RULING_LAND + "\n"},
        )
        got = ids(ruled_store.open_entries(ruled_store.ruled_entries(repo), repo))
        self.assertEqual(got, ["elsewhere"], "the text at another path closed the entry: %r" % got)


class LiftGuardsTests(RepoCase):
    def open_guarded_entries(self):
        repo = self.make_repo("guards", store=fixture.ruling_files({
            "guarded": fixture.entry("guarded", supersedes=[
                {"kind": "guard-rule", "ref": "guard-apps"},
                {"kind": "test", "ref": "lint/test_x.py::case"},
            ]),
            "shut": fixture.entry("shut", status="closed",
                                  supersedes=[{"kind": "guard-rule", "ref": "guard-shut"}]),
        }))
        return ruled_store.open_entries(ruled_store.ruled_entries(repo), repo)

    def test_the_switch_defaults_on_so_an_open_entry_lifts_its_guard(self):
        self.assertIs(ruled_store.ENTRIES_LIFT_GUARDS, True, "ENTRIES_LIFT_GUARDS is not True")
        self.assertEqual(ruled_store.lifted_guards(self.open_guarded_entries()), ["guard-apps"],
                         "the switch is on by default, yet an open entry's guard was not lifted")

    def test_switch_off_lifts_no_guard(self):
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", False):
            got = ruled_store.lifted_guards(self.open_guarded_entries())
        self.assertEqual(got, [], "the switch is off, yet %r was lifted" % got)

    def test_switch_on_lifts_the_guard_refs_of_open_entries_only(self):
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            got = ruled_store.lifted_guards(self.open_guarded_entries())
        self.assertEqual(got, ["guard-apps"], "switch on lifted %r, want only the open entry's guard-rule ref" % got)

    def test_an_entry_that_check_entry_flags_or_is_not_open_lifts_nothing(self):
        good = fixture.entry("good", supersedes=[{"kind": "guard-rule", "ref": "guard-apps"}])
        flagged = fixture.entry("no-source", source=None, supersedes=[{"kind": "guard-rule", "ref": "guard-apps"}])
        pending = fixture.entry("pending", status="pending", supersedes=[{"kind": "guard-rule", "ref": "guard-apps"}])
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            control = ruled_store.lifted_guards([good])
            got_flagged = ruled_store.lifted_guards([flagged])
            got_pending = ruled_store.lifted_guards([pending])
        self.assertEqual(control, ["guard-apps"], "control: a complete open entry did not lift its guard")
        self.assertEqual(got_flagged, [], "an entry that check_entry flags lifted a guard: %r" % got_flagged)
        self.assertEqual(got_pending, [], "an entry whose status is not open lifted a guard: %r" % got_pending)


def guard_entry(rid, at=fixture.AT, guard_ref="guard-apps", status="open"):
    """A store entry whose supersedes names one guard rule: the shape ruling_for_guard reads."""
    return fixture.entry(rid, at=at, status=status, supersedes=[{"kind": "guard-rule", "ref": guard_ref}])


class RulingForGuardTests(unittest.TestCase):
    def test_the_newest_open_entry_that_names_the_guard_is_returned(self):
        entries = [guard_entry("older", at="2026-11-10T09:00:00-06:00"),
                   guard_entry("newest", at="2026-11-12T09:00:00-06:00"),
                   guard_entry("middle", at="2026-11-11T09:00:00-06:00")]
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            got = ruled_store.ruling_for_guard("guard-apps", entries)
        self.assertIsNotNone(got, "no entry returned, though three open entries name the guard")
        self.assertEqual(got["id"], "newest", "returned %r, want the newest open entry" % got["id"])

    def test_the_newest_is_the_later_instant_across_a_clock_change(self):
        # 01:30 -05:00 is 06:30 UTC; 01:10 -06:00 is 07:10 UTC, so the second is later though its text sorts first
        entries = [guard_entry("earlier-instant", at=DST_CDT), guard_entry("later-instant", at=DST_CST)]
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            got = ruled_store.ruling_for_guard("guard-apps", entries)
        self.assertIsNotNone(got, "no entry returned, though two open entries name the guard")
        self.assertEqual(got["id"], "later-instant",
                         "returned %r, want the later instant (07:10 UTC, not the text-newest 06:30 UTC)" % got["id"])

    def test_the_one_open_entry_that_names_the_guard_is_returned(self):
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            got = ruled_store.ruling_for_guard("guard-apps", [guard_entry("only")])
        self.assertIsNotNone(got, "no entry returned for the one open entry that names the guard")
        self.assertEqual(got["id"], "only", "returned %r, want the one open entry" % got["id"])

    def test_switch_off_gives_none_though_an_open_entry_names_the_guard(self):
        entries = [guard_entry("only")]
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            on = ruled_store.ruling_for_guard("guard-apps", entries)
        self.assertIsNotNone(on, "control: the switch on finds the entry")
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", False):
            off = ruled_store.ruling_for_guard("guard-apps", entries)
        self.assertIsNone(off, "the switch is off, yet an entry was returned: %r" % off)

    def test_a_closed_entry_is_ignored(self):
        entries = [guard_entry("shut-newest", at="2026-11-12T09:00:00-06:00", status="closed"),
                   guard_entry("open-older", at="2026-11-10T09:00:00-06:00")]
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            got = ruled_store.ruling_for_guard("guard-apps", entries)
            only_shut = ruled_store.ruling_for_guard("guard-apps", [guard_entry("shut", status="closed")])
        self.assertIsNotNone(got, "no entry returned, though an open entry names the guard")
        self.assertEqual(got["id"], "open-older", "returned %r, want the open entry, not the closed one" % got["id"])
        self.assertIsNone(only_shut, "a closed entry alone was returned: %r" % only_shut)

    def test_a_prose_scoped_ref_governs_its_rule_id_in_both_lookups(self):
        scoped = fixture.entry("scoped", supersedes=[{"kind": "guard-rule", "ref": "builder-test-edit only for docs/"}])
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            got = ruled_store.ruling_for_guard("builder-test-edit", [scoped])
            lifted = ruled_store.lifted_guards([scoped])
            shorter = ruled_store.ruling_for_guard("builder-test", [scoped])
        self.assertIsNotNone(got, "ruling_for_guard did not find the rule id that a prose-scoped ref names")
        self.assertEqual(got["id"], "scoped", "returned %r for the prose-scoped ref" % got["id"])
        self.assertEqual(lifted, ["builder-test-edit"], "lifted_guards gave %r, want the rule id alone" % lifted)
        self.assertIsNone(shorter, "a shorter name matched a rule id it does not equal: %r" % shorter)

    def test_a_colon_after_the_rule_id_is_stripped_in_both_lookups(self):
        colon = fixture.entry("colon", supersedes=[{"kind": "guard-rule", "ref": "builder-test-edit: only for docs/"}])
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            got = ruled_store.ruling_for_guard("builder-test-edit", [colon])
            lifted = ruled_store.lifted_guards([colon])
        self.assertIsNotNone(got, "ruling_for_guard did not strip the colon after the rule id")
        self.assertEqual(lifted, ["builder-test-edit"], "lifted_guards gave %r, want the rule id with no colon" % lifted)

    def test_a_ref_whose_first_token_is_not_kebab_case_lifts_nothing(self):
        path = fixture.entry("path", supersedes=[{"kind": "guard-rule",
                                                  "ref": "settings.json:271,376: keep the timeouts"}])
        kept = fixture.entry("kept", supersedes=[{"kind": "guard-rule", "ref": "guard-apps only for docs/"}])
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            lifted = ruled_store.lifted_guards([path, kept])
        self.assertEqual(lifted, ["guard-apps"], "lifted_guards gave %r, want only the kebab-case rule id" % lifted)

    def test_an_entry_that_check_entry_flags_or_is_not_open_governs_nothing(self):
        flagged = fixture.entry("no-source", source=None, supersedes=[{"kind": "guard-rule", "ref": "guard-apps"}])
        pending = guard_entry("pending", status="pending")
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            control = ruled_store.ruling_for_guard("guard-apps", [guard_entry("good")])
            got_flagged = ruled_store.ruling_for_guard("guard-apps", [flagged])
            got_pending = ruled_store.ruling_for_guard("guard-apps", [pending])
        self.assertIsNotNone(control, "control: a complete open entry was not returned")
        self.assertIsNone(got_flagged, "an entry that check_entry flags governed: %r" % got_flagged)
        self.assertIsNone(got_pending, "an entry whose status is not open governed: %r" % got_pending)

    def test_an_entry_marked_unread_is_ignored(self):
        unread = fixture.entry("unread-newest", at="2026-11-12T09:00:00-06:00",
                               supersedes=[{"kind": "guard-rule", "ref": "guard-apps"}],
                               supersedes_none="unread: triage has not read this entry yet")
        read = guard_entry("read-older", at="2026-11-10T09:00:00-06:00")
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            control = ruled_store.ruling_for_guard("guard-apps", [read])
            got = ruled_store.ruling_for_guard("guard-apps", [unread, read])
        self.assertIsNotNone(control, "control: the read entry alone was not returned")
        self.assertIsNotNone(got, "no entry returned, though a read entry names the guard")
        self.assertEqual(got["id"], "read-older",
                         "returned %r, want the read entry: an entry whose supersedes_none reads unread does not govern"
                         % got["id"])

    def test_only_a_guard_rule_ref_counts_and_another_guard_gives_none(self):
        test_kind = fixture.entry("test-kind", supersedes=[{"kind": "test", "ref": "guard-apps"}])
        with mock.patch.object(ruled_store, "ENTRIES_LIFT_GUARDS", True):
            got_test = ruled_store.ruling_for_guard("guard-apps", [test_kind])
            got_other = ruled_store.ruling_for_guard("guard-other", [guard_entry("named")])
        self.assertIsNone(got_test, "a test ref matched a guard name: %r" % got_test)
        self.assertIsNone(got_other, "an entry naming another guard matched: %r" % got_other)


class GuardRulingLineTests(unittest.TestCase):
    def test_the_line_names_the_id_the_owner_time_and_the_ruling(self):
        entry = fixture.entry("ruled-apps-keep", ruling="Owner: keep the apps' access as is.")
        self.assertEqual(ruled_store.guard_ruling_line(entry),
                         "ruled by ruled-apps-keep (owner %s): Owner: keep the apps' access as is." % fixture.AT,
                         "guard_ruling_line did not print the id, owner time and ruling of the entry")

    def test_the_ruling_is_cut_to_one_hundred_characters(self):
        ruling = "a" * 100 + "TAILMARK" + "b" * 40
        got = ruled_store.guard_ruling_line(fixture.entry("long", ruling=ruling))
        self.assertEqual(got, "ruled by long (owner %s): %s" % (fixture.AT, ruling[:100]),
                         "the guard line is not the ruling cut to 100 characters: %r" % got)


class CheckEntryTests(unittest.TestCase):
    def test_complete_entries_have_no_problem(self):
        self.assertEqual(ruled_store.check_entry(fixture.entry("listed")), [], "a complete entry has a problem")
        reasoned = fixture.entry("reasoned", supersedes=None, supersedes_none="the ruling fixes wording only")
        self.assertEqual(ruled_store.check_entry(reasoned), [], "an entry with supersedes_none has a problem")

    def test_each_missing_required_key_is_one_problem_that_names_it(self):
        for key in ("id", "at", "ruling", "source"):
            with self.subTest(key=key):
                problems = ruled_store.check_entry(fixture.entry("r", **{key: None}))
                self.assertEqual(len(problems), 1, "missing %s: want one problem, got %r" % (key, problems))
                self.assertTrue(names(problems[0], key), "missing %s: the problem does not name it: %r"
                                % (key, problems[0]))

    def test_a_naive_at_is_one_problem_and_a_zoned_at_passes(self):
        self.assertEqual(ruled_store.check_entry(fixture.entry("zoned")), [], "control: a zoned at has a problem")
        problems = ruled_store.check_entry(fixture.entry("naive", at="2026-11-12T14:15:00"))
        self.assertEqual(len(problems), 1, "a naive at: want one problem, got %r" % problems)
        self.assertTrue(names(problems[0], "at"), "a naive at: the problem does not name at: %r" % problems[0])

    def test_an_unreadable_at_is_one_problem(self):
        problems = ruled_store.check_entry(fixture.entry("odd", at="12 Nov 2026, mid-afternoon"))
        self.assertEqual(len(problems), 1, "an unreadable at: want one problem, got %r" % problems)
        self.assertTrue(names(problems[0], "at"), "an unreadable at: the problem does not name at: %r" % problems[0])

    def test_a_migrated_entry_with_neither_supersedes_key_fails(self):
        self.assertEqual(ruled_store.check_entry(fixture.entry("ok")), [], "control: a listed supersedes has a problem")
        problems = ruled_store.check_entry(fixture.entry("migrated", supersedes=None))
        self.assertEqual(len(problems), 1, "migrated entry with neither key: want one problem, got %r" % problems)
        self.assertIn("supersedes", problems[0], "the problem does not name supersedes: %r" % problems[0])


    def test_a_status_outside_open_and_closed_is_one_problem_that_names_it(self):
        self.assertEqual(ruled_store.check_entry(fixture.entry("shut", status="closed")), [],
                         "control: a closed status has a problem")
        problems = ruled_store.check_entry(fixture.entry("odd", status="pending"))
        self.assertEqual(len(problems), 1, "a pending status: want one problem, got %r" % problems)
        self.assertTrue(names(problems[0], "status"), "a pending status: the problem does not name status: %r"
                        % problems[0])


class ScopeTests(unittest.TestCase):
    """The optional `scope` key: which repos a ruling governs. check_entry refuses a scope it cannot read. The shape
    that passes is a control, green on the old reader, which ignores scope. The refusals are the red cases."""

    def test_a_scope_naming_visibility_or_repos_passes_check_entry(self):
        for scope in ({"visibility": "private"}, {"visibility": "public"},
                      {"repos": ["example-owner/example-repo"]}):
            with self.subTest(scope=scope):
                problems = ruled_store.check_entry(fixture.entry("scoped", scope=scope))
                self.assertEqual(problems, [], "a valid scope %r has a problem: %r" % (scope, problems))

    def test_an_unknown_scope_key_is_refused(self):
        problems = ruled_store.check_entry(fixture.entry("odd-key", scope={"colour": "red"}))
        self.assertEqual(len(problems), 1, "an unknown scope key: want one problem, got %r" % problems)
        self.assertTrue(names(problems[0], "scope") and "colour" in problems[0],
                        "the problem does not name scope and its unknown key: %r" % problems[0])

    def test_a_scope_that_is_not_an_object_is_refused(self):
        problems = ruled_store.check_entry(fixture.entry("text-scope", scope="private"))
        self.assertEqual(len(problems), 1, "a text scope: want one problem, got %r" % problems)
        self.assertTrue(names(problems[0], "scope"), "the problem does not name scope: %r" % problems[0])

    def test_a_visibility_other_than_public_or_private_is_refused(self):
        problems = ruled_store.check_entry(fixture.entry("typo", scope={"visibility": "privat"}))
        self.assertEqual(len(problems), 1, "a visibility typo: want one problem, got %r" % problems)
        self.assertTrue(names(problems[0], "scope") and "privat" in problems[0],
                        "the problem does not name scope and the bad visibility: %r" % problems[0])

    def test_a_refused_scope_keeps_its_ruling_in_scope_in_a_public_repo(self):
        import layout  # lint/layout.py, the one reader of the visibility key
        public = visible_repo("refused-scope-public", "public")
        self.assertEqual(layout.caution(public)["level"], "public", "scope control: the repo does not read as public")
        valid = fixture.entry("valid-private", scope={"visibility": "private"})
        self.assertEqual(ruled_store.check_entry(valid), [], "scope control: a valid private scope has a problem")
        self.assertFalse(ruled_store.in_scope(valid, public),
                         "scope control: a private ruling is in scope in a public repo")
        refused = fixture.entry("refused", scope={"visibility": "private", "repos": "oops"})
        self.assertNotEqual(ruled_store.check_entry(refused), [],
                            "scope control: check_entry accepts the refused scope")
        self.assertTrue(ruled_store.in_scope(refused, public),
                        "a ruling whose scope check_entry refuses left the store's scope in a public repo")

    def test_an_unreadable_layout_keeps_the_ruling_in_scope_without_raising(self):
        import layout  # lint/layout.py, the one reader of the visibility key
        private = visible_repo("unreadable-layout-private", "private")
        valid = fixture.entry("valid-private", scope={"visibility": "private"})
        self.assertTrue(ruled_store.in_scope(valid, private),
                        "scope control: a private ruling is not in scope in a private repo")
        bad_path = os.path.join(run_folder(), "unreadable-layout.json")
        with open(bad_path, "w", encoding="utf-8") as handle:
            handle.write("{bad")
        with mock.patch.object(layout, "LAYOUT_PATH", bad_path):
            with self.assertRaises(layout.LayoutError,
                                   msg="scope control: the bad layout file does not raise LayoutError"):
                layout.layout()
            try:
                kept = ruled_store.in_scope(valid, private)
            except Exception as exc:
                self.fail("in_scope raised %s on an unreadable layout file: %s" % (type(exc).__name__, exc))
        self.assertTrue(kept, "in_scope hid a private ruling while the layout file is unreadable")

    def test_a_repos_that_is_not_a_list_is_refused(self):
        listed = fixture.entry("listed", scope={"repos": ["example-owner/example-repo"]})
        self.assertEqual(ruled_store.check_entry(listed), [], "scope control: a list of repo names has a problem")
        problems = ruled_store.check_entry(fixture.entry("text-repos", scope={"repos": "oops"}))
        self.assertEqual(len(problems), 1, "a text repos: want one problem, got %r" % problems)
        self.assertTrue(names(problems[0], "repos"), "the problem does not name repos: %r" % problems[0])

    def test_a_repos_list_with_a_non_text_item_is_refused(self):
        listed = fixture.entry("listed", scope={"repos": ["example-owner/example-repo"]})
        self.assertEqual(ruled_store.check_entry(listed), [], "scope control: a list of repo names has a problem")
        numbered = fixture.entry("number-repo", scope={"repos": ["example-owner/example-repo", 7]})
        problems = ruled_store.check_entry(numbered)
        self.assertEqual(len(problems), 1, "a non-text repos item: want one problem, got %r" % problems)
        self.assertTrue(names(problems[0], "repos"), "the problem does not name repos: %r" % problems[0])


class SessionLinesTests(RepoCase):
    def test_no_store_and_no_open_entry_print_nothing(self):
        absent = self.make_repo("absent", main={"README.md": "main\n"})
        self.assertEqual(ruled_store.session_lines(absent), [], "a repo with no store printed lines")
        closed = self.make_repo(
            "closed",
            store=fixture.ruling_files({
                "shut": fixture.entry("shut", status="closed"),
                "landed": fixture.entry("landed", lands_in={"path": "docs/rules.md", "contains": RULING_LAND}),
            }),
            main={"docs/rules.md": RULING_LAND + "\n"},
        )
        self.assertEqual(ruled_store.session_lines(closed), [], "a store with no open entry printed lines")

    def test_one_open_entry_prints_the_header_the_entry_and_the_command(self):
        repo = self.make_repo("one", store=fixture.ruling_files({
            "r-1": fixture.entry("r-1", supersedes=[{"kind": "test", "ref": "lint/test_x.py::case_a"}]),
        }))
        lines = ruled_store.session_lines(repo)
        self.assertEqual(len(lines), 3, "want header, one entry, command; got %r" % lines)
        self.assertEqual(lines[0], HEADER % (1, 0), "header: %r" % lines[0])
        self.assertTrue(lines[1].startswith("  r-1 %s: " % fixture.AT), "entry line: %r" % lines[1])
        self.assertIn("| supersedes ", lines[1], "entry line has no supersedes part: %r" % lines[1])
        self.assertIn("lint/test_x.py::case_a", lines[1], "entry line does not name its supersedes ref: %r" % lines[1])
        self.assertIn("python3 lint/ruled_store.py list", lines[2], "command line: %r" % lines[2])
        self.assertIn(repo, lines[2], "command line does not name the repo: %r" % lines[2])
        # The two windows: the session start and the question hook are hooks, the store check is not.
        import limits
        import question_form
        in_hook = limits.limit("hook-read-silence-seconds")
        for label, call, window in (
                ("session start", lambda: ruled_store.session_lines(repo), in_hook),
                ("question hook", lambda: question_form._ruled_candidates([repo], [], set()), in_hook),
                ("check", lambda: ruled_store.check_store(repo), ruled_store._nowindow.hang_seconds_default())):
            with self.subTest(window=label):
                real, seen = ruled_store._nowindow.run, []

                def run(argv, *args, **kwargs):
                    seen.append((kwargs.get("hang"), kwargs.get("timeout")))
                    return real(argv, *args, **kwargs)

                with mock.patch.object(ruled_store._nowindow, "run", run):
                    call()
                self.assertTrue(seen, "scope: %s started no git" % label)
                self.assertEqual(set(seen), {(window, None)}, "%s: (hang, total limit) of its git reads" % label)

    def test_a_supersedes_none_entry_says_none(self):
        repo = self.make_repo("none", store=fixture.ruling_files({
            "r-2": fixture.entry("r-2", supersedes=None, supersedes_none="the ruling fixes wording only"),
        }))
        lines = ruled_store.session_lines(repo)
        self.assertEqual(len(lines), 3, "want header, one entry, command; got %r" % lines)
        self.assertIn("| supersedes none", lines[1], "entry line does not say none: %r" % lines[1])

    def test_the_ruling_is_cut_at_one_hundred_characters(self):
        ruling = "a" * 100 + "TAILMARK" + "b" * 60
        repo = self.make_repo("cut", store=fixture.ruling_files({"long": fixture.entry("long", ruling=ruling)}))
        lines = ruled_store.session_lines(repo)
        entries = entry_lines(lines)
        self.assertEqual(len(entries), 1, "want one entry line, got %r" % lines)
        self.assertIn(ruling[:100], entries[0], "the ruling is cut shorter than 100 characters: %r" % entries[0])
        self.assertNotIn(ruling[:101], entries[0], "the ruling is cut longer than 100 characters: %r" % entries[0])
        self.assertNotIn("TAILMARK", entries[0], "the ruling's tail reached the session line: %r" % entries[0])

    def test_the_header_counts_every_open_entry_and_lists_the_five_newest(self):
        entries = {
            "r%02d" % day: fixture.entry("r%02d" % day, at="2026-11-%02dT09:00:00-06:00" % day,
                                         supersedes=None, supersedes_none="a reason")
            for day in range(1, 13)
        }
        repo = self.make_repo("twelve", store=fixture.ruling_files(entries))
        lines = ruled_store.session_lines(repo)
        self.assertLessEqual(len(lines), 8, "session lines exceed 8: %d lines" % len(lines))
        self.assertEqual(lines[0], HEADER % (12, 0), "header: %r" % lines[0])
        listed = [line.split()[0] for line in entry_lines(lines)]
        self.assertEqual(listed, ["r12", "r11", "r10", "r09", "r08"], "listed %r, want the five newest" % listed)
        self.assertIn("python3 lint/ruled_store.py list", lines[-1], "command line: %r" % lines[-1])

    def test_newest_first_compares_instants_across_a_clock_change(self):
        repo = self.make_repo("dst", store=fixture.ruling_files({
            "cdt": fixture.entry("cdt", at=DST_CDT),
            "cst": fixture.entry("cst", at=DST_CST),
        }))
        listed = [line.split()[0] for line in entry_lines(ruled_store.session_lines(repo))]
        self.assertEqual(listed, ["cst", "cdt"], "newest first by instant, got %r" % listed)


# The cut cases. The fixture cap is small, so five whole entry lines overrun it; each ref is over REF_CUT, so it shows cut.
SESSION_CAP = 5200
CUT_ENTRIES = 7  # open entries: more than SESSION_ENTRIES, so the header counts the five not shown
CUT_REFS = 11
CUT_REF = "lint/test_ruled_store.py::case_" + "x" * 70  # 101 characters: shown as REF_CUT characters and "..."
CUT_AT = "2026-11-%02dT09:00:00-06:00"
PRINTED = "p" * 2100  # text the session start printed before this block, as its ss_seen holds it
POINTER = re.compile(r"^showing (\d+) of (\d+): the command below$")  # the cut block's last list line: shown of total


class SessionLineCapTests(RepoCase):
    """`--session-line REPO SHARE` cuts its entry lines to one share of the room the stdin text leaves (hooks/hook_text.py
    fit, through the stdout cap of hooks/limits.json). The cases run the copy of lint/ruled_store.py in a fixture tree
    (testing/capped_tree.py), whose limits file caps stdout at SESSION_CAP, so the live limits file is never read."""

    def setUp(self):
        super().setUp()
        self.tree = capped_tree.make_tree(run_folder(), [capped_tree.stdout_row(SESSION_CAP)], self.addCleanup)
        self.module = os.path.join(self.tree, "lint", "ruled_store.py")

    def session_block(self, repo, stdin="", share=None):
        """The lines the CLI prints. `share` is its SHARE argument, and `stdin` is the text the session start pipes in."""
        argv = [sys.executable, self.module, "--session-line", repo]
        if share is not None:
            argv.append(str(share))
        answer = subprocess.run(argv, input=stdin.encode("utf-8"), capture_output=True, env=fixture.ENV, timeout=120)
        self.assertEqual(answer.returncode, 0, "--session-line exited %d: %s"
                         % (answer.returncode, answer.stderr.decode("utf-8", "replace")))
        return answer.stdout.decode("utf-8").splitlines()

    @staticmethod
    def room(stdin, share):
        """The characters one part may print: the cap, less the stdin text and the newline a print adds, one share of it.
        This is the budget hooks/hook_text.py fit works out, written here so the case checks it rather than calls it."""
        return (SESSION_CAP - len(stdin) - 1) // share

    def assert_cut_block(self, lines, cause):
        """The block keeps the newest entries first, from one up to SESSION_ENTRIES, then the pointer line, then the command."""
        newest = ["cut-%d" % day for day in range(CUT_ENTRIES, 0, -1)]
        self.assertEqual(lines[0], HEADER % (CUT_ENTRIES, 0), "%s: header is %r" % (cause, lines[0]))
        self.assertTrue(lines[-1].startswith("  read them in full"), "%s: the command line is missing: %r" % (cause, lines[-1]))
        found = POINTER.match(lines[-2])
        self.assertIsNotNone(found, "%s: the line before the command is not the pointer: %r" % (cause, lines[-2]))
        kept = [line.split()[0] for line in lines[1:-2]]
        self.assertGreaterEqual(len(kept), 1, "%s: no entry line was kept: %r" % (cause, lines))
        self.assertEqual(kept, newest[:len(kept)], "%s: the kept entries are not the newest ones, first: %r" % (cause, kept))
        self.assertEqual(len(kept), int(found.group(1)), "%s: the pointer does not count the entries kept" % cause)
        self.assertEqual(int(found.group(2)), ruled_store.SESSION_ENTRIES,
                         "%s: the pointer does not give the five entries the block shows as its total" % cause)

    def test_a_block_over_its_room_is_cut_and_keeps_the_first_entries(self):
        repo = self.make_repo("cut", store=fixture.ruling_files({
            "cut-%d" % day: fixture.entry("cut-%d" % day, at=CUT_AT % day,
                                          supersedes=[{"kind": "test", "ref": CUT_REF} for _ in range(CUT_REFS)])
            for day in range(1, CUT_ENTRIES + 1)}))
        uncut = "\n".join(ruled_store.session_lines(repo))
        self.assertGreater(len(uncut), SESSION_CAP,
                           "scope: the block is %d characters uncut, within the fixture cap of %d, so no cut is due"
                           % (len(uncut), SESSION_CAP))
        # The hook's own call, with no text before it: the block must fit the whole room.
        lines = self.session_block(repo)
        text = "\n".join(lines)
        self.assertLessEqual(len(text), self.room("", 1),
                             "the block with no text before it is %d characters, over the %d the cap leaves: no cut"
                             % (len(text), self.room("", 1)))
        self.assert_cut_block(lines, "no text before the block")
        # One share of the room that PRINTED leaves: the first of two parts cannot take all of it.
        lines = self.session_block(repo, PRINTED, share=2)
        text = "\n".join(lines)
        self.assertLessEqual(len(text), self.room(PRINTED, 2),
                             "the block is %d characters, over its share of %d after %d characters printed: "
                             "the printed text is not taken off the room, or the share is not taken"
                             % (len(text), self.room(PRINTED, 2), len(PRINTED) + 1))
        self.assert_cut_block(lines, "one share after printed text")
        # Control: two entries print whole in the same room.
        pair = self.make_repo("pair", store=fixture.ruling_files({
            "pair-1": fixture.entry("pair-1", at=CUT_AT % 1),
            "pair-2": fixture.entry("pair-2", at=CUT_AT % 2),
        }))
        lines = self.session_block(pair, PRINTED, share=2)
        self.assertEqual(len(lines), 4, "control: two entries did not print whole: %r" % lines)
        self.assertEqual([line.split()[0] for line in lines[1:3]], ["pair-2", "pair-1"],
                         "control: the two entries are not newest first: %r" % lines)
        self.assertFalse(any(POINTER.match(line) for line in lines), "control: a pointer line printed: %r" % lines)


def step_file(slug, status):
    """The roadmap step file a store ref carries for `slug`, with its status."""
    return {"roadmap/data/steps/%s.json" % slug: '{"slug": "%s", "status": "%s"}' % (slug, status)}


def target_entry(rid, at=AT):
    """A ruling that supersedes nothing, so it adds no ref to the shared-ref check: a ruling a case may name."""
    return fixture.entry(rid, at=at, supersedes=None, supersedes_none="new question, supersedes nothing")


def checking_entry(rid, ref, at=AFTER_CUTOFF):
    """A ruling whose only supersedes is one ruling ref, `ref`. Dated after the cutoff unless `at` says otherwise."""
    return fixture.entry(rid, at=at, supersedes=[{"kind": "ruling", "ref": ref}])


class CheckStoreTests(RepoCase):
    def store_with(self, name, entries, steps=None, when=EARLIER):
        files = fixture.ruling_files(entries)
        files.update(steps or {})
        return self.make_repo(name, store=files, when=when)

    def test_a_clean_store_has_no_problem(self):
        repo = self.store_with("clean", {"ok": fixture.entry("ok")})
        self.assertEqual(ruled_store.check_store(repo), [], "a clean store has a problem")

    def test_every_check_entry_problem_is_listed(self):
        bad = {"no-zone": fixture.entry("no-zone", at="2026-11-12T14:15:00"),
               "no-ruling": fixture.entry("no-ruling", ruling=None)}
        expected = [problem for entry in bad.values() for problem in ruled_store.check_entry(entry)]
        self.assertEqual(len(expected), 2, "control: want two check_entry problems, got %r" % expected)
        got = ruled_store.check_store(self.store_with("problems", bad))
        for problem in expected:
            self.assertTrue(any(problem in line for line in got),
                            "check_store did not list the check_entry problem %r: %r" % (problem, got))

    def test_two_open_entries_that_supersede_one_ref_are_flagged(self):
        repo = self.store_with("twins", {
            "rule-a": fixture.entry("rule-a", at="2026-11-10T09:00:00-06:00"),
            "rule-b": fixture.entry("rule-b", at="2026-11-11T09:00:00-06:00"),
        })
        want = "entries rule-a and rule-b both supersede lint/test_ruled_store.py::test_case"
        got = ruled_store.check_store(repo)
        self.assertTrue(any(want in line for line in got), "check_store did not flag the shared ref: %r" % got)

    def test_refs_match_by_their_first_token(self):
        repo = self.store_with("tokens", {
            "rule-a": fixture.entry("rule-a", at="2026-11-10T09:00:00-06:00",
                                    supersedes=[{"kind": "test",
                                                 "ref": "lint/test_ruled_store.py::test_case check the flow"}]),
            "rule-b": fixture.entry("rule-b", at="2026-11-11T09:00:00-06:00"),
        })
        got = ruled_store.check_store(repo)
        self.assertTrue(any("both supersede lint/test_ruled_store.py::test_case" in line and "rule-a" in line
                            and "rule-b" in line for line in got),
                        "a ref with trailing text did not match its first token: %r" % got)

    def test_the_same_token_under_another_kind_is_not_flagged(self):
        repo = self.store_with("kinds", {
            "rule-a": fixture.entry("rule-a", at="2026-11-10T09:00:00-06:00",
                                    supersedes=[{"kind": "guard-rule", "ref": "lint/test_ruled_store.py::test_case"}]),
            "rule-b": fixture.entry("rule-b", at="2026-11-11T09:00:00-06:00"),
        })
        flagged = [line for line in ruled_store.check_store(repo) if "both supersede" in line]
        self.assertEqual(flagged, [], "a guard-rule ref and a test ref were flagged as one: %r" % flagged)

    def test_a_closed_entry_sharing_a_ref_is_not_flagged(self):
        repo = self.store_with("closed-twin", {
            "rule-a": fixture.entry("rule-a", at="2026-11-10T09:00:00-06:00"),
            "rule-b": fixture.entry("rule-b", at="2026-11-11T09:00:00-06:00", status="closed"),
        })
        flagged = [line for line in ruled_store.check_store(repo) if "both supersede" in line]
        self.assertEqual(flagged, [], "a closed entry was counted as a second supersede: %r" % flagged)

    def test_an_open_entry_on_a_done_step_is_flagged(self):
        repo = self.store_with("done-step", {"stepped": fixture.entry("stepped", step="ruled-store-one-home")},
                               steps=step_file("ruled-store-one-home", "done"))
        want = "step ruled-store-one-home is done but entry stepped is still open"
        got = ruled_store.check_store(repo)
        self.assertTrue(any(want in line for line in got), "check_store did not flag the open entry: %r" % got)

    def test_a_closed_entry_on_a_done_step_is_not_flagged(self):
        repo = self.store_with("done-closed", {
            "stepped": fixture.entry("stepped", step="ruled-store-one-home", status="closed")},
            steps=step_file("ruled-store-one-home", "done"))
        flagged = [line for line in ruled_store.check_store(repo) if "is done but entry" in line]
        self.assertEqual(flagged, [], "a closed entry was flagged against its done step: %r" % flagged)

    def test_a_missing_step_file_is_no_problem(self):
        repo = self.store_with("no-step", {"stepped": fixture.entry("stepped", step="no-such-step")})
        self.assertEqual(ruled_store.check_store(repo), [], "an entry whose step file is missing was reported")

    def test_a_steps_list_is_flagged_only_when_every_listed_step_is_done(self):
        steps = {}
        for slug, status in (("step-one", "done"), ("step-two", "done"), ("step-open", "in_progress")):
            steps.update(step_file(slug, status))
        repo = self.store_with("steps-list", {
            "stepped-all": fixture.entry("stepped-all", steps=["step-one", "step-two"],
                                         supersedes=[{"kind": "test", "ref": "lint/test_ruled_store.py::stepped-all"}]),
            "stepped-mixed": fixture.entry("stepped-mixed", steps=["step-one", "step-open"],
                                           supersedes=[{"kind": "test",
                                                        "ref": "lint/test_ruled_store.py::stepped-mixed"}]),
        }, steps=steps)
        got = ruled_store.check_store(repo)
        self.assertTrue(any("stepped-all" in line and "done" in line for line in got),
                        "check_store did not flag an entry whose every listed step is done: %r" % got)
        mixed = [line for line in got if "stepped-mixed" in line and "done" in line]
        self.assertEqual(mixed, [], "an entry with a step still open was flagged as done: %r" % mixed)

    def test_a_single_step_keeps_its_one_line(self):
        repo = self.store_with("single-step", {"solo": fixture.entry("solo", step="step-one")},
                               steps=step_file("step-one", "done"))
        got = ruled_store.check_store(repo)
        self.assertTrue(any("step step-one is done but entry solo is still open" in line for line in got),
                        "control: a single done step was not flagged: %r" % got)

    def test_an_entry_landed_on_main_whose_step_is_done_is_quiet(self):
        # The entry's text is on origin/main, so open_entries takes it as closed by lands_in. check reads it as main
        # does: no problem. A "step is done but entry is still open" line here would tell triage to close a ruling
        # that main has already closed.
        repo = self.make_repo("landed-done", store={
            **fixture.ruling_files({"landed": fixture.entry(
                "landed", step="step-one", lands_in={"path": "docs/rules.md", "contains": RULING_LAND})}),
            **step_file("step-one", "done"),
        }, main={"docs/rules.md": RULING_LAND + "\n"})
        got = ruled_store.check_store(repo)
        self.assertEqual(got, [], "check flagged an entry already on main, whose step is done: %r" % got)

    def test_an_unparseable_store_file_is_flagged_and_skipped(self):
        repo = self.store_with("broken-file", {"ok": fixture.entry("ok"), "broken": "{not json"})
        self.assertEqual([e["id"] for e in ruled_store.ruled_entries(repo)], ["ok"],
                         "control: the valid entry did not read, or the broken file was not skipped")
        got = ruled_store.check_store(repo)
        self.assertTrue(any("broken.json" in line and "is not valid JSON" in line for line in got),
                        "check_store did not flag the unparseable store file: %r" % got)

    def test_a_guard_ref_with_no_rule_id_is_flagged(self):
        repo = self.store_with("no-rule-id", {"non-kebab": fixture.entry("non-kebab", supersedes=[
            {"kind": "guard-rule", "ref": "settings.json:271,376: keep the timeouts"}])})
        got = ruled_store.check_store(repo)
        self.assertTrue(any("entry non-kebab: guard-rule ref names no rule id" in line for line in got),
                        "check_store did not flag a guard-rule ref with no rule id: %r" % got)

    def test_check_cli_refuses_an_open_entry_on_a_done_step(self):
        repo = self.store_with("cli-step", {"stepped": fixture.entry("stepped", step="ruled-store-one-home")},
                               steps=step_file("ruled-store-one-home", "done"))
        proc = subprocess.run([sys.executable, MODULE, "check", repo], capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 1, "check exited %d on an open entry whose step is done, want 1: %s"
                         % (proc.returncode, proc.stderr))
        self.assertIn("step ruled-store-one-home is done but entry stepped is still open", proc.stdout + proc.stderr,
                      "check did not name the open entry on a done step")

    def check_ref(self, name, targets, ref, rid="chk", at=AFTER_CUTOFF):
        """check_store of `targets` plus one checking entry `rid`, dated `at`, whose only supersedes is `ref`."""
        entries = dict(targets)
        entries[rid] = checking_entry(rid, ref, at)
        return ruled_store.check_store(self.store_with(name, entries, when=AFTER_CUTOFF))

    def assertOneRulingProblem(self, got, rid, cause):
        """Exactly one problem line names `rid` and the word ruling, and that line names `cause`."""
        lines = [line for line in got if names(line, rid) and names(line, "ruling")]
        self.assertEqual(len(lines), 1, "want one ruling problem for %s, got %r" % (rid, got))
        self.assertIn(cause, lines[0], "the ruling problem for %s names the wrong cause: %r" % (rid, lines[0]))

    def test_an_exact_ruling_id_with_trailing_prose_passes(self):
        targets = {"own-820-c": target_entry("own-820-c", at=AT)}
        got = self.check_ref("exact", targets, "own-820-c keeps the store to one place")
        self.assertEqual(got, [], "an exact ruling id with prose after it was flagged: %r" % got)

    def test_a_near_miss_ruling_id_is_flagged(self):
        targets = {"own-820-c": target_entry("own-820-c", at=AT)}
        self.assertEqual(self.check_ref("near-miss-ok", targets, "own-820-c keeps the store to one place"), [],
                         "control: the exact id did not pass")
        got = self.check_ref("near-miss", targets, "own-802-c keeps the store to one place")
        self.assertOneRulingProblem(got, "chk", CAUSE_NO_RULING)

    def test_a_prefix_of_a_ruling_id_is_flagged(self):
        targets = {"own-820-c-five-repos": target_entry("own-820-c-five-repos", at=AT)}
        self.assertEqual(self.check_ref("prefix-ok", targets, "own-820-c-five-repos keeps the store to one place"), [],
                         "control: the full id did not pass")
        got = self.check_ref("prefix", targets, "own-820-c keeps the store to one place")
        self.assertOneRulingProblem(got, "chk", CAUSE_NO_RULING)

    def test_a_ruling_id_not_in_the_store_is_flagged(self):
        targets = {"own-820-c": target_entry("own-820-c", at=AT)}
        self.assertEqual(self.check_ref("absent-ok", targets, "own-820-c keeps the store to one place"), [],
                         "control: the stored id did not pass")
        got = self.check_ref("absent", targets, "own-999-z keeps the store to one place")
        self.assertOneRulingProblem(got, "chk", CAUSE_NO_RULING)

    def test_a_ruling_ref_naming_its_own_entry_is_flagged(self):
        targets = {"own-820-c": target_entry("own-820-c", at=AT)}
        self.assertEqual(self.check_ref("self-ok", targets, "own-820-c keeps the store to one place", rid="own-901-a"),
                         [], "control: a ref to an earlier ruling did not pass")
        got = self.check_ref("self", targets, "own-901-a keeps the store to one place", rid="own-901-a")
        self.assertOneRulingProblem(got, "own-901-a", CAUSE_NOT_EARLIER)

    def test_a_ruling_ref_naming_a_later_ruling_is_flagged(self):
        targets = {"own-820-c": target_entry("own-820-c", at=AT),
                   "own-911-b": target_entry("own-911-b", at=TARGET_LATER)}
        self.assertEqual(self.check_ref("later-ok", targets, "own-820-c keeps the store to one place"), [],
                         "control: a ref to an earlier ruling did not pass")
        got = self.check_ref("later", targets, "own-911-b keeps the store to one place")
        self.assertOneRulingProblem(got, "chk", CAUSE_NOT_EARLIER)

    def test_a_ruling_ref_naming_a_ruling_at_the_same_instant_is_flagged(self):
        targets = {"own-820-c": target_entry("own-820-c", at=AT),
                   "own-921-b": target_entry("own-921-b", at=AFTER_CUTOFF)}
        self.assertEqual(self.check_ref("same-ok", targets, "own-820-c keeps the store to one place"), [],
                         "control: a ref to an earlier ruling did not pass")
        got = self.check_ref("same", targets, "own-921-b keeps the store to one place")
        self.assertOneRulingProblem(got, "chk", CAUSE_NOT_EARLIER)

    def test_an_empty_ruling_ref_is_flagged(self):
        targets = {"own-820-c": target_entry("own-820-c", at=AT)}
        self.assertEqual(self.check_ref("empty-ok", targets, "own-820-c keeps the store to one place"), [],
                         "control: a valid ref did not pass")
        got = self.check_ref("empty", targets, "")
        self.assertOneRulingProblem(got, "chk", CAUSE_BAD_REF)

    def test_a_ruling_ref_that_is_not_a_string_is_flagged(self):
        targets = {"own-820-c": target_entry("own-820-c", at=AT)}
        self.assertEqual(self.check_ref("string-ok", targets, "own-820-c keeps the store to one place"), [],
                         "control: a valid ref did not pass")
        for index, ref in enumerate((None, 42)):
            with self.subTest(ref=ref):
                got = self.check_ref("not-a-string-%d" % index, targets, ref)
                self.assertOneRulingProblem(got, "chk", CAUSE_BAD_REF)

    def test_a_file_last_committed_before_the_cutoff_is_not_checked(self):
        repo = self.store_with("before", {"chk": checking_entry("chk", "Rule-one keeps the apps.", at=AT)},
                               when=EARLIER)
        self.assertEqual(ids(ruled_store.ruled_entries(repo)), ["chk"], "control: the entry did not read")
        self.assertEqual(ruled_store.check_store(repo), [],
                         "a file last committed before the cutoff was checked for its ruling ref")

    def test_an_entry_dated_after_the_cutoff_but_committed_before_it_is_not_checked(self):
        repo = self.store_with("late-at", {
            "chk": checking_entry("chk", "Rule-one keeps the apps.", at=AFTER_CUTOFF)}, when=EARLIER)
        self.assertEqual(ids(ruled_store.ruled_entries(repo)), ["chk"], "control: the entry did not read")
        self.assertEqual(ruled_store.check_store(repo), [],
                         "an entry committed before the cutoff was checked because its at is after it")

    def test_the_commit_cutoff_is_compared_as_an_instant_not_as_text(self):
        # 12:00 UTC is 06:00 CST, before the cutoff, though its text sorts after the cutoff's 11:33.
        repo = self.store_with("utc-before", {
            "chk": checking_entry("chk", "Rule-one keeps the apps.", at=AFTER_CUTOFF)},
            when="2026-11-15T12:00:00+00:00")
        self.assertEqual(ids(ruled_store.ruled_entries(repo)), ["chk"], "control: the entry did not read")
        self.assertEqual(ruled_store.check_store(repo), [],
                         "a file committed before the cutoff by instant was checked: text order was used")

    def test_a_target_is_compared_as_an_instant_not_as_text(self):
        # 12:00 -05:00 is 11:00 CST, earlier than the checking entry's 11:50 CST, though its text sorts after it.
        targets = {"own-820-c": target_entry("own-820-c", at=AT),
                   "own-911-b": target_entry("own-911-b", at="2026-11-15T12:00:00-05:00")}
        got = self.check_ref("target-instant", targets, "own-911-b keeps the store to one place",
                             at="2026-11-15T11:50:00-06:00")
        self.assertEqual(got, [], "an earlier ruling by instant was flagged as not earlier: %r" % got)

    def test_a_commit_at_the_cutoff_is_checked_and_one_second_before_is_not(self):
        repo = self.store_history("cutoff", [
            (BEFORE_CUTOFF, {"chk-before": checking_entry("chk-before", "Rule-one keeps the apps.")}),
            (RULING_CUTOFF, {"chk-at": checking_entry("chk-at", "Rule-two keeps the store.")}),
        ])
        self.assertEqual(sorted(ids(ruled_store.ruled_entries(repo))), ["chk-at", "chk-before"],
                         "control: the two entries did not read")
        got = ruled_store.check_store(repo)
        self.assertEqual([line for line in got if names(line, "chk-before") and names(line, "ruling")], [],
                         "a file last committed one second before the cutoff was checked: %r" % got)
        self.assertOneRulingProblem(got, "chk-at", CAUSE_NO_RULING)

    def test_a_supersedes_none_entry_after_the_cutoff_passes(self):
        repo = self.store_with("none-after", {"chk": fixture.entry(
            "chk", at=AFTER_CUTOFF, supersedes=None, supersedes_none="new question, supersedes nothing")},
            when=AFTER_CUTOFF)
        self.assertEqual(ids(ruled_store.ruled_entries(repo)), ["chk"], "control: the entry did not read")
        self.assertEqual(ruled_store.check_store(repo), [], "a supersedes_none entry after the cutoff was flagged")

    def test_a_store_of_many_rulings_flags_only_the_bad_ref(self):
        entries = {}
        for number in range(25):
            entries["own-%03d" % number] = target_entry("own-%03d" % number, at=AT)
            entries["chk-%03d" % number] = checking_entry(
                "chk-%03d" % number, "own-%03d keeps the store to one place" % number,
                at="2026-11-15T12:%02d:00-06:00" % number)
        entries["chk-bad"] = checking_entry("chk-bad", "own-999-z keeps the store to one place",
                                            at="2026-11-15T12:30:00-06:00")
        repo = self.store_with("many", entries, when=AFTER_CUTOFF)
        self.assertEqual(len(ruled_store.ruled_entries(repo)), 51, "control: the store did not read whole")
        got = ruled_store.check_store(repo)
        self.assertEqual(len([line for line in got if names(line, "ruling")]), 1,
                         "want one ruling problem in 51 entries: %r" % got)
        self.assertOneRulingProblem(got, "chk-bad", CAUSE_NO_RULING)

    def test_a_file_re_committed_after_the_cutoff_is_checked(self):
        # The entry's at is before the cutoff, so only its commit date puts its file in scope.
        def entries(text, ref):
            return {"own-820-c": target_entry("own-820-c", at=EARLIER),
                    "chk": fixture.entry("chk", at=AT, ruling=text, supersedes=[{"kind": "ruling", "ref": ref}])}

        good = self.store_history("re-commit-ok", [
            (EARLIER, entries("first text", "Rule-one keeps the apps.")),
            (AFTER_CUTOFF, entries("revised text", "own-820-c keeps the store to one place")),
        ])
        self.assertEqual(ruled_store.check_store(good), [],
                         "control: a valid ref in the re-committed file did not pass")
        repo = self.store_history("re-commit", [
            (EARLIER, entries("first text", "Rule-one keeps the apps.")),
            (AFTER_CUTOFF, entries("revised text", "Rule-one keeps the apps.")),
        ])
        self.assertOneRulingProblem(ruled_store.check_store(repo), "chk", CAUSE_NO_RULING)

    def test_a_file_added_after_the_cutoff_is_checked(self):
        # The entry's at is before the cutoff, so only the commit that adds its file puts it in scope.
        target = {"own-820-c": target_entry("own-820-c", at=EARLIER)}
        good = self.store_history("added-ok", [
            (EARLIER, target),
            (AFTER_CUTOFF, dict(target, chk=checking_entry("chk", "own-820-c keeps the store to one place", at=AT))),
        ])
        self.assertEqual(ruled_store.check_store(good), [], "control: a valid ref in the added file did not pass")
        repo = self.store_history("added", [
            (EARLIER, target),
            (AFTER_CUTOFF, dict(target, chk=checking_entry("chk", "Rule-one keeps the apps.", at=AT))),
        ])
        self.assertOneRulingProblem(ruled_store.check_store(repo), "chk", CAUSE_NO_RULING)


class CostAndCliTests(RepoCase):
    def test_reading_the_store_starts_one_ls_tree_and_one_cat_file(self):
        repo = self.make_repo("cost", store=fixture.ruling_files(
            {"r%d" % number: fixture.entry("r%d" % number) for number in range(6)}))
        trace = os.path.join(self.root, "git-trace.log")
        with mock.patch.dict(os.environ, {"GIT_TRACE": trace}):
            entries = ruled_store.ruled_entries(repo)
        self.assertEqual(len(entries), 6, "control: the six entries did not all read")
        with open(trace, encoding="utf-8") as handle:
            starts = [line.split("built-in: git ", 1)[1].strip() for line in handle if "built-in: git " in line]
        self.assertEqual(len(starts), 2, "git starts for one read: %r" % starts)
        self.assertTrue(any("ls-tree" in start for start in starts), "no ls-tree start: %r" % starts)
        self.assertTrue(any("cat-file --batch" in start for start in starts), "no cat-file --batch start: %r" % starts)

    def test_session_line_flag_prints_the_session_lines(self):
        repo = self.make_repo("flag", store=fixture.ruling_files({"r1": fixture.entry("r1")}))
        proc = subprocess.run([sys.executable, MODULE, "--session-line", repo], capture_output=True, text=True,
                              timeout=60)
        self.assertEqual(proc.returncode, 0, "--session-line exited %d: %s" % (proc.returncode, proc.stderr))
        self.assertTrue(proc.stdout.strip(), "control: --session-line printed nothing")
        self.assertEqual(proc.stdout.splitlines(), ruled_store.session_lines(repo),
                         "--session-line did not print session_lines")

    def test_list_prints_every_open_entry_in_full(self):
        long_ruling = "Owner: " + "word " * 30 + "END-MARK."
        repo = self.make_repo("list", store=fixture.ruling_files({
            "open-a": fixture.entry("open-a"),
            "open-b": fixture.entry("open-b", ruling=long_ruling),
            "closed-old": fixture.entry("closed-old", status="closed"),
        }))
        proc = subprocess.run([sys.executable, MODULE, "list", repo], capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, "list exited %d: %s" % (proc.returncode, proc.stderr))
        self.assertIn("open-a", proc.stdout, "list did not print the open entry open-a")
        self.assertIn("open-b", proc.stdout, "list did not print the open entry open-b")
        self.assertIn(long_ruling, proc.stdout, "list cut or dropped the long ruling")
        self.assertNotIn("closed-old", proc.stdout, "list printed a closed entry")

    def test_check_exits_one_on_a_problem_and_zero_when_clean(self):
        clean = self.make_repo("clean", store=fixture.ruling_files({"ok": fixture.entry("ok")}))
        broken = self.make_repo("broken", store=fixture.ruling_files({
            "ok": fixture.entry("ok"),
            "migrated": fixture.entry("migrated", supersedes=None),
        }))
        passed = subprocess.run([sys.executable, MODULE, "check", clean], capture_output=True, text=True, timeout=60)
        self.assertEqual(passed.returncode, 0, "check on a clean store exited %d: %s"
                         % (passed.returncode, passed.stderr))
        failed = subprocess.run([sys.executable, MODULE, "check", broken], capture_output=True, text=True, timeout=60)
        self.assertEqual(failed.returncode, 1, "check on a store with a migrated entry exited %d, want 1"
                         % failed.returncode)
        self.assertIn("migrated", failed.stdout + failed.stderr, "check did not name the entry it refused")

    def assertUnknown(self, proc):
        """check exited 3 and printed a line that starts with unknown: the store could not be read, not clean."""
        text = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 3, "check on an unreadable store exited %d, want 3: %s"
                         % (proc.returncode, text))
        self.assertTrue(any(line.startswith("unknown") for line in text.splitlines()),
                        "check on an unreadable store printed no line that starts with unknown: %r" % text)

    def test_check_exits_three_and_says_unknown_when_git_cannot_start(self):
        repo = self.make_repo("no-git", store=fixture.ruling_files({"ok": fixture.entry("ok")}))
        empty_path = os.path.join(self.root, "empty-path")
        os.makedirs(empty_path)
        self.assertEqual(ids(ruled_store.ruled_entries(repo)), ["ok"], "control: the store does not read with git")
        self.assertIsNone(shutil.which("git", path=empty_path), "scope: git is still found on the empty PATH")
        with mock.patch.dict(os.environ, {"PATH": empty_path}):
            self.assertEqual(ruled_store.read_store(repo)[1], "unreadable",
                             "git that cannot start did not read as unreadable")
        proc = subprocess.run([sys.executable, MODULE, "check", repo], capture_output=True, text=True, timeout=60,
                              env=dict(os.environ, PATH=empty_path))
        self.assertUnknown(proc)
        args = ["rev-parse", "--verify", "-q", "HEAD"]
        with stand_in.silent_child(ruled_store._nowindow, lambda argv: "rev-parse" in argv) as reached:
            read = ruled_store._git(repo, args)
        self.assertTrue(reached, "scope: no `git rev-parse` start was picked")
        self.assertEqual(read, (None, b""), "a silent git read was waited out, not stopped on a hang")

    def test_check_exits_three_and_says_unknown_when_a_ruling_blob_is_lost(self):
        repo = self.make_repo("lost-blob", store=fixture.ruling_files({"ok": fixture.entry("ok")}))
        blob = fixture.git(repo, "rev-parse", "%s:%s/ok.json" % (fixture.STORE_REF, RULINGS_DIR))
        loose = os.path.join(repo, ".git", "objects", blob[:2], blob[2:])
        self.assertTrue(os.path.isfile(loose), "scope: the ruling blob is not a loose object that can be removed")
        self.assertEqual(ids(ruled_store.ruled_entries(repo)), ["ok"],
                         "control: the store does not read before the loss")
        remove_loose_object(loose)
        self.assertEqual(ruled_store.read_store(repo)[1], "unreadable", "a lost ruling blob did not read as unreadable")
        self.assertUnknown(subprocess.run([sys.executable, MODULE, "check", repo], capture_output=True, text=True,
                                          timeout=60))

    def test_check_exits_three_and_says_unknown_when_the_store_log_cannot_be_read(self):
        repo = self.store_history("lost-history", [
            (EARLIER, {"own-820-c": target_entry("own-820-c", at=AT)}),
            (AFTER_CUTOFF, {"own-820-c": target_entry("own-820-c", at=AT),
                            "chk": checking_entry("chk", "own-820-c keeps the store to one place")}),
        ])
        self.assertEqual(ruled_store.check_store(repo), [], "control: the intact history did not check clean")
        parent = fixture.git(repo, "rev-parse", "%s~1" % fixture.STORE_REF)
        loose = os.path.join(repo, ".git", "objects", parent[:2], parent[2:])
        self.assertTrue(os.path.isfile(loose), "scope: the parent commit is not a loose object that can be removed")
        remove_loose_object(loose)
        self.assertEqual(ruled_store.read_store(repo)[1], "ok", "scope: the store listing no longer reads")
        proc = subprocess.run([sys.executable, MODULE, "check", repo], capture_output=True, text=True, timeout=60)
        self.assertUnknown(proc)

    def run_check(self, repo):
        return subprocess.run([sys.executable, MODULE, "check", repo], capture_output=True, text=True, timeout=60)

    def assertFlaggedRef(self, proc, rid):
        """check exited 1 and printed one problem line that names `rid`, the word ruling, and the no-ruling cause."""
        text = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, "check exited %d, want 1: %s" % (proc.returncode, text))
        lines = [line for line in text.splitlines() if names(line, rid) and names(line, "ruling")]
        self.assertEqual(len(lines), 1, "want one ruling problem for %s, got %r" % (rid, text))
        self.assertIn(CAUSE_NO_RULING, lines[0], "the ruling problem for %s names the wrong cause: %r"
                      % (rid, lines[0]))

    def test_check_exits_three_and_says_unknown_when_a_rulings_tree_cannot_be_read(self):
        repo = self.make_repo("lost-tree", store=fixture.ruling_files({"ok": fixture.entry("ok")}))
        self.assertEqual(self.run_check(repo).returncode, 0, "control: the intact store did not check clean")
        tree = fixture.git(repo, "rev-parse", "%s:%s" % (fixture.STORE_REF, RULINGS_DIR))
        loose = os.path.join(repo, ".git", "objects", tree[:2], tree[2:])
        self.assertTrue(os.path.isfile(loose), "scope: the rulings tree is not a loose object that can be removed")
        remove_loose_object(loose)
        listing = _nowindow.run([VCS, "-C", repo, "ls-tree", "-z", "--name-only", fixture.STORE_REF, RULINGS_DIR + "/"],
                                capture_output=True, env=ENV, timeout=60)
        self.assertNotEqual(listing.returncode, 0, "scope: the listing still reads with the rulings tree gone")
        self.assertUnknown(self.run_check(repo))

    def test_check_exits_zero_when_the_store_has_no_rulings_folder(self):
        repo = self.make_repo("no-folder", store={"roadmap/README.md": "No rulings yet.\n"})
        self.assertEqual(ruled_store.read_store(repo)[1], "absent",
                         "scope: a store with no rulings folder did not read as absent")
        proc = self.run_check(repo)
        self.assertEqual(proc.returncode, 0, "check on a store with no rulings folder exited %d: %s"
                         % (proc.returncode, proc.stderr))
        self.assertFalse(any(line.startswith("unknown") for line in (proc.stdout + proc.stderr).splitlines()),
                         "check on a store with no rulings folder printed an unknown line")

    def test_a_file_added_then_a_back_dated_commit_on_top_is_still_checked(self):
        def store(name, ref):
            return self.store_history(name, [
                (AFTER_CUTOFF, {"chk": checking_entry("chk", ref, at=AT)}),
                (BACK_DATED_TIP, {"own-820-c": target_entry("own-820-c", at=EARLIER)}),
            ])

        self.assertEqual(self.run_check(store("back-dated-ok", "own-820-c keeps the store to one place")).returncode, 0,
                         "control: a valid ref on the back-dated history did not check clean")
        self.assertFlaggedRef(self.run_check(store("back-dated", "Rule-one keeps the apps.")), "chk")

    def test_a_branch_commit_dated_before_the_cutoff_is_checked_when_merged_after_it(self):
        def store(name, ref):
            repo = self.make_repo(name)
            own = {"own-820-c": target_entry("own-820-c", at=EARLIER)}
            other = {"other": target_entry("other", at=EARLIER)}
            chk = {"chk": checking_entry("chk", ref, at=AT)}
            base = fixture.point_ref(repo, fixture.STORE_REF, fixture.ruling_files(own), self.root, when=EARLIER)
            tip = fixture.point_ref(repo, fixture.STORE_REF, fixture.ruling_files({**own, **other}), self.root,
                                    parents=(base,), when=BACK_DATED_TIP)
            side = fixture.point_ref(repo, "refs/heads/side", fixture.ruling_files({**own, **chk}), self.root,
                                     parents=(base,), when=BRANCH_COMMIT)
            fixture.point_ref(repo, fixture.STORE_REF, fixture.ruling_files({**own, **other, **chk}), self.root,
                              parents=(tip, side), when=MERGED_AT)
            return repo

        self.assertEqual(self.run_check(store("merged-ok", "own-820-c keeps the store to one place")).returncode, 0,
                         "control: a valid ref on the merged history did not check clean")
        self.assertFlaggedRef(self.run_check(store("merged", "Rule-one keeps the apps.")), "chk")

    def test_a_file_last_committed_before_the_cutoff_in_a_full_history_is_skipped(self):
        repo = self.store_history("old-full", [
            (EARLIER, {"own-820-c": target_entry("own-820-c", at=EARLIER),
                       "chk": checking_entry("chk", "Rule-one keeps the apps.", at=AT)}),
            (AFTER_CUTOFF, {"own-820-c": target_entry("own-820-c", at=EARLIER),
                            "other": target_entry("other", at=EARLIER)}),
        ])
        self.assertEqual(fixture.git(repo, "rev-parse", "--is-shallow-repository"), "false",
                         "scope: the history is shallow")
        proc = self.run_check(repo)
        self.assertEqual(proc.returncode, 0, "an old file in a full history was not skipped: %s"
                         % (proc.stdout + proc.stderr))

    def test_check_exits_three_and_says_unknown_on_a_shallow_store(self):
        repo = self.store_history("shallow", [
            (EARLIER, {"own-820-c": target_entry("own-820-c", at=EARLIER),
                       "chk": checking_entry("chk", "Rule-one keeps the apps.", at=AT)}),
            (AFTER_CUTOFF, {"own-820-c": target_entry("own-820-c", at=EARLIER),
                            "other": target_entry("other", at=EARLIER)}),
        ])
        self.assertEqual(self.run_check(repo).returncode, 0, "control: the full history did not check clean")
        self.assertEqual(fixture.git(repo, "rev-parse", "--is-shallow-repository"), "false",
                         "control: the history reads as shallow before the marker")
        tip = fixture.git(repo, "rev-parse", fixture.STORE_REF)
        with open(os.path.join(repo, ".git", "shallow"), "w", encoding="utf-8") as handle:
            handle.write(tip + "\n")
        self.assertEqual(fixture.git(repo, "rev-parse", "--is-shallow-repository"), "true",
                         "scope: the repo did not read as shallow")
        self.assertUnknown(self.run_check(repo))

    def test_check_exits_three_when_the_store_tip_commit_cannot_be_read(self):
        repo = self.make_repo("lost-tip", store=fixture.ruling_files({"ok": fixture.entry("ok")}))
        self.assertEqual(self.run_check(repo).returncode, 0, "control: the intact store did not check clean")
        tip = fixture.git(repo, "rev-parse", fixture.STORE_REF)
        loose = os.path.join(repo, ".git", "objects", tip[:2], tip[2:])
        self.assertTrue(os.path.isfile(loose), "scope: the tip commit is not a loose object that can be removed")
        remove_loose_object(loose)
        self.assertEqual(fixture.git(repo, "rev-parse", fixture.STORE_REF), tip, "scope: the ref no longer resolves")
        listing = _nowindow.run([VCS, "-C", repo, "ls-tree", "-z", "--name-only", fixture.STORE_REF,
                                 RULINGS_DIR + "/"], capture_output=True, env=ENV, timeout=60)
        self.assertNotEqual(listing.returncode, 0, "scope: the listing still reads with the tip commit gone")
        self.assertUnknown(self.run_check(repo))

    def test_check_exits_three_when_one_blob_of_three_cannot_be_read(self):
        repo = self.make_repo("lost-blob-three", store=fixture.ruling_files({
            "r1": target_entry("r1", at=EARLIER),
            "r2": target_entry("r2", at=EARLIER),
            "r3": checking_entry("r3", "Rule-one keeps the apps.", at=AT),
        }), when=AFTER_CUTOFF)
        self.assertFlaggedRef(self.run_check(repo), "r3")
        blob = fixture.git(repo, "rev-parse", "%s:%s/r3.json" % (fixture.STORE_REF, RULINGS_DIR))
        loose = os.path.join(repo, ".git", "objects", blob[:2], blob[2:])
        self.assertTrue(os.path.isfile(loose), "scope: the r3 blob is not a loose object that can be removed")
        remove_loose_object(loose)
        found = _nowindow.run([VCS, "-C", repo, "cat-file", "-e", blob], capture_output=True, env=ENV, timeout=60)
        self.assertNotEqual(found.returncode, 0, "scope: the r3 blob still reads")
        self.assertUnknown(self.run_check(repo))

    def test_a_merge_checks_only_the_file_it_adds_to_the_main_line(self):
        def store(name, s1_ref):
            repo = self.make_repo(name)
            r1 = {"r1": target_entry("r1", at=EARLIER)}
            o1 = {"o1": fixture.entry("o1", at=AT, ruling="Owner: an old free-text ruling.",
                                      supersedes=[{"kind": "ruling", "ref": "Rule-one keeps the apps."}])}
            s1 = {"s1": checking_entry("s1", s1_ref, at=NOV16_AT)}
            base = fixture.point_ref(repo, fixture.STORE_REF, fixture.ruling_files(r1), self.root, when=EARLIER)
            main = fixture.point_ref(repo, fixture.STORE_REF, fixture.ruling_files({**r1, **o1}), self.root,
                                     parents=(base,), when=MAIN_LINE_O1)
            side = fixture.point_ref(repo, "refs/heads/side", fixture.ruling_files({**r1, **s1}), self.root,
                                     parents=(base,), when=SIDE_S1)
            fixture.point_ref(repo, fixture.STORE_REF, fixture.ruling_files({**r1, **o1, **s1}), self.root,
                              parents=(main, side), when=MERGE_NOV16)
            return repo

        ok = self.run_check(store("merge-ok", "r1 keeps the store to one place"))
        self.assertEqual(ok.returncode, 0, "the merged store did not check clean: %s" % (ok.stdout + ok.stderr))
        bad = self.run_check(store("merge-bad", "Rule-one keeps the apps."))
        self.assertFlaggedRef(bad, "s1")
        self.assertFalse(any(names(line, "o1") and names(line, "ruling")
                             for line in (bad.stdout + bad.stderr).splitlines()),
                         "the merge flagged o1, whose last change on the main line is before the cutoff")

    def assertNoRulingLine(self, proc, rid, message):
        """No problem line names `rid` with the word ruling."""
        flagged = [line for line in (proc.stdout + proc.stderr).splitlines()
                   if names(line, rid) and names(line, "ruling")]
        self.assertEqual(flagged, [], message)

    def o1_text(self, **over):
        """The store file text of entry o1, which carries a free-prose ruling ref unless `over` changes it."""
        body = fixture.entry("o1", at=AT, supersedes=[{"kind": "ruling", "ref": "Rule-one keeps the apps."}])
        body.update(over)
        return fixture.ruling_files({"o1": body})["%s/o1.json" % RULINGS_DIR]

    def rename_history(self, name, old_text, new_text):
        """A store that keeps r1, has o1 at o1.json before the cutoff, then has the file at o2.json after it, with
        new_text. Returns (repo, before, after): the commit shas before and after the rename."""
        repo = self.make_repo(name)
        keep = fixture.ruling_files({"r1": target_entry("r1", at=EARLIER)})
        before = fixture.point_ref(repo, fixture.STORE_REF, {**keep, "%s/o1.json" % RULINGS_DIR: old_text},
                                   self.root, when=EARLIER)
        after = fixture.point_ref(repo, fixture.STORE_REF, {**keep, "%s/o2.json" % RULINGS_DIR: new_text},
                                  self.root, parents=(before,), when=AFTER_CUTOFF)
        return repo, before, after

    def rename_status(self, repo, before, after):
        """The name-status lines of the diff between two store commits, with renames detected."""
        done = _nowindow.run([VCS, "-C", repo, "diff-tree", "-r", "-M", "--name-status", before, after],
                             capture_output=True, text=True, env=ENV, timeout=60)
        self.assertEqual(done.returncode, 0, "scope: the diff of the two store commits did not run")
        return done.stdout

    def test_a_pure_rename_after_the_cutoff_leaves_an_old_entry_unchecked(self):
        repo, before, after = self.rename_history("pure-rename", self.o1_text(), self.o1_text())
        self.assertIn("R100", self.rename_status(repo, before, after), "scope: the rename is not a pure rename")
        proc = self.run_check(repo)
        self.assertEqual(proc.returncode, 0, "a pure rename after the cutoff was checked: %s"
                         % (proc.stdout + proc.stderr))

    def test_a_rename_with_an_edit_after_the_cutoff_is_checked(self):
        edited = self.o1_text(ruling="Owner: edited after the cutoff.")
        repo, before, after = self.rename_history("rename-edit", self.o1_text(), edited)
        status = self.rename_status(repo, before, after)
        self.assertTrue(status.startswith("R") and "R100" not in status,
                        "scope: the edited rename is not a partial rename: %r" % status)
        good, _before, _after = self.rename_history("rename-edit-ok", self.o1_text(), self.o1_text(
            ruling="Owner: edited after the cutoff.", supersedes=[{"kind": "ruling", "ref": "r1 keeps the store"}]))
        self.assertEqual(self.run_check(good).returncode, 0, "control: a valid ref on the edited rename did not pass")
        self.assertFlaggedRef(self.run_check(repo), "o1")

    def test_a_new_entry_under_a_renamed_away_name_is_checked(self):
        def build(name, n1_ref):
            repo, _before, after = self.rename_history(name, self.o1_text(), self.o1_text())
            keep = fixture.ruling_files({"r1": target_entry("r1", at=EARLIER)})
            new = fixture.ruling_files({"n1": fixture.entry("n1", at=AT, supersedes=[{"kind": "ruling",
                                                                                       "ref": n1_ref}])})
            new_text = new["%s/n1.json" % RULINGS_DIR]
            fixture.point_ref(repo, fixture.STORE_REF, {**keep, "%s/o2.json" % RULINGS_DIR: self.o1_text(),
                                                        "%s/o1.json" % RULINGS_DIR: new_text},
                              self.root, parents=(after,), when=TARGET_LATER)
            return repo

        ok = self.run_check(build("new-under-old-name-ok", "r1 keeps the store to one place"))
        self.assertNoRulingLine(ok, "o1", "the renamed entry o1 was flagged")
        self.assertEqual(ok.returncode, 0, "control: the valid new entry did not check clean: %s"
                         % (ok.stdout + ok.stderr))
        bad = self.run_check(build("new-under-old-name", "Rule-two keeps the store."))
        self.assertFlaggedRef(bad, "n1")
        self.assertNoRulingLine(bad, "o1", "the renamed entry o1 was flagged")

    def test_a_deleted_entry_file_after_the_cutoff_is_not_read(self):
        keep = fixture.ruling_files({"r1": target_entry("r1", at=EARLIER)})
        control = self.make_repo("deleted-before", store={**keep, "%s/o1.json" % RULINGS_DIR: self.o1_text()},
                                 when=EARLIER)
        self.assertEqual(self.run_check(control).returncode, 0, "control: the store before the delete did not pass")
        repo = self.make_repo("deleted")
        before = fixture.point_ref(repo, fixture.STORE_REF, {**keep, "%s/o1.json" % RULINGS_DIR: self.o1_text()},
                                   self.root, when=EARLIER)
        fixture.point_ref(repo, fixture.STORE_REF, dict(keep), self.root, parents=(before,), when=AFTER_CUTOFF)
        proc = self.run_check(repo)
        self.assertEqual(proc.returncode, 0, "a deleted entry file was read: %s" % (proc.stdout + proc.stderr))
        self.assertEqual(proc.stdout + proc.stderr, "", "a deleted entry file raised output")

    def ruling_text(self, rid, ref, **over):
        """The store file text of entry `rid`, dated AT, whose only supersedes is the ruling ref `ref`."""
        body = fixture.entry(rid, at=AT, supersedes=[{"kind": "ruling", "ref": ref}])
        body.update(over)
        return fixture.ruling_files({rid: body})["%s/%s.json" % (RULINGS_DIR, rid)]

    def path_history(self, name, steps):
        """A store that keeps r1, then one commit per (when, path, text) step, oldest first. Each commit's tree is r1
        plus that one file. Returns (repo, shas): the commit shas in order."""
        repo = self.make_repo(name)
        keep = fixture.ruling_files({"r1": target_entry("r1", at=EARLIER)})
        shas, parent = [], None
        for when, path, text in steps:
            tree = {**keep, path: text}
            parent = fixture.point_ref(repo, fixture.STORE_REF, tree, self.root,
                                       parents=(parent,) if parent else (), when=when)
            shas.append(parent)
        return repo, shas

    def test_a_pure_rename_after_the_cutoff_keeps_a_recent_entry_checked(self):
        def build(name, ref):
            return self.path_history(name, [
                (AFTER_CUTOFF, "%s/n1.json" % RULINGS_DIR, self.ruling_text("n1", ref)),
                (RENAMED_1230, "%s/n2.json" % RULINGS_DIR, self.ruling_text("n1", ref)),
            ])

        good, _shas = build("recent-rename-ok", "r1 keeps the store to one place")
        self.assertEqual(self.run_check(good).returncode, 0, "control: a valid ref on the renamed entry did not pass")
        repo, shas = build("recent-rename", "zzz bad")
        self.assertIn("R100", self.rename_status(repo, shas[0], shas[1]), "scope: the move is not a pure rename")
        self.assertFlaggedRef(self.run_check(repo), "n1")

    def test_a_chain_of_pure_renames_after_the_cutoff_keeps_a_recent_entry_checked(self):
        def build(name, ref):
            return self.path_history(name, [
                (AFTER_CUTOFF, "%s/n1.json" % RULINGS_DIR, self.ruling_text("n1", ref)),
                (RENAMED_1230, "%s/n2.json" % RULINGS_DIR, self.ruling_text("n1", ref)),
                (TARGET_LATER, "%s/n3.json" % RULINGS_DIR, self.ruling_text("n1", ref)),
            ])

        good, _shas = build("chain-rename-ok", "r1 keeps the store to one place")
        self.assertEqual(self.run_check(good).returncode, 0, "control: a valid ref on the renamed chain did not pass")
        repo, shas = build("chain-rename", "zzz bad")
        self.assertIn("R100", self.rename_status(repo, shas[1], shas[2]), "scope: the second move is not a pure rename")
        self.assertFlaggedRef(self.run_check(repo), "n1")

    def test_a_chain_of_pure_renames_of_an_old_entry_after_the_cutoff_stays_unchecked(self):
        repo, shas = self.path_history("old-chain", [
            (EARLIER, "%s/o1.json" % RULINGS_DIR, self.ruling_text("o1", "Rule-one keeps the apps.")),
            (AFTER_CUTOFF, "%s/o2.json" % RULINGS_DIR, self.ruling_text("o1", "Rule-one keeps the apps.")),
            (RENAMED_1230, "%s/o3.json" % RULINGS_DIR, self.ruling_text("o1", "Rule-one keeps the apps.")),
        ])
        self.assertIn("R100", self.rename_status(repo, shas[0], shas[1]), "scope: the first move is not a pure rename")
        self.assertIn("R100", self.rename_status(repo, shas[1], shas[2]), "scope: the second move is not a pure rename")
        proc = self.run_check(repo)
        self.assertEqual(proc.returncode, 0, "an old entry renamed twice after the cutoff was checked: %s"
                         % (proc.stdout + proc.stderr))

    def test_check_on_an_absent_store_exits_zero_and_is_not_unknown(self):
        repo = self.make_repo("absent", main={"README.md": "main\n"})
        self.assertEqual(ruled_store.read_store(repo)[1], "absent",
                         "scope: a repo with no store did not read as absent")
        proc = subprocess.run([sys.executable, MODULE, "check", repo], capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, "check on an absent store exited %d: %s" % (proc.returncode, proc.stderr))
        self.assertFalse(any(line.startswith("unknown") for line in (proc.stdout + proc.stderr).splitlines()),
                         "check on an absent store printed an unknown line: %r" % proc.stdout)


class ReadStoreAtCommitTests(RepoCase):
    """read_store_at_commit's fetch: none when the repo holds the recorded commit, and at most one per process when it
    does not. Each fetch is counted at the git start: the stub records each argv that holds "fetch", refuses it without
    running it (no origin is touched), and passes every other start to the real run. _fetched is reset in each case."""

    MISSING = ("1" * 40, "2" * 40)  # two commits that nothing in a repo holds, so each read takes the missing path

    def fetch_stub(self):
        """(fetches, stub): stub stands in for ruled_store._nowindow.run; fetches lists the argv of each fetch it sees."""
        return git_start_stub(lambda argv: "fetch" in argv,
                              lambda argv: subprocess.CompletedProcess(argv, 1, stdout=b"", stderr=b"stub: fetch refused\n"))

    def test_a_commit_the_repo_holds_starts_no_fetch(self):
        repo = self.make_repo("held", store=fixture.ruling_files({"o1": fixture.entry("o1")}))
        commit = ruled_store.store_commit(repo)
        self.assertEqual(ruled_store.store_commit(repo, commit), commit, "scope: the fixture repo does not hold its store commit")
        fetches, stub = self.fetch_stub()
        with mock.patch.object(ruled_store, "_fetched", False), mock.patch.object(ruled_store._nowindow, "run", new=stub):
            entries, state = ruled_store.read_store_at_commit(repo, commit)
        self.assertEqual(fetches, [], "a fetch ran for a commit the repo holds: %r" % fetches)
        self.assertEqual(state, "ok", "the store at a held commit did not read as ok: %r" % state)
        self.assertEqual(ids(entries), ["o1"], "the store at a held commit lost its ruling: %r" % ids(entries))

    def test_two_missing_commits_on_two_pages_start_at_most_one_fetch(self):
        repo = self.make_repo("missing")
        first, second = self.MISSING
        fetches, stub = self.fetch_stub()
        with mock.patch.object(ruled_store, "_fetched", False), mock.patch.object(ruled_store._nowindow, "run", new=stub):
            self.assertEqual(ruled_store.read_store_at_commit(repo, first), ([], "absent"),
                             "scope: a commit nothing holds did not read as absent")
            self.assertEqual(len(fetches), 1, "scope: the first missing commit started %d fetches, want 1: %r" % (len(fetches), fetches))
            self.assertEqual(ruled_store.read_store_at_commit(repo, second), ([], "absent"),
                             "scope: the second missing commit did not read as absent")
        self.assertLessEqual(len(fetches), 1, "two missing commits on two pages started %d fetches, want at most 1: %r"
                             % (len(fetches), fetches))


class SilentStoreFetch(RepoCase):
    def test_a_silent_store_fetch_is_stopped_as_a_hang_and_the_commit_reads_absent(self):
        repo = self.make_repo("silent")
        err = io.StringIO()
        with mock.patch.object(ruled_store, "_fetched", False), contextlib.redirect_stderr(err), \
                test_nowindow.silent_starts(ruled_store._nowindow, lambda argv: "fetch" in argv) as ends:
            answer = ruled_store.read_store_at_commit(repo, "1" * 40)
        test_nowindow.assert_stopped_as_hung(self, ends)
        self.assertEqual(answer, ([], "absent"), "a stopped fetch changed the read")
        self.assertIn("did not run", err.getvalue(), "a stopped fetch was not reported")


class FilesAtCommitStates(RepoCase):
    """files_at_commit's three states, which the reads of the concept pages depend on: an absent path is left out and the
    state is ok; a path whose blob is lost reads unreadable beside the paths that came back; a lost root tree reads
    unreadable. The concept cases in test_hook_catalog.py depend on these states, so a batched reader must keep them."""

    def commit_of(self, name, files):
        """(repo, commit): a fixture repo whose one commit holds `files`, pointed at by refs/heads/states."""
        repo = self.make_repo(name)
        return repo, fixture.point_ref(repo, "refs/heads/states", files, self.root)

    def drop_object(self, repo, sha):
        """Remove the loose object `sha`: git still names it, but cannot read it."""
        loose = os.path.join(repo, ".git", "objects", sha[:2], sha[2:])
        self.assertTrue(os.path.isfile(loose), "scope: %s is not a loose object, so this case cannot remove it" % sha)
        remove_loose_object(loose)
        done = _nowindow.run([VCS, "-C", repo, "cat-file", "-e", sha], capture_output=True, env=ENV, timeout=60)
        self.assertNotEqual(done.returncode, 0, "scope: %s is still readable after the removal" % sha)

    def test_an_absent_path_is_left_out_and_the_state_is_ok(self):
        repo, commit = self.commit_of("absent", {"docs/a.md": "# A\n"})
        found, state = ruled_store.files_at_commit(repo, commit, ["docs/a.md", "docs/absent.md"])
        self.assertEqual(state, "ok", "an absent path gave state %r, want ok" % state)
        self.assertEqual(found, {"docs/a.md": b"# A\n"}, "the absent path should be left out and the present one returned: %r" % found)

    def test_a_lost_blob_is_unreadable_and_the_readable_path_still_comes_back(self):
        repo, commit = self.commit_of("lost-blob", {"docs/a.md": "# A\n", "docs/b.md": "# B, the lost one\n"})
        self.drop_object(repo, fixture.git(repo, "rev-parse", "%s:docs/b.md" % commit))
        found, state = ruled_store.files_at_commit(repo, commit, ["docs/a.md", "docs/b.md"])
        self.assertEqual(state, "unreadable", "a lost blob gave state %r, want unreadable" % state)
        self.assertEqual(found.get("docs/a.md"), b"# A\n", "the readable path did not come back: %r" % found)

    def test_a_lost_root_tree_is_unreadable(self):
        repo, commit = self.commit_of("lost-tree", {"docs/a.md": "# A\n"})
        self.drop_object(repo, fixture.git(repo, "rev-parse", "%s^{tree}" % commit))
        found, state = ruled_store.files_at_commit(repo, commit, ["docs/a.md"])
        self.assertEqual(state, "unreadable", "a lost tree gave state %r, want unreadable" % state)


WINDOWS_COMMAND_LINE_LIMIT = 32767  # CreateProcess counts the terminating NUL, so a line of this many characters already fails
LONG_LIST = 1000  # its paths alone pass the limit, so one git start cannot carry them
SAME_SECOND = "2026-12-01T09:00:00-06:00"  # a parent and its child committed in one second: their committer dates tie


def listed_path(index):
    """The repo-relative path of listed record `index`, about forty characters. The fixture writes only a few of them."""
    return "docs/zz-synthetic/pad-record-%04d-list.md" % index


def at_windows_limit(argv):
    """True when the command line for `argv` is at or over the Windows limit."""
    return len(subprocess.list2cmdline(argv)) >= WINDOWS_COMMAND_LINE_LIMIT


def paths_at_the_limit(prefix):
    """Listed paths that make one command line of exactly the limit after `prefix` (an argv). The last path is
    lengthened by the characters that are left over."""
    paths, length = [], len(subprocess.list2cmdline(prefix))
    while length + 2 * (len(listed_path(len(paths))) + 1) <= WINDOWS_COMMAND_LINE_LIMIT:
        paths.append(listed_path(len(paths)))
        length += len(paths[-1]) + 1
    last = listed_path(len(paths))
    paths.append(last + "x" * (WINDOWS_COMMAND_LINE_LIMIT - length - 1 - len(last)))
    return paths


class LongPathListTests(RepoCase):
    """uncommitted_paths splits a long path list into batches, one git start each, and combines their answers.
    last_commit_touching sends its paths on stdin, so one git start answers for any length. Each case states the answer
    for the short list first, then requires the long list to match it. over_limit refuses each start at or over the
    Windows limit with the error CreateProcess raises, so the cases mean the same on every platform."""

    def over_limit(self):
        """(refused, stub): refuses each git start at or over the Windows command-line limit."""
        return git_start_stub(at_windows_limit,
                              lambda argv: OSError(errno.ENAMETOOLONG, "The filename or extension is too long"))

    def write_files(self, repo, files):
        """Writes {path: text} into repo on disk. Git hears of a file only when a case stages or commits it."""
        for path, text in files.items():
            full = os.path.join(repo, *path.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)

    def commit_all(self, repo, message, when=None):
        """Stages and commits every change with one git add and one git commit. `when` (an ISO time with a zone), if
        given, is both the author and the committer date. Returns the new commit."""
        git(repo, "add", "-A")
        dates = {"GIT_AUTHOR_DATE": git_time(when), "GIT_COMMITTER_DATE": git_time(when)} if when else {}
        git(repo, "commit", "-q", "-m", message, env=dict(ENV, **dates))
        return git(repo, "rev-parse", "HEAD")

    def test_uncommitted_paths_of_a_long_list_is_the_short_list_answer(self):
        repo = self.make_repo("dirty")
        self.write_files(repo, {listed_path(0): "a\n", listed_path(250): "b\n", listed_path(500): "c\n"})
        self.commit_all(repo, "fixture: three committed records")
        self.write_files(repo, {listed_path(0): "a, edited\n", listed_path(500): "c, edited\n", listed_path(999): "new\n"})
        git(repo, "add", listed_path(500))  # staged; 0 stays unstaged, 999 is untracked, 250 stays clean
        full = [listed_path(i) for i in range(LONG_LIST)]
        short = [listed_path(i) for i in (0, 250, 500, 999)]
        dirty = sorted(listed_path(i) for i in (0, 500, 999))
        self.assertTrue(at_windows_limit(["git", "-C", repo, "--literal-pathspecs", "status", "--porcelain",
                                          "--untracked-files=all", "--"] + full),
                        "scope: the listed paths fit one command line, so this case does not reach the limit")
        _refused, stub = self.over_limit()
        with mock.patch.object(ruled_store._nowindow, "run", new=stub):
            short_answer = ruled_store.uncommitted_paths(repo, short)
            listed = ruled_store.uncommitted_paths(repo, full)
        self.assertEqual(sorted(short_answer or []), dirty,
                         "scope: the short list gave %r, want the dirty records %r" % (short_answer, dirty))
        self.assertIsNotNone(listed, "uncommitted_paths over %d listed paths gave None: one git start over the Windows "
                                     "command-line limit failed" % LONG_LIST)
        self.assertEqual(sorted(listed), sorted(short_answer), "uncommitted_paths over %d listed paths gave %r, want the "
                         "short list's %r" % (LONG_LIST, sorted(listed), sorted(short_answer)))

    def test_last_commit_touching_of_a_long_list_finds_the_newest_touch_in_any_part(self):
        repo = self.make_repo("touched")
        self.write_files(repo, {listed_path(0): "first\n"})
        parent = self.commit_all(repo, "fixture: the parent touches the first listed record", when=SAME_SECOND)
        self.write_files(repo, {listed_path(LONG_LIST - 1): "second\n"})
        newest = self.commit_all(repo, "fixture: the child touches the last listed record", when=SAME_SECOND)
        ends = [listed_path(0), listed_path(LONG_LIST - 1)]
        full = [listed_path(i) for i in range(LONG_LIST)]
        self.assertEqual(git(repo, "rev-parse", newest + "^"), parent, "scope: the newest commit is not the child of the parent")
        self.assertEqual(git(repo, "show", "-s", "--format=%ct", parent), git(repo, "show", "-s", "--format=%ct", newest),
                         "scope: the parent and the child differ in committer time, so their dates do not tie")
        self.assertTrue(at_windows_limit(["git", "-C", repo, "--literal-pathspecs", "log", "-1", "--format=%H", "HEAD", "--"]
                                         + full),
                        "scope: the listed paths fit one command line, so this case does not reach the limit")
        _refused, stub = self.over_limit()
        with mock.patch.object(ruled_store._nowindow, "run", new=stub):
            short_answer = ruled_store.last_commit_touching(repo, "HEAD", ends)
            listed = ruled_store.last_commit_touching(repo, "HEAD", full)
        self.assertEqual(short_answer, (newest, "ok"),
                         "scope: the two ends in one call read %r, want the child %s" % (short_answer, newest))
        self.assertEqual(listed, (newest, "ok"), "last_commit_touching over %d listed paths read %r, want the child %s, the "
                         "newest touch" % (LONG_LIST, listed, newest))

    def test_last_commit_touching_of_a_long_list_that_no_commit_touched_is_none_and_ok(self):
        repo = self.make_repo("untouched")
        self.write_files(repo, {"README.md": "not listed\n"})
        self.commit_all(repo, "fixture: an unlisted file")
        full = [listed_path(i) for i in range(LONG_LIST)]
        self.assertTrue(at_windows_limit(["git", "-C", repo, "--literal-pathspecs", "log", "-1", "--format=%H", "HEAD", "--"]
                                         + full),
                        "scope: the listed paths fit one command line, so this case does not reach the limit")
        _refused, stub = self.over_limit()
        with mock.patch.object(ruled_store._nowindow, "run", new=stub):
            short_answer = ruled_store.last_commit_touching(repo, "HEAD", [listed_path(0)])
            listed = ruled_store.last_commit_touching(repo, "HEAD", full)
        self.assertEqual(short_answer, (None, "ok"), "scope: a short list no commit touched read %r, want (None, 'ok')"
                         % (short_answer,))
        self.assertEqual(listed, (None, "ok"), "last_commit_touching over %d listed paths no commit touched read %r, want "
                         "(None, 'ok') and not unreadable" % (LONG_LIST, listed))

    def test_uncommitted_paths_of_a_list_at_the_limit_is_split(self):
        repo = self.make_repo("at-limit-dirty")
        self.write_files(repo, {"README.md": "committed\n"})
        self.commit_all(repo, "fixture: a README")
        self.write_files(repo, {listed_path(0): "new\n"})  # untracked: the one listed path that is dirty
        prefix = ["git", "-C", repo, "--literal-pathspecs", "status", "--porcelain", "--untracked-files=all", "--"]
        full = paths_at_the_limit(prefix)
        self.assertEqual(len(subprocess.list2cmdline(prefix + full)), WINDOWS_COMMAND_LINE_LIMIT,
                         "scope: the listed paths do not make one command line of exactly the limit")
        _refused, stub = self.over_limit()
        with mock.patch.object(ruled_store._nowindow, "run", new=stub):
            short_answer = ruled_store.uncommitted_paths(repo, [listed_path(0)])
            listed = ruled_store.uncommitted_paths(repo, full)
        self.assertEqual(short_answer, [listed_path(0)],
                         "scope: the one listed path read %r, want it dirty" % (short_answer,))
        self.assertIsNotNone(listed, "uncommitted_paths over a list at the limit gave None: its one git start was refused")
        self.assertEqual(listed, [listed_path(0)], "uncommitted_paths over a list at the limit gave %r, want the dirty record"
                         % (listed,))

    def test_last_commit_touching_of_a_list_at_the_limit_is_one_call(self):
        repo = self.make_repo("at-limit-touched")
        self.write_files(repo, {listed_path(0): "first\n"})
        touched = self.commit_all(repo, "fixture: a listed record")
        prefix = ["git", "-C", repo, "--literal-pathspecs", "log", "-1", "--format=%H", "HEAD", "--"]
        full = paths_at_the_limit(prefix)
        self.assertEqual(len(subprocess.list2cmdline(prefix + full)), WINDOWS_COMMAND_LINE_LIMIT,
                         "scope: the listed paths do not make one command line of exactly the limit")
        refused, stub = self.over_limit()
        with mock.patch.object(ruled_store._nowindow, "run", new=stub):
            short_answer = ruled_store.last_commit_touching(repo, "HEAD", [listed_path(0)])
            listed = ruled_store.last_commit_touching(repo, "HEAD", full)
        self.assertEqual(short_answer, (touched, "ok"), "scope: the one listed path read %r, want the commit %s"
                         % (short_answer, touched))
        self.assertEqual(refused, [], "last_commit_touching sent a start at the limit: git refused %d start(s), so the list "
                         "did not go on stdin" % len(refused))
        self.assertEqual(listed, (touched, "ok"), "last_commit_touching over a list at the limit read %r, want the commit %s"
                         % (listed, touched))

    def test_last_commit_touching_of_a_long_list_whose_newest_touch_is_a_merge_names_the_merge(self):
        repo = self.make_repo("merged")
        self.write_files(repo, {"README.md": "base\n"})
        base = self.commit_all(repo, "fixture: a base")
        git(repo, "checkout", "-q", "-b", "side-a")
        self.write_files(repo, {listed_path(0): "from side a\n"})
        self.commit_all(repo, "fixture: side a changes the first listed record")
        git(repo, "checkout", "-q", "-b", "side-b", base)
        self.write_files(repo, {listed_path(LONG_LIST - 1): "from side b\n"})
        self.commit_all(repo, "fixture: side b changes the last listed record")
        git(repo, "merge", "-q", "--no-ff", "-m", "fixture: the merge changes both listed records", "side-a")
        merge = git(repo, "rev-parse", "HEAD")
        side_b, side_a = git(repo, "rev-parse", merge + "^1"), git(repo, "rev-parse", merge + "^2")
        ends = [listed_path(0), listed_path(LONG_LIST - 1)]
        full = [listed_path(i) for i in range(LONG_LIST)]
        self.assertTrue(git(repo, "diff", "--name-only", side_b, merge, "--", *ends),
                        "scope: the merge changes no listed record against its first parent, so it is not a touch of its own")
        self.assertTrue(git(repo, "diff", "--name-only", side_a, merge, "--", *ends),
                        "scope: the merge changes no listed record against its second parent, so it is not a touch of its own")
        self.assertTrue(at_windows_limit(["git", "-C", repo, "--literal-pathspecs", "log", "-1", "--format=%H", "HEAD", "--"]
                                         + full),
                        "scope: the listed paths fit one command line, so this case does not reach the limit")
        _refused, stub = self.over_limit()
        with mock.patch.object(ruled_store._nowindow, "run", new=stub):
            short_answer = ruled_store.last_commit_touching(repo, "HEAD", ends)
            listed = ruled_store.last_commit_touching(repo, "HEAD", full)
        self.assertEqual(short_answer, (merge, "ok"),
                         "scope: the two ends in one call read %r, want the merge %s" % (short_answer, merge))
        self.assertEqual(listed, (merge, "ok"), "last_commit_touching over %d listed paths read %r, want the merge %s, the "
                         "newest touch" % (LONG_LIST, listed, merge))

    def test_a_failed_git_start_of_last_commit_touching_is_unreadable_not_a_commit(self):
        repo = self.make_repo("failed-start")
        self.write_files(repo, {listed_path(0): "first\n"})
        self.commit_all(repo, "fixture: a listed record")
        full = [listed_path(i) for i in range(LONG_LIST)]

        def answer(argv):
            return subprocess.CompletedProcess(argv, 128, b"", b"fatal: the log start failed")

        refused, stub = git_start_stub(lambda argv: "log" in argv, answer)
        with mock.patch.object(ruled_store._nowindow, "run", new=stub):
            listed = ruled_store.last_commit_touching(repo, "HEAD", full)
        self.assertTrue(refused, "scope: no git start was refused, so the case never reached the failed call")
        self.assertEqual(listed, (None, "unreadable"), "last_commit_touching over %d listed paths whose one git start failed "
                         "read %r, want (None, 'unreadable')" % (LONG_LIST, listed))


class RulingPathTests(unittest.TestCase):
    def test_ruling_path_is_the_store_folder_then_the_id_and_json(self):
        ruling_path = getattr(ruled_store, "ruling_path", None)
        self.assertIsNotNone(ruling_path, "lint/ruled_store.py has no ruling_path, so a ruling file's path has no one home")
        self.assertEqual(ruling_path("own-12"), ruled_store.STORE_DIR + "own-12.json",
                         "ruling_path('own-12') is not STORE_DIR, the id and .json joined")


class HasRulingTests(unittest.TestCase):
    def home_has_ruling(self):
        has_ruling = getattr(ruled_store, "has_ruling", None)
        self.assertIsNotNone(has_ruling, "lint/ruled_store.py has no has_ruling, so a ruling file's presence has no one home")
        return has_ruling

    def test_has_ruling_is_true_when_cat_file_exits_0(self):
        has_ruling = self.home_has_ruling()

        def answer(argv):
            return (0, "")

        self.assertTrue(has_ruling("c0ffee", "own-12", answer), "has_ruling is not True when cat-file -e exits 0")

    def test_has_ruling_is_false_when_cat_file_exits_nonzero(self):
        has_ruling = self.home_has_ruling()

        def answer(argv):
            return (128, "fatal: path not in tree")

        self.assertFalse(has_ruling("c0ffee", "own-12", answer), "has_ruling is not False when cat-file -e exits nonzero")

    def test_has_ruling_asks_cat_file_for_the_commit_and_the_ruling_path(self):
        has_ruling = self.home_has_ruling()
        asked = []

        def answer(argv):
            asked.append(argv)
            return (0, "")

        has_ruling("c0ffee", "own-12", answer)
        want = [["cat-file", "-e", "c0ffee:" + ruled_store.ruling_path("own-12")]]
        self.assertEqual(asked, want, "has_ruling hands run %r, not cat-file -e of the commit and the home's ruling_path" % asked)


class ExpressRefusalTests(unittest.TestCase):
    def test_express_refusal_calls_has_ruling_and_builds_no_cat_file_read(self):
        with open(os.path.join(REPO, "merge", "merge.py"), encoding="utf-8") as source:
            tree = ast.parse(source.read())
        found = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "express_refusal"]
        self.assertEqual(len(found), 1, "scope: merge/merge.py does not hold one express_refusal to read")
        attrs = {(node.func.value.id, node.func.attr) for node in ast.walk(found[0])
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)}
        self.assertIn(("ruled_store", "has_ruling"), attrs, "express_refusal does not call ruled_store.has_ruling")
        strings = {node.value for node in ast.walk(found[0]) if isinstance(node, ast.Constant) and isinstance(node.value, str)}
        self.assertNotIn("cat-file", strings, "express_refusal still builds its own git cat-file read of a ruling file")


# StepReadersOneHome: the roadmap step folder and the ruled store are read in one home, lint/ruled_store.py. Which
# files count, and what a read is, is in reader_hits. Reads are keyed by (file, function), so a second reader inside a
# kept file still fails. KEPT holds today's readers; a kept reader names the later item that moves it, or why it stays.
REPO = os.path.abspath(os.path.join(HERE, ".."))
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
STEP_TEXT = ("data/steps", "roadmap/rulings")  # a string literal that holds one of these reads a step or ruled-store folder
REF_TEXT = ("origin/roadmap", "refs/remotes/origin/roadmap")  # a string literal equal to one of these names the record branch
ENV_TEXT = ("ROADMAP_STEPS_FOLDER",)  # an env name whose value is the step folder; a literal equal to it reads that folder
DATA_ROOT = ruled_store.DATA_DIR.rstrip("/")  # the folder the step, topic and meta folders sit in; a join that ends here with an unnamed folder reads one
FOLDER_NAMES = ("STEP_DIR", "STEP_REF", "STEP_PATH", "STORE_REF", "STORE_DIR")  # the constants that hold those folders and refs
HOME = "lint/ruled_store.py"  # the one home; the scan does not read it
HOME_FUNCS = ("step_path", "ruling_path", "data_names", "data_files", "step_folder")  # their results are home paths
LISTERS = ("data_names", "data_files")  # their last argument is the data folder; only "steps" is a home
HOME_PATH, RECORD_REF = object(), object()  # marks among a string's pieces: a home function's result, the record-branch call
READ_VERBS = ("show", "cat-file", "ls-tree", "grep", "log", "diff", "archive", "rev-list", "blame")  # git verbs that read content
PATH_READS = ("read_text", "read_bytes", "open", "iterdir", "glob", "rglob")  # methods that read the path they are called on
PATH_CALLS = ("open", "io.open", "os.listdir", "os.scandir", "os.walk", "glob.glob", "glob.iglob")  # calls that read the path they are given
PASSED_THROUGH = ("encode", "decode", "strip", "rstrip", "lstrip")  # methods that hand on their receiver
WRAPS = ("str", "fspath", "abspath", "realpath", "normpath", "expanduser", "sorted", "list", "tuple", "set", "reversed",
         "enumerate")  # calls that hand on their first argument
MESSAGE_CALLS = ("log", "debug", "info", "warning", "warn", "error", "say", "print")  # their words are text, not git arguments
INCIDENTS = (  # two readers found out of line once; each replay test checks that the scan flags its reader at its commit
    ("e4ff6cd98c9ec315754aa4d6c700ec4ced2e383d", "hooks/question_form.py"),  # the question form's _read_steps
    ("82506320ffea0b7ec577949ad2196eb7352037b2", "hooks/feedback_guard.py"),  # the feedback guard's roadmap_candidates
)
KEPT = {
    ("skills/project-ops/scripts/scaffold.py", "<module>"): "FOLDERS, the layout a new record branch gets; it makes folders and reads none; stays",
    ("skills/project-ops/scripts/scaffold.py", "plan"): "lists the folders a new record branch gets; it makes folders and reads none; stays",
}


def _is_text(stmt):
    """True for a bare string statement, which is a docstring when it opens a module, a class or a def."""
    return isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str)


class Seq(list):
    """The pieces of each element of a tuple or list, kept apart so that a join or a `*` can splice them."""


def dotted(node):
    """`a.b` for a name or an attribute of a name, else "" (a call, a subscript)."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return node.value.id + "." + node.attr
    return ""


def called(node):
    func = node.func
    return func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""


def marked(parts, mark):
    if isinstance(parts, Seq):
        return any(marked(item, mark) for item in parts)
    return any(part is mark for part in parts)


def own_nodes(scope):
    """The nodes of a module, class or def, without those of the defs and classes inside it, in source order."""
    out, stack = [], list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        if not isinstance(node, SCOPES):
            out.append(node)
            stack.extend(ast.iter_child_nodes(node))
    def place(node):  # a comprehension clause carries no position, so it takes its target's
        at = node.target if isinstance(node, ast.comprehension) else node
        return getattr(at, "lineno", 0), getattr(at, "col_offset", 0)

    return sorted(out, key=place)


def reader_hits(src, name="<source>"):
    """-> sorted [(line, function, what)], one per read of a step or ruled-store folder in `src`. `function` is the scope:
    Class.method for a method, <module> outside any def. A docstring is text, and a comment is not in the tree at all.
    Besides a spelled folder or ref, a raw read of what lint/ruled_store.py or the record-branch call gives is a read."""
    tree = ast.parse(src, filename=name)
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module,) + SCOPES) and node.body and _is_text(node.body[0])}

    # The names bound to the home module and to its parts, so another module's `data_files` is not the home's.
    homes, imported = {"ruled_store"}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            homes.update(a.asname for a in node.names if a.name == "ruled_store" and a.asname)
        elif isinstance(node, ast.ImportFrom) and node.module == "ruled_store":
            imported.update({a.asname or a.name: a.name for a in node.names})

    consts = {}  # a module-level name bound to a string the file spells out in full, so a use of the name reads that string

    def home_name(node):
        """The ruled_store name `node` refers to, or None."""
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in homes:
            return node.attr
        return imported.get(node.id) if isinstance(node, ast.Name) else None

    def reads_text(text):
        bare = text.strip("/")  # a join's "/" pieces sit at the edge of a run whose other end is unknown
        return bare in REF_TEXT or bare in ENV_TEXT or any(part in text for part in STEP_TEXT) \
            or any(text.startswith(ref + ":") for ref in REF_TEXT)  # a ref prefix that begins a run: `git show origin/roadmap:<path>`

    def is_join(func):
        if isinstance(func, ast.Attribute):
            return func.attr in ("join", "joinpath")
        return isinstance(func, ast.Name) and func.id in ("Path", "PurePath")

    def is_format(func):
        return isinstance(func, ast.Attribute) and func.attr == "format"

    def pieces(node, env):
        """The pieces of a string-valued expression: a str where the text is known, None where it is not, and a mark for a
        home path or the record branch. A join or a `/` puts a "/" between its parts, so a folder spelled across
        arguments reads as one run. `env` holds the pieces of each name bound so far in the scope."""
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            return [node.value.decode("utf-8", "replace") if isinstance(node.value, bytes) else node.value]
        if home_name(node) == "DATA_DIR":
            return [ruled_store.DATA_DIR]
        if isinstance(node, ast.Name):
            return env.get(node.id, [None])
        if isinstance(node, (ast.Tuple, ast.List)):
            return Seq(pieces(item, env) for item in node.elts)
        if isinstance(node, ast.Starred):
            return pieces(node.value, env)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Div)):
            left, right = pieces(node.left, env), pieces(node.right, env)
            if isinstance(left, Seq) or isinstance(right, Seq):
                return Seq((left if isinstance(left, Seq) else [left]) + (right if isinstance(right, Seq) else [right]))
            return left + (["/"] if isinstance(node.op, ast.Div) else []) + right
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            return format_pieces(node, env)
        if isinstance(node, ast.IfExp):
            body, other = pieces(node.body, env), pieces(node.orelse, env)
            return other if marked(other, HOME_PATH) or marked(other, RECORD_REF) else body
        if isinstance(node, ast.Subscript):
            value = pieces(node.value, env)
            return [HOME_PATH] if marked(value, HOME_PATH) else [None]
        if isinstance(node, ast.JoinedStr):
            out = []
            for part in node.values:
                out += flat(pieces(part.value if isinstance(part, ast.FormattedValue) else part, env))
            return out
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            inner = dict(env)
            for clause in node.generators:
                bind_loop(inner, clause)
            return flat(pieces(node.elt, inner))
        if isinstance(node, ast.Call):
            return call_pieces(node, env)
        if isinstance(node, ast.NamedExpr):
            return pieces(node.value, env)
        if isinstance(node, ast.BoolOp):
            values = [pieces(value, env) for value in node.values]
            return next((v for v in values if marked(v, HOME_PATH) or marked(v, RECORD_REF)), [None])
        return [None]

    def flat(parts):
        return [None] if isinstance(parts, Seq) else parts

    def call_pieces(node, env):
        what = home_name(node.func)
        if what in HOME_FUNCS:
            folder = pieces(node.args[-1], env) if what in LISTERS and node.args else [None]
            return [None] if len(folder) == 1 and folder[0] not in (None, "steps") else [HOME_PATH]
        if called(node) == "record_branch":
            return [RECORD_REF]
        if is_format(node.func):
            return format_call_pieces(node, env)
        if is_join(node.func):
            return join_pieces(node, env)
        if called(node) in WRAPS:
            return pieces(node.args[0], env) if node.args else [None]
        if called(node) in PASSED_THROUGH and isinstance(node.func, ast.Attribute):
            return pieces(node.func.value, env)
        return [None]

    def join_pieces(node, env):
        sep, args = "/", node.args
        holder = getattr(node.func, "value", None)
        if isinstance(holder, ast.Constant) and isinstance(holder.value, str) and len(args) == 1:  # "x".join(items)
            sep = holder.value
            items = pieces(args[0], env)
            items = list(items) if isinstance(items, Seq) else [items]
        else:
            items = []
            if called(node) == "joinpath" and holder is not None:
                items.append(flat(pieces(holder, env)))
            for arg in args:
                value = pieces(arg, env)
                items += list(value) if isinstance(arg, ast.Starred) and isinstance(value, Seq) else [flat(value)]
        out = []
        for i, item in enumerate(items):
            out += ([sep] if i else []) + flat(item)
        return out

    def filled(template, args, mark, env):
        """`template` with each `mark` replaced by the pieces of the argument that takes its place, in order."""
        parts = template.split(mark)
        if len(args) != len(parts) - 1:
            return [template] + [m for a in args for m in flat(pieces(a, env)) if m in (HOME_PATH, RECORD_REF)]
        out = [parts[0]]
        for arg, part in zip(args, parts[1:]):
            out += flat(pieces(arg, env)) + [part]
        return out

    def format_pieces(node, env):
        """`"%s/%s" % (a, b)`: the template's text between its %s marks, with each argument's pieces between them."""
        template = pieces(node.left, env)
        if len(template) != 1 or not isinstance(template[0], str):
            return [None]
        return filled(template[0], node.right.elts if isinstance(node.right, ast.Tuple) else [node.right], "%s", env)

    def format_call_pieces(node, env):
        """`"{}/{0}/{kind}".format(...)`: each field takes its positional or keyword argument."""
        template = pieces(node.func.value, env)
        if len(template) != 1 or not isinstance(template[0], str):
            return [None]
        try:
            fields = list(string.Formatter().parse(template[0]))
        except ValueError:
            return [template[0]]
        keywords = {k.arg: k.value for k in node.keywords if k.arg}
        out, auto = [], 0
        for text, field, _spec, _conversion in fields:
            out.append(text)
            if field is None:
                continue
            if field == "":
                field, auto = str(auto), auto + 1
            arg = node.args[int(field)] if field.isdigit() and int(field) < len(node.args) else keywords.get(field)
            out += [None] if arg is None else flat(pieces(arg, env))
        return out

    def runs_of(parts):
        """The known text between two unknown pieces or marks is one run."""
        runs = [""]
        for part in flat(parts):
            if isinstance(part, str):
                runs[-1] = re.sub("//+", "/", runs[-1] + part)
            else:
                runs.append("")
        return runs

    def hits_of(parts):
        """The `what` of each read in one string expression: a run that names a folder is a read, and a run that ends at
        the data root with an unknown piece after it reads an unnamed folder."""
        runs = runs_of(parts)
        out = ["text %r" % run[:40] for run in runs if reads_text(run)]
        out += ["data root joined with an unnamed folder" for run in runs[:-1] if run.rstrip("/").endswith(DATA_ROOT)]
        return out

    def bind(env, target, value):
        if isinstance(target, ast.Name):
            env[target.id] = value
        elif isinstance(target, (ast.Tuple, ast.List)):
            apart = isinstance(value, Seq) and len(value) == len(target.elts)
            unsplit = [HOME_PATH] if marked(value, HOME_PATH) else [None]  # `for i, p in enumerate(listing)`
            for i, item in enumerate(target.elts):
                bind(env, item, value[i] if apart else unsplit)

    def grown(before, added):
        """A name after `+=`: a list gains elements, and a string gains text."""
        if isinstance(before, Seq) or isinstance(added, Seq):
            return Seq((before if isinstance(before, Seq) else [before]) + (added if isinstance(added, Seq) else [added]))
        return before + added

    def bind_loop(env, loop):
        """The target of a `for` or a comprehension clause takes a home mark from what it walks, else it is unknown."""
        bind(env, loop.target, [HOME_PATH] if marked(pieces(loop.iter, env), HOME_PATH) else [None])

    def env_of(scope, outer):
        """The pieces of each name the scope binds, read in source order over the enclosing scope's names."""
        env = dict(outer)
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            spec = scope.args
            for arg in spec.posonlyargs + spec.args + spec.kwonlyargs + [spec.vararg, spec.kwarg]:
                if arg is not None:
                    env.pop(arg.arg, None)
        for node in own_nodes(scope):
            if isinstance(node, ast.Assign):
                value = pieces(node.value, env)
                for target in node.targets:
                    bind(env, target, value)
            elif isinstance(node, (ast.For, ast.comprehension)):
                bind_loop(env, node)
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                bind(env, node.target, pieces(node.value, env))
            elif isinstance(node, ast.NamedExpr):
                bind(env, node.target, pieces(node.value, env))
            elif isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Add) and isinstance(node.target, ast.Name):
                env[node.target.id] = grown(env.get(node.target.id, [None]), pieces(node.value, env))
            elif isinstance(node, ast.Call) and called(node) == "append" and len(node.args) == 1:
                name = dotted(getattr(node.func, "value", node))
                if isinstance(env.get(name), Seq):
                    env[name] = Seq(env[name] + [pieces(node.args[0], env)])
        return env

    def is_record_read(args, env):
        """The `what` of each home value a git read is given. A home path always counts. The record branch counts when
        no path follows it: after a `:` or a `--`, the path decides."""
        values, todo = [], list(args)
        while todo:
            arg = todo.pop(0)
            if isinstance(arg, (ast.List, ast.Tuple)):
                todo = list(arg.elts) + todo
                continue
            value = pieces(arg.value if isinstance(arg, ast.Starred) else arg, env)
            values += list(value) if isinstance(value, Seq) else [value]
        values = [flat(v) for v in values]
        if not any(len(v) == 1 and v[0] in READ_VERBS for v in values):
            return []
        out = ["a git read of a home path" for v in values if marked(v, HOME_PATH)]
        if ["--"] not in values:
            for v in values:
                at = next((i for i, part in enumerate(v) if part is RECORD_REF), None)
                if at is not None and ":" not in "".join(p for p in v[at:] if isinstance(p, str)):
                    out.append("a git read of the record branch")
        return out

    def writes(node, at):
        """True when an open call's mode, at position `at` or `mode=`, only writes."""
        modes = node.args[at:at + 1] + [k.value for k in node.keywords if k.arg == "mode"]
        return any(isinstance(m, ast.Constant) and isinstance(m.value, str) and "+" not in m.value
                   and set(m.value) & set("wax") for m in modes)

    def raw_reads(node, env):
        """The `what` of each raw read the call `node` makes of a home path, ref or folder."""
        out = []
        verb = called(node)
        if verb == "Ref" and any(marked(pieces(a, env), RECORD_REF) for a in node.args):
            out.append("the record branch in Ref")
        if dotted(node.func) in PATH_CALLS and node.args and not writes(node, 1) and marked(pieces(node.args[0], env), HOME_PATH):
            out.append("%s of a home path" % dotted(node.func))
        if isinstance(node.func, ast.Attribute):
            if verb in PATH_READS and not (verb == "open" and writes(node, 0)) and marked(pieces(node.func.value, env), HOME_PATH):
                out.append(".%s of a home path" % verb)
            if verb == "jsons" and len(node.args) == 1:
                folder = flat(pieces(node.args[0], env))
                if len(folder) != 1 or folder[0] in (None, "steps") or not isinstance(folder[0], str):
                    out.append("jsons of the steps or an unnamed folder")
        if verb in MESSAGE_CALLS:
            return out
        return out + is_record_read(node.args + [k.value for k in node.keywords if k.arg == "input"], env)

    def names_folder(node, tainted):
        if isinstance(node, ast.Name):
            return node.id in FOLDER_NAMES or node.id in tainted
        return isinstance(node, ast.Attribute) and node.attr in FOLDER_NAMES

    tainted = set()  # a module-level name bound to a read holds it too, so a function that uses that name is a reader
    module_env = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            value, names = pieces(stmt.value, module_env), [t.id for t in stmt.targets if isinstance(t, ast.Name)]
            for target in stmt.targets:
                bind(module_env, target, value)
            if len(names) == 1 and not isinstance(value, Seq) and all(isinstance(part, str) for part in value):
                consts[names[0]] = "".join(value)
            # A tuple or a call (`re.compile(...)`) is not a piece-wise string, so each string it spells is judged as well.
            spelled = [n.value for n in ast.walk(stmt.value) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            if hits_of(value) or any(reads_text(text) for text in spelled) \
                    or any(names_folder(n, tainted) for n in ast.walk(stmt.value)):
                tainted.update(names)
    found = []

    def builds(node):
        """A string expression built from pieces: a join, a `/`, a `+`, a `%`, a `.format` or an f-string, or a module name
        bound to a string."""
        if isinstance(node, ast.Name):
            return node.id in consts
        if isinstance(node, ast.BinOp):
            return isinstance(node.op, (ast.Add, ast.Div, ast.Mod))
        if isinstance(node, ast.Call):
            return is_join(node.func) or is_format(node.func)
        return isinstance(node, ast.JoinedStr)

    def visit(node, scope, env):
        if isinstance(node, SCOPES):
            scope = scope + [node.name]
            env = env_of(node, env)
        where = ".".join(scope) or "<module>"
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            text = pieces(node, env)[0]
            if id(node) not in docstrings and reads_text(text):
                found.append((node.lineno, where, "text %r" % text[:40]))
        elif builds(node):
            # A run can hold a read that no one constant holds, so each builder is judged on its pieces. A nested builder
            # is judged again, on a part of the same text: the set below keeps one hit per read.
            found.extend((node.lineno, where, what) for what in hits_of(pieces(node, env)))
        if isinstance(node, ast.Call):
            found.extend((node.lineno, where, what) for what in raw_reads(node, env))
        if names_folder(node, tainted):
            found.append((node.lineno, where, "name %s" % (node.id if isinstance(node, ast.Name) else node.attr)))
        elif isinstance(node, ast.ImportFrom) and any(alias.name in FOLDER_NAMES for alias in node.names):
            found.append((node.lineno, where, "import"))
        for child in ast.iter_child_nodes(node):
            visit(child, scope, env)

    visit(tree, [], env_of(tree, {}))
    return sorted(set(found))


_FOUND = {}  # reader_hits by file name and source digest: a text that two trees share is parsed once per run


def found_in(rel, src):
    """reader_hits(src, rel), memoized on the text. A replay's two trees and the live tree share most files."""
    key = (rel, hashlib.sha256(src.encode("utf-8")).digest())
    if key not in _FOUND:
        _FOUND[key] = reader_hits(src, rel)
    return _FOUND[key]


def scan(sources):
    """-> ({(file, function): [(line, what), ...]}, [file:line of each file that does not parse]) for {file: source}."""
    hits, unread = {}, []
    for rel in sorted(sources):
        if rel == HOME:
            continue
        try:
            found = found_in(rel, sources[rel])
        except SyntaxError as err:
            unread.append("%s:%s" % (rel, err.lineno))
            continue
        for line, function, what in found:
            hits.setdefault((rel, function), []).append((line, what))
    return hits, unread


def live_sources():
    """-> {file: source} for the repo's non-test .py files, each read once from disk."""
    sources = {}
    for rel in test_nowindow.repo_python_files(REPO):
        with open(os.path.join(REPO, rel), encoding="utf-8") as handle:
            sources[rel] = handle.read()
    return sources


def tree_sources(rev):
    """-> {file: source} for the non-test .py files of commit `rev`, from one `git archive` held in memory. None when git
    cannot give that commit (a shallow clone has none of the older ones)."""
    answer = _nowindow.run([VCS, "-C", REPO, "archive", "--format=tar", rev], capture_output=True, env=ENV, timeout=60)
    if answer.returncode != 0:
        return None
    sources = {}
    with tarfile.open(fileobj=io.BytesIO(answer.stdout)) as tar:
        members = {m.name: m for m in tar.getmembers() if m.isfile()}
        for rel in test_nowindow.repo_python_paths(list(members)):
            sources[rel] = tar.extractfile(members[rel]).read().decode("utf-8")
    return sources


RULED_FILE = "lint/test_ruled_store.py"  # the file whose KEPT a growth check compares, at each rev


def git_show(root, rev, path):
    """The text of `path` at `rev` in `root`, or None when git cannot give it. The growth check takes its base ref from its
    caller: a test never names origin/main."""
    try:
        return git(root, "show", "%s:%s" % (rev, path))
    except (RuntimeError, OSError):
        return None


class KeptUnreadable(ValueError):
    """A test file whose KEPT cannot be read: it does not parse, or its KEPT is not a literal dict."""


def kept_of(src):
    """The KEPT dict in a test file's source, read with ast and never imported. None when the file has no KEPT statement;
    KeptUnreadable when the file does not parse or its KEPT is not a literal dict."""
    try:
        body = ast.parse(src).body
    except SyntaxError as err:
        raise KeptUnreadable("the file does not parse at line %s" % err.lineno)
    for stmt in body:
        if isinstance(stmt, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "KEPT" for t in stmt.targets):
            value = stmt.value
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.target.id == "KEPT":
            value = stmt.value
        else:
            continue
        try:
            kept = ast.literal_eval(value)
        except (ValueError, TypeError):  # a non-literal node, or a bare `KEPT: dict` with no value
            kept = None
        if not isinstance(kept, dict):
            raise KeptUnreadable("KEPT is not a literal dict")
        return kept
    return None


def growth_verdict(base_src, messages, kept):
    """-> ("unknown", why) when git gave no base copy of the file or no range messages; else ("checked", [the pairs in
    `kept` that the base lacks and that no `Reader-added: <file>::<function>` line of any message names])."""
    if base_src is None or messages is None:
        return "unknown", "git cannot read the base's copy of this file or the commits of the range, so KEPT growth is not checked"
    try:
        base = kept_of(base_src) or {}  # no KEPT in the base is a base with no list, so every pair counts as added
    except KeptUnreadable as err:
        return "unknown", "KEPT in the base's copy of this file is unreadable (%s), so KEPT growth is not checked" % err
    named = set()
    for message in messages:
        named.update(re.findall(r"^Reader-added: (\S+?)::(\S+)\s*$", message, re.M))
    return "checked", sorted(pair for pair in kept if pair not in base and pair not in named)


def growth_check(root, base, head="HEAD"):
    """The growth verdict for base..head in `root`: the KEPT pairs that head's copy of this file adds over base's, and that no
    commit of the range names. The range is read by check_red_run.commits, the read the commit checks use. It leaves out
    merge commits, so a trailer on a merge names nothing: a pair a merge adds needs a Reader-added line on another commit.
    Both the base copy and the range start at the merge base of base and head, so a pair that main dropped after the branch
    was cut, or after a CI merge commit's older main, reads as unchanged. Git finding no merge base is unknown."""
    try:
        base = git(root, "merge-base", base, head)
    except (RuntimeError, OSError):
        return "unknown", "git finds no merge base of %s and %s, so KEPT growth is not checked" % (base, head)
    try:
        messages = [row[3] for row in check_red_run.commits(root, base, head, "", lambda rel: False)]
    except check_red_run.Unknown as err:
        return "unknown", str(err)
    head_src = git_show(root, head, RULED_FILE)
    if head_src is None:
        return "unknown", "git cannot read %s at %s, so KEPT growth is not checked" % (RULED_FILE, head)
    try:
        kept = kept_of(head_src)
    except KeptUnreadable as err:
        return "unknown", "KEPT in %s at %s is unreadable (%s), so KEPT growth is not checked" % (RULED_FILE, head, err)
    if kept is None:
        return "unknown", "%s at %s has no KEPT statement, so KEPT growth is not checked" % (RULED_FILE, head)
    return growth_verdict(git_show(root, base, RULED_FILE), messages, kept)


def kept_source(pairs):
    """A test file's source whose KEPT holds `pairs`, each with the reason 'r'."""
    return "KEPT = {%s}\n" % ", ".join("(%r, %r): 'r'" % pair for pair in pairs)


def growth_repo(name):
    """-> (repo, scratch): a repo for one growth case under this run's folder. Its .git folder is point_ref's scratch."""
    root = init_repo(os.path.join(run_folder(), name))
    return root, os.path.join(root, ".git")


class StepReadersOneHome(unittest.TestCase):
    """Cost: runs only inside a test run. Reads each repo .py file from disk once per live scan, and parses each distinct
    text once per run (found_in), so the two live scans and the replays share their parses. The replay parses only the
    files its commit changed. Starts git for the replay (one `git archive` for each incident commit and for its parent,
    four in all, only when present) and for each growth case (its own repo under the run folder). Starts one Python
    process, this file under `--base` with an unreadable ref, in the exit-2 subtest of the unreadable-base case. Writes
    only into the run folder, which teardown removes. Adds no timer. The growth check takes its base ref from its caller: a test never
    reads origin/main."""

    def test_no_read_of_a_step_or_ruled_store_folder_outside_kept(self):
        hits, unread = scan(live_sources())
        self.assertEqual(unread, [], "scope: these files do not parse, so the scan cannot read them: " + ", ".join(unread))
        self.assertIn(("skills/project-ops/scripts/scaffold.py", "plan"), hits, "scope: the scan did not reach skills/project-ops/scripts/scaffold.py, which lists the folders in plan")
        stray = ["%s::%s line %d" % (rel, function, min(line for line, _ in lines))
                 for (rel, function), lines in sorted(hits.items()) if (rel, function) not in KEPT]
        self.assertEqual(stray, [], "a read of a step or ruled-store folder in code, outside KEPT: " + ", ".join(stray))

    def test_every_kept_entry_matches_a_read(self):
        hits, _ = scan(live_sources())
        dead = ["%s::%s" % pair for pair in sorted(KEPT) if pair not in hits]
        self.assertEqual(dead, [], "KEPT holds an entry with no read of a step or ruled-store folder: " + ", ".join(dead))

    def test_kept_grows_only_with_a_reader_added_trailer(self):
        """KEPT growth is judged over base..head. A pair that a commit of the range adds with no Reader-added line is flagged,
        on any commit of the range; the same range with the line is clear. A merge of a base that already holds the pair
        adds nothing over that base, so its message needs no line."""
        root, scratch = growth_repo("grows")
        pair = ("skills/x.py", "read_it")
        base = point_ref(root, "refs/heads/main", {RULED_FILE: kept_source([])}, scratch, message="base")
        bare = point_ref(root, "refs/heads/pr-bare", {RULED_FILE: kept_source([pair])}, scratch, parents=[base],
                         message="Test: add a reader")
        point_ref(root, "refs/heads/pr-bare", {RULED_FILE: kept_source([pair])}, scratch, parents=[bare], message="Test: tidy")
        with self.subTest("an unnamed pair on an earlier commit of the range"):
            self.assertEqual(growth_check(root, "refs/heads/main", "refs/heads/pr-bare"), ("checked", [pair]))
        named = point_ref(root, "refs/heads/pr-named", {RULED_FILE: kept_source([pair])}, scratch, parents=[base],
                          message="Test: add a reader\n\nReader-added: %s::%s" % pair)
        point_ref(root, "refs/heads/pr-named", {RULED_FILE: kept_source([pair])}, scratch, parents=[named], message="Test: tidy")
        with self.subTest("the same range with the line on the commit that adds the pair"):
            self.assertEqual(growth_check(root, "refs/heads/main", "refs/heads/pr-named"), ("checked", []))
        ahead = point_ref(root, "refs/heads/base-ahead", {RULED_FILE: kept_source([pair])}, scratch, parents=[base],
                          message="Test: a reader on the base\n\nReader-added: %s::%s" % pair)
        branch = point_ref(root, "refs/heads/pr-merge", {RULED_FILE: kept_source([])}, scratch, parents=[base],
                           message="Test: unrelated")
        point_ref(root, "refs/heads/pr-merge", {RULED_FILE: kept_source([pair])}, scratch, parents=[branch, ahead],
                  message="Merge the base into pr-merge")
        with self.subTest("a merge of a base that already holds the pair"):
            self.assertEqual(growth_check(root, "refs/heads/base-ahead", "refs/heads/pr-merge"), ("checked", []))

    def moved_main(self, name):
        """-> (root, scratch, old, new, dropped): main at `old` holds `dropped`; main later moved to `new`, which dropped it."""
        root, scratch = growth_repo(name)
        dropped = ("skills/old.py", "read_old")
        old = point_ref(root, "refs/heads/main", {RULED_FILE: kept_source([dropped])}, scratch, message="old main")
        new = point_ref(root, "refs/heads/main", {RULED_FILE: kept_source([])}, scratch, parents=[old], message="main drops the pair")
        return root, scratch, old, new, dropped

    def test_growth_a_branch_cut_before_main_dropped_a_pair_adds_nothing(self):
        root, scratch, old, new, dropped = self.moved_main("cut-before-drop")
        point_ref(root, "refs/heads/pr", {RULED_FILE: kept_source([dropped])}, scratch, parents=[old], message="Test: unrelated")
        self.assertEqual(growth_check(root, new, "refs/heads/pr"), ("checked", []),
                         "a branch cut before main dropped %s::%s is read as adding it" % dropped)

    def test_growth_still_flags_a_pair_added_beyond_the_merge_base_when_main_moved(self):
        root, scratch, old, new, dropped = self.moved_main("add-beyond-base")
        added = ("skills/new.py", "read_new")
        point_ref(root, "refs/heads/pr", {RULED_FILE: kept_source([dropped, added])}, scratch, parents=[old], message="Test: add a reader")
        self.assertEqual(growth_check(root, new, "refs/heads/pr"), ("checked", [added]),
                         "only the pair the branch adds past its merge base should be flagged")

    def test_growth_a_merge_commit_built_on_older_main_adds_nothing_once_main_moved(self):
        root, scratch, old, new, dropped = self.moved_main("merge-on-older-main")
        branch = point_ref(root, "refs/heads/pr", {RULED_FILE: kept_source([dropped])}, scratch, parents=[old], message="Test: unrelated")
        point_ref(root, "refs/heads/ci-merge", {RULED_FILE: kept_source([dropped])}, scratch, parents=[old, branch],
                  message="Merge the pull request into older main")
        self.assertEqual(growth_check(root, new, "refs/heads/ci-merge"), ("checked", []),
                         "a CI merge commit on older main is read as adding %s::%s" % dropped)

    def test_growth_with_no_merge_base_is_unknown_not_clear(self):
        root, scratch = growth_repo("no-merge-base")
        pair = ("skills/x.py", "read_it")
        point_ref(root, "refs/heads/main", {RULED_FILE: kept_source([pair])}, scratch, message="one root")
        point_ref(root, "refs/heads/pr", {RULED_FILE: kept_source([pair])}, scratch, message="Test: another root")
        verdict, why = growth_check(root, "refs/heads/main", "refs/heads/pr")
        self.assertEqual(verdict, "unknown", "histories with no common commit were read as %r: %r" % (verdict, why))
        self.assertIn("no merge base", why)

    def test_growth_names_each_added_pair_that_no_trailer_names(self):
        base = "KEPT = {('a.py', 'f'): 'r'}\n"
        kept = {("a.py", "f"): "r", ("b.py", "g"): "r", ("c.py", "h"): "r"}
        self.assertEqual(growth_verdict(base, ["Subject\n\nReader-added: c.py::h\n"], kept), ("checked", [("b.py", "g")]))

    def test_growth_trailer_must_name_the_pair_exactly(self):
        kept = {("c.py", "h"): "r"}
        self.assertEqual(growth_verdict("KEPT = {}\n", ["Reader-added: c.py::hh\n"], kept), ("checked", [("c.py", "h")]))
        self.assertEqual(growth_verdict("KEPT = {}\n", ["Reader-added: c.py::h\n"], kept), ("checked", []))

    def test_growth_with_no_base_copy_or_no_range_is_unknown_not_clear(self):
        kept = {("c.py", "h"): "r"}
        self.assertEqual(growth_verdict(None, ["Reader-added: c.py::h\n"], kept)[0], "unknown")
        self.assertEqual(growth_verdict("KEPT = {}\n", None, kept)[0], "unknown")
        with self.subTest("the --base mode, run as the CI step runs it, exits 2 and says unknown"):
            proc = subprocess.run([sys.executable, os.path.abspath(__file__), "--base", "refs/heads/no-such-base-ref"],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(proc.returncode, 2, "--base with a ref git cannot read exited %d, not 2; stdout %r; stderr %r"
                             % (proc.returncode, proc.stdout, proc.stderr))
            self.assertTrue(proc.stdout.startswith("unknown:"), "--base with a ref git cannot read printed no unknown line: %r" % proc.stdout)
        root, scratch = growth_repo("unreadable-kept")
        base = point_ref(root, "refs/heads/main", {RULED_FILE: "KEPT = {}\n"}, scratch, message="base")
        shapes = (
            ("an annotated KEPT counts its pairs", 'KEPT: dict = {("c.py", "h"): "r"}\n', ("checked", [("c.py", "h")])),
            ("no KEPT statement", "x = 1\n", "unknown"),
            ("a KEPT that is not a literal", "KEPT = dict(c=1)\n", "unknown"),
        )
        for n, (label, src, want) in enumerate(shapes):
            with self.subTest(label):
                point_ref(root, "refs/heads/pr-%d" % n, {RULED_FILE: src}, scratch, parents=[base], message="Test: an unnamed pair")
                try:
                    got = growth_check(root, "refs/heads/main", "refs/heads/pr-%d" % n)
                except Exception as err:  # the red names the cause: the check raised where it should answer
                    got = "raised %s" % type(err).__name__
                if want == "unknown":
                    self.assertEqual(got[0] if isinstance(got, tuple) else got, "unknown", "KEPT as %s gives %r" % (label, got))
                else:
                    self.assertEqual(got, want, "KEPT as %s gives %r" % (label, got))

    def test_a_base_with_no_kept_list_counts_every_pair_as_added(self):
        kept = {("c.py", "h"): "r", ("d.py", "i"): "r"}
        self.assertEqual(growth_verdict("x = 1\n", [], kept), ("checked", [("c.py", "h"), ("d.py", "i")]))

    def assertReplayFlags(self, rev, rel):
        parent, commit = tree_sources(rev + "^"), tree_sources(rev)
        if parent is None or commit is None:
            self.skipTest("unknown: git cannot give %s or its parent here (a shallow clone has none of the older commits)" % rev[:10])
        # A reader is judged from its own file's text, so a file the commit did not change flags the same pairs in both trees:
        # only the changed files can add a pair over the parent. Scanning them alone keeps the replay's flagged set the same.
        changed = [name for name in sorted(set(parent) | set(commit)) if parent.get(name) != commit.get(name)]
        parent_hits, parent_unread = scan({name: parent[name] for name in changed if name in parent})
        commit_hits, commit_unread = scan({name: commit[name] for name in changed if name in commit})
        if parent_unread or commit_unread:
            self.skipTest("unknown: a file of %s does not parse: %s" % (rev[:10], ", ".join(parent_unread + commit_unread)))
        flagged = sorted(pair for pair in commit_hits if pair not in parent_hits)  # KEPT as the parent's readers were
        self.assertTrue(any(pair[0] == rel for pair in flagged),
                        "the replay of %s, with KEPT from its parent's readers, did not flag %s; it flagged %s"
                        % (rev[:10], rel, flagged))

    def test_replay_of_the_question_form_incident_flags_its_file(self):
        self.assertReplayFlags(*INCIDENTS[0])

    def test_replay_of_the_feedback_guard_incident_flags_its_file(self):
        self.assertReplayFlags(*INCIDENTS[1])

    def test_a_second_reader_in_a_kept_file_is_flagged_under_its_own_function(self):
        src = 'STEP_DIR = "roadmap/data/steps"\n\n\ndef _again():\n    return "roadmap/data/steps/x.json"\n'
        hits, _ = scan({"skills/project-ops/scripts/scaffold.py": src})
        self.assertEqual([pair for pair in hits if pair not in KEPT], [("skills/project-ops/scripts/scaffold.py", "_again")])

    def test_a_reader_through_build_load_with_a_bare_origin_roadmap_is_flagged(self):
        src = 'import build\n\n\ndef sync(root):\n    return build.load(build.Ref(root, "origin/roadmap"))\n'
        hits, _ = scan({"hooks/new_sync.py": src})
        self.assertEqual(sorted(hits), [("hooks/new_sync.py", "sync")])
        self.assertRows((
            ("Ref with an f-string of the call",
             'def f(root):\n    return build.load(build.Ref(root, f"origin/{layout.record_branch(root)}"))\n'),
            ("Ref of a name bound on the line above",
             'def f(root):\n    ref = "origin/" + layout.record_branch(root)\n    return build.Ref(root, ref)\n'),
            ("a git log of the ref",
             'def f(root):\n    branch = layout.record_branch(root)\n    return git(root, "log", "-1", "refs/remotes/origin/" + branch)\n'),
            ("an argv list bound first",
             'def f(root):\n    argv = ["git", "ls-tree", "origin/%s" % layout_module().record_branch(root)]\n    return run(argv)\n'),
        ), "the scan misses the record branch used as a ref")

    def test_text_that_is_a_docstring_or_a_comment_is_not_a_read(self):
        cases = (
            ("a module docstring", '"""Reads roadmap/data/steps and origin/roadmap."""\n'),
            ("a function docstring", 'def f():\n    """Reads roadmap/data/steps."""\n    return 1\n'),
            ("a class docstring", 'class C:\n    """Holds STEP_DIR and roadmap/rulings."""\n'),
            ("a comment", "x = 1  # roadmap/data/steps and origin/roadmap\n"),
        )
        for label, src in cases:
            with self.subTest(label):
                hits, _ = scan({"hooks/x.py": src})
                self.assertEqual(hits, {}, "%s is text, so it is no read: %s" % (label, hits))

    def test_a_read_after_a_comment_opener_a_lone_quote_or_a_line_break_is_found(self):
        cases = (
            ("a comment opener inside a string, then a read", 'X = "# not a comment"; Y = "roadmap/data/steps"\n', 1),
            ("a read inside a multi-line string", 'DOC = """\nsee the list\nroadmap/rulings\n"""\n', 1),
            ("a lone quote in a comment, then a read", "# don't read it\nP = 'data/steps'\n", 2),
        )
        for label, src, line in cases:
            with self.subTest(label):
                hits, _ = scan({"hooks/x.py": src})
                self.assertEqual(sorted({at for at, _ in hits.get(("hooks/x.py", "<module>"), [])}), [line],
                                 "the read at line %d was not found: %s" % (line, hits))

    def test_a_module_level_name_bound_to_a_read_is_a_read_in_each_function_that_uses_it(self):
        """A name bound to a string that spells a read, to a tuple that holds one, or to a call (re.compile) that holds one
        is a read in each function that uses it."""
        sources = {
            "a string": 'PATH = "roadmap/data/steps/%s.json"\n\n\ndef who(slug):\n    return PATH % slug\n',
            "a tuple": 'FOLDERS = ("roadmap/data/steps", "briefs")\n\n\ndef who():\n    return FOLDERS\n',
            "a call": 'import re\nSTEP = re.compile(r"roadmap/data/steps/[^/]+")\n\n\ndef who(text):\n    return STEP.search(text)\n',
        }
        for label, src in sources.items():
            with self.subTest(label):
                hits, _ = scan({"hooks/x.py": src})
                self.assertEqual(sorted(hits), [("hooks/x.py", "<module>"), ("hooks/x.py", "who")])

    def test_an_attribute_or_an_import_of_a_folder_constant_is_a_read(self):
        src = 'from override import STEP_REF\n\n\ndef g():\n    return override.STEP_DIR\n'
        hits, _ = scan({"hooks/x.py": src})
        self.assertEqual(sorted(hits), [("hooks/x.py", "<module>"), ("hooks/x.py", "g")])

    def test_a_path_join_that_spells_a_step_folder_across_its_arguments_is_a_read(self):
        cases = (
            ("os.path.join across its arguments",
             'import os\n\n\ndef f(root):\n    return os.path.join(root, "roadmap", "data", "steps")\n', "f"),
            ("pathlib.Path across its arguments",
             'from pathlib import Path\n\n\ndef g(root):\n    return Path(root, "roadmap", "data", "steps")\n', "g"),
            ("control: a join of roadmap and briefs",
             'import os\n\n\ndef h(root):\n    return os.path.join(root, "roadmap", "briefs", "x.md")\n', None),
        )
        for label, src, function in cases:
            with self.subTest(label):
                hits, _ = scan({"hooks/x.py": src})
                want = [("hooks/x.py", function)] if function else []
                self.assertEqual(sorted(hits), want, ("the scan misses a read of the step folder in %s: %s" if function
                                                      else "the scan flags a control, %s: %s") % (label, hits))

    def test_a_data_root_joined_with_an_unnamed_folder_is_a_read(self):
        cases = (
            ("a path division",
             'DATA = "roadmap/data"\n\n\ndef sync(repo, folder):\n    return (repo / DATA / folder).glob("*.json")\n', "sync"),
            ("a percent format",
             'DATA = "roadmap/data"\n\n\ndef names(repo, folder):\n    return "%s/%s/" % (DATA, folder)\n', "names"),
            ("os.path.join with a folder taken from a tuple",
             'import os\n\nDATA = "roadmap/data"\n\n\ndef load_all(repo):\n    for folder in ("steps", "topics"):\n'
             '        yield os.path.join(repo, DATA, folder)\n', "load_all"),
            ("an f-string",
             'def sync(folder):\n    return f"roadmap/data/{folder}"\n', "sync"),
            ("a format call",
             'DATA = "roadmap/data"\n\n\ndef names(folder):\n    return "{}/{}/".format(DATA, folder)\n', "names"),
            ("control: the data root with a meta folder",
             'DATA = "roadmap/data"\n\n\ndef meta(repo):\n    return repo / DATA / "meta" / "page-built.json"\n', None),
        )
        for label, src, function in cases:
            with self.subTest(label):
                hits, _ = scan({"hooks/x.py": src})
                want = [("hooks/x.py", function)] if function else []
                self.assertEqual(sorted(hits), want, ("the scan misses a data-root read with an unnamed folder in %s: %s"
                                                      if function else "the scan flags a control, %s: %s") % (label, hits))

    def test_a_ref_or_a_step_folder_built_by_plus_percent_fstring_or_format_is_a_read(self):
        cases = (
            ("a plus that spells the ref",
             'import build\n\n\ndef sync(root):\n    return build.load(build.Ref(root, "origin/" + "roadmap"))\n', "sync"),
            ("a plus that spells the step folder",
             'DATA = "roadmap/data"\n\n\ndef steps():\n    return DATA + "/steps"\n', "steps"),
            ("adjacent literals that spell the ref",
             'import build\n\n\ndef sync(root):\n    return build.load(build.Ref(root, "origin/" "roadmap"))\n', "sync"),
            ("an f-string that spells the step folder",
             'DATA = "roadmap/data"\n\n\ndef steps(slug):\n    return f"{DATA}/steps/{slug}.json"\n', "steps"),
            ("a format call that passes the step folder as an argument",
             'def steps(slug):\n    return "roadmap/data/{}/{}.json".format("steps", slug)\n', "steps"),
            ("a plus that begins with the ref prefix",
             'def show(p):\n    return git("show", "origin/roadmap:" + p)\n', "show"),
            ("a percent format that begins with the ref prefix",
             'def show(p):\n    return git("show", "origin/roadmap:%s" % p)\n', "show"),
            ("an f-string that begins with the ref prefix",
             'def show(p):\n    return git("show", f"origin/roadmap:{p}")\n', "show"),
            ("control: the ref prefix of another ref",
             'def show(p):\n    return git("show", "origin/main:" + p)\n', None),
            ("control: a plus of the data root and meta",
             'DATA = "roadmap/data"\n\n\ndef m():\n    return DATA + "/meta"\n', None),
        )
        for label, src, function in cases:
            with self.subTest(label):
                hits, _ = scan({"hooks/x.py": src})
                want = [("hooks/x.py", function)] if function else []
                self.assertEqual(sorted(hits), want, ("the scan misses a read spelled by a plus or adjacent literals in %s: %s"
                                                      if function else "the scan flags a control, %s: %s") % (label, hits))
        self.assertRows((
            ("a keyword format", 'def f():\n    return "roadmap/data/{kind}".format(kind="steps")\n'),
            ("an indexed format", 'def f():\n    return "{0}/{1}".format("roadmap/data", "steps")\n'),
            ("a join on a slash string", 'def f():\n    return "/".join(["roadmap", "data", "steps"])\n'),
            ("a function-local data root",
             'def f(repo):\n    data = "roadmap/data"\n    return os.path.join(repo, data, "steps")\n'),
            ("starred parts", 'def f(repo):\n    parts = ("roadmap", "data", "steps")\n    return Path(repo, *parts)\n'),
            ("bytes", 'def f(out):\n    return out.split(b"roadmap/data/steps/")\n'),
            ("an imported STEP_PATH", 'def f(slug):\n    from feedback_guard import STEP_PATH\n    return slug\n'),
            ("the steps folder by jsons", 'def f(source):\n    return source.jsons("steps")\n'),
            ("an unnamed folder by jsons",
             'def f(source):\n    return {folder: source.jsons(folder) for folder in ("steps", "topics")}\n'),
            ("the home's data folder plus steps", 'def f():\n    return ruled_store.DATA_DIR + "steps"\n'),
            ("the home's data folder imported and joined",
             'def f(repo):\n    from ruled_store import DATA_DIR as base\n    return os.path.join(repo, base, "steps")\n'),
        ), "the scan misses a spelling of the step folder")

    def assertRows(self, rows, message):
        """Each row is (label, source): the source's one function `f` must be the one flagged pair, or nothing when
        `message` is the control's."""
        for label, src in rows:
            with self.subTest(label):
                hits, unread = scan({"hooks/x.py": src})
                self.assertEqual(unread, [], "scope: the row does not parse: %s" % label)
                want = [] if message.startswith("control") else [("hooks/x.py", "f")]
                self.assertEqual(sorted(hits), want, "%s: %s gives %s" % (message, label, hits))

    def test_a_home_path_that_is_opened_listed_or_read_by_git_is_a_read(self):
        self.assertRows((
            ("step_path to open", 'def f(s):\n    return open(ruled_store.step_path(s))\n'),
            ("step_path joined, then read_text",
             'def f(root, s):\n    path = root / ruled_store.step_path(s)\n    return path.read_text()\n'),
            ("a spec bound first, then git show",
             'def f(r, ref, s):\n    spec = "%s:%s" % (ref, ruled_store.step_path(s))\n    return git(r, "show", spec)\n'),
            ("a path, then a spec, then cat-file",
             'def f(r, branch, s):\n    path = ruled_store.step_path(s)\n'
             '    return run(r, ["cat-file", "-p", "refs/remotes/origin/%s:%s" % (branch, path)])\n'),
            ("ruling_path in a git log pathspec",
             'def f(r, rid):\n    return git(r, "log", "-1", "HEAD", "--", ruled_store.ruling_path(rid))\n'),
            ("data_names, each name opened",
             'def f(r, ref):\n    for name in ruled_store.data_names(r, ref, "steps"):\n        open(os.path.join(r, name))\n'),
            ("data_files, the first opened",
             'def f(r):\n    from ruled_store import data_files as found\n    return io.open(found(r, "steps")[0])\n'),
            ("step_folder listed", 'def f():\n    folder = ruled_store.step_folder()\n    return os.listdir(folder)\n'),
            ("a listing bound first, then a comprehension",
             'def f(r, ref):\n    names = ruled_store.data_names(r, ref, "steps")\n    return [open(n) for n in names]\n'),
            ("a list of specs sent to cat-file",
             'def f(ref, slugs):\n    specs = ["%s:%s" % (ref, ruled_store.step_path(s)) for s in slugs]\n'
             '    return run(["git", "cat-file", "--batch"], input="\\n".join(specs))\n'),
            ('a listing with a fallback, then git show',
             'def f(r, ref):\n    for n in ruled_store.data_names(r, ref, "steps") or []:\n        git(r, "show", n)\n'),
            ('glob over step_folder',
             'def f():\n    return glob.glob(os.path.join(ruled_store.step_folder(), "*.json"))\n'),
            ('walk over step_folder',
             'def f():\n    return list(os.walk(ruled_store.step_folder()))\n'),
            ('a sorted listing',
             'def f(r):\n    return [open(n) for n in sorted(ruled_store.data_files(r, "steps"))]\n'),
            ('an enumerated listing',
             'def f(r):\n    for i, n in enumerate(ruled_store.data_files(r, "steps")):\n        open(n)\n'),
            ('abspath of a home path',
             'def f(s):\n    return open(os.path.abspath(ruled_store.step_path(s)))\n'),
            ('an annotated binding',
             'def f(s):\n    p: str = ruled_store.step_path(s)\n    return open(p)\n'),
            ('a walrus binding',
             'def f(s):\n    if (p := ruled_store.step_path(s)):\n        return open(p)\n'),
            ('argv grown by +=',
             'def f(s):\n    argv = ["git", "show"]\n    argv += [ruled_store.step_path(s)]\n    return run(argv)\n'),
            ('argv grown by append',
             'def f(ref, s):\n    argv = ["git", "show"]\n    argv.append("%s:%s" % (ref, ruled_store.step_path(s)))\n    return run(argv)\n'),
            ('a read-and-write open',
             'def f(s):\n    return open(ruled_store.step_path(s), "r+")\n'),
        ), "the scan misses a raw read of a home's path")

    def test_a_home_call_that_reads_nothing_raw_is_not_a_read(self):
        self.assertRows((
            ("another module's data_files", 'def f(d):\n    return [open(p) for p in mutate_shared.data_files(d)]\n'),
            ("a home path to a checker", 'def f(self, s):\n    return self._held(ruled_store.step_path(s))\n'),
            ("a home path in a message",
             'def f(root, rid):\n    record = layout.record_branch(root)\n'
             '    return f"no entry at origin/{record}:{ruled_store.ruling_path(rid)}"\n'),
            ("a plans spec sent to cat-file",
             'def f(root, slugs):\n    ref = "origin/" + layout.record_branch(root)\n'
             '    asked = "".join("refs/remotes/%s:plans/%s.md\\n" % (ref, s) for s in slugs)\n'
             '    return run(["git", "cat-file", "--batch"], input=asked.encode("utf-8"))\n'),
            ("a fetch and an ls-remote of the record branch",
             'def f(root):\n    record = layout.record_branch(root)\n    git(root, "fetch", "origin", record)\n'
             '    return git(root, "ls-remote", "origin", f"refs/heads/{record}")\n'),
            ("a pathspec of another folder",
             'def f(root, home):\n    ref = "origin/" + layout.record_branch(root)\n'
             '    return git(root, "ls-tree", ref, "--", home)\n'),
            ("the same name bound in another function",
             'def g(r, s):\n    spec = ruled_store.step_path(s)\n    return spec\n\n\n'
             'def f(r, spec):\n    return git(r, "show", spec)\n'),
            ("the topics folder by jsons", 'def f(source):\n    return source.jsons("topics")\n'),
            ("a Ref of main", 'def f(r):\n    return build.Ref(r, "origin/main")\n'),
            ("the home's data folder plus meta", 'def f():\n    return ruled_store.DATA_DIR + "meta"\n'),
            ("the topics folder by data_names",
             'def f(r, ref):\n    return [open(n) for n in ruled_store.data_names(r, ref, "topics")]\n'),
            ('a home path opened to write',
             'def f(s, text):\n    with open(ruled_store.step_path(s), "w") as out:\n        out.write(text)\n'),
            ('a home path opened to append by keyword',
             'def f(s):\n    return io.open(ruled_store.step_path(s), mode="ab")\n'),
            ('a home path opened to write by its method',
             'def f(root, s):\n    return (root / ruled_store.step_path(s)).open("w")\n'),
            ('a message call whose first word is a git verb',
             'def f(s):\n    return log("diff", ruled_store.step_path(s))\n'),
        ), "control: the scan flags a call that is no raw read")

    def test_each_home_name_the_scan_matches_exists_in_the_home(self):
        for name in HOME_FUNCS + ("DATA_DIR",):
            with self.subTest(name):
                self.assertTrue(hasattr(ruled_store, name), "lint/ruled_store.py holds no %s, which the scan matches" % name)


STEP_FOLDER = "roadmap/data/steps"  # the record branch's folder of step files, one JSON object each
STEP_FILE = STEP_FOLDER + "/%s.json"


def step_tree(*slugs):
    """{path: text} for a steps folder holding one valid step per slug: its note is "n-<slug>", its why "w-<slug>"."""
    return {STEP_FILE % slug: json.dumps({"note": "n-" + slug, "why": "w-" + slug}) for slug in slugs}


DEEP = 1000000  # levels of nesting: json parses 1000 levels on Python 3.12 and 3.15, and raises at 100000 on 3.12 and at 150000 on 3.15


@contextlib.contextmanager
def git_starts_recorded():
    """Yields the argv of each git start that ruled_store makes through _nowindow in the block. Each start still runs."""
    starts = []
    real_popen, real_run = ruled_store._nowindow.Popen, ruled_store._nowindow.run

    def popen(argv, *args, **kwargs):
        starts.append(list(argv))
        return real_popen(argv, *args, **kwargs)

    def run(argv, *args, **kwargs):
        starts.append(list(argv))
        return real_run(argv, *args, **kwargs)

    with mock.patch.object(ruled_store._nowindow, "Popen", new=popen), \
            mock.patch.object(ruled_store._nowindow, "run", new=run):
        yield starts


class TimeoutSpy:
    """Wraps one Popen object. Each communicate and wait records the timeout it was given, by keyword or position, so a
    case can check the timeout reached the git process; every other attribute is the wrapped object's."""

    def __init__(self, proc):
        self.proc = proc
        self.timeouts = []

    def __getattr__(self, name):
        return getattr(self.proc, name)

    def communicate(self, *args, **kwargs):
        self.timeouts.append(kwargs.get("timeout", args[1] if len(args) > 1 else None))
        return self.proc.communicate(*args, **kwargs)

    def wait(self, *args, **kwargs):
        self.timeouts.append(kwargs.get("timeout", args[0] if args else None))
        return self.proc.wait(*args, **kwargs)


class StepRecordsTests(RepoCase):
    """step_records in lint/ruled_store.py, the one reader of the step folder: (records, state, bad). Cost: each case
    starts git through _nowindow in its own repo under this run's folder; the spy cases start it once more at most.
    Writes only into that folder, which teardown removes. Adds no timer."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "step_records", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no step_records, the one reader of the step folder")
        return fn

    def test_reads_each_step_file_on_the_record_branch(self):
        repo = self.make_repo("ok", store=step_tree("alpha", "beta"))
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "alpha"), "blob")
        self.assertEqual(self.reader()(repo), ({"alpha": {"note": "n-alpha", "why": "w-alpha"},
                                                "beta": {"note": "n-beta", "why": "w-beta"}}, "ok", []))

    def test_a_steps_folder_with_no_step_file_reads_as_ok_with_no_records(self):
        repo = self.make_repo("empty", store={STEP_FOLDER + "/README.txt": "no steps yet\n"})
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FOLDER), "tree")
        self.assertEqual(self.reader()(repo), ({}, "ok", []))

    def test_a_folder_that_is_no_repository_reads_as_absent(self):
        folder = os.path.join(self.root, "plain")
        os.makedirs(folder)
        self.assertFalse(os.path.exists(os.path.join(folder, ".git")), "scope: the folder holds no .git entry")
        self.assertEqual(self.reader()(folder), ({}, "absent", []))

    def test_a_missing_default_ref_reads_as_absent_though_a_local_roadmap_branch_holds_steps(self):
        repo = self.make_repo("no-default")
        fixture.point_ref(repo, "refs/heads/roadmap", step_tree("local"), self.root)
        self.assertEqual(fixture.git(repo, "cat-file", "-t", "refs/heads/roadmap:" + STEP_FILE % "local"), "blob")
        self.assertEqual(fixture.git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/"), "",
                         "scope: the repo holds no origin ref")
        self.assertEqual(self.reader()(repo), ({}, "absent", []))

    def test_a_missing_fork_ref_reads_as_absent_and_never_falls_back_to_the_default_ref(self):
        repo = self.make_repo("no-fork", store=step_tree("old"), record_branch="roadmap-fork")
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "old"), "blob")
        self.assertEqual(fixture.git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/roadmap-fork"), "",
                         "scope: the fork ref is missing")
        self.assertEqual(self.reader()(repo), ({}, "absent", []))

    def test_a_ref_with_no_steps_folder_reads_as_absent(self):
        repo = self.make_repo("no-steps", store=fixture.ruling_files({"alpha": entry("alpha")}))
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + RULINGS_DIR), "tree")
        self.assertEqual(self.reader()(repo), ({}, "absent", []))

    def test_the_fork_ref_is_read_when_the_extras_name_it(self):
        repo = self.make_repo("fork", store=step_tree("old"), record_branch="roadmap-fork")
        fixture.point_ref(repo, "refs/remotes/origin/roadmap-fork", step_tree("fork-only"), self.root)
        self.assertEqual(fixture.git(repo, "cat-file", "-t", "refs/remotes/origin/roadmap-fork:" + STEP_FILE % "fork-only"),
                         "blob")
        records, state, bad = self.reader()(repo)
        self.assertEqual((sorted(records), state, bad), (["fork-only"], "ok", []))

    def test_a_step_file_that_is_no_json_object_is_named_in_bad_and_left_out_of_records(self):
        store = step_tree("good")
        store[STEP_FILE % "list"] = "[1, 2]\n"
        store[STEP_FILE % "broken"] = "{not json\n"
        store[STEP_FILE % "bytes"] = b'{"note": "caf\xe9"}'  # not UTF-8: strict decoding names it bad, it is no record
        repo = self.make_repo("bad", store=store)
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "list"), "blob")
        records, state, bad = self.reader()(repo)
        self.assertEqual(state, "ok")
        self.assertEqual(sorted(bad), ["broken.json", "bytes.json", "list.json"])
        self.assertEqual(sorted(records), ["good"])

    def test_a_step_nested_past_the_parser_stack_is_named_in_bad_and_the_others_are_read(self):
        """json.loads raises RecursionError, which is no ValueError, on a file nested past the parser's stack guard. The
        read must name that file in bad, leave it out of records, and still read the other step, with state "ok"."""
        store = step_tree("good")
        store[STEP_FILE % "deep"] = "[" * DEEP + "]" * DEEP
        repo = self.make_repo("deep", store=store)
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "deep"), "blob")
        try:
            records, state, bad = self.reader()(repo)
        except Exception as exc:  # the red: a failed assert that names the raise, not a crash
            self.fail("step_records raised %s on a step nested %d levels deep: %s" % (type(exc).__name__, DEEP, exc))
        self.assertEqual(state, "ok")
        self.assertEqual(bad, ["deep.json"])
        self.assertEqual(sorted(records), ["good"])

    def test_a_submodule_entry_at_a_step_path_is_skipped_and_the_read_is_ok(self):
        """A submodule (a gitlink, mode 160000) at a step path is no blob. The read skips it, as the old ls-tree blob
        filter did, and reads the other step with state ok. Its commit is not in the repo, as for a submodule not fetched."""
        repo = self.make_repo("gitlink", store=step_tree("good"), gitlinks={STEP_FILE % "sub": "ab" * 20})
        listed = fixture.git(repo, "ls-tree", STORE_REF, STEP_FILE % "sub")
        self.assertTrue(listed.startswith("160000 commit "), "scope: the step path is no gitlink: %r" % (listed,))
        self.assertEqual(self.reader()(repo), ({"good": {"note": "n-good", "why": "w-good"}}, "ok", []))

    def test_a_git_start_that_fails_reads_as_unreadable(self):
        repo = self.make_repo("refused", store=step_tree("alpha"))
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "alpha"), "blob")
        with mock.patch.object(ruled_store._nowindow, "Popen", side_effect=OSError("no git")), \
                mock.patch.object(ruled_store._nowindow, "run", side_effect=OSError("no git")):
            records, state, bad = self.reader()(repo)
        self.assertTrue(state.startswith("unreadable: "), "the state of a failed git start: %r" % state)
        self.assertEqual((records, bad), ({}, []))

    def test_one_git_start_reads_every_step(self):
        repo = self.make_repo("one-start", store=step_tree("alpha", "beta", "gamma"))
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "gamma"), "blob")
        with git_starts_recorded() as starts:
            records, state, bad = self.reader()(repo)
        self.assertEqual((sorted(records), state), (["alpha", "beta", "gamma"], "ok"))
        self.assertEqual(len(starts), 1, "git starts: %r" % starts)
        self.assertIn("cat-file", starts[0])

    def test_a_record_branch_key_that_is_no_branch_name_reads_as_unreadable_with_no_git_start(self):
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        repo = self.make_repo("bad-key", store=step_tree("alpha"), record_branch="roadmap fork")
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "alpha"), "blob",
                         "scope: the default ref holds a step, so a read that ignores the key would say ok")
        with self.assertRaises(layout.BranchNameError, msg="scope: layout.record_branch must reject the key"):
            layout.record_branch(repo)
        with git_starts_recorded() as starts:
            records, state, bad = self.reader()(repo)
        self.assertTrue(state.startswith("unreadable"), "the state of a rejected record-branch key: %r" % state)
        self.assertEqual((records, bad), ({}, []))
        self.assertEqual(starts, [], "git starts for a rejected record-branch key: %r" % starts)

    def test_a_git_that_stalls_before_its_header_is_cut_off_by_the_timeout(self):
        """timeout bounds the whole read, not only the last communicate and the early-exit wait. A git that prints
        nothing before its tree header, here a child that sleeps 5 s, ends at the timeout of 1 s as "unreadable: git
        timed out" and leaves no child running. Without that bound the read waits out the sleep and answers "unreadable:
        git gave no tree", so the state names the timer. No clock is read: the answer is the state."""
        reader = self.reader()
        repo = self.make_repo("stalled", store=step_tree("alpha"))
        started, box = [], {}
        real_popen = ruled_store._nowindow.Popen

        def stalled(argv, *args, **kwargs):
            # The stub git: a child that prints nothing and sleeps, in place of a git that stalls before its header.
            proc = real_popen([sys.executable, "-c", "import time; time.sleep(5)"], *args, **kwargs)
            started.append((argv, proc))
            return proc

        worker = threading.Thread(target=lambda: box.update(out=reader(repo, timeout=1)), daemon=True)
        try:
            with mock.patch.object(ruled_store._nowindow, "Popen", new=stalled):
                worker.start()
                worker.join(30)  # a hang guard, well above the stub's 5 s sleep; the state below is the answer
            self.assertTrue(started, "scope: step_records started no git process")
            self.assertIn("cat-file", started[0][0], "scope: the stalled start is the step read: %r" % (started[0][0],))
            self.assertFalse(worker.is_alive(), "step_records still blocked 30 s after timeout=1, on the header line")
            _records, state, _bad = box["out"]
            self.assertEqual(state, "unreadable: git timed out", "the state of a stalled read with timeout=1")
            self.assertEqual([proc.pid for _argv, proc in started if proc.poll() is None], [],
                             "child processes still running after the read")
        finally:
            for _argv, proc in started:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
            worker.join(5)

    def test_a_grandchild_that_holds_the_pipes_does_not_hold_the_read_past_its_timeout(self):
        """timeout ends the whole read when a child of git holds git's stdout and stderr open. The timer ends git and
        every process below it, so the read answers "unreadable: git timed out" at the timeout, and the grandchild is
        gone when the call returns. The stub git starts that grandchild, which inherits the pipes and blocks on a pipe
        this test holds, then blocks on the grandchild. No clock is read: the answer is the state and the thread's join."""
        if os.name == "nt":
            self.skipTest("POSIX only: the stub passes a pipe to its grandchild with pass_fds, which has no Windows form")
        reader = self.reader()
        repo = self.make_repo("pipe-holder", store=step_tree("alpha"))
        stub = (
            "import os, subprocess, sys\n"
            "child = subprocess.Popen([sys.executable, '-c', 'import sys; sys.stdin.read()'], stdin=int(sys.argv[1]))\n"
            "os.write(int(sys.argv[2]), str(child.pid).encode() + b'\\n')\n"
            "child.wait()\n"
        )
        hold_read, hold_write = os.pipe()  # the grandchild's stdin; only this test holds hold_write, so the grandchild blocks on it
        ready_read, ready_write = os.pipe()  # the stub writes its grandchild's pid here, once the grandchild holds the pipes
        started, holders, box = [], [], {}
        real_popen = ruled_store._nowindow.Popen

        def stalled(argv, *args, **kwargs):
            proc = real_popen([sys.executable, "-c", stub, str(hold_read), str(ready_write)], *args,
                              pass_fds=(hold_read, ready_write), **kwargs)
            started.append(proc)
            # The timer starts after this call returns, so it starts only once the grandchild holds the pipes.
            holders.extend(int(pid) for pid in os.read(ready_read, 32).split())
            return proc

        def read():
            try:
                box["out"] = reader(repo, timeout=1)
            except Exception as exc:  # a raise fails the case by name, not as an unhandled error in the thread
                box["raised"] = exc

        worker = threading.Thread(target=read, daemon=True)
        try:
            with mock.patch.object(ruled_store._nowindow, "Popen", new=stalled):
                worker.start()
                worker.join(10)  # a hang cap, far above timeout=1: only a read that never returns reaches it
            self.assertTrue(started and holders, "scope: the stub git did not start its grandchild")
            self.assertFalse(worker.is_alive(), "step_records still blocked 10 s after timeout=1: the timer ended git, "
                                                "and the grandchild that holds git's pipes outlived it")
            self.assertNotIn("raised", box, "step_records raised: %r" % (box.get("raised"),))
            _records, state, _bad = box["out"]
            self.assertTrue(state.startswith("unreadable"), "the state of a read whose git timed out: %r" % (state,))
        finally:
            os.close(hold_write)  # the grandchild reads EOF here and exits
            for pid in holders:
                with contextlib.suppress(OSError):
                    os.kill(pid, signal.SIGKILL)  # reap the grandchild, whatever the read did
            for proc in started:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
            os.close(ready_write)  # with the stub ended, this is the last write end: a read still waiting for a pid ends
            worker.join(10)
            os.close(ready_read)
            os.close(hold_read)

    def test_an_extras_file_that_is_no_utf8_reads_as_unreadable_not_a_raise(self):
        """layout.record_branch reads the extras file as UTF-8. A file that is not UTF-8 raises UnicodeDecodeError, which
        is no LayoutError, so step_records must answer with an "unreadable" state and not raise."""
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        reader = self.reader()
        repo = self.make_repo("bad-utf8", store=step_tree("alpha"))
        extras = os.path.join(repo, ".claude", "layout-extras.json")
        os.makedirs(os.path.dirname(extras), exist_ok=True)
        with open(extras, "wb") as handle:
            handle.write(b'{"kinds": {}, "record-branch": "\xff\xfe"}')
        with self.assertRaises(UnicodeDecodeError, msg="scope: layout.record_branch must raise on this file"):
            layout.record_branch(repo)
        try:
            records, state, bad = reader(repo)
        except Exception as exc:  # the red: a failed assert that names the raise, not a crash
            self.fail("step_records raised %s on a non-UTF-8 extras file: %s" % (type(exc).__name__, exc))
        self.assertTrue(state.startswith("unreadable"), "state of a non-UTF-8 extras file: %r" % state)
        self.assertEqual((records, bad), ({}, []))

    def test_the_timeout_given_reaches_the_git_process(self):
        repo = self.make_repo("timeout", store=step_tree("alpha"))
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "alpha"), "blob")
        spies = []
        real_popen = ruled_store._nowindow.Popen

        def popen(argv, *args, **kwargs):
            spy = TimeoutSpy(real_popen(argv, *args, **kwargs))
            spies.append(spy)
            return spy

        with mock.patch.object(ruled_store._nowindow, "Popen", new=popen):
            records, state, bad = self.reader()(repo, timeout=7)
        self.assertEqual(state, "ok")
        timed = [t for spy in spies for t in spy.timeouts if t is not None]
        self.assertTrue(timed, "no communicate or wait of the git process took a timeout")
        self.assertEqual(set(timed), {7}, "timeouts given to the git process: %r" % timed)


class StepTextsTests(RepoCase):
    """step_texts in lint/ruled_store.py, the raw view of the step folder: ({git path: text}, state). It reads through the
    reader step_records uses, so a file that does not parse is kept as its text. Cost: one git start in each case's repo
    under this run's folder. Writes only into that folder, which teardown removes. Adds no timer of its own."""

    def reader(self):
        """The home's raw reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "step_texts", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no step_texts, the raw reader of the step folder")
        return fn

    def test_each_step_file_comes_back_as_its_text_under_its_git_path(self):
        store = step_tree("alpha", "beta")
        repo = self.make_repo("texts", store=store)
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "alpha"), "blob")
        texts, state = self.reader()(repo)
        self.assertEqual(state, "ok")
        self.assertEqual(texts, {STEP_FILE % "alpha": store[STEP_FILE % "alpha"],
                                 STEP_FILE % "beta": store[STEP_FILE % "beta"]},
                         "step_texts did not return each step's text under its git path: %r" % (texts,))

    def test_a_step_that_does_not_parse_comes_back_as_its_raw_text(self):
        store = step_tree("good")
        broken = '{"note": "raw-marker", "why": '  # not closed, so it is no JSON object; the text is still the step
        store[STEP_FILE % "broken"] = broken
        repo = self.make_repo("raw", store=store)
        texts, state = self.reader()(repo)
        self.assertEqual(state, "ok")
        self.assertEqual(texts, {STEP_FILE % "good": store[STEP_FILE % "good"], STEP_FILE % "broken": broken},
                         "a step that does not parse was not returned as its raw text: %r" % (texts,))

    def test_a_non_utf8_step_comes_back_with_replacement_characters(self):
        raw = b'{"note": "caf\xe9"}'  # the e-acute of latin-1: not UTF-8
        repo = self.make_repo("latin1", store={STEP_FILE % "legacy": raw})
        texts, state = self.reader()(repo)
        self.assertEqual(state, "ok")
        self.assertEqual(texts, {STEP_FILE % "legacy": '{"note": "caf\ufffd"}'},
                         "a non-UTF-8 step was not decoded with replacement characters: %r" % (texts,))

    def test_a_step_nested_past_the_parser_stack_comes_back_as_its_raw_text(self):
        """step_texts parses nothing, so a file nested past the parser's stack guard comes back as its text, under its git
        path, with state ok and no raise: the view a check scans as text."""
        deep = "[" * DEEP + "]" * DEEP
        store = step_tree("good")
        store[STEP_FILE % "deep"] = deep
        repo = self.make_repo("deep-text", store=store)
        try:
            texts, state = self.reader()(repo)
        except Exception as exc:  # the red: a failed assert that names the raise, not a crash
            self.fail("step_texts raised %s on a step nested %d levels deep: %s" % (type(exc).__name__, DEEP, exc))
        self.assertEqual(state, "ok")
        self.assertEqual(sorted(texts), [STEP_FILE % "deep", STEP_FILE % "good"])
        self.assertTrue(texts[STEP_FILE % "deep"] == deep,
                        "step_texts did not return the deep step's text as it is: %d characters back, %d sent"
                        % (len(texts[STEP_FILE % "deep"]), len(deep)))
        self.assertEqual(texts[STEP_FILE % "good"], store[STEP_FILE % "good"])

    def test_a_missing_ref_folder_or_repo_reads_as_absent(self):
        plain = os.path.join(self.root, "plain")
        os.makedirs(plain)
        no_ref = self.make_repo("no-ref")
        no_folder = self.make_repo("no-folder", store=fixture.ruling_files({"alpha": entry("alpha")}))
        self.assertEqual(self.reader()(no_ref), ({}, "absent"), "step_texts with no origin ref did not read as absent")
        self.assertEqual(self.reader()(no_folder), ({}, "absent"), "step_texts with no steps folder did not read as absent")
        self.assertEqual(self.reader()(plain), ({}, "absent"), "step_texts with no repository did not read as absent")

    def test_one_git_start_reads_every_step(self):
        repo = self.make_repo("one-start", store=step_tree("alpha", "beta", "gamma"))
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "gamma"), "blob")
        with git_starts_recorded() as starts:
            texts, state = self.reader()(repo)
        self.assertEqual((sorted(texts), state), (sorted(STEP_FILE % slug for slug in ("alpha", "beta", "gamma")), "ok"))
        self.assertEqual(len(starts), 1, "git starts: %r" % starts)
        self.assertIn("cat-file", starts[0])


class RecordRefsTests(RepoCase):
    """record_refs in lint/ruled_store.py: ((origin ref, local ref), None) for the record branch lint/layout.py reads, or
    ((), "unreadable: <ExcType>") when its key is no branch name. Cost: reads the layout extras file of its repo, no git
    start. Writes only into that repo under this run's folder, which teardown removes."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "record_refs", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no record_refs, the one place the record-branch refs are made")
        return fn

    def test_the_default_record_branch_gives_its_origin_and_local_refs(self):
        repo = self.make_repo("default")
        self.assertEqual(self.reader()(repo), (("refs/remotes/origin/roadmap", "refs/heads/roadmap"), None))

    def test_a_fork_record_branch_key_gives_the_fork_refs(self):
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        repo = self.make_repo("fork", record_branch="roadmap-fork")
        self.assertEqual(layout.record_branch(repo), "roadmap-fork", "scope: the extras file does not name the fork")
        self.assertEqual(self.reader()(repo), (("refs/remotes/origin/roadmap-fork", "refs/heads/roadmap-fork"), None))

    def test_a_record_branch_key_that_is_no_branch_name_gives_a_reason_and_no_refs(self):
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        repo = self.make_repo("bad-key", record_branch="roadmap fork")
        with self.assertRaises(layout.BranchNameError, msg="scope: layout.record_branch must reject the key"):
            layout.record_branch(repo)
        self.assertEqual(self.reader()(repo), ((), "unreadable: BranchNameError"))


FORK_BRANCH = "records-fork"  # a fork's record branch: the layout extras key names it, and its origin ref holds the store and steps
FORK_REF = "refs/remotes/origin/" + FORK_BRANCH


class StoreRefTests(RepoCase):
    """store_ref in lint/ruled_store.py: ("origin/<branch>", None) for the record branch lint/layout.py reads, or
    (None, "unreadable: <ExcType>") when its key is no branch name. It is the one place the store ref is derived. Cost: reads
    the layout extras file of its repo, no git start. Writes only into that repo under this run's folder, which teardown removes."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "store_ref", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no store_ref, the one place the store ref is derived")
        return fn

    def test_the_default_record_branch_gives_its_origin_ref(self):
        repo = self.make_repo("default")
        self.assertEqual(self.reader()(repo), ("origin/roadmap", None))

    def test_a_fork_record_branch_key_gives_the_fork_origin_ref(self):
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        repo = self.make_repo("fork", record_branch=FORK_BRANCH)
        self.assertEqual(layout.record_branch(repo), FORK_BRANCH, "scope: the extras file does not name the fork")
        self.assertEqual(self.reader()(repo), ("origin/" + FORK_BRANCH, None))

    def test_a_record_branch_key_that_is_no_branch_name_gives_a_reason_and_no_ref(self):
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        repo = self.make_repo("bad-key", record_branch="records fork")
        with self.assertRaises(layout.BranchNameError, msg="scope: layout.record_branch must reject the key"):
            layout.record_branch(repo)
        self.assertEqual(self.reader()(repo), (None, "unreadable: BranchNameError"))

    def test_the_store_ref_constant_is_gone(self):
        self.assertFalse(hasattr(ruled_store, "STORE_REF"),
                         "lint/ruled_store.py still holds STORE_REF: the store ref comes from the record branch key")


class ForkRecordBranchReadTests(RepoCase):
    """The readers that take no ref read the record branch the layout extras key names: read_store, store_commit and
    step_statuses. Each repo holds a decoy on the default ref and the real content on the fork's origin ref, so a read of
    the default answers differently. Cost: git starts in its own repo under this run's folder. Writes only there."""

    def test_read_store_with_no_ref_reads_the_fork_store(self):
        repo = self.make_repo("read", store=fixture.ruling_files({"default-only": fixture.entry("default-only")}),
                              record_branch=FORK_BRANCH)
        fixture.point_ref(repo, FORK_REF, fixture.ruling_files({"fork-only": fixture.entry("fork-only")}), self.root)
        self.assertEqual(ids(ruled_store.read_store(repo, FORK_REF)[0]), ["fork-only"],
                         "control: the fork ref does not hold fork-only")
        self.assertEqual(ids(ruled_store.read_store(repo)[0]), ["fork-only"],
                         "read_store with no ref read the default store, not the record branch the key names")

    def test_store_commit_with_no_ref_names_the_fork_store_commit(self):
        repo = self.make_repo("commit", store=fixture.ruling_files({"default-only": fixture.entry("default-only")}),
                              record_branch=FORK_BRANCH)
        fork = fixture.point_ref(repo, FORK_REF, fixture.ruling_files({"fork-only": fixture.entry("fork-only")}), self.root)
        self.assertEqual(ruled_store.store_commit(repo, FORK_REF), fork, "control: the fork ref does not name its commit")
        self.assertEqual(ruled_store.store_commit(repo), fork,
                         "store_commit with no ref named the default store's commit, not the record branch the key names")

    def test_step_statuses_with_no_ref_reads_the_fork_steps(self):
        repo = self.make_repo("steps", store=step_file("alpha", "open"), record_branch=FORK_BRANCH)
        fixture.point_ref(repo, FORK_REF, step_file("alpha", "done"), self.root)
        self.assertEqual(fixture.git(repo, "cat-file", "-t", FORK_REF + ":" + STEP_FILE % "alpha"), "blob",
                         "control: the fork ref does not hold the step alpha")
        self.assertEqual(ruled_store.step_statuses(repo, ["alpha"]), {"alpha": "done"},
                         "step_statuses with no ref read the default ref's steps, not the record branch the key names")


class BadRecordBranchKeyReadTests(RepoCase):
    """A record-branch key that is no branch name (lint/layout.py BranchNameError) gives each reader that takes no ref its
    unreadable answer, though the default ref holds a readable store and a done step. Cost: the repo's own git starts only.
    Writes only under this run's folder."""

    def bad_repo(self, name):
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        store = {**fixture.ruling_files({"default-only": fixture.entry("default-only")}), **step_file("alpha", "done")}
        repo = self.make_repo(name, store=store, record_branch="records fork")
        self.assertEqual(fixture.git(repo, "cat-file", "-t", fixture.STORE_REF + ":" + RULINGS_DIR + "/default-only.json"),
                         "blob", "control: the default ref does not hold the ruling")
        with self.assertRaises(layout.BranchNameError, msg="scope: layout.record_branch must reject the key"):
            layout.record_branch(repo)
        return repo

    def test_store_commit_with_no_ref_is_none(self):
        repo = self.bad_repo("commit")
        self.assertIsNone(ruled_store.store_commit(repo), "a rejected record-branch key still named the default store's commit")

    def test_read_store_with_no_ref_is_unreadable(self):
        repo = self.bad_repo("read")
        self.assertEqual(ruled_store.read_store(repo), ([], "unreadable"),
                         "a rejected record-branch key still read the default store")

    def test_ruled_entries_with_no_ref_is_empty(self):
        repo = self.bad_repo("entries")
        self.assertEqual(ruled_store.ruled_entries(repo), [], "a rejected record-branch key still returned the default store's rulings")

    def test_step_statuses_with_no_ref_is_empty(self):
        repo = self.bad_repo("steps")
        self.assertEqual(ruled_store.step_statuses(repo, ["alpha"]), {},
                         "a rejected record-branch key still read the default ref's step statuses")


RULINGS_FULL = 40  # a full-size ruling folder: the count reads every file, not a first page of names


def store_ref_of(repo):
    """The store ref that lint/ruled_store.py derives for this repo. A home with no such name fails as an assert that names it."""
    fn = getattr(ruled_store, "store_ref", None)
    if not callable(fn):
        raise AssertionError("scope: lint/ruled_store.py holds no store_ref, the one place the store ref is derived")
    return fn(repo)[0]


class StepBlobTests(RepoCase):
    """step_blob in lint/ruled_store.py: the bytes of one step file at a ref, or None when the file or the ref is missing.
    Cost: one git start (_batch_blobs) in its own repo under this run's folder. Writes only there, which teardown removes."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "step_blob", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no step_blob, the one reader of a step file at a ref")
        return fn

    def test_returns_the_step_file_bytes_at_the_ref(self):
        repo = self.make_repo("present", store=step_tree("alpha"))
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "alpha"), "blob")
        self.assertEqual(self.reader()(repo, store_ref_of(repo), "alpha"),
                         step_tree("alpha")[STEP_FILE % "alpha"].encode("utf-8"))

    def test_a_step_missing_at_the_ref_gives_none(self):
        repo = self.make_repo("missing-step", store=step_tree("alpha"))
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + STEP_FILE % "alpha"), "blob",
                         "control: the ref does not hold the step that is present")
        self.assertIsNone(self.reader()(repo, store_ref_of(repo), "beta"))

    def test_a_ref_that_is_missing_gives_none(self):
        repo = self.make_repo("no-ref", store=None)
        self.assertEqual(fixture.git(repo, "for-each-ref", "--format=%(refname)", STORE_REF), "",
                         "control: the repo holds the store ref")
        self.assertIsNone(self.reader()(repo, store_ref_of(repo), "alpha"))


class RulingFileCountTests(RepoCase):
    """ruling_file_count in lint/ruled_store.py: the `*.json` names in the ruling folder at a ref, 0 when git fails.
    Cost: one git start (ls-tree) in its own repo under this run's folder. Writes only there, which teardown removes."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "ruling_file_count", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no ruling_file_count, the one count of the ruling folder")
        return fn

    def test_counts_each_json_ruling_file_and_no_other_name(self):
        store = fixture.ruling_files({"alpha": entry("alpha"), "beta": entry("beta")})
        store[RULINGS_DIR + "/README.txt"] = "not a ruling\n"
        repo = self.make_repo("json-and-other", store=store)
        listing = fixture.git(repo, "ls-tree", "--name-only", STORE_REF, ruled_store.STORE_DIR)
        self.assertEqual(len(listing.splitlines()), 3, "control: the ruling folder does not list three names: %r" % listing)
        self.assertEqual(self.reader()(repo, store_ref_of(repo)), 2)

    def test_a_folder_with_no_json_name_counts_zero(self):
        repo = self.make_repo("no-json", store={RULINGS_DIR + "/README.txt": "no rulings yet\n"})
        self.assertEqual(fixture.git(repo, "cat-file", "-t", STORE_REF + ":" + RULINGS_DIR), "tree",
                         "control: the ruling folder is not at the ref")
        self.assertEqual(self.reader()(repo, store_ref_of(repo)), 0)

    def test_a_ref_that_is_missing_counts_zero(self):
        repo = self.make_repo("no-ref", store=None)
        self.assertEqual(fixture.git(repo, "for-each-ref", "--format=%(refname)", STORE_REF), "",
                         "control: the repo holds the store ref")
        self.assertEqual(self.reader()(repo, store_ref_of(repo)), 0)

    def test_a_full_size_store_counts_every_json_ruling_file(self):
        store = fixture.ruling_files({"r%02d" % n: entry("r%02d" % n) for n in range(RULINGS_FULL)})
        store[RULINGS_DIR + "/README.txt"] = "not a ruling\n"
        repo = self.make_repo("full", store=store)
        self.assertEqual(self.reader()(repo, store_ref_of(repo)), RULINGS_FULL)


class RecordLinesTests(RepoCase):
    """record_lines in lint/ruled_store.py: the rows of a git grep of the step folder and the ruled store at one commit, as
    ([path, line number, stripped text] rows, None), or (None, reason) when the run failed. The run is the caller's. The
    cases pass one that starts git in the repo and answers a non-zero exit as its reason, as lint/search_claims.py _child
    does. Cost: one git grep in each case's repo under this run's folder. Writes only into that folder, which teardown removes."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "record_lines", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no record_lines, the one place the record-branch lines are read")
        return fn

    def runner(self, repo, argvs):
        """A run for record_lines: it records each argv in `argvs`, then starts git in `repo`. A non-zero exit answers the reason."""
        def run(argv):
            argvs.append(list(argv))
            done = subprocess.run(argv, cwd=repo, capture_output=True, text=True, env=ENV)
            return "git exited %d" % done.returncode if done.returncode else done
        return run

    def test_each_line_of_the_steps_and_the_rulings_is_one_row_with_its_number(self):
        store = {
            STEP_FILE % "alpha": '{\n  "why": "Prune: the alpha step."\n}\n',
            "roadmap/rulings/own-ruling.json": '{"words": "Prune: the ruling."}\n',
            "roadmap/other/note.txt": "prune outside both folders\n",
        }
        repo = self.make_repo("rows", store=store)
        sha = fixture.git(repo, "rev-parse", STORE_REF)
        argvs = []
        rows, reason = self.reader()(sha, self.runner(repo, argvs))
        self.assertEqual(argvs, [["git", "grep", "-n", "-e", "", sha, "--", "roadmap/data/steps", "roadmap/rulings/"]],
                         "the git grep argv of the one read")
        self.assertIsNone(reason, "a read that holds lines gave a reason: %r" % reason)
        self.assertEqual(sorted(rows), sorted([
            ["roadmap/data/steps/alpha.json", "1", "{"],
            ["roadmap/data/steps/alpha.json", "2", '"why": "Prune: the alpha step."'],
            ["roadmap/data/steps/alpha.json", "3", "}"],
            ["roadmap/rulings/own-ruling.json", "1", '{"words": "Prune: the ruling."}'],
        ]), "the rows of the two folders, numbered and stripped; the note outside both folders is no row")

    def test_a_commit_with_no_line_in_either_folder_reads_as_no_row_and_no_reason(self):
        repo = self.make_repo("empty", store={"roadmap/other/note.txt": "prune outside both folders\n"})
        sha = fixture.git(repo, "rev-parse", STORE_REF)
        self.assertEqual(self.reader()(sha, self.runner(repo, [])), ([], None))

    def test_a_run_that_fails_gives_its_reason_and_no_rows(self):
        reason = "git exited 128: fatal: bad object"
        self.assertEqual(self.reader()("a" * 40, lambda argv: reason), (None, reason))


class RulingRefLinesTests(RepoCase):
    """ruling_ref_lines in lint/ruled_store.py: the `"ref":` lines of the ruled store, one git grep over the refs the caller
    names, as ([(ruling id, line text), ...], None). A line text is what git prints after `<ref>:roadmap/rulings/<id>.json:`,
    unstripped. The run is the caller's: it returns a CompletedProcess (returncode, stdout, stderr), or a reason string when
    git cannot start. Cost: one git grep in each case's repo under this run's folder. Writes only into that folder, which
    teardown removes."""

    REFS = ("refs/heads/roadmap", "refs/remotes/origin/roadmap")  # local first, as the hook lists them today
    LINE = '  "ref": "docs/decisions/one.md"'

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "ruling_ref_lines", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no ruling_ref_lines, the one place the ruled store's ref lines are read")
        return fn

    def runner(self, repo, argvs):
        """A run for ruling_ref_lines: it records each argv in `argvs`, then starts git in `repo` and returns the CompletedProcess."""
        def run(argv):
            argvs.append(list(argv))
            return subprocess.run(argv, cwd=repo, capture_output=True, encoding="utf-8", errors="replace", env=ENV)
        return run

    def ref_repo(self, name, refs):
        """A repo whose refs each hold the ruled store files in `refs` ({ref: {path: text}})."""
        repo = fixture.init_repo(os.path.join(self.root, name))
        for ref, files in refs.items():
            fixture.point_ref(repo, ref, files, self.root)
        return repo

    def test_each_ref_line_on_each_ref_is_one_row_with_its_ruling_id(self):
        local = {"roadmap/rulings/r1.json": '{\n%s\n}\n' % self.LINE}
        origin = {"roadmap/rulings/r1.json": '{\n%s\n}\n' % self.LINE,
                  "roadmap/rulings/r2.json": '{\n  "ref": "docs/decisions/two.md"\n}\n'}
        repo = self.ref_repo("two-refs", {self.REFS[0]: local, self.REFS[1]: origin})
        argvs = []
        rows, reason = self.reader()(self.REFS, self.runner(repo, argvs))
        # copy-of: lint/ruled_store.py: the test pins the exact git grep argv
        self.assertEqual(argvs, [["git", "grep", "-I", "--no-color", "-e", '"ref":', *self.REFS, "--", ruled_store.STORE_DIR.rstrip("/")]],
                         "the git grep argv of the one read")
        self.assertIsNone(reason, "a read that holds ref lines gave a reason: %r" % reason)
        self.assertEqual(sorted(rows), sorted([("r1", self.LINE), ("r1", self.LINE),
                                               ("r2", '  "ref": "docs/decisions/two.md"')]),
                         "one row per ref line on each ref: the local r1, the origin r1 and the origin r2")

    def test_a_ref_with_no_ref_line_gives_no_row_and_no_reason(self):
        repo = self.ref_repo("no-line", {self.REFS[0]: {"roadmap/rulings/r1.json": '{\n  "id": "r1"\n}\n'}})
        with self.subTest("a ruling file with no ref line"):
            self.assertEqual(self.reader()(self.REFS[:1], self.runner(repo, [])), ([], None))
        repo = self.ref_repo("no-folder", {self.REFS[0]: {"roadmap/other/note.txt": "ref outside the folder\n"}})
        with self.subTest("no rulings folder on the ref"):
            self.assertEqual(self.reader()(self.REFS[:1], self.runner(repo, [])), ([], None))

    def test_an_error_exit_or_stderr_gives_the_reason_with_stderr_on_one_line_and_cut_at_120(self):
        cases = (
            (128, "fatal: bad object\n", "unreadable: git grep exit 128: fatal: bad object"),
            (1, "error: could not read blob\n", "unreadable: git grep exit 1: error: could not read blob"),
            (0, "warning:  split\n   lines\n", "unreadable: git grep exit 0: warning: split lines"),
            (128, "e" * 200 + "\n", "unreadable: git grep exit 128: " + "e" * 120),
        )
        for code, err, reason in cases:
            with self.subTest(exit=code, stderr=err[:24]):
                done = subprocess.CompletedProcess(["git"], code, "", err)
                self.assertEqual(self.reader()(self.REFS, lambda argv: done), (None, reason))

    def test_a_reason_string_from_run_comes_back_as_the_reason(self):
        self.assertEqual(self.reader()(self.REFS, lambda argv: "git exited 1"), (None, "git exited 1"))

    def test_a_line_outside_the_ruled_store_folder_or_with_no_ref_is_odd(self):
        odd = (
            'refs/heads/roadmap:roadmap/rulings/sub/r1.json:  "ref": "docs/decisions/one.md"\n',
            'roadmap/rulings/r1.json:  "ref": "docs/decisions/one.md"\n',
        )
        for line in odd:
            with self.subTest(line=line[:40]):
                done = subprocess.CompletedProcess(["git"], 0, line, "")
                self.assertEqual(self.reader()(self.REFS, lambda argv: done), (None, "unreadable: odd git grep line"))


class StepSlugTests(unittest.TestCase):
    """step_slug in lint/ruled_store.py: the file name without its extension for a path under the step folder, else None.
    The ids are those lint/search_claims.py gave a step before the move: any file under the folder. No git, no file."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "step_slug", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no step_slug, the one place a step's id is made")
        return fn

    def test_a_step_file_gives_its_name_without_the_last_extension(self):
        self.assertEqual(self.reader()(STEP_FOLDER + "/alpha.v2.json"), "alpha.v2")

    def test_a_file_in_a_subfolder_of_the_steps_folder_gives_its_own_name(self):
        self.assertEqual(self.reader()(STEP_FOLDER + "/sub/beta.json"), "beta")

    def test_a_ruling_gives_none(self):
        self.assertIsNone(self.reader()("roadmap/rulings/own-ruling.json"))

    def test_a_folder_that_only_starts_with_the_steps_name_gives_none(self):
        self.assertIsNone(self.reader()(STEP_FOLDER + "X/alpha.json"))


def tearDownModule():
    for folder in _RUN:
        shutil.rmtree(folder, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


def growth_cli(argv):
    """`--base REF`: the KEPT growth check of REF..HEAD in this repo, which CI runs on a pull request with REF = origin/<base>.
    Exit 0 when clear, 1 when a pair is added that no commit of the range names, 2 when git cannot read the range.
    Cost: 1 git log and 2 git show, no file written, once per pull request."""
    if len(argv) != 2 or argv[0] != "--base":
        print("usage: test_ruled_store.py --base REF", file=sys.stderr)
        return 2
    state, detail = growth_check(REPO, argv[1])
    if state == "unknown":
        print("unknown: " + detail)
        return 2
    if detail:
        print("KEPT adds a pair that no Reader-added line in %s..HEAD names: %s"
              % (argv[1], ", ".join("%s::%s" % pair for pair in detail)))
        return 1
    print("KEPT growth is clear for %s..HEAD" % argv[1])
    return 0


class StepPathTests(unittest.TestCase):
    """step_path in lint/ruled_store.py: the repo path of a step file, STEP_DIR plus the slug plus `.json`. It is the one
    place a hook makes a step file's path, and a hook calls it at each read. No git, no file."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "step_path", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no step_path, the one place a step file's path is made")
        return fn

    def test_a_slug_gives_its_json_file_under_the_step_folder(self):
        self.assertEqual(self.reader()("alpha"), "roadmap/data/steps/alpha.json")

    def test_step_dir_is_the_roadmap_data_steps_folder(self):
        self.assertEqual(ruled_store.STEP_DIR, "roadmap/data/steps/",
                         "lint/ruled_store.py moved STEP_DIR off the record branch's step folder")


class StepFileTests(unittest.TestCase):
    """is_step_file in lint/ruled_store.py: True when a path, slash-normalised, ends in the step folder and one name with
    `.json`, at the string start or after a `/`. The expected answers are written out row by row. No git, no file."""

    def reader(self):
        """The home's reader. Checked present first, so a home with no such name fails as an assert, not an AttributeError."""
        fn = getattr(ruled_store, "is_step_file", None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no is_step_file, the one test of a path as a step file")
        return fn

    def test_a_step_file_path_is_judged_a_step_file(self):
        fn = self.reader()
        for path in ("roadmap/data/steps/alpha.json",
                     "/home/user/repo/roadmap/data/steps/alpha.json",  # absolute
                     "roadmap/data/steps/a.b.json",                     # a name with a dot
                     "roadmap\\data\\steps\\alpha.json"):               # a Windows path, slash-normalised first
            with self.subTest(path=path):
                self.assertIs(fn(path), True, "%r is a step file, but is_step_file says no" % path)

    def test_a_path_outside_the_step_file_shape_is_not_judged_one(self):
        fn = self.reader()
        for path in ("roadmap/data/steps/sub/alpha.json",  # a folder under the step folder
                     "roadmap/data/topics/alpha.json",     # another folder
                     "roadmap/data/steps/alpha.txt",       # another extension
                     "roadmap/data/steps/alpha.json.bak",  # .json is not the end of the name
                     "xroadmap/data/steps/alpha.json",     # the folder name begins inside a word
                     "roadmap/data/steps/.json",           # no name before .json
                     ""):                                  # the empty path
            with self.subTest(path=path):
                self.assertIs(fn(path), False, "%r is not a step file, but is_step_file says yes" % path)


class StepNamesGoneTests(unittest.TestCase):
    """The step names the hooks held before step_path: hooks/override.py's STEP_REF and STEP_DIR, hooks/feedback_guard.py's
    STEP_PATH, and hooks/guard_merge.py's _STEP_FILE. Each spells a path that lint/ruled_store.py now makes or judges, so none
    may stay as a module name. The hooks load as modules from hooks/ on the path this file sets. skills/roadmap/build.py
    loads by its path, so no import path is needed for it. No git, no file."""

    def test_override_holds_no_step_ref(self):
        override = importlib.import_module("override")
        self.assertFalse(hasattr(override, "STEP_REF"), "hooks/override.py still holds STEP_REF, a second spelling of the record ref")

    def test_override_holds_no_step_dir(self):
        override = importlib.import_module("override")
        self.assertFalse(hasattr(override, "STEP_DIR"), "hooks/override.py still holds STEP_DIR, a second spelling of the step folder")

    def test_feedback_guard_holds_no_step_path(self):
        guard = importlib.import_module("feedback_guard")
        self.assertFalse(hasattr(guard, "STEP_PATH"), "hooks/feedback_guard.py still holds STEP_PATH, a second spelling of the step file path")

    def test_guard_merge_holds_no_step_file(self):
        guard = importlib.import_module("guard_merge")
        self.assertFalse(hasattr(guard, "_STEP_FILE"),
                         "hooks/guard_merge.py still holds _STEP_FILE, a second spelling of the step file pattern")

    def test_build_holds_no_blob_batch_parser(self):
        # The one parser of a `cat-file --batch` answer is the home's; build.py starts no batch read of its own.
        with open(os.path.join(REPO, "skills", "roadmap", "build.py"), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        lines = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Constant) and node.value == "--batch"]
        self.assertEqual(lines, [], "skills/roadmap/build.py starts a cat-file --batch of its own, at these lines")

    def test_build_holds_no_data_constant(self):
        spec = importlib.util.spec_from_file_location("roadmap_build_under_test", os.path.join(REPO, "skills", "roadmap", "build.py"))
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        self.assertFalse(hasattr(build, "DATA"),
                         "skills/roadmap/build.py still holds DATA, a second spelling of the roadmap data folder")


class StepFolderHomeTests(RepoCase):
    """step_folder and folder_step_files in lint/ruled_store.py: the step folder that the ROADMAP_STEPS_FOLDER variable names,
    and each `*.json` file of a folder as (slug, parsed value, error text), in file-name order. Each case gets the reader and
    the variable's name from the home inside the case, so a home with no such name fails as an assert, not at import.
    Cost: no process. Writes only under this case's folder, which teardown removes."""

    def reader(self, name):
        fn = getattr(ruled_store, name, None)
        self.assertTrue(callable(fn), "lint/ruled_store.py holds no %s, so the step folder is not read through the home" % name)
        return fn

    def env_name(self):
        name = getattr(ruled_store, "STEP_FOLDER_ENV", None)
        self.assertIsInstance(name, str, "lint/ruled_store.py holds no STEP_FOLDER_ENV, the name of the step folder variable")
        return name

    def steps_folder(self):
        folder = os.path.join(self.root, "steps")
        os.makedirs(folder)
        return folder

    def write(self, folder, name, text):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_step_folder_gives_the_env_folder_when_set(self):
        fn = self.reader("step_folder")
        folder = self.steps_folder()
        with mock.patch.dict(os.environ, {self.env_name(): folder}):
            self.assertEqual(fn(), folder, "step_folder did not give the folder the variable names")

    def test_step_folder_is_none_when_the_env_is_unset_or_empty(self):
        fn = self.reader("step_folder")
        env = self.env_name()
        with mock.patch.dict(os.environ):
            os.environ.pop(env, None)
            self.assertIsNone(fn(), "step_folder gave a folder with the variable unset")
            os.environ[env] = ""
            self.assertIsNone(fn(), "step_folder gave a folder with the variable empty")

    def test_folder_step_files_orders_by_file_name_so_a_dash_file_comes_before_its_plain_file(self):
        fn = self.reader("folder_step_files")
        folder = self.steps_folder()
        self.write(folder, "a.json", '{"status": "open"}')
        self.write(folder, "a-b.json", '{"status": "done"}')
        self.assertEqual(fn(folder), [("a-b", {"status": "done"}, None), ("a", {"status": "open"}, None)],
                         "folder_step_files did not list the files in file-name order")

    def test_an_unreadable_or_non_json_file_gives_its_error_text_and_no_value(self):
        fn = self.reader("folder_step_files")
        folder = self.steps_folder()
        self.write(folder, "good.json", '{"status": "open"}')
        self.write(folder, "broken.json", "{not json")
        os.makedirs(os.path.join(folder, "gone.json"))  # a folder under a .json name: opening it fails
        got = {slug: (value, error) for slug, value, error in fn(folder)}
        self.assertEqual(got.get("good"), ({"status": "open"}, None), "a readable file lost its value beside a bad one")
        for slug in ("broken", "gone"):
            self.assertIn(slug, got, "folder_step_files left out %s.json" % slug)
            value, error = got[slug]
            self.assertIsNone(value, "%s.json gave a parsed value" % slug)
            self.assertTrue(error, "%s.json gave no error text" % slug)

    def test_a_missing_folder_or_a_file_in_its_place_raises_oserror(self):
        fn = self.reader("folder_step_files")
        with self.assertRaises(OSError, msg="a missing folder gave no OSError"):
            fn(os.path.join(self.root, "no-such-steps"))
        self.write(self.root, "a-file", "x")
        with self.assertRaises(OSError, msg="a file in place of the folder gave no OSError"):
            fn(os.path.join(self.root, "a-file"))

    def test_has_step_is_os_path_exists_of_the_slugs_json_file(self):
        fn = self.reader("has_step")
        folder = self.steps_folder()
        self.write(folder, "foo.json", '{"status": "open"}')
        self.assertTrue(fn(folder, "foo"), "has_step did not find foo.json for the slug foo")
        self.assertFalse(fn(folder, "bar"), "has_step found bar.json, which the folder does not hold")
        self.assertEqual(fn(folder, "Foo"), os.path.exists(os.path.join(folder, "Foo.json")),
                         "has_step(folder, 'Foo') is not os.path.exists of Foo.json on this disk")


class RoadmapDataFolderTests(RepoCase):
    """data_names, data_files and has_data_dir in lint/ruled_store.py: the `*.json` files directly under a roadmap data folder,
    read from a git ref or from a checkout, and whether a checkout holds the data folder. Each case builds its files under
    this case's folder. Starts git only for data_names. Writes only under this case's folder, which teardown removes."""

    def write(self, root, rel, text):
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_data_names_skips_nested_folders_and_files_that_are_not_json(self):
        repo = self.make_repo("nested", store={
            "roadmap/data/steps/a.json": "{}\n",
            "roadmap/data/steps/sub/b.json": "{}\n",
            "roadmap/data/steps/c.txt": "x\n",
        })
        self.assertEqual(ruled_store.data_names(repo, fixture.STORE_REF, "steps"), ["roadmap/data/steps/a.json"],
                         "data_names listed a file in a nested folder, or a file that is not `*.json`")

    def test_data_names_is_none_when_git_cannot_read_the_ref(self):
        repo = self.make_repo("bad-ref", store={"roadmap/data/steps/a.json": "{}\n"})
        self.assertIsNone(ruled_store.data_names(repo, "refs/remotes/origin/no-such-ref", "steps"),
                          "data_names gave a list for a ref git cannot read, not None")

    def test_data_names_comes_back_sorted(self):
        repo = self.make_repo("sorted", store={
            "roadmap/data/steps/b.json": "{}\n",
            "roadmap/data/steps/c.json": "{}\n",
            "roadmap/data/steps/a.json": "{}\n",
        })
        self.assertEqual(ruled_store.data_names(repo, fixture.STORE_REF, "steps"),
                         ["roadmap/data/steps/a.json", "roadmap/data/steps/b.json", "roadmap/data/steps/c.json"],
                         "data_names did not return the file names in sorted order")

    def test_data_files_lists_the_json_files_of_the_folder_sorted(self):
        checkout = os.path.join(self.root, "checkout")
        self.write(checkout, "roadmap/data/steps/b.json", "{}\n")
        self.write(checkout, "roadmap/data/steps/a.json", "{}\n")
        self.write(checkout, "roadmap/data/steps/notes.txt", "x\n")
        self.assertEqual(ruled_store.data_files(checkout, "steps"),
                         ["roadmap/data/steps/a.json", "roadmap/data/steps/b.json"],
                         "data_files did not list the folder's json files in sorted order as repo-relative paths")

    def test_data_files_is_empty_for_a_folder_the_checkout_does_not_hold(self):
        checkout = os.path.join(self.root, "empty-checkout")
        os.makedirs(checkout)
        self.assertEqual(ruled_store.data_files(checkout, "topics"), [],
                         "data_files gave files for a folder the checkout does not hold, not []")

    def test_has_data_dir_is_true_only_where_the_data_folder_is(self):
        with_data = os.path.join(self.root, "with-data")
        self.write(with_data, "roadmap/data/steps/a.json", "{}\n")
        without = os.path.join(self.root, "without-data")
        os.makedirs(without)
        self.assertTrue(ruled_store.has_data_dir(with_data),
                        "has_data_dir is False for a checkout that holds roadmap/data")
        self.assertFalse(ruled_store.has_data_dir(without),
                         "has_data_dir is True for a checkout that holds no roadmap/data")


class StepFirstCommitsTests(RepoCase):
    """step_first_commits in lint/ruled_store.py: each step file's first-add time on a ref, which is the author date, as a
    tz-aware datetime, of the commit that first added it. The fixture gives each commit its author date. Starts git only.
    Writes only under this case's folder, which teardown removes."""

    def test_the_first_add_time_wins_over_a_later_edit(self):
        repo = self.make_repo("first-add")
        first = fixture.point_ref(repo, "refs/heads/rec", {"roadmap/data/steps/alpha.json": '{"status": "open"}\n'},
                                  self.root, author="2026-11-10T09:00:00+00:00")
        fixture.point_ref(repo, "refs/heads/rec", {"roadmap/data/steps/alpha.json": '{"status": "done"}\n'}, self.root,
                          parents=(first,), author="2026-11-12T09:00:00+00:00")
        self.assertEqual(ruled_store.step_first_commits(repo, "refs/heads/rec"),
                         {"alpha": datetime.fromisoformat("2026-11-10T09:00:00+00:00")},
                         "step_first_commits did not give the author time of the commit that first added alpha.json")

    def test_a_ref_git_cannot_read_gives_none(self):
        repo = self.make_repo("bad-ref")
        self.assertIsNone(ruled_store.step_first_commits(repo, "refs/heads/no-such-ref"),
                          "step_first_commits gave a dict for a ref git cannot read, not None")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--base"]:
        sys.exit(growth_cli(sys.argv[1:]))
    unittest.main(verbosity=2)
