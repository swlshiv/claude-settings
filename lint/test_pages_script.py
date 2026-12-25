#!/usr/bin/env python3
"""Cases for .github/scripts/pages.py, the script that writes the generated pages (docs/records.md and docs/catalog.md) to the
orphan branch `pages` after each push to main (decision records-index-at-merge).

Run: python3 lint/test_pages_script.py -v
CI: the step "Pages script fixture suite" runs this file. This suite does not change checks.yml.

Each case makes a bare origin whose main holds a fixture tree, and a clone of it. The script runs in the clone. Each read is of the
bare origin: its `pages` ref, that commit's parents, files and message, and main's tip. Never the clone's origin/main. The real
generator (lint/hook_catalog.py) runs through GENERATOR, so the pages are the ones the generator writes. The fixture tree is
test_hook_catalog's files() and RULED, imported, not copied.

Cases:
  FirstRuns: the first run makes a root commit of the pages only; a second run on a new main commit has the first as its
    parent; a re-run of one commit pushes nothing; a site with nothing to publish pushes nothing; a site with 25 records
    publishes every row.
  CatalogParts: a catalog part (a hooks/, skills/ or mods/ folder) gets the catalog only with a settings.json: with none, the run
    publishes its records page alone, exit 0.
  ConceptPages: the concept page goes to the pages branch beside the records and catalog pages, in one commit, filled from the
    store; a run whose generator writes no concept page while the branch holds one is UNKNOWN (exit 2) and pushes nothing.
  Refusals: main is never written, also when PAGES_BRANCH is the base branch; a branch name that is not plain is refused.
  UNKNOWN: a missing LINK_BASE and a generator that exits 2 are UNKNOWN (exit 2) and push nothing; a rejected push is exit 1 and
    `pages: failed:`.
  Failures: a generator that exits 1 is `pages: failed:` with exit 1 and pushes nothing.
  Tokens: the generator's environment holds no GH_TOKEN; the token header rides on the calls to origin alone (the git calls are logged by a
    shim on PATH, POSIX only).
  Links: the records page's links are absolute; a relative link in a gist is made absolute; a link inside a code span stays.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, ".github", "scripts", "pages.py")
REAL_GENERATOR = os.path.join(HERE, "hook_catalog.py")
sys.path.insert(0, HERE)

import _test_git  # noqa: E402  the one home of the test-run commit-signing opt-out, applied to the script's env
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _nowindow  # noqa: E402  the limit and the time of git's silence stop (hooks/_nowindow.py)
import ruled_store  # noqa: E402  the git location variables a fixture must not inherit
from test_hook_catalog import AT, RULED, concept_entry, concept_page, files, fixture_git, put, skill_md  # noqa: E402  the catalog suite's fixture tree and helpers, not a copy

RUN_DIR = _test_temp.run_folder()
PAGES = ("docs/catalog.md", "docs/records.md")  # the two pages the generator writes for this fixture
BASE = "https://github.example/o/r/blob/main"  # the LINK_BASE every case uses, with no trailing slash
# The script's own variables. A case sets the ones it needs; the rest are removed from the child's environment.
SCRIPT_ENV = ("GH_TOKEN", "LINK_BASE", "PAGES_BRANCH", "BASE_BRANCH", "GENERATOR")
REAL_GIT = shutil.which("git")  # resolved before a shim is put first on PATH
# A stand-in generator that writes one page: whether its environment holds a GH_TOKEN, as the page's text.
ENV_WRITER = (
    "import os, sys\n"
    "out = sys.argv[sys.argv.index('--out') + 1]\n"
    "os.makedirs(os.path.join(out, 'docs'), exist_ok=True)\n"
    "with open(os.path.join(out, 'docs', 'env.md'), 'w', encoding='utf-8') as handle:\n"
    "    handle.write('# env\\n' + repr(os.environ.get('GH_TOKEN')))\n")


def clean_env():
    """os.environ without git's location variables, as fixture_git reads it: an outer repo never answers for a fixture."""
    return {key: value for key, value in os.environ.items() if key not in ruled_store.STRIPPED}


def script_env(**over):
    """The environment of one script run. Each `over` key sets that variable; None removes it. Git's location variables are removed."""
    env = {key: value for key, value in clean_env().items() if key not in SCRIPT_ENV}
    env.update({"LINK_BASE": BASE + "/", "PAGES_BRANCH": "pages", "BASE_BRANCH": "main", "GENERATOR": REAL_GENERATOR})
    for key, value in over.items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    return _test_git.apply(env)


def bare_git(bare, *args):
    """-> (exit code, stdout) of one git read in the bare origin."""
    done = subprocess.run(["git", "-C", bare, *args], capture_output=True, text=True, env=clean_env(), check=False, timeout=60)
    return done.returncode, done.stdout.strip()


class Pages(unittest.TestCase):
    """The shared fixture: a bare origin whose main holds the tree `spec`, and a clone of it that the script runs in."""

    def origin(self, spec):
        home = tempfile.mkdtemp(prefix="pages_", dir=RUN_DIR)
        self.addCleanup(shutil.rmtree, home, True)
        self.home = home
        self.bare = os.path.join(home, "origin.git")
        self.clone = os.path.join(home, "clone")
        work = os.path.join(home, "work")
        os.makedirs(work)
        fixture_git(work, "init", "-q")
        fixture_git(work, "symbolic-ref", "HEAD", "refs/heads/main")
        for rel, text in spec.items():
            put(work, rel, text)
        fixture_git(work, "add", "-A")
        fixture_git(work, "commit", "-q", "--no-verify", "-m", "main")
        fixture_git(home, "init", "-q", "--bare", self.bare)
        fixture_git(self.bare, "symbolic-ref", "HEAD", "refs/heads/main")
        fixture_git(work, "remote", "add", "origin", self.bare)
        fixture_git(work, "push", "-q", "origin", "main")
        fixture_git(home, "clone", "-q", self.bare, self.clone)
        return self.clone

    def advance_main(self, rel, text):
        """One more commit on main, pushed to origin by the fixture's own work tree, then pulled into the clone the script runs in."""
        work = os.path.join(self.home, "work")
        put(work, rel, text)
        fixture_git(work, "add", "-A")
        fixture_git(work, "commit", "-q", "--no-verify", "-m", "next")
        fixture_git(work, "push", "-q", "origin", "main")
        fixture_git(self.clone, "pull", "-q", "--ff-only")

    def run_script(self, **over):
        """-> (exit code, stdout and stderr) of one run of the script in the clone."""
        done = subprocess.run([sys.executable, SCRIPT], cwd=self.clone, env=script_env(**over), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120)
        return done.returncode, done.stdout + done.stderr

    def run_logged(self, **over):
        """-> (exit code, stdout and stderr, the argv line of each git call the script made). A `git` shim first on PATH logs each call,
        then runs the real git. POSIX only: the shim is a shell script."""
        folder = os.path.join(self.home, "shim")
        os.makedirs(folder, exist_ok=True)
        log = os.path.join(folder, "calls.log")
        shim = os.path.join(folder, "git")
        with open(shim, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("#!/bin/sh\nprintf '%s\\n' \"$*\" >> " + shlex.quote(log) + "\nexec " + shlex.quote(REAL_GIT) + " \"$@\"\n")
        os.chmod(shim, 0o755)
        env = script_env(**over)
        env["PATH"] = folder + os.pathsep + env.get("PATH", "")
        done = subprocess.run([sys.executable, SCRIPT], cwd=self.clone, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120)
        calls = []
        if os.path.isfile(log):
            with open(log, encoding="utf-8") as handle:
                calls = handle.read().splitlines()
        return done.returncode, done.stdout + done.stderr, calls

    def main_tip(self):
        return bare_git(self.bare, "rev-parse", "refs/heads/main")[1]

    def pages_tip(self):
        """The commit of the pages branch in the bare origin, or None when it has none."""
        code, out = bare_git(self.bare, "rev-parse", "--verify", "-q", "refs/heads/pages")
        return out if code == 0 else None

    def refs(self):
        return bare_git(self.bare, "for-each-ref", "--format=%(refname) %(objectname)")[1]

    def parents(self, sha):
        return bare_git(self.bare, "rev-list", "--parents", "-n", "1", sha)[1].split()[1:]

    def names(self, sha):
        return set(bare_git(self.bare, "ls-tree", "-r", "--name-only", sha)[1].split())

    def message(self, sha):
        return bare_git(self.bare, "log", "-1", "--format=%B", sha)[1]

    def page(self, sha, rel):
        return bare_git(self.bare, "show", "%s:%s" % (sha, rel))[1]

    def stand_in_generator(self, body):
        path = os.path.join(self.home, "stand-in.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path


RECORDS_FILE = "decisions/ruled.md"
CONCEPT = "docs/concepts/merging.md"  # a concept page: its block is empty on main, so the generator fills it from the store
RULING = "r-one"
# One catalog part per folder kind, each alone in a repo with no settings.json.
CATALOG_PARTS = (
    ("hooks", "hooks/ok.py", '"""Does one thing, plainly."""\nprint("ok")\n'),
    ("skills", "skills/alpha/SKILL.md", skill_md("description: Use when testing alpha.")),
    ("mods", "mods/tw/README.md", "# tw\n\nA mod that does one thing.\n"),
)


def writes(*rels):
    """The body of a stand-in generator: it writes each of `rels` under the --out folder the script gives it, and nothing else."""
    return (
        "import os, sys\n"
        "out = sys.argv[sys.argv.index('--out') + 1]\n"
        "for rel in %r:\n"
        "    path = os.path.join(out, rel)\n"
        "    os.makedirs(os.path.dirname(path), exist_ok=True)\n"
        "    with open(path, 'w', encoding='utf-8') as handle:\n"
        "        handle.write('# ' + rel + '\\n')\n" % (rels,))


class FirstRuns(Pages):
    def test_first_run_publishes_the_pages_as_a_root_commit_naming_its_source(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        main_before = self.main_tip()
        code, out = self.run_script()
        self.assertEqual(code, 0, "the first run exits %d, not 0:\n%s" % (code, out))
        self.assertIn("pages: pushed", out)
        tip = self.pages_tip()
        self.assertIsNotNone(tip, "the first run pushed no pages branch:\n%s" % out)
        self.assertEqual(self.parents(tip), [], "the first pages commit has a parent: it should be a root commit")
        self.assertEqual(self.names(tip), set(PAGES), "the pages commit holds files other than the generated pages")
        self.assertIn("Pages-source: %s" % main_before, self.message(tip), "the commit does not name the main commit it was built from")
        self.assertIn("Built from commit %s" % main_before, self.page(tip, "docs/records.md"), "the records page does not name its commit")
        self.assertEqual(self.main_tip(), main_before, "the run moved main")
        self.assertEqual({line.split()[0] for line in self.refs().splitlines()}, {"refs/heads/main", "refs/heads/pages"},
                         "the run wrote a branch other than main and pages")

    def test_a_second_run_on_a_new_main_commit_has_the_first_pages_commit_as_parent(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        self.assertEqual(self.run_script()[0], 0, "the first run failed: scope")
        first = self.pages_tip()
        self.advance_main("decisions/second.md", RULED.replace("Ruled thing", "Second thing"))
        new_main = self.main_tip()
        code, out = self.run_script()
        self.assertEqual(code, 0, "the second run exits %d, not 0:\n%s" % (code, out))
        second = self.pages_tip()
        self.assertNotEqual(second, first, "a new main commit made no new pages commit:\n%s" % out)
        self.assertEqual(self.parents(second), [first], "the second pages commit does not have the first pages commit as its parent")
        self.assertIn("Built from commit %s" % new_main, self.page(second, "docs/records.md"), "the new page does not name the new main commit")
        self.assertEqual(self.main_tip(), new_main, "the run moved main")

    def test_a_rerun_of_one_commit_pushes_nothing(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        self.assertEqual(self.run_script()[0], 0, "the first run failed: scope")
        first = self.pages_tip()
        code, out = self.run_script()
        self.assertEqual(code, 0, "the re-run exits %d, not 0:\n%s" % (code, out))
        self.assertIn("pages: nothing changed", out)
        self.assertEqual(self.pages_tip(), first, "a re-run of the same commit pushed a new pages commit")

    def test_a_site_with_nothing_to_publish_pushes_nothing(self):
        self.origin({"README.md": "# A repo\n"})
        before = self.refs()
        code, out = self.run_script()
        self.assertEqual(code, 0, "a site with nothing to publish exits %d, not 0:\n%s" % (code, out))
        self.assertIn("pages: nothing to publish", out)
        self.assertIsNone(self.pages_tip(), "a site with nothing to publish pushed a pages branch")
        self.assertEqual(self.refs(), before, "a site with nothing to publish changed a ref")

    def test_a_site_with_25_records_publishes_every_row(self):
        spec = files()
        for n in range(25):
            spec["decisions/rec-%02d.md" % n] = RULED.replace("Ruled thing", "Thing %02d" % n)
        self.origin(spec)
        code, out = self.run_script()
        self.assertEqual(code, 0, "the full-size run exits %d, not 0:\n%s" % (code, out))
        page = self.page(self.pages_tip(), "docs/records.md")
        for n in range(25):
            self.assertIn("| `rec-%02d` |" % n, page, "the records page has no row for rec-%02d" % n)

    def test_a_page_the_generator_stops_writing_is_gone_from_the_branch_in_the_same_commit(self):
        """The first run's generator writes three pages, the next, on a new main commit, writes two. The second commit is one commit on the
        first run's tip and holds the two: the page it stopped writing is not carried into it."""
        self.origin(files(extra={RECORDS_FILE: RULED}))
        code, out = self.run_script(GENERATOR=self.stand_in_generator(writes("docs/records.md", "docs/catalog.md", "docs/extra.md")))
        self.assertEqual(code, 0, "the first run exits %d, not 0:\n%s" % (code, out))
        first = self.pages_tip()
        self.advance_main("README.md", "next\n")
        code, out = self.run_script(GENERATOR=self.stand_in_generator(writes("docs/records.md", "docs/catalog.md")))
        self.assertEqual(code, 0, "the second run exits %d, not 0:\n%s" % (code, out))
        second = self.pages_tip()
        self.assertEqual(self.names(second), {"docs/records.md", "docs/catalog.md"}, "a page the generator stopped writing is still on the branch")
        self.assertNotEqual(second, first, "the second run pushed nothing")
        self.assertEqual(self.parents(second), [first], "the second run's commit is not one commit on the first run's tip")


class CatalogParts(Pages):
    """A catalog part (a hooks/, skills/ or mods/ folder) gets the catalog only with a settings.json. The catalog is read from
    settings.json, so a part with none makes the full run exit 2: such a repo gets its records page alone."""

    def test_a_catalog_part_gets_the_catalog_only_with_a_settings_json(self):
        cases = [("%s/ and no settings.json" % folder, {RECORDS_FILE: RULED, rel: text}, False) for folder, rel, text in CATALOG_PARTS]
        cases.append(("skills/ and a settings.json", files(extra={RECORDS_FILE: RULED}), True))
        for label, spec, settings in cases:
            with self.subTest(label):
                self.origin(spec)
                self.assertEqual("settings.json" in self.names(self.main_tip()), settings,
                                 "scope: the fixture does not match its label: %s" % label)
                code, out = self.run_script()
                self.assertEqual(code, 0, "a catalog part with %s exits %d, not 0:\n%s" % (label, code, out))
                tip = self.pages_tip()
                self.assertIsNotNone(tip, "a catalog part with %s pushed no pages branch:\n%s" % (label, out))
                want = set(PAGES) if settings else {"docs/records.md"}
                self.assertEqual(self.names(tip), want,
                                 "a catalog part with %s publishes %r, not %r" % (label, sorted(self.names(tip)), sorted(want)))
                self.assertIn("[`decisions/ruled.md`](%s/decisions/ruled.md)" % BASE, self.page(tip, "docs/records.md"),
                              "a catalog part with %s: the records page has no row for the record" % label)


class ConceptPages(Pages):
    """The concept pages reach the pages branch with the records and catalog pages, filled by the generator from the store."""

    def roadmap(self, rulings):
        """Give the fixture origin a roadmap branch that holds each ruling, and fetch it into the clone, where the generator reads
        it as origin/roadmap. -> the branch's commit."""
        work = os.path.join(self.home, "work")
        fixture_git(work, "checkout", "-q", "-b", "roadmap-rulings")
        for entry in rulings:
            put(work, "roadmap/rulings/%s.json" % entry["id"], json.dumps(entry))
        fixture_git(work, "add", "-A")
        fixture_git(work, "commit", "-q", "--no-verify", "-m", "rulings")
        fixture_git(work, "push", "-q", "origin", "HEAD:refs/heads/roadmap")
        fixture_git(work, "checkout", "-q", "main")
        fixture_git(self.clone, "fetch", "-q", "origin")
        return bare_git(self.bare, "rev-parse", "refs/heads/roadmap")[1]

    def test_the_concept_page_goes_to_the_pages_branch_beside_the_records_and_catalog_pages_in_one_commit(self):
        self.origin(files(extra={RECORDS_FILE: RULED, CONCEPT: concept_page(["ruling: %s" % RULING], block="")}))
        store = self.roadmap([concept_entry(RULING, AT, "Ruling one.", quote="Ruling one.")])
        code, out = self.run_script()
        self.assertEqual(code, 0, "the first run exits %d, not 0:\n%s" % (code, out))
        tip = self.pages_tip()
        self.assertIsNotNone(tip, "the first run pushed no pages branch:\n%s" % out)
        self.assertEqual(self.names(tip), set(PAGES) | {CONCEPT},
                         "the pages commit does not hold the concept page beside the records and catalog pages: %r" % sorted(self.names(tip)))
        page = self.page(tip, CONCEPT)
        self.assertIn("Built from store commit %s" % store, page, "the concept page does not name the store commit it was built from: %r" % page)
        self.assertIn("Ruling one.", page, "the concept page holds no text of its ruling: %r" % page)
        code, out = self.run_script()
        self.assertEqual(code, 0, "the re-run exits %d, not 0:\n%s" % (code, out))
        self.assertIn("pages: nothing changed", out, "a re-run of the same commit with a concept page did not report no change:\n%s" % out)
        self.assertEqual(self.pages_tip(), tip, "a re-run of the same commit pushed a new pages commit")

    def test_a_run_whose_generator_writes_no_concept_page_while_the_branch_holds_one_is_unknown_and_pushes_nothing(self):
        self.origin(files(extra={RECORDS_FILE: RULED, CONCEPT: concept_page(["ruling: %s" % RULING], block="")}))
        self.roadmap([concept_entry(RULING, AT, "Ruling one.", quote="Ruling one.")])
        code, out = self.run_script()
        self.assertEqual(code, 0, "the first run exits %d, not 0:\n%s" % (code, out))
        tip = self.pages_tip()
        self.assertIsNotNone(tip, "scope: the first run pushed no pages branch:\n%s" % out)
        self.assertIn(CONCEPT, self.names(tip), "scope: the first run must publish the concept page, or the branch holds none to protect")
        self.advance_main("README.md", "next\n")
        code, out = self.run_script(GENERATOR=self.stand_in_generator(writes("docs/records.md", "docs/catalog.md")))
        self.assertEqual(code, 2, "a run whose generator writes no concept page while the branch holds one exits %d, not 2:\n%s" % (code, out))
        self.assertIn("pages: UNKNOWN:", out, "that run prints no UNKNOWN line:\n%s" % out)
        self.assertEqual(self.pages_tip(), tip, "that run moved the pages branch, so the concept page went with the stale tree")


class Refusals(Pages):
    def test_main_is_never_written_when_the_pages_branch_is_the_base_branch(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        before = self.main_tip()
        code, out = self.run_script(PAGES_BRANCH="main")
        self.assertEqual(code, 1, "a pages branch named main is refused with exit 1, not %d:\n%s" % (code, out))
        self.assertIn("pages: refused:", out)
        self.assertEqual(self.main_tip(), before, "the run wrote main: main moved from %s to %s" % (before, self.main_tip()))

    def test_a_branch_name_that_is_not_plain_is_refused_and_nothing_is_pushed(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        for name in ("pages/x", "pages x"):
            with self.subTest(name):
                before = self.refs()
                code, out = self.run_script(PAGES_BRANCH=name)
                self.assertEqual(code, 1, "the branch name %r is not refused with exit 1, got %d:\n%s" % (name, code, out))
                self.assertIn("pages: refused:", out)
                self.assertEqual(self.refs(), before, "the refused branch name %r changed a ref" % name)


class Unknowns(Pages):
    def test_a_missing_link_base_is_unknown_with_exit_2_and_pushes_nothing(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        before = self.refs()
        code, out = self.run_script(LINK_BASE=None)
        self.assertEqual(code, 2, "a missing LINK_BASE is UNKNOWN with exit 2, not %d:\n%s" % (code, out))
        self.assertIn("pages: UNKNOWN:", out, "a missing LINK_BASE does not print an UNKNOWN line:\n%s" % out)
        self.assertEqual(self.refs(), before, "a run with no LINK_BASE changed a ref")

    def test_a_generator_that_exits_2_is_unknown_with_exit_2_and_pushes_nothing(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        before = self.refs()
        stand_in = self.stand_in_generator("import sys\nsys.stderr.write('generator broke\\n')\nsys.exit(2)\n")
        code, out = self.run_script(GENERATOR=stand_in)
        self.assertEqual(code, 2, "a generator that exits 2 makes the run exit %d, not 2:\n%s" % (code, out))
        self.assertIn("pages: UNKNOWN:", out, "a generator that exits 2 does not print an UNKNOWN line:\n%s" % out)
        self.assertEqual(self.refs(), before, "a run whose generator exited 2 changed a ref")

    def test_a_generator_that_writes_no_page_while_the_pages_branch_stands_is_unknown_and_pushes_nothing(self):
        """The branch stands from a first run. On a new main commit the generator writes no page: the old pages would pass as current, so the
        run is UNKNOWN with exit 2, and it pushes nothing."""
        self.origin(files(extra={RECORDS_FILE: RULED}))
        code, out = self.run_script()
        self.assertEqual(code, 0, "the first run exits %d, not 0:\n%s" % (code, out))
        tip = self.pages_tip()
        self.advance_main("README.md", "next\n")
        code, out = self.run_script(GENERATOR=self.stand_in_generator(writes()))
        self.assertEqual(code, 2, "a run that writes no page while the branch stands exits %d, not 2:\n%s" % (code, out))
        self.assertIn("pages: UNKNOWN:", out, "a run that writes no page while the branch stands prints no UNKNOWN line:\n%s" % out)
        self.assertEqual(self.pages_tip(), tip, "a run that writes no page moved the pages branch")

    def test_a_rejected_push_is_exit_1_and_names_the_push(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        before = self.refs()
        hook = os.path.join(self.bare, "hooks", "pre-receive")
        with open(hook, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("#!/bin/sh\necho 'refused by the test origin' >&2\nexit 1\n")
        os.chmod(hook, 0o755)
        code, out = self.run_script()
        self.assertEqual(code, 1, "a rejected push exits %d, not 1:\n%s" % (code, out))
        self.assertIn("pages: failed:", out, "a rejected push does not print the pages: failed: line:\n%s" % out)
        self.assertIn("the push of", out, "a rejected push does not name the push:\n%s" % out)
        self.assertIsNone(self.pages_tip(), "a rejected push left a pages branch")
        self.assertEqual(self.refs(), before, "a rejected push changed a ref")


class Failures(Pages):
    def test_a_generator_that_exits_1_is_failed_with_exit_1_and_pushes_nothing(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        before = self.refs()
        stand_in = self.stand_in_generator("import sys\nsys.stderr.write('generator broke\\n')\nsys.exit(1)\n")
        code, out = self.run_script(GENERATOR=stand_in)
        self.assertEqual(code, 1, "a generator that exits 1 makes the run exit %d, not 1:\n%s" % (code, out))
        self.assertIn("pages: failed:", out, "a generator that exits 1 does not print the pages: failed: line:\n%s" % out)
        self.assertEqual(self.refs(), before, "a run whose generator exited 1 changed a ref")


class Tokens(Pages):
    def test_the_generator_runs_with_no_gh_token_in_its_environment(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        code, out = self.run_script(GH_TOKEN="ghs_fixture_token_value", GENERATOR=self.stand_in_generator(ENV_WRITER))
        self.assertEqual(code, 0, "the run exits %d, not 0:\n%s" % (code, out))
        page = self.page(self.pages_tip(), "docs/env.md")
        self.assertEqual(page, "# env\nNone", "the generator's environment holds a GH_TOKEN: its page reads %r" % page)

    @unittest.skipUnless(os.name == "posix", "the git shim is a POSIX shell script")
    def test_the_token_header_rides_on_the_calls_to_origin_alone(self):
        # A private repo refuses a read with no token, so each read of origin carries it, as the push does. No local call does.
        self.origin(files(extra={RECORDS_FILE: RULED}))
        code, out, calls = self.run_logged(GH_TOKEN="ghs_fixture_token_value")
        self.assertEqual(code, 0, "the run exits %d, not 0:\n%s" % (code, out))
        code, out, second = self.run_logged(GH_TOKEN="ghs_fixture_token_value")  # the branch now stands, so this run fetches its tip
        self.assertEqual(code, 0, "the second run exits %d, not 0:\n%s" % (code, out))
        calls += [line for line in second if line not in calls]
        remote = [line for line in calls if " ls-remote " in line or " fetch " in line or " push origin " in line]
        for verb in (" ls-remote ", " fetch ", " push origin "):
            self.assertTrue([line for line in remote if verb in line], "scope: the run made no%scall:\n%s" % (verb, "\n".join(calls)))
        for line in remote:
            self.assertIn("http.extraheader", line, "a call to origin carries no token header:\n%s" % line)
            # git's silence stop: a stuck server's keepalives are 1 byte a second, so a limit of 1 ends it only by luck.
            stop = dict(re.findall(r"http\.(lowSpeed\w+)=(\d+)", line))
            self.assertEqual(stop, {"lowSpeedLimit": str(getattr(_nowindow, "LOW_SPEED_LIMIT", 10)),
                                    "lowSpeedTime": str(_nowindow.HANG_SECONDS_DEFAULT)},
                             "a call to origin has another silence stop:\n%s" % line)
        for line in calls:
            if line not in remote:
                self.assertNotIn("http.extraheader", line, "a local call carries the token header:\n%s" % line)


class Links(Pages):
    def test_records_page_links_are_absolute_to_the_base_branch(self):
        self.origin(files(extra={RECORDS_FILE: RULED}))
        code, out = self.run_script()
        self.assertEqual(code, 0, "the run exits %d, not 0:\n%s" % (code, out))
        page = self.page(self.pages_tip(), "docs/records.md")
        self.assertIn("[`decisions/ruled.md`](%s/decisions/ruled.md)" % BASE, page, "the row link is not absolute to the base branch")
        self.assertNotIn("](decisions/ruled.md)", page, "a relative row link is left on the published page")

    def test_a_relative_link_in_a_gist_is_made_absolute(self):
        # The gist is the record's first sentence, so the link sits in it. Its target is made absolute; where it resolves is not asserted.
        gist = RULED.replace("The thing is ruled.", "The thing is ruled, see [the note](notes/note.md).")
        self.origin(files(extra={RECORDS_FILE: gist}))
        code, out = self.run_script()
        self.assertEqual(code, 0, "the run exits %d, not 0:\n%s" % (code, out))
        page = self.page(self.pages_tip(), "docs/records.md")
        self.assertIn("the note", page, "scope: the gist's link text is not on the page:\n%s" % page)
        self.assertNotIn("](notes/note.md)", page, "a relative link in a gist is left relative on the published page")
        self.assertRegex(page, r"\[the note\]\(" + re.escape(BASE) + r"/[^)]*note\.md\)", "the gist's link is not absolute to the base branch")

    def test_a_gist_link_that_climbs_out_of_the_record_folder_resolves_from_the_record(self):
        """A record in decisions/ whose gist links ../NOTE.md: the target is NOTE.md at the repo root, so the link is the base branch's NOTE.md."""
        gist = RULED.replace("The thing is ruled.", "The thing is ruled, see [the root note](../NOTE.md).")
        self.origin(files(extra={RECORDS_FILE: gist}))
        code, out = self.run_script()
        self.assertEqual(code, 0, "the run exits %d, not 0:\n%s" % (code, out))
        page = self.page(self.pages_tip(), "docs/records.md")
        self.assertIn("[the root note](%s/NOTE.md)" % BASE, page, "the ../ link does not resolve from the record's folder to the root:\n%s" % page)
        self.assertNotIn("](../NOTE.md)", page, "a ../ link in a gist is left relative on the published page")

    def test_a_link_inside_a_code_span_stays_as_written(self):
        gist = RULED.replace("The thing is ruled.", "The thing is ruled, see `[code](kept.md)`.")
        self.origin(files(extra={RECORDS_FILE: gist}))
        code, out = self.run_script()
        self.assertEqual(code, 0, "the run exits %d, not 0:\n%s" % (code, out))
        page = self.page(self.pages_tip(), "docs/records.md")
        self.assertIn("`[code](kept.md)`", page, "a link inside a code span was rewritten or dropped:\n%s" % page)


if __name__ == "__main__":
    unittest.main()
