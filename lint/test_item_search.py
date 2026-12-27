#!/usr/bin/env python3
"""The item-search tool, bin/item-search (body in lint/search_claims.py), of decision search-claim-matches-search.

The tool takes plain words, matches case-blind, and matches a word form whose root is four letters or more ("pruned"
finds "prune" and "pruning"). It prints each hit as `path:line: text`, and its last line is always
`N hits in <stores> for <words>`, which reads `0 hits in ...` when nothing matched. "need" must not match "new".

The contract these cases assume (the builder matches it):
- `bin/item-search <words...>`, run in a repo; the repo is the one that holds the working directory.
- The stores of a repo with no stores file are docs/decisions, docs/debts, docs/notes and docs/todo.md.
- `--in <path>` (repeatable) searches a file or a folder after the stores and names it in the stores line. A path that does
  not exist prints `absent: <path>` and stays out of the stores line. A folder is searched for each text file under it, of
  any suffix (tests/guard holds .py cases), and not below a .git or node_modules folder. A file with a NUL byte in its first
  8192 bytes is binary and is not searched. A text file of any size that a folder walk finds is searched line by line, so a
  file over 2,000,000 bytes is searched too and prints no `skipped:` line. A folder from which no file is read stays out of
  the stores line.
- Exit 0 on hits and on none. The guard reads the last line; a non-zero exit would read as a failed call.

Each case runs the tool in a fixture repo built in a folder of this run's run folder (lint/_test_temp.py). The user's
config and home are set to that run folder, so no run reads a real stores list or the real ledger. The first assertion
of every case is that the tool exists, so a checkout without it fails on the missing tool, and no crash counts as the red.

Run with:

    python3 lint/test_item_search.py -v
"""
import gzip
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  the commit-signing opt-out, imported before any fixture that commits (one home)
import _test_standin  # noqa: E402  the stand-in programs of a test: a gh and a git on PATH, one home (lint/_test_standin.py)
import _test_temp  # noqa: E402  the run folder of this run, swept of old siblings (lint/_test_temp.py)
import search_claims  # noqa: E402  the guard's reader of an item-search call's words (`_item_words`)
sys.path.insert(0, search_claims.HOOKS_DIR)
import guard_core  # noqa: E402  the one quote-aware segment cutter; the reader's tokens come from it (`_tokens`)

TOOL = os.path.join(HERE, "..", "bin", "item-search")
RUN = _test_temp.run_folder()
CFG = os.path.join(RUN, "config")  # the user-level config: no stores list of the user is read
os.makedirs(CFG, exist_ok=True)
ENV = dict(os.environ, CLAUDE_CONFIG_DIR=CFG, HOME=RUN, USERPROFILE=RUN)
MISSING = "missing tool: bin/item-search is not built, so no search of a store can run"
HIT = re.compile(r"^(?P<path>[^:\n]+):(?P<line>\d+): (?P<text>.+)$")
LAST = re.compile(r"^(?P<count>\d+) hits in (?P<stores>.+) for (?P<words>.+)$")
# The fixture stores. "prune" finds three lines (feed-reader, todo, stale-lanes); "need" finds the one that holds "needed";
# "new" finds only new-gripe-rule, which "need" must not reach.
FILES = {
    "docs/notes/feed-reader.md": "- feed-reader: The feedback inbox has no named reader for pruning.\n",
    "docs/notes/lane-queue.md": "- lane-queue: Each lane needed its next item named.\n",
    "docs/decisions/new-gripe-rule.md": "# A new gripe rule\n\nThe new rule adds a check.\n",
    "docs/todo.md": "- [ ] Prune the stale feed pages.\n",
    "docs/debts/stale-lanes.md": "# stale lanes\n\nWhat: the lanes were pruned by hand.\n",
}
# The --in cases add one file outside every default store, in a folder of its own. Neither the folder's name nor the
# file's name occurs in the file's text, so a path word that leaked into the search could not match the line.
IN_FILE = "scratch/widget-review.md"
IN_FOLDER = "scratch"
IN_FILES = dict(FILES, **{IN_FILE: "- the pruning was checked by hand.\n"})
MISSING_IN = "scratch/missing-review.md"  # not on disk
IN_CODE_FILE = "scratch/widget_case.py"  # a .py case in the IN_FOLDER: the folder search reads .py files as well
IN_SHELL_FILE = "scratch/widget_check.sh"  # a .sh file in the IN_FOLDER: read too, so no suffix list decides what is searched
IN_JSON_FILE = "scratch/widget_case.json"  # a .json file in the IN_FOLDER: read too
IN_BINARY_FILE = "scratch/widget_dump.txt"  # a .txt with a NUL byte at byte 8191, the last of the first 8192: binary, skipped
PROBE_BYTES = 8192  # the head of a file the binary check reads: a NUL in it makes the file binary
BINARY_TEXT = "the pruning step was checked"  # the hit, before the filler, so a file read in full would print a hit
IN_FOLDER_FILES = dict(IN_FILES, **{
    IN_CODE_FILE: "# the widget case checks the pruning step.\n",
    IN_SHELL_FILE: "# the widget check runs the pruning step.\n",
    IN_JSON_FILE: '{"check": "the pruning step"}\n',
    # Filler runs to the last byte of the head, then the NUL: a checker that reads fewer bytes than the head sees no NUL.
    IN_BINARY_FILE: BINARY_TEXT + "x" * (PROBE_BYTES - 1 - len(BINARY_TEXT)) + "\0" + "tail",
})
# Files under a .git or node_modules folder below IN_FOLDER: a folder search reads neither, so no hit prints for them.
SKIPPED_DIR_FILES = {
    "scratch/.git/widget_ref.txt": b"the pruning step is in git.\n",
    "scratch/node_modules/pkg/widget_dep.txt": b"the pruning step is in a dependency.\n",
}
HUGE_LIMIT = 2000000  # the byte size a big file is over: HUGE_DATA is over it, and a folder walk searches it
HUGE_FOLDER = "huge-only"  # an --in folder whose one text file is over HUGE_LIMIT, so the walk must search that file
HUGE_FILE = HUGE_FOLDER + "/widget_huge.txt"
HUGE_WORD = "gigantic"  # in the huge file's first line only: no default store holds it, so a count of it is the file's hit
HUGE_TEXT = BINARY_TEXT + " " + HUGE_WORD  # prune and gigantic both hit line 1 of the huge file
# The last line starts at byte HUGE_LIMIT, so a walk that reads only the first HUGE_LIMIT bytes never sees its hit.
HUGE_TAIL = "Prune the last line of the big file.\n"
HUGE_TAIL_HIT = HUGE_FILE + ":3: "  # line 1 is HUGE_TEXT, line 2 is one run of x, line 3 is HUGE_TAIL
HUGE_DATA = (HUGE_TEXT + "\n").encode("ascii") + b"x" * (HUGE_LIMIT - len(HUGE_TEXT) - 2) + b"\n" + HUGE_TAIL.encode("ascii")
HUGE_BINARY_FILE = HUGE_FOLDER + "/widget_dump.txt"  # a .txt of the same size with a NUL byte at byte 8191: binary, never searched
HUGE_BINARY_DATA = BINARY_TEXT.encode("ascii") + b"x" * (PROBE_BYTES - 1 - len(BINARY_TEXT)) + b"\0" + b"x" * (HUGE_LIMIT + 1 - PROBE_BYTES)
MIXED_FOLDER = "mixed-store"  # an --in folder with one note and one file over HUGE_LIMIT: a store that holds a big text file
MIXED_NOTE = MIXED_FOLDER + "/widget_note.txt"
MIXED_HUGE = MIXED_FOLDER + "/widget_huge.txt"
MIXED_NOTE_TEXT = b"the pruning step is in this note.\n"
EMPTY_IN = "scratch/empty-review"  # an --in folder made with no file in it: no file of it is read
# Word-form pairs: each word of a pair must find the other's line, in both directions.
FORM_PAIRS = (("rule", "ruling"), ("plan", "planning"), ("make", "making"), ("name", "naming"), ("file", "filing"))


def git(repo, *args):
    subprocess.run(["git", "-C", repo, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", *args],
                   check=True, capture_output=True, env=ENV)


REPO_SLUG = "fixture-owner/fixture-repo"
ORIGIN_URL = "https://github.com/%s.git" % REPO_SLUG


def fixture_repo(files=FILES):
    """A git repo in a new folder of the run folder, with `files` ({repo path: text}) committed."""
    repo = tempfile.mkdtemp(dir=RUN)
    for rel, text in files.items():
        path = os.path.join(repo, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "fixture")
    git(repo, "remote", "add", "origin", ORIGIN_URL)  # a --prior-work run names the repo it searches from this; nothing is fetched
    return repo


def write_raw(repo, files):
    """Write `files` ({repo path: bytes}) into `repo` without a commit: a search reads the working tree, and git add skips
    a .git path. Each file goes in the repo, which is in the run folder, so the fixture is removed with the run."""
    for rel, data in files.items():
        path = os.path.join(repo, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)


def run_tool(repo, *words):
    """(exit code, output lines) of the tool run in `repo` with `words`."""
    done = subprocess.run([sys.executable, TOOL, *words], cwd=repo, capture_output=True, text=True, env=ENV, timeout=120)
    return done.returncode, [line for line in done.stdout.splitlines() if line.strip()], done.stderr


def hit_lines(lines):
    """The `path:line: text` lines of an output, without its last line."""
    return [line for line in lines[:-1]]


class ItemSearchTests(unittest.TestCase):
    def setUp(self):
        self.repo = fixture_repo()
        self.addCleanup(shutil.rmtree, self.repo, True)

    def assert_tool(self):
        self.assertTrue(os.path.isfile(TOOL), MISSING)

    # ---- the matching: plain words, case-blind, word forms of a root of four letters or more

    def test_incident_prune_finds_the_pruning_line(self):
        # Catches: the incident of Dec 2, 2026. "prune" must find the sheet line that says "pruning" (a word form).
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "prune")
        self.assertIn("docs/notes/feed-reader.md:1: ", "\n".join(lines),
                      "prune did not find the line that holds pruning: %s" % lines)

    def test_matching_is_case_blind(self):
        # Catches: a search that reads "PRUNE" as a different word from "Prune" in docs/todo.md.
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "PRUNE")
        self.assertTrue(any(line.startswith("docs/todo.md:1: ") for line in lines),
                        "PRUNE did not find the capitalised line in docs/todo.md: %s" % lines)

    def test_a_word_form_with_a_four_letter_root_matches(self):
        # Catches: a search that matches only the word as written. "pruned" shares the root "prun" with "pruning" and "Prune".
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "pruned")
        found = "\n".join(lines)
        self.assertIn("docs/notes/feed-reader.md:1: ", found, "pruned did not find pruning: %s" % lines)
        self.assertIn("docs/todo.md:1: ", found, "pruned did not find Prune: %s" % lines)

    def test_need_does_not_match_new(self):
        # Catches: a stemmer with no minimum root, so "need" (stripped to "ne") matches every line with "new".
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "need")
        self.assertFalse(any(line.startswith("docs/decisions/new-gripe-rule.md:") for line in lines),
                         "need matched a line that holds only new: %s" % lines)

    def test_each_word_form_pair_matches_the_other_both_ways(self):
        # Catches: a stemmer that cuts one word form and not its partner, so "rule" misses the ruling line, "plan" misses
        # planning, and "make" misses making. Each word first finds its own line (scope), then its partner's (subject).
        self.assert_tool()
        repo = self.form_repo()
        for word, partner in FORM_PAIRS + tuple((b, a) for a, b in FORM_PAIRS):
            with self.subTest(word=word, partner=partner):
                code, lines, _ = run_tool(repo, word)
                found = "\n".join(lines)
                self.assertIn("docs/notes/form-%s.md:1: " % word, found, "%s did not find its own line: %s" % (word, lines))
                self.assertIn("docs/notes/form-%s.md:1: " % partner, found,
                              "%s did not find the %s line: %s" % (word, partner, lines))

    def form_repo(self):
        """A fixture repo with one line per word of FORM_PAIRS, in docs/notes, removed when the case ends."""
        files = dict(FILES)
        for pair in FORM_PAIRS:
            for word in pair:
                files["docs/notes/form-%s.md" % word] = "- the %s is recorded here.\n" % word
        repo = fixture_repo(files)
        self.addCleanup(shutil.rmtree, repo, True)
        return repo

    def test_need_matches_a_word_form_of_itself(self):
        # Control for the one above: "need" still finds the word form "needed", so the root is kept at four letters.
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "need")
        self.assertTrue(any(line.startswith("docs/notes/lane-queue.md:1: ") for line in lines),
                        "need did not find needed: %s" % lines)

    # ---- the output: one line per hit, and a last line that always holds the count and the stores

    def test_each_hit_prints_path_line_and_text(self):
        # Catches: a tool that prints the words only, or a path that is not the file the hit is in.
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "prune")
        hits = hit_lines(lines)
        self.assertTrue(hits, "prune printed no hit lines: %s" % lines)
        for line in hits:
            match = HIT.match(line)
            self.assertIsNotNone(match, "a hit line is not path:line: text: %r" % line)
            self.assertTrue(match.group("path").replace("\\", "/").endswith(
                ("docs/notes/feed-reader.md", "docs/todo.md", "docs/debts/stale-lanes.md")),
                "a hit names a file that holds no hit: %r" % line)
        self.assertIn("pruning", "\n".join(hits), "the hit text is not the line that matched: %s" % hits)

    def test_last_line_counts_the_hits_and_names_the_stores(self):
        # Catches: a tool whose last line is missing, miscounts, or does not name the stores it searched.
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "prune")
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        self.assertEqual(int(last.group("count")), len(hit_lines(lines)), "the count is not the hit lines: %s" % lines)
        self.assertEqual(last.group("words").strip(), "prune", "the last line names other words: %r" % last.group("words"))
        for store in ("docs/decisions", "docs/debts", "docs/notes", "docs/todo.md"):
            self.assertIn(store, last.group("stores"), "the stores line does not name %s: %r" % (store, last.group("stores")))

    def test_zero_hits_prints_a_zero_hits_last_line_and_exits_zero(self):
        # Catches: a none with no last line (the guard has nothing to read), or a non-zero exit that reads as a failed call.
        # Only the tool's last line backs a none (owner, 15:03 CST Dec 2, 2026, ruling 53a).
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "widget")
        self.assertEqual(code, 0, "a search with no hit exited %d, which reads as a failed call" % code)
        self.assertEqual(len(lines), 1, "a none printed more than the one last line: %s" % lines)
        self.assertRegex(lines[0], r"^0 hits in .+ for widget$", "the none line is not `0 hits in <stores> for widget`")

    def test_a_search_with_hits_exits_zero(self):
        # Control: a search that found hits exits zero too, so the exit code never tells a hit from a none.
        self.assert_tool()
        code, lines, _ = run_tool(self.repo, "prune")
        self.assertEqual(code, 0, "a search with hits exited %d" % code)

    # ---- --in <path>: a file or a folder searched after the stores and named in the stores line

    def in_repo(self, files=IN_FILES):
        """A fixture repo that holds `files` (IN_FILES by default), outside every default store, removed when the case ends."""
        repo = fixture_repo(files)
        self.addCleanup(shutil.rmtree, repo, True)
        return repo

    def test_in_path_nothing_is_read_from_is_left_out_of_the_stores_line(self):
        # Catches: an --in path that no file was read from still named in the stores line, so a none reads as covering
        # it: a missing path (MISSING_IN), and a folder that is on disk with no file in it (EMPTY_IN).
        self.assert_tool()
        repo = self.in_repo()
        os.makedirs(os.path.join(repo, *EMPTY_IN.split("/")))
        code, lines, _ = run_tool(repo, "--in", MISSING_IN, "--in", EMPTY_IN, "prune")
        self.assertIn("absent: %s" % MISSING_IN, lines, "a missing --in path printed no `absent: <path>` line: %s" % lines)
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        self.assertNotIn(MISSING_IN, last.group("stores"),
                         "the stores line names the missing path, which was never read: %r" % last.group("stores"))
        self.assertNotIn(EMPTY_IN, last.group("stores"),
                         "the stores line names the empty --in folder, from which no file was read: %r" % last.group("stores"))

    def test_in_value_is_not_searched_as_a_word(self):
        # Catches: the --in path's parts (scratch, widget, review, md) searched as words, which AND into the search and
        # drop every hit. The old tool keeps them as words: it fails here only as "option missing" and the words group.
        self.assert_tool()
        repo = self.in_repo()
        code, plain, _ = run_tool(repo, "prune")
        self.assertEqual(int(LAST.match(plain[-1]).group("count")), 3, "scope: a plain prune finds three default hits: %s" % plain)
        code, lines, _ = run_tool(repo, "--in", IN_FILE, "prune")
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        self.assertEqual(last.group("words").strip(), "prune",
                         "the --in path was searched as words: the last line names %r" % last.group("words"))
        self.assertTrue(any(line.startswith(IN_FILE + ":1: ") for line in lines),
                        "the --in file was not searched for prune: %s" % lines)
        self.assertEqual(int(last.group("count")), 4, "the count is not the three default hits and the --in file's hit: %s" % lines)

    def test_in_folder_is_searched_and_named_in_the_stores_line(self):
        # Catches: an --in folder that is not walked, so its files never count; a folder walk that reads a fixed list of
        # suffixes, so the .py, .sh and .json files in it never count; a folder walk that reads a binary file, so the NUL
        # file counts, at any size; a folder walk that descends into a .git or node_modules folder; a folder walk that skips a
        # text file over HUGE_LIMIT (it must search it, print its hits on line 1 and on its last line, print no `skipped:` line
        # for it, and keep its folder in the stores line), or reads only its head; an explicit --in file with a NUL byte that
        # is read; an explicit --in file over HUGE_LIMIT that is not read; a store that holds a big text file and drops out of
        # the stores line; or a stores line that drops the folder.
        self.assert_tool()
        repo = self.in_repo(IN_FOLDER_FILES)
        write_raw(repo, SKIPPED_DIR_FILES)
        code, lines, _ = run_tool(repo, "--in", IN_FOLDER, "prune")
        self.assertTrue(any(line.startswith(IN_FILE + ":1: ") for line in lines),
                        "the --in folder's .md file was not searched for prune: %s" % lines)
        self.assertTrue(any(line.startswith(IN_CODE_FILE + ":1: ") for line in lines),
                        "the --in folder's .py file was not searched for prune: %s" % lines)
        for path in (IN_SHELL_FILE, IN_JSON_FILE):
            with self.subTest(file=path):
                self.assertTrue(any(line.startswith(path + ":1: ") for line in lines),
                                "the --in folder's file %s was not searched for prune: %s" % (path, lines))
        with self.subTest(file=IN_BINARY_FILE):
            self.assertFalse(any(line.startswith(IN_BINARY_FILE + ":") for line in lines),
                             "the binary file %s (a NUL byte in its first 8192 bytes) was searched: %s" % (IN_BINARY_FILE, lines))
        for rel in SKIPPED_DIR_FILES:
            with self.subTest(file=rel):
                self.assertFalse(any(line.startswith(rel + ":") for line in lines),
                                 "a folder search read %s, which is below a .git or node_modules folder: %s" % (rel, lines))
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        self.assertIn(IN_FOLDER, last.group("stores").split(", "),
                      "the stores line does not name the --in folder: %r" % last.group("stores"))
        # A folder whose one text file is over HUGE_LIMIT, beside a binary file of the same size: the walk searches the text
        # file line by line (line 1 and the last line hit), prints no `skipped:` line for it, and leaves the binary file out.
        write_raw(repo, {HUGE_FILE: HUGE_DATA, HUGE_BINARY_FILE: HUGE_BINARY_DATA})
        code, lines, _ = run_tool(repo, "--in", HUGE_FOLDER, "prune")
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        with self.subTest(row="over-limit file: line 1 hit"):
            self.assertTrue(any(line.startswith(HUGE_FILE + ":1: ") for line in lines),
                            "a file over %d bytes in a folder was not searched for prune on line 1: %s" % (HUGE_LIMIT, lines))
        with self.subTest(row="over-limit file: last line hit"):
            self.assertTrue(any(line.startswith(HUGE_TAIL_HIT) for line in lines),
                            "a file over %d bytes in a folder was not searched to its last line for prune: %s" % (HUGE_LIMIT, lines))
        with self.subTest(row="over-limit file: no skipped line"):
            self.assertFalse(any(line.startswith("skipped: ") and HUGE_FILE in line for line in lines),
                             "a folder walk printed a `skipped:` line for a file over %d bytes: %s" % (HUGE_LIMIT, lines))
        with self.subTest(row="over-limit file: stores line"):
            self.assertIn(HUGE_FOLDER, last.group("stores").split(", "),
                          "the stores line does not name a folder whose text file was read: %r" % last.group("stores"))
        with self.subTest(row="over-limit binary file: not searched"):
            self.assertFalse(any(line.startswith(HUGE_BINARY_FILE + ":") for line in lines),
                             "a binary file of %d bytes (a NUL byte in its first 8192 bytes) was searched: %s" % (HUGE_LIMIT + 1, lines))
        # An explicit --in path to a file with a NUL byte near its start: the file is binary, so no line of it is a hit.
        code, lines, _ = run_tool(repo, "--in", IN_BINARY_FILE, "prune")
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        with self.subTest(row="explicit NUL file: not read"):
            self.assertFalse(any(line.startswith(IN_BINARY_FILE + ":") for line in lines),
                             "an explicit --in file with a NUL byte in its first 8192 bytes was read: %s" % lines)
        # An explicit --in path to a file over HUGE_LIMIT is read whole, as a folder walk reads one. Its hit counts, and no
        # `skipped:` line names it.
        code, lines, _ = run_tool(repo, "--in", HUGE_FILE, HUGE_WORD)
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        with self.subTest(row="explicit over-limit file: read"):
            self.assertTrue(any(line.startswith(HUGE_FILE + ":1: ") for line in lines),
                            "an explicit --in file over %d bytes was not read for %s: %s" % (HUGE_LIMIT, HUGE_WORD, lines))
        with self.subTest(row="explicit over-limit file: no skipped line"):
            self.assertFalse(any(line.startswith("skipped: ") and HUGE_FILE in line for line in lines),
                             "an explicit --in file over %d bytes printed a `skipped:` line: %s" % (HUGE_LIMIT, lines))
        with self.subTest(row="explicit over-limit file: hit counted"):
            self.assertEqual(int(last.group("count")), 1,
                             "the count line does not count the one hit of the explicit file: %r" % lines[-1])
        with self.subTest(row="explicit over-limit file: named in stores line"):
            self.assertIn(HUGE_FILE, last.group("stores").split(", "),
                          "the stores line does not name the explicit file that was read: %r" % last.group("stores"))
        # A store with a file over HUGE_LIMIT beside a note: the walk searches both, so the store stays in the stores line.
        write_raw(repo, {MIXED_NOTE: MIXED_NOTE_TEXT, MIXED_HUGE: HUGE_DATA})
        code, lines, _ = run_tool(repo, "--in", MIXED_FOLDER, "prune")
        self.assertTrue(any(line.startswith(MIXED_NOTE + ":1: ") for line in lines),
                        "scope: the --in folder's note was not read for prune: %s" % lines)
        with self.subTest(row="over-limit file beside a note: searched"):
            self.assertTrue(any(line.startswith(MIXED_HUGE + ":1: ") for line in lines),
                            "the over-limit file of the --in folder was not searched for prune: %s" % lines)
        with self.subTest(row="over-limit file beside a note: no skipped line"):
            self.assertFalse(any(line.startswith("skipped: ") and MIXED_HUGE in line for line in lines),
                             "the over-limit file of the --in folder printed a `skipped:` line: %s" % lines)
        code, lines, _ = run_tool(repo, "--in", MIXED_FOLDER, "quasar")
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        self.assertEqual(int(last.group("count")), 0, "quasar matched a line, so the last line is no none: %r" % lines[-1])
        with self.subTest(row="zero-hit stores line"):
            self.assertIn(MIXED_FOLDER, last.group("stores").split(", "),
                          "the stores line drops a store whose big file was searched and held no hit: %r" % last.group("stores"))

    def test_in_path_already_a_store_is_not_counted_twice(self):
        # Catches: an --in path that is already a store searched a second time, so each hit prints twice and the count and
        # the stores line name docs/notes twice. The old tool has no --in: it fails here only as "option missing".
        self.assert_tool()
        repo = self.in_repo()
        code, plain, _ = run_tool(repo, "prune")
        plain_last = LAST.match(plain[-1]) if plain else None
        self.assertIsNotNone(plain_last, "scope: a plain prune printed no last line: %s" % plain)
        self.assertIn("docs/notes", plain_last.group("stores").split(", "),
                      "scope: docs/notes is not a default store in a plain run: %r" % plain_last.group("stores"))
        code, lines, _ = run_tool(repo, "--in", "docs/notes", "prune")
        last = LAST.match(lines[-1]) if lines else None
        self.assertIsNotNone(last, "the last line is not `N hits in <stores> for <words>`: %r" % (lines[-1:] or [None]))
        self.assertEqual(last.group("stores").split(", ").count("docs/notes"), 1,
                         "docs/notes is named more than once in the stores line: %r" % last.group("stores"))
        self.assertEqual(int(last.group("count")), int(plain_last.group("count")),
                         "an --in path already a store changed the count: %s" % lines)
        hits = hit_lines(lines)
        self.assertEqual(len(hits), len(set(hits)), "a hit line is printed twice: %s" % hits)


def item_words(command):
    """The words the guard reads from one shell command, read as its caller reads it: the tokens, then `_item_words`."""
    return search_claims._item_words(search_claims._tokens(command, guard_core))


class InWordsTests(unittest.TestCase):
    def test_the_guard_reads_an_in_call_as_its_words_without_the_path(self):
        # Catches: the guard's reader of an item-search call (`_item_words`) that keeps the --in path as a word, so the
        # Search it makes carries the path's parts. The old reader keeps them, so this fails there on the words.
        words = search_claims._item_words(["bin/item-search", "--in", "ledger/x-open-work.md", "resume"])
        self.assertEqual(words, ["resume"], "the guard reads the --in path as a search word: %r" % (words,))
        # Catches: a shell redirect (`2>&1`, `>`, `2>`, `>/dev/null`) read as a search word, with the file it points at, so
        # a none is judged on words the call never searched. The spaced rows pin the target too: /dev/null is no word.
        for tokens in (
                ["bin/item-search", "--in", "tests", "foo", "2>&1"],
                ["bin/item-search", "--in", "tests", "foo", ">", "/dev/null"],
                ["bin/item-search", "--in", "tests", "foo", "2>", "/dev/null"],
                ["bin/item-search", "--in", "tests", "foo", ">/dev/null"],
                ["bin/item-search", "--in", "tests", "foo", "2>/dev/null"]):
            with self.subTest(tokens=tokens):
                words = search_claims._item_words(tokens)
                self.assertEqual(words, ["foo"], "a redirect read as a search word of %r: %r" % (tokens, words))
        # Catches: a quoted `">"`, `">=3"` or `'2>&1'` argv token read as a shell redirect. The reader then drops the token,
        # and for `>` the next real word too, so a none is judged on fewer words than the call searched. The shell takes off
        # the quotes, so the token is a word the call searches. The commands are strings, since the quotes are the point.
        for command, words in (
                ("bin/item-search --in tests '>' foo", [">", "foo"]),
                ('bin/item-search --in tests ">=3" foo', [">=3", "foo"]),
                ("bin/item-search --in tests '2>&1'", ["2>&1"])):
            with self.subTest(command=command):
                got = item_words(command)
                self.assertEqual(got, words, "a quoted token read as a redirect, so the search words lose it: %r" % (got,))
        # The control beside those rows: unquoted, `>`, `>=3` and `2>&1` stay redirects. A bare `>` takes foo as its target.
        for command, words in (
                ("bin/item-search --in tests > foo", []),
                ("bin/item-search --in tests foo >=3", ["foo"]),
                ("bin/item-search --in tests >=3 foo", ["foo"]),
                ("bin/item-search --in tests foo 2>&1", ["foo"])):
            with self.subTest(command=command):
                got = item_words(command)
                self.assertEqual(got, words, "an unquoted redirect read as a search word, or its target read as one: %r" % (got,))


# ---- --prior-work: one run that searches every source of prior work (decision shared-savings-every-surface, Read A)
# The run prints each hit, then `sources searched: N/N`, then the unchanged last line. gh and git are stand-ins on PATH:
# gh answers a REST pull-request search with the rows of PRIOR_STUB_GH_OUT and logs each call, and git logs each call and refuses the network
# verbs. Each case runs the tool in a fixture repo of this run's run folder, so no run reaches the network or a real origin.
PRIOR_WORD = "prune"
SOURCES = re.compile(r"^sources searched: (\d+)/(\d+)$")
# The sources pattern an installed guard holds. A frozen copy of the pattern that lint/search_claims.py held at origin/main, not the
# live constant: an installed guard reads the output of the tool it was installed with, so this copy must not move with the tool.
OLDER_SOURCES = re.compile(r"^sources searched: (\d+)/(\d+)\r?$", re.M)
# The last-line pattern an installed guard holds, frozen the same way. A closest id rides on the last line, so this must still match it.
OLDER_ITEM_LAST = re.compile(r"^(?P<count>\d+) hits? in (?P<stores>.+?) for (?P<words>.+?)\r?$", re.M)
NETWORK_VERBS = ("fetch", "ls-remote", "pull", "push", "clone")
GH_PR_MARKER = "pr-marker-p1"
BRANCH_MARKER = "marker-b1"  # the branch archive/prune-marker-b1: a branch of the archive/ kind, named in the run's branch read
GH_PR_TITLE = "Prune the feed, %s." % GH_PR_MARKER


def search_row(number, title, state="open", merged_at=None):
    """One item of GitHub's REST issue search for a pull request. A merged one is `closed` with `pull_request.merged_at`."""
    return {"number": number, "title": title, "state": state, "pull_request": {"merged_at": merged_at}}


GH_PR_OUT = json.dumps([search_row(4471, GH_PR_TITLE)])
# Each source of the run, with the marker its fixture line holds. A hit of that source prints its marker.
COMMIT_MARKER = "commit-marker-m1"
SOURCE_MARKERS = (
    ("pull request (gh)", GH_PR_MARKER),
    ("branch (archive/*)", BRANCH_MARKER),
    ("commit message", COMMIT_MARKER),
    ("decision", "decision-marker-d1"),
    ("debt", "debt-marker-t1"),
    ("note", "note-marker-n1"),
    ("concept page", "concept-marker-k1"),
    ("glossary", "glossary-marker-g1"),
    ("roadmap ref", "roadmap-marker-r1"),
)
PRIOR_FILES = {
    "docs/decisions/feed-decision.md": "# Feed\n\nPrune the feed, decision-marker-d1.\n",
    "docs/debts/feed-debt.md": "# Feed debt\n\nWhat: prune it by hand, debt-marker-t1.\n",
    "docs/notes/feed-note.md": "- feed-note: prune the queue, note-marker-n1.\n",
    "docs/concepts/feed-concept.md": "# Feed concept\n\nPrune the feed, concept-marker-k1.\n",
    "GLOSSARY.md": "# Glossary\n\n**Prune**: glossary-marker-g1.\n",
}
ROADMAP_FILE = "roadmap/data/steps/feed-step.json"
ROADMAP_TEXT = '{"why": "Prune the feed, roadmap-marker-r1."}\n'
RULING_FILE = "roadmap/rulings/own-feed-ruling.json"  # the ruled store's folder, which holds rulings no step repeats
RULING_TEXT = '{"words": "Prune the feed, ruling-marker-r2."}\n'
# The gh stand-in: logs its argv and answers only GitHub's REST issue search, as a cloud session's gh does: `gh pr list` and
# GraphQL are refused. It reads `q` as GitHub does: an unquoted `key:value` is a qualifier, a leading `-` excludes, a quoted
# phrase is literal text, and every other word must be in the title. Pages hold per_page items (30 by default, 100 at most)
# and a search returns at most 1000. It has no --jq and no --template.
GH_SHIM = '''#!/usr/bin/env python3
# A stand-in gh for a test: logs its argv, then answers a REST search of pull requests.
import json
import os
import re
import sys
import urllib.parse
argv = sys.argv[1:]
with open(os.environ["PRIOR_STUB_LOG"], "a", encoding="utf-8") as log:
    log.write("gh " + json.dumps(argv) + "\\n")


def fail(message):
    sys.stderr.write("gh: " + message + "\\n")
    sys.exit(1)


if os.environ.get("PRIOR_STUB_GH_FAIL"):
    fail("not logged in")
if os.environ.get("PRIOR_STUB_GH_ERROR"):
    fail(os.environ["PRIOR_STUB_GH_ERROR"])
if argv[:1] != ["api"]:
    fail("GraphQL is not available from Claude Code sessions; use the REST API. (HTTP 403)")
method, endpoint, fields, paginate, slurp = None, None, {}, False, False
rest = argv[1:]
while rest:
    arg = rest.pop(0)
    name, eq, value = arg.partition("=") if arg.startswith("--") else (arg, "", "")
    if name in ("-X", "--method"):
        method = value if eq else rest.pop(0)
    elif name in ("-f", "-F", "--field", "--raw-field"):
        key, _, text = (value if eq else rest.pop(0)).partition("=")
        fields[key] = text
    elif name in ("-H", "--header", "--hostname", "--cache"):
        if not eq:
            rest.pop(0)
    elif name == "--paginate":
        paginate = True
    elif name == "--slurp":
        slurp = True
    elif name.startswith("-"):
        fail("the stand-in has no flag " + name)
    else:
        endpoint = arg
path, _, query = (endpoint or "").partition("?")
if path.strip("/") != "search/issues":
    fail("Not Found (HTTP 404)")
if (method or ("POST" if fields else "GET")).upper() != "GET":
    fail("Not Found (HTTP 404)")
fields = dict(urllib.parse.parse_qsl(query), **fields)


def plain(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


repo = os.environ.get("PRIOR_STUB_GH_REPO", "fixture-owner/fixture-repo")
words, excluded, states, kinds, repos = [], [], [], [], []
for token in re.findall(r'-?"[^"]*"|\\S+', fields.get("q", "")):
    negated, body = token.startswith("-"), token.lstrip("-")
    if body.startswith('"'):
        (excluded if negated else words).append(plain(body))
    elif re.match(r"[A-Za-z_]+:", body):
        key, _, value = body.lower().partition(":")
        if key == "repo":
            repos.append(value)
        elif key in ("is", "type", "state"):
            (kinds if value in ("pr", "pull-request", "issue") else states).append(value)
        else:
            fail("Validation Failed (HTTP 422)")
    else:
        (excluded if negated else words).append(plain(body))
if repos != [repo.lower()]:
    fail("Validation Failed: the listed users and repositories cannot be searched (HTTP 422)")
if not kinds:
    fail("Validation Failed: Query must include 'is:issue' or 'is:pull-request' (HTTP 422)")
count = os.environ.get("PRIOR_STUB_GH_ROWS")
if count:
    rows = [{"number": i, "title": "Prune row %d, pr-row-%d." % (i, i), "state": "open", "pull_request": {"merged_at": None}}
            for i in range(1, int(count) + 1)]
else:
    rows = json.loads(os.environ.get("PRIOR_STUB_GH_OUT", "[]"))


def matches(row):
    title = " " + plain(row["title"]) + " "
    if any(word not in title for word in words) or any(word in title for word in excluded):
        return False
    merged = bool(row["pull_request"]["merged_at"])
    return all({"open": row["state"] == "open", "closed": row["state"] == "closed", "merged": merged,
                "unmerged": not merged}.get(state, False) for state in states)


rows = [row for row in rows if matches(row)]
total = int(os.environ.get("PRIOR_STUB_GH_TOTAL") or len(rows))
size = min(int(fields.get("per_page", 30)), 100)
page = int(fields.get("page", 1))
if (page - 1) * size >= 1000:
    fail("Only the first 1000 search results are available (HTTP 422)")
pages = []
while True:
    pages.append({"total_count": total, "incomplete_results": bool(os.environ.get("PRIOR_STUB_GH_INCOMPLETE")),
                  "items": rows[:1000][(page - 1) * size:page * size]})
    if not paginate or page * size >= min(len(rows), 1000):
        break
    page += 1
if slurp:
    sys.stdout.write(json.dumps(pages))
else:
    sys.stdout.write(os.environ.get("PRIOR_STUB_GH_BETWEEN", "").join(json.dumps(one) for one in pages))
'''
# The git stand-in: logs its argv, refuses the network verbs, and runs every other verb with the real git (REAL_GIT).
GIT_SHIM = '''#!/usr/bin/env python3
# A stand-in git for a test: logs its argv, refuses a network verb, and runs any other with the real git.
import json
import os
import subprocess
import sys
args = sys.argv[1:]
with open(os.environ["PRIOR_STUB_LOG"], "a", encoding="utf-8") as log:
    log.write("git " + json.dumps(args) + "\\n")
rest, skip = [], False
for arg in args:
    if skip:
        skip = False
    elif arg in ("-C", "-c", "--git-dir", "--work-tree"):
        skip = True
    else:
        rest.append(arg)
if rest and rest[0] in ("fetch", "ls-remote", "pull", "push", "clone"):
    sys.stderr.write("stub git: refused the network verb %s\\n" % rest[0])
    sys.exit(1)
sys.exit(subprocess.call([REAL_GIT] + args))
'''
REAL_GIT = shutil.which("git")  # read before a stand-in is put first on PATH


def stub_env(gh_out="[]", gh_fail=False, gh_rows=None, **answers):
    """(env, log, folder): the environment with a gh and a git stand-in first on PATH, the calls they log to `log`, and the
    folder they are written in (a folder of the run folder, removed by the caller's cleanup). `gh_rows` makes gh answer that
    many pull requests, each holding the search words, paged as GitHub pages them. `answers` sets PRIOR_STUB_GH_<NAME>:
    error (gh fails with that message), total (total_count), incomplete (incomplete_results), repo (the one repo it holds), between (text between two pages)."""
    folder = tempfile.mkdtemp(dir=RUN)
    stubs = os.path.join(folder, "stubs")
    _test_standin.write_standin(stubs, "gh", GH_SHIM)
    _test_standin.write_standin(stubs, "git", GIT_SHIM.replace("REAL_GIT", json.dumps(REAL_GIT)))
    log = os.path.join(folder, "calls.log")
    env = dict(ENV, PATH=stubs + os.pathsep + os.environ.get("PATH", ""), PRIOR_STUB_LOG=log, PRIOR_STUB_GH_OUT=gh_out)
    if gh_fail:
        env["PRIOR_STUB_GH_FAIL"] = "1"
    if gh_rows is not None:
        env["PRIOR_STUB_GH_ROWS"] = str(gh_rows)
    env.update({"PRIOR_STUB_GH_%s" % name.upper(): str(value) for name, value in answers.items()})
    return env, log, folder


def git_run(repo, *args, stdin=None, index=None):
    """The stdout of one real git call in `repo`, with a fixture identity. `index` names the index file the call reads."""
    env = dict(ENV, GIT_INDEX_FILE=index) if index else ENV
    done = subprocess.run(["git", "-C", repo, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", *args],
                          input=stdin, check=True, capture_output=True, text=True, env=env)
    return done.stdout


def prior_repo():
    """A fixture repo with a hit of each source of PRIOR_WORD: a decision, debt, note, concept page, glossary line, an archive/
    branch, a commit message on a side branch, and a roadmap ref (refs/remotes/origin/roadmap, built without a checkout)."""
    repo = fixture_repo(dict(FILES, **PRIOR_FILES))
    git_run(repo, "branch", "archive/prune-marker-b1")
    side = git_run(repo, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "Prune the lane, commit-marker-m1").strip()
    git_run(repo, "update-ref", "refs/heads/side-commit", side)
    roadmap_ref(repo, {ROADMAP_FILE: ROADMAP_TEXT, RULING_FILE: RULING_TEXT})
    return repo


ROADMAP_REF = "refs/remotes/origin/roadmap"  # the default record branch, as the checkout holds it: a ref, never fetched


def roadmap_ref(repo, files, ref=ROADMAP_REF):
    """Build `ref` (refs/remotes/origin/roadmap by default) in `repo` from `files` ({repo path: text}), without a checkout: a
    temporary index holds the files, so the checkout is left as it is. Each ref has its own index file, so two refs in one repo
    each hold only their own files."""
    index = os.path.join(repo, ".git", ref.rsplit("/", 1)[1] + "-index")
    for rel, text in files.items():
        blob = git_run(repo, "hash-object", "-w", "--stdin", stdin=text).strip()
        git_run(repo, "update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, rel), index=index)
    tree = git_run(repo, "write-tree", index=index).strip()
    roadmap = git_run(repo, "commit-tree", tree, "-m", "roadmap fixture").strip()
    git_run(repo, "update-ref", ref, roadmap)


EXTRAS_FILE = ".claude/layout-extras.json"  # the layout extras file; its "record-branch" key names the record branch lint/layout.py reads
FORK_BRANCH = "roadmap-fork"
FORK_REF = "refs/remotes/origin/" + FORK_BRANCH
FORK_STEP = "roadmap/data/steps/fork-step.json"  # a step that only the fork branch holds
FORK_TEXT = '{"why": "Prune the feed, fork-marker-f1."}\n'


def record_branch_repo(key, refs):
    """A fixture repo of FILES and PRIOR_FILES whose layout extras file names `key` as its record branch, with each ref of `refs`
    ({ref name: {repo path: text}}) built by roadmap_ref."""
    files = dict(FILES, **PRIOR_FILES)
    files[EXTRAS_FILE] = json.dumps({"kinds": {}, "record-branch": key}) + "\n"
    repo = fixture_repo(files)
    for ref, held in refs.items():
        roadmap_ref(repo, held, ref=ref)
    return repo


# The closest-match cases: a repo where no line holds all of CLOSEST_WORDS, so the run is a none with no hit. Each record and
# step holds one or two of the words. beta-step holds two (stale, feed) and is the closest step; the others hold stale only.
# feed-queue holds two (feed, queue) and is the closest record; queue-debt and stale-note hold one each.
CLOSEST_WORDS = ("stale", "queue", "feed")
CLOSEST_FILES = {
    "docs/decisions/feed-queue.md": "# Feed queue\n\nFeed the queue later.\n",
    "docs/debts/queue-debt.md": "# Queue debt\n\nWhat: the queue is long.\n",
    "docs/notes/stale-note.md": "- stale-note: stale sweep of the lanes.\n",
}
CLOSEST_STEPS = {
    "roadmap/data/steps/beta-step.json": '{"why": "Feed the stale lanes."}\n',
    "roadmap/data/steps/gamma-step.json": '{"why": "Stale branches wait."}\n',
    "roadmap/data/steps/kappa-step.json": '{"why": "Stale notes sit."}\n',
    "roadmap/data/steps/omega-step.json": '{"why": "Stale sweep."}\n',
}


# The step whose words sit on two of its lines: six of the eleven SPLIT_WORDS on its first line, five on its second, so no line holds
# all eleven. solo-step holds seven of them on one line, so a step scored on its first line alone falls behind solo-step.
SPLIT_WORDS = ("amber", "basil", "cobalt", "dingo", "ember", "fennel", "gravel", "harbor", "ivory", "jasper", "kelp")
SPLIT_STEPS = {
    "roadmap/data/steps/split-step.json": '{"title": "amber basil cobalt dingo ember fennel",\n  "why": "gravel harbor ivory jasper kelp."}\n',
    "roadmap/data/steps/solo-step.json": '{"why": "amber basil cobalt dingo ember fennel gravel."}\n',
}


def closest_repo(steps=CLOSEST_STEPS):
    """A fixture repo of CLOSEST_FILES, with `steps` (CLOSEST_STEPS by default) as its roadmap ref (refs/remotes/origin/roadmap)."""
    repo = fixture_repo(CLOSEST_FILES)
    roadmap_ref(repo, steps)
    return repo


def run_with(repo, env, *args):
    """(exit code, output lines, stderr) of the tool run in `repo` with `args` and the stand-ins of `env`."""
    done = subprocess.run([sys.executable, TOOL, *args], cwd=repo, capture_output=True, text=True, env=env, timeout=120)
    return done.returncode, [line for line in done.stdout.splitlines() if line.strip()], done.stderr


def piped_run(repo, env, pipe="", words=(PRIOR_WORD,)):
    """(command, stdout) of the --prior-work run of `words` in `repo` with `pipe` (such as ` | tail -20`) after it, run by a shell
    as an agent runs it. `command` is the command a transcript records; `stdout` is the text its tool result holds: the pipe's output."""
    text = " ".join(words)
    line = "%s %s --prior-work %s%s" % (shlex.quote(sys.executable), shlex.quote(TOOL), text, pipe)
    done = subprocess.run(["sh", "-c", line], cwd=repo, capture_output=True, text=True, env=env, timeout=120)
    return "bin/item-search --prior-work %s%s" % (text, pipe), done.stdout


def bash_transcript(command, text, name="Bash"):
    """The transcript records of one `name` call (Bash, or PowerShell) of `command` and its result `text`, as
    `search_claims.searches` reads them."""
    use = {"type": "tool_use", "id": "run1", "name": name, "input": {"command": command}}
    result = {"type": "tool_result", "tool_use_id": "run1", "content": text}
    return [{"type": "assistant", "message": {"content": [use]}}, {"type": "user", "message": {"content": [result]}}]


def backing_gap(command, text, name="Bash"):
    """(searches, gap) of one call of `command` with result `text`: the gap is None when a --prior-work run of that call backs
    PRIOR_WORD, else the sentence `prior_run_gap` gives for the refusal."""
    found = search_claims.searches(bash_transcript(command, text, name))
    return found, search_claims.prior_run_gap(found, [PRIOR_WORD])


def crlf(text):
    """The text as a Windows console prints it: each line ends in CRLF."""
    return "".join(line + "\r\n" for line in text.splitlines())


def logged(log, tool):
    """The argv lists of each `tool` call (`gh` or `git`) the stand-ins logged, in order. No log file is no call."""
    calls = []
    if os.path.isfile(log):
        with open(log, encoding="utf-8") as handle:
            for line in handle:
                name, _, argv = line.rstrip("\n").partition(" ")
                if name == tool:
                    calls.append(json.loads(argv))
    return calls


def pr_searches(log):
    """(argv, q words) of each gh call the stand-in logged that searches GitHub's REST issue search."""
    found = []
    for argv in logged(log, "gh"):
        if argv[:1] != ["api"] or not any(arg.lstrip("/").startswith("search/issues") for arg in argv):
            continue
        query = next((arg[2:] for arg in argv if arg.startswith("q=")), None)
        if query is None:
            query = next((urllib.parse.parse_qs(arg.partition("?")[2]).get("q", [""])[0] for arg in argv if "?" in arg), "")
        found.append((argv, query.split()))
    return found


def git_verb(argv):
    """The verb of a git argv: the first word that is not a `-C`, `-c` or `--git-dir` option or its value."""
    skip = False
    for arg in argv:
        if skip:
            skip = False
        elif arg in ("-C", "-c", "--git-dir", "--work-tree"):
            skip = True
        else:
            return arg
    return ""


STALE_HIT_FILE = "docs/decisions/stale-feed-queue.md"  # a file hit of CLOSEST_WORDS, printed beside the closest step beta-step
PAREN_HIT = "docs/decisions/feed (old)" + " " * 8 + "notes.md"  # a hit path with a parenthesis and a run of spaces in it
PRINT_END = re.compile(r"^(total: \d+|showing \d+ of \d+|none \(total: 0\))$")  # the line a --prior-work run prints after its hits
PRINT_SKIP = re.compile(r"^(sources searched: |unknown: |unreadable: )")
PR_HIT = re.compile(r"^pull request (?P<id>#\d+) ")
COMMIT_HIT = re.compile(r"^commit (?P<id>[0-9a-f]{4,}): ")
BRANCH_HIT = re.compile(r"^branch (?P<id>\S.*)$")


def printed_hits(lines):
    """The hit lines of a --prior-work run, in print order: each line before its total line, except the sources line and the
    unknown and unreadable lines."""
    hits = []
    for line in lines:
        if PRINT_END.match(line):
            break
        if not PRINT_SKIP.match(line):
            hits.append(line)
    return hits


def hit_id(line):
    """(kind, id) of one printed hit: a file hit's path before its first colon, a pull request's `#N`, a commit's short hash, a
    branch's name. A line of no hit shape gives (other, None)."""
    pr = PR_HIT.match(line)
    if pr:
        return "pull request", pr.group("id")
    commit = COMMIT_HIT.match(line)
    if commit:
        return "commit", commit.group("id")
    branch = BRANCH_HIT.match(line)
    if branch:
        return "branch", branch.group("id")
    hit = HIT.match(line)
    if hit:
        return "file", hit.group("path")
    return "other", None


def closest_hit_repo():
    """A fixture repo of CLOSEST_FILES and STALE_HIT_FILE, a file hit of CLOSEST_WORDS, with CLOSEST_STEPS as its roadmap ref: a run
    of CLOSEST_WORDS prints that hit and names the closest step beta-step."""
    repo = fixture_repo(dict(CLOSEST_FILES, **{STALE_HIT_FILE: "# Stale feed queue\n\nThe stale feed queue waits.\n"}))
    roadmap_ref(repo, CLOSEST_STEPS)
    return repo


class PriorWorkTests(unittest.TestCase):
    def setUp(self):
        self.repo = prior_repo()
        self.addCleanup(shutil.rmtree, self.repo, True)
        self.env, self.log, folder = stub_env(gh_out=GH_PR_OUT)
        self.addCleanup(shutil.rmtree, folder, True)

    def assert_tool(self):
        self.assertTrue(os.path.isfile(TOOL), MISSING)

    def sources_line(self, lines):
        """The (searched, total) of the `sources searched: N/N` line, which is the first line of a --prior-work run. Fails the
        case when the run's first line is not that line."""
        match = SOURCES.match(lines[0]) if lines else None
        self.assertIsNotNone(match, "the first line is not `sources searched: N/N`: %r" % (lines[:1] or [None]))
        return int(match.group(1)), int(match.group(2))

    def test_prior_work_prints_a_hit_from_each_source(self):
        # Catches: a --prior-work run that searches the stores only, and misses a source: the pull requests (gh), the branches
        # (archive/* too), the commit messages, the concept pages, the glossary or the roadmap ref. One subtest per source.
        self.assert_tool()
        code, lines, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        for source, marker in SOURCE_MARKERS:
            with self.subTest(source=source):
                self.assertTrue(any(marker in line for line in lines),
                                "the --prior-work run printed no %s hit (marker %s): %s" % (source, marker, lines))

    def test_prior_work_prints_a_ruling_the_roadmap_ref_holds_when_no_step_repeats_it(self):
        # Catches: a roadmap source that reads the step files only, so a prior-work check misses a ruling in the ruled store
        # (roadmap/rulings/) whose words no step repeats. The step hit stays the control: both print, each from its own file.
        self.assert_tool()
        code, lines, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertTrue(any("ruling-marker-r2" in line and RULING_FILE in line for line in lines),
                        "the --prior-work run printed no hit from %s: %s" % (RULING_FILE, lines))
        self.assertTrue(any("roadmap-marker-r1" in line and ROADMAP_FILE in line for line in lines),
                        "the step-file hit is gone from the --prior-work run: %s" % lines)

    def test_prior_work_prints_the_sources_line_first_then_the_hits_then_the_last_line(self):
        # Catches: a run that prints the sources line after its hits, or no `sources searched: N/N` line first, a line that reads
        # a gap for a run whose every source ran, or a total below the nine sources the decision names.
        self.assert_tool()
        code, lines, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        searched, total = self.sources_line(lines)
        self.assertEqual(searched, total, "every source ran, so the sources line should read N/N, got %r" % lines[0])
        self.assertGreaterEqual(total, len(SOURCE_MARKERS), "the sources line counts fewer sources than the run names: %r" % lines[0])
        self.assertTrue(any(HIT.match(line) for line in lines[1:-1]), "no hit line follows the sources line: %s" % lines)
        self.assertRegex(lines[-1], r"^\d+ hits in .+ for prune$", "the last line is not the unchanged `N hits in ... for prune`")

    def test_prior_work_prints_at_most_100_hit_rows_then_a_showing_line(self):
        # Catches: a run that prints fewer than 100 hit rows, or prints them before the sources line, or ends the rows with
        # no `showing K of N` line for a cut. A run of 150 pull requests prints 100 rows after the sources line, then
        # `showing 100 of 150` as the line before the last: K is the rows printed, N the whole count of hit lines.
        self.assert_tool()
        env, _, folder = stub_env(gh_rows=150)
        self.addCleanup(shutil.rmtree, folder, True)
        code, lines, _ = run_with(self.repo, env, "--prior-work", PRIOR_WORD)
        self.sources_line(lines)
        # A sources line printed again near the end is no hit row: the rows, the `showing` line and the last line are read without it.
        body = [line for line in lines if not SOURCES.match(line)]
        showing = [i for i, line in enumerate(body) if re.match(r"^showing \d+ of \d+$", line)]
        self.assertTrue(showing, "no `showing K of N` line follows the hits of a run with 150 pull-request hits: %s" % body[:3])
        self.assertEqual(showing[0], len(body) - 2, "the `showing K of N` line is not the line before the last: %r" % body[showing[0]:])
        rows = body[:showing[0]]
        self.assertEqual(len(rows), 100, "the run printed %d hit rows after the sources line, not 100" % len(rows))
        shown, total = (int(n) for n in re.match(r"^showing (\d+) of (\d+)$", body[showing[0]]).groups())
        self.assertEqual(shown, 100, "the `showing` line says %d shown, not 100: %r" % (shown, body[showing[0]]))
        self.assertEqual(total, hit_count(body), "the `showing` line counts %d hits, not the run's %d: %r"
                         % (total, hit_count(body), body[showing[0]]))

    def test_prior_work_lists_pull_requests_in_every_state(self):
        # Catches: a pull-request read by `gh pr list`, which is GraphQL and refused to a cloud session, or a REST search
        # narrowed to one state: the spawn check needs every state, so one search names the repo and no state.
        self.assert_tool()
        run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        searches = pr_searches(self.log)
        self.assertEqual(len(searches), 1, "the run made no one REST search of pull requests: gh calls %r" % logged(self.log, "gh"))
        self.assertEqual(logged(self.log, "gh"), [searches[0][0]], "the run made a gh call beside its one REST search")
        self.assertEqual(sorted(searches[0][1]), sorted(["repo:" + REPO_SLUG, "is:pr", PRIOR_WORD]),
                         "the query is not the repo, is:pr and the word, so it may be narrowed: %r" % searches[0][1])

    def test_prior_work_prints_each_pull_request_with_its_number_state_and_title(self):
        # Catches: a merged pull request printed as closed (REST says `closed` and gives pull_request.merged_at), or a line
        # with no state or title.
        self.assert_tool()
        rows = [search_row(11, "Prune open"), search_row(12, "Prune dropped", "closed"),
                search_row(13, "Prune landed", "closed", "2026-01-02T03:04:05Z")]
        env, _, folder = stub_env(gh_out=json.dumps(rows))
        self.addCleanup(shutil.rmtree, folder, True)
        _, lines, _ = run_with(self.repo, env, "--prior-work", PRIOR_WORD)
        self.assertEqual([line for line in lines if PR_HIT.match(line)],
                         ["pull request #11 (open): Prune open", "pull request #12 (closed): Prune dropped",
                          "pull request #13 (merged): Prune landed"], "the pull-request lines: %s" % lines)

    def test_prior_work_searches_the_repo_the_origin_names(self):
        # Catches: a repo name read from a github.com URL only, so a cloud session (whose origin is a local proxy) or an ssh
        # clone searches nothing.
        self.assert_tool()
        for label, url in (("https", "https://github.com/swlshiv/banchi"), ("ssh", "git@github.com:swlshiv/banchi.git"),
                           ("cloud proxy", "http://local_proxy@127.0.0.1:41001/git/swlshiv/banchi")):
            with self.subTest(origin=label):
                git_run(self.repo, "remote", "set-url", "origin", url)
                env, log, folder = stub_env(gh_out=GH_PR_OUT, repo="swlshiv/banchi")
                self.addCleanup(shutil.rmtree, folder, True)
                _, lines, _ = run_with(self.repo, env, "--prior-work", PRIOR_WORD)
                self.assertTrue(any(GH_PR_MARKER in line for line in lines),
                                "no pull-request hit for the %s origin: gh calls %r, lines %s" % (label, logged(log, "gh"), lines))

    def test_prior_work_with_no_github_remote_says_unknown_and_searches_nothing(self):
        # Catches: a repo with no remote, or a remote that is not GitHub, read as "no pull request", or searched on GitHub
        # under the name of another host's path.
        self.assert_tool()
        for label, url in (("another host", "https://gitlab.com/fixture-owner/fixture-repo.git"),
                           ("a folder", "/srv/git/fixture-owner/fixture-repo.git"), ("no remote", None)):
            with self.subTest(origin=label):
                if url:
                    git_run(self.repo, "remote", "set-url", "origin", url)
                else:
                    git_run(self.repo, "remote", "remove", "origin")
                env, log, folder = stub_env(gh_out=GH_PR_OUT)
                self.addCleanup(shutil.rmtree, folder, True)
                _, lines, _ = run_with(self.repo, env, "--prior-work", PRIOR_WORD)
                unknown = [line for line in lines if line.startswith("unknown: pull requests (")]
                self.assertTrue(unknown and re.search("remote|origin|GitHub", unknown[0]),
                                "%s: no `unknown: pull requests` line names the remote as the cause: %s" % (label, lines[:4]))
                self.assertEqual(logged(log, "gh"), [], "%s: the run still asked GitHub" % label)

    def test_prior_work_words_that_github_reads_as_qualifiers_narrow_nothing(self):
        # Catches: the typed text passed to GitHub, where `is:open` drops closed pull requests, a leading `-` excludes the word
        # it should find, and the search still reads as complete.
        self.assert_tool()
        title = "Prune feed: keep rows open"
        env, log, folder = stub_env(gh_out=json.dumps([search_row(12, title, "closed")]))
        self.addCleanup(shutil.rmtree, folder, True)
        _, lines, _ = run_with(self.repo, env, "--prior-work", PRIOR_WORD, "is:open", "-feed", '"keep')
        unknown = any(line.startswith("unknown: pull requests (") and re.search("qualifier|word", line) for line in lines)
        self.assertTrue(unknown or "pull request #12 (closed): " + title in lines,
                        "a closed pull request that holds each word is missed, and no unknown says why: gh calls %r, %s"
                        % (logged(log, "gh"), lines[:4]))

    def test_prior_work_reads_git_branches_and_commits_and_no_network_verb(self):
        # Catches: a run that reads no branch, or no commit message, from git; and a run that fetches or lists a remote.
        self.assert_tool()
        run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        verbs = [git_verb(argv) for argv in logged(self.log, "git")]
        self.assertTrue({"branch", "for-each-ref"} & set(verbs), "the run listed no branch through git: git verbs %s" % verbs)
        self.assertIn("log", verbs, "the run read no commit message through git: git verbs %s" % verbs)
        network = [verb for verb in verbs if verb in NETWORK_VERBS]
        self.assertFalse(network, "the run made a network git call: %s" % network)

    def test_prior_work_prints_unknown_for_a_source_that_cannot_run(self):
        # Catches: a source that cannot run (gh is not logged in) printed as covered, so the sources line reads N/N; or a run
        # that stops at the unreadable source and prints no hit of the sources after it (the branch hit still prints).
        self.assert_tool()
        env, _, folder = stub_env(gh_out=GH_PR_OUT, gh_fail=True)
        self.addCleanup(shutil.rmtree, folder, True)
        code, lines, _ = run_with(self.repo, env, "--prior-work", PRIOR_WORD)
        unknown = [line for line in lines if re.search("unknown", line, re.I) and re.search(r"pull request|\bPRs?\b|\bgh\b", line, re.I)]
        self.assertTrue(unknown, "no `unknown` line names the pull-request source that could not run: %s" % lines)
        searched, total = self.sources_line(lines)
        self.assertLess(searched, total, "the sources line reads %d/%d for a run whose pull-request source did not run" % (searched, total))
        self.assertTrue(any(BRANCH_MARKER in line for line in lines), "the branch hit did not print after the pull-request source failed: %s" % lines)

    def test_prior_work_prints_the_cause_of_a_refused_search(self):
        # Catches: a 403, a 422 or the search rate limit (30 a minute) read as no pull request, or an unknown that hides which.
        self.assert_tool()
        for label, error in (("403", "Resource not accessible by integration (HTTP 403)"),
                             ("422", "Validation Failed (HTTP 422)"),
                             ("rate limit", "API rate limit exceeded for user ID 1. (HTTP 403)")):
            with self.subTest(refusal=label):
                env, _, folder = stub_env(gh_out=GH_PR_OUT, error=error)
                self.addCleanup(shutil.rmtree, folder, True)
                _, lines, _ = run_with(self.repo, env, "--prior-work", PRIOR_WORD)
                self.assertTrue(any(line.startswith("unknown: pull requests (") and error in line for line in lines),
                                "no `unknown: pull requests` line gives the cause %r: %s" % (error, lines[:4]))

    def test_prior_work_with_no_hit_prints_the_sources_line_and_a_zero_hits_last_line(self):
        # Catches: a none with no sources line (the spawn check cannot read its full sources), or a none whose last line is not
        # `0 hits in <stores> for <words>`, which is the proof a none rests on.
        self.assert_tool()
        code, lines, _ = run_with(self.repo, self.env, "--prior-work", "widget")
        self.assertEqual(code, 0, "a run with no hit exited %d, which reads as a failed call" % code)
        searched, total = self.sources_line(lines)
        self.assertEqual(searched, total, "every source ran, so the sources line should read N/N, got %r" % lines[-2])
        self.assertRegex(lines[-1], r"^0 hits in .+ for widget$", "the none's last line is not `0 hits in <stores> for widget`")

    def test_a_plain_run_prints_no_sources_line_and_calls_no_gh(self):
        # Control, green on the old tool too: a plain store search keeps its shape, and reads no pull request.
        self.assert_tool()
        code, lines, _ = run_with(self.repo, self.env, PRIOR_WORD)
        self.assertFalse(any(SOURCES.match(line) for line in lines), "a plain run printed a sources line: %s" % lines)
        self.assertRegex(lines[-1], r"^\d+ hits in .+ for prune$", "a plain run's last line changed: %r" % lines[-1])
        self.assertEqual(logged(self.log, "gh"), [], "a plain run called gh")

    def test_prior_work_with_every_store_unreadable_goes_on_and_names_each_as_unknown(self):
        # Catches: a run that exits 2 when no store can be read, so the branch, commit and gh sources never print and no
        # `unknown` line names the stores. The run goes on: each unreadable store is one `unknown` line, and the sources line
        # reads a gap. The stores are the default four and the prior ones (concept pages, glossary).
        self.assert_tool()
        if getattr(os, "geteuid", lambda: 1)() == 0:
            self.skipTest("root reads a folder with no read bit, so no store can be made unreadable")
        stores = ("docs/decisions", "docs/debts", "docs/notes", "docs/todo.md", "docs/concepts", "GLOSSARY.md")
        for rel in stores:
            path = os.path.join(self.repo, rel)
            os.chmod(path, 0)
            self.addCleanup(os.chmod, path, 0o700)  # runs before the repo's removal, which the setUp registered first
        code, lines, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertEqual(code, 0, "a run with every store unreadable exited %d, so the other sources did not run" % code)
        self.assertTrue(any(BRANCH_MARKER in line for line in lines),
                        "the branch hit did not print with every store unreadable: %s" % lines)
        for rel in stores:
            self.assertTrue(any(line.startswith("unknown:") and rel in line for line in lines),
                            "no `unknown` line names the unreadable store %s: %s" % (rel, lines))
        searched, total = self.sources_line(lines)
        self.assertLess(searched, total, "the sources line reads %d/%d with four stores unread" % (searched, total))

    def test_prior_work_reads_pull_requests_with_the_limit_of_the_search(self):
        # Catches: a REST search that reads GitHub's default page of 30, or starts one gh per page: one gh call asks for
        # 100 a page, the most GitHub gives, and for every page.
        self.assert_tool()
        env, log, folder = stub_env(gh_rows=250)
        self.addCleanup(shutil.rmtree, folder, True)
        run_with(self.repo, env, "--prior-work", PRIOR_WORD)
        searches = pr_searches(log)
        self.assertEqual(len(searches), 1, "250 matching pull requests cost these gh calls, not one search: %r" % logged(log, "gh"))
        self.assertIn("per_page=100", searches[0][0], "the search does not ask for 100 a page")
        self.assertIn("--paginate", searches[0][0], "the search reads one page only")

    def test_prior_work_counts_every_pull_request_row_the_read_returns(self):
        # Catches: a pull-request read that keeps one page (30 or 100) of 250 matching rows, so the run's count misses the
        # rest. The count of a run with 250 rows is the count of a run with none, plus 250. White space between two pages
        # counts the same.
        self.assert_tool()
        none_env, _, none_folder = stub_env(gh_rows=0)
        self.addCleanup(shutil.rmtree, none_folder, True)
        _, none_lines, _ = run_with(self.repo, none_env, "--prior-work", PRIOR_WORD)
        without = hit_count(none_lines)
        for label, answers in (("pages end to end", {}), ("a newline between pages", {"between": "\n"})):
            with self.subTest(pages=label):
                rows_env, _, rows_folder = stub_env(gh_rows=250, **answers)
                self.addCleanup(shutil.rmtree, rows_folder, True)
                _, rows_lines, _ = run_with(self.repo, rows_env, "--prior-work", PRIOR_WORD)
                with_rows = hit_count(rows_lines)
                self.assertEqual(with_rows - without, 250, "%s: the run counts %d pull-request hits for 250 matching rows"
                                 % (label, with_rows - without))

    def test_prior_work_at_the_pull_request_cap_says_unknown_capped_and_leaves_a_gap(self):
        # Catches: a pull-request search that fills its cap, returns fewer rows than its total, or that GitHub marks
        # incomplete_results, read as complete, so the sources line reads N/N over a list cut short.
        self.assert_tool()
        for label, cause, rows, answers in (("1000 rows", "capped", 1000, {}),
                                            ("4657 matches", "capped", 1000, {"total": 4657}),
                                            ("incomplete results", "incomplete", 2, {"incomplete": 1}),
                                            ("2 rows of 5 matches", "", 2, {"total": 5})):
            with self.subTest(search=label):
                env, _, folder = stub_env(gh_rows=rows, **answers)
                self.addCleanup(shutil.rmtree, folder, True)
                _, lines, _ = run_with(self.repo, env, "--prior-work", PRIOR_WORD)
                said = [line for line in lines if line.startswith("unknown: pull requests (") and cause in line]
                self.assertTrue(said, "%s: no `unknown: pull requests (... %s ...)` line: %s" % (label, cause, lines[:3]))
                searched, total = self.sources_line(lines)
                self.assertLess(searched, total, "%s: the sources line reads %d/%d" % (label, searched, total))

    def index_path(self):
        return os.path.join(self.repo, ".git", "prior-work-index.json.gz")

    def git_verbs(self):
        """The git verbs the run started, less the one read of the origin that names the repo to search."""
        verbs = [git_verb(argv) for argv in logged(self.log, "git")]
        self.assertLessEqual(verbs.count("remote"), 1, "the run read the origin more than once: %s" % verbs)
        return [verb for verb in verbs if verb != "remote"]

    def fresh_log(self):
        if os.path.isfile(self.log):
            os.remove(self.log)

    def test_prior_work_saves_an_index_and_a_run_with_nothing_new_reads_refs_only(self):
        # Catches: a --prior-work run that reads every commit and the roadmap again each time (the saved index of decision
        # shared-savings-every-surface, S2b): the second run of an unchanged repo starts one git read (the refs), writes no file,
        # and prints the same commit and roadmap hits as the first, which reads and writes the index once.
        self.assert_tool()
        _, first, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertTrue(os.path.isfile(self.index_path()), "the first run saved no index at %s" % self.index_path())
        saved = os.stat(self.index_path()).st_mtime_ns
        self.fresh_log()
        _, second, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertEqual(self.git_verbs(), ["for-each-ref"], "an unchanged repo cost git reads %s, not the refs alone" % self.git_verbs())
        self.assertEqual(os.stat(self.index_path()).st_mtime_ns, saved, "a run with nothing new rewrote the index")
        self.assertEqual(second, first, "the run from the index printed other lines than the run that built it")

    def test_prior_work_reads_only_the_commits_since_the_index(self):
        # Catches: an index that is never refreshed (a commit made after it is missed), or one rebuilt whole on each change:
        # one `log` of what the old tips do not reach and one `rev-list` count, and the new hit prints beside the old.
        self.assert_tool()
        run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        head = git_run(self.repo, "rev-parse", "HEAD").strip()
        later = git_run(self.repo, "commit-tree", "HEAD^{tree}", "-p", head, "-m", "Prune again, commit-marker-m9").strip()
        git_run(self.repo, "update-ref", "refs/heads/later-commit", later)
        self.fresh_log()
        _, lines, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertTrue(any("commit-marker-m9" in line for line in lines), "a commit made after the index is not found: %s" % lines)
        self.assertTrue(any(COMMIT_MARKER in line for line in lines), "a commit the index holds is gone: %s" % lines)
        self.assertEqual(self.git_verbs(), ["for-each-ref", "log", "rev-list"],
                         "a change of one ref cost git reads %s" % self.git_verbs())

    def bulk_tips(self, count, tag):
        """`count` commits, each on its own branch under refs/heads/bulk-<tag>/, built by one fast-import so the fixture is one git start."""
        lines = []
        for number in range(count):
            message = "%sbulk %s-%d, commit-marker-%s%d" % ("Prune " if number == count - 1 else "", tag, number, tag, number)  # only the last holds the search word, so the hits stay under the display cut
            lines += ["commit refs/heads/bulk-%s/%d" % (tag, number), "committer fixture <fixture@example.invalid> %d +0000" % (1000 + number),
                      "data %d" % len(message.encode()), message, ""]
        done = subprocess.run(["git", "-C", self.repo, "fast-import", "--quiet"], input=("\n".join(lines) + "\n").encode(),
                              capture_output=True, env=ENV)  # bytes: text mode would write CRLF on Windows and fast-import reads it into the ref name
        self.assertEqual(done.returncode, 0, "the fixture import failed: %s" % done.stderr[-300:].decode())

    def test_prior_work_names_no_tip_on_a_git_command_line_so_a_clone_with_many_refs_still_reads(self):
        # Catches: tips named as git arguments (the first read, the `--not` read of the old tips, the count), so a clone with
        # thousands of refs passes the 32,767-character Windows command line and git never starts: `unknown: commit messages` on
        # every run (q_max, 7,541 refs). The case below reads the argument length with a faked git start, because the stand-in's log stays empty on Windows.
        self.assert_tool()
        self.bulk_tips(900, "a")  # 900 tips of 41 characters each pass the limit when named as arguments
        _, first, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertTrue(any("commit-marker-a899" in line for line in first), "the first read lost a commit of a bulk ref: %s" % first[:3])
        self.assertFalse(any(line.startswith("unknown:") and "commit messages" in line for line in first), "commit messages read unknown: %s" % first[:3])
        self.bulk_tips(1, "b")
        self.fresh_log()
        _, second, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertTrue(any("commit-marker-b0" in line for line in second), "the incremental read lost the new commit: %s" % second[:3])

    def test_prior_work_reads_commits_with_the_tips_on_input_not_as_arguments(self):
        # Catches: a tip named as a git argument in the first read, the `--not` read of the old tips, or the count, so a clone with
        # thousands of refs passes the 32,767-character Windows command line. The case fakes the git start, so it reads the
        # arguments and input of each call on any OS, where the stand-in's log stays empty on Windows.
        self.assert_tool()
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
        import git_reads
        import search_claims
        old = {"refs/heads/old": "%040x" % 1}
        tips = {"refs/heads/old": "%040x" % 1}
        for number in range(2, 902):
            tips["refs/heads/n%d" % number] = "%040x" % number
        calls = []

        def fake(where, *args, stdin=None, **kwargs):
            calls.append((args, stdin))
            if args[0] == "rev-list":
                return subprocess.CompletedProcess(["git"], 0, stdout="2\n", stderr="")
            return subprocess.CompletedProcess(["git"], 0, stdout="\x1eabc1234\x1fnew commit\n", stderr="")

        real = git_reads._git
        self.addCleanup(setattr, git_reads, "_git", real)
        git_reads._git = fake
        index = {"tips": old, "commits": [["def5678", "old commit"]]}
        rows, why = search_claims._indexed_commits(self.repo, index, tips)
        self.assertIsNone(why, "the incremental read failed: %s" % why)
        self.assertEqual([call[0][0] for call in calls], ["log", "rev-list"], "the incremental read made calls %s" % [c[0][0] for c in calls])
        for args, stdin in calls:
            self.assertLess(len(" ".join(args)), 32767, "git %s was started with %d characters of arguments" % (args[0], len(" ".join(args))))
            self.assertIn("--stdin", args)
            self.assertTrue(all(tip in stdin for tip in tips.values()), "git %s was not given every tip on its input" % args[0])
        self.assertIn("^%040x" % 1, calls[0][1], "the old tip is not excluded on the log's input")

    def test_prior_work_names_a_timeout_and_a_failed_start_apart(self):
        # Catches: one text for a git read that ran past its timeout and a git that never started, which hid a 32,767-character
        # command line (q_max) behind a line that read as a slow clone.
        self.assert_tool()
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
        import git_reads
        import search_claims
        real = git_reads._git

        def failing(error):
            def fake(where, *args, why=None, **kwargs):
                why.append(error)
                return None
            return fake
        self.addCleanup(setattr, git_reads, "_git", real)
        git_reads._git = failing(subprocess.TimeoutExpired("git", 60))
        slow = search_claims._child(["git", "log"], self.repo)
        git_reads._git = failing(FileNotFoundError(206, "The filename or extension is too long"))
        broken = search_claims._child(["git", "log"], self.repo)
        self.assertIn("did not finish", slow)
        self.assertIn("could not start", broken)
        self.assertNotEqual(slow, broken)
        # A silent child is stopped on a hang, with no total limit, and reads as a read that did not finish.
        git_reads._git = real
        sys.path.append(os.path.join(os.path.dirname(HERE), "testing"))
        import silent_child as stand_in  # a silent, idle child that a hang stop must end (testing/silent_child.py)
        rows = (("git", ["git", "log", "-1"], lambda argv: "log" in argv),
                ("gh", ["gh", "pr", "list"], lambda argv: os.path.basename(argv[0]).split(".")[0] == "gh"))
        for label, args, picks in rows:
            with self.subTest(read=label):
                with stand_in.silent_child(git_reads._nowindow, picks, "[]") as reached:
                    answer = search_claims._child(args, self.repo)
                self.assertTrue(reached, "scope: no %s start was picked" % label)
                self.assertTrue(isinstance(answer, str) and "did not finish" in answer,
                                "a silent %s was not stopped on a hang and read as unfinished" % label)

    def test_prior_work_rebuilds_the_index_when_a_ref_is_deleted(self):
        # Catches: an index that keeps the commits of a deleted branch, so a prior-work run reports work that is gone.
        self.assert_tool()
        run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        git_run(self.repo, "update-ref", "-d", "refs/heads/side-commit")
        git_run(self.repo, "reflog", "expire", "--expire=now", "--all")
        git_run(self.repo, "gc", "--prune=now", "--quiet")
        _, lines, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertFalse(any(COMMIT_MARKER in line for line in lines), "a commit of a deleted branch is still reported: %s" % lines)

    def test_prior_work_finds_a_commit_only_a_tag_reaches_after_the_index_is_saved(self):
        # Catches: an index keyed on branch tips only, so a commit that only a tag (or the stash, or a janitor ref) holds is
        # missed until a branch moves: a false none from a source the run names as read.
        self.assert_tool()
        run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        only = git_run(self.repo, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "Prune by tag, commit-marker-t7").strip()
        git_run(self.repo, "update-ref", "refs/tags/only-tag", only)
        _, lines, _ = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertTrue(any("commit-marker-t7" in line for line in lines), "a tag-only commit is not found: %s" % lines)

    def test_prior_work_rebuilds_a_damaged_index_instead_of_crashing(self):
        # Catches: a saved index whose bytes are damaged (zlib.error) that crashes every later run until someone deletes it.
        self.assert_tool()
        run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        with open(self.index_path(), "rb") as handle:
            data = bytearray(handle.read())
        for offset in range(len(data) // 3, len(data) // 3 + 8):
            data[offset] ^= 0xFF
        with open(self.index_path(), "wb") as handle:
            handle.write(bytes(data))
        code, lines, err = run_with(self.repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertEqual(code, 0, "a damaged index crashed the run: %s" % err[-300:])
        self.assertTrue(any(COMMIT_MARKER in line for line in lines), "the rebuilt run lost the commit hit: %s" % lines)

    def test_prior_work_index_holds_repo_text_only(self):
        # Catches: an index that copies text from outside the committed history (an untracked file, the environment) into a file
        # the owner may share: decision public-paths-no-scrub, ruling 6.
        self.assert_tool()
        with open(os.path.join(self.repo, "untracked-secret.txt"), "w", encoding="utf-8") as handle:
            handle.write("untracked-secret-marker prune\n")
        env = dict(self.env, PRIOR_WORK_ENV_MARKER="env-secret-marker")
        run_with(self.repo, env, "--prior-work", PRIOR_WORD)
        with gzip.open(self.index_path(), "rt", encoding="utf-8") as handle:
            text = handle.read()
        for marker in ("untracked-secret-marker", "env-secret-marker"):
            self.assertNotIn(marker, text, "the index holds %s, which no commit holds" % marker)
        self.assertIn(COMMIT_MARKER, text)

    def test_prior_work_run_piped_through_tail_20_still_backs_its_line(self):
        # Catches: a --prior-work run of more than 20 lines whose output a pipe into `tail -20` cuts. The sources line prints first,
        # so the tail loses it, and the guard pairs no sources line with the call: a Prior work line that names this run backs
        # nothing. The controls, the same run with no pipe and with `tail -100`, back the line, so the cut is the one cause.
        # `tail -2` is the blessed short form: the run prints its sources line again just before the last line, so it keeps both.
        self.assert_tool()
        env, _, folder = stub_env(gh_rows=50)
        self.addCleanup(shutil.rmtree, folder, True)
        _, whole = piped_run(self.repo, env)
        self.assertGreater(len(whole.splitlines()), 20, "the run printed %d lines, not more than 20" % len(whole.splitlines()))
        for pipe in ("", " | tail -100", " | tail -20", " | tail -2"):
            with self.subTest(pipe=pipe or "no pipe"):
                command, text = piped_run(self.repo, env, pipe)
                found = search_claims.searches(bash_transcript(command, text))
                self.assertEqual(len(found), 1, "the call pairs with %d searches, not its one last line: %r" % (len(found), text[-80:]))
                # Version gap: an installed guard reads this output with the patterns it was installed with. Its sources pattern and
                # its last-line pattern must both still match the output of each pipe, or the older guard counts no run.
                self.assertIsNotNone(OLDER_SOURCES.search(text), "an older guard's reader finds no `sources searched: N/N` line in "
                                     "the output of `%s`, so it counts no run" % command)
                self.assertIsNotNone(OLDER_ITEM_LAST.search(text), "an older guard's reader finds no `N hits in ... for ...` last line "
                                     "in the output of `%s`, so it counts no run" % command)
                self.assertTrue(any(SOURCES.match(line) for line in text.splitlines()),
                                "the output of `%s` holds no `sources searched: N/N` line, so no run backs the line" % command)
                gap = search_claims.prior_run_gap(found, [PRIOR_WORD])
                self.assertIsNone(gap, "the run through `%s` backs no line: %s" % (command, gap))

    def assert_backs(self, command, text, name="Bash"):
        """The run in the transcript of `command` with output `text` backs PRIOR_WORD: one search pairs with the call, no gap."""
        found, gap = backing_gap(command, text, name)
        self.assertEqual(len(found), 1, "the output of `%s` pairs with %d searches, not its one last line: %r"
                         % (command, len(found), text[-80:]))
        self.assertIsNone(gap, "the run through `%s` backs no line: %s" % (command, gap))

    def test_prior_work_run_piped_into_a_filter_that_keeps_both_lines_backs_its_line(self):
        # Catches: a --prior-work run piped into a filter other than `tail -N` (`2>&1 | head`, `cut | head`, `grep -v`, or
        # PowerShell's `Select-Object -First`) refused, though its output still holds its sources line and its last line. The
        # run prints 16 lines, so a head of 20 cuts none. The PowerShell form is the same output with CRLF line ends.
        self.assert_tool()
        _, whole = piped_run(self.repo, self.env)
        self.assertLessEqual(len(whole.splitlines()), 20, "the run printed %d lines, more than 20" % len(whole.splitlines()))
        for pipe in (" 2>&1 | head -20", " | cut -c1-300 | head -20", " | grep -v zzzz"):
            with self.subTest(pipe=pipe):
                command, text = piped_run(self.repo, self.env, pipe)
                self.assert_backs(command, text)
        with self.subTest(pipe=" | Select-Object -First 20 (PowerShell, CRLF)"):
            _, text = piped_run(self.repo, self.env, " | head -20")
            self.assert_backs("bin/item-search --prior-work %s | Select-Object -First 20" % PRIOR_WORD, crlf(text), "PowerShell")

    def test_prior_work_run_piped_into_a_filter_that_cuts_its_last_line_is_refused_naming_the_pipe(self):
        # Catches: a --prior-work run whose output a filter cuts before its last line (`2>&1 | head -12`, `cut | head -14`, an
        # empty `head -0`, `tail -1`, or PowerShell's `Select-Object -First 20` on CRLF output). Its refusal said only that no
        # run came through, so the agent could not see which pipe cut the run. The refusal must quote the filter after the `|`.
        self.assert_tool()
        env, _, folder = stub_env(gh_rows=50)
        self.addCleanup(shutil.rmtree, folder, True)
        _, whole = piped_run(self.repo, env)
        lines = whole.splitlines()
        self.assertGreater(len(lines), 20, "the run printed %d lines, not more than 20" % len(lines))
        self.assertLess(len(lines[-1]), 300, "the last line is %d characters, so `cut -c1-300` would cut it too" % len(lines[-1]))
        for pipe, named in ((" 2>&1 | head -12", "head -12"), (" | cut -c1-300 | head -14", "head -14"),
                            (" | head -0", "head -0"), (" | tail -1", "tail -1")):
            with self.subTest(pipe=pipe):
                command, text = piped_run(self.repo, env, pipe)
                _, gap = backing_gap(command, text)
                self.assertIsNotNone(gap, "the run through `%s` backs its line, so the cut was not refused" % command)
                self.assertIn(named, gap, "the refusal of `%s` does not name the pipe `%s`: %s" % (command, named, gap))
        with self.subTest(pipe=" | Select-Object -First 20 (PowerShell, CRLF)"):
            _, text = piped_run(self.repo, env, " | head -20")
            command = "bin/item-search --prior-work %s | Select-Object -First 20" % PRIOR_WORD
            _, gap = backing_gap(command, crlf(text), "PowerShell")
            self.assertIsNotNone(gap, "the run through `%s` backs its line, so the cut was not refused" % command)
            self.assertIn("Select-Object -First 20", gap, "the refusal does not name the pipe: %s" % gap)

    def test_prior_work_prints_up_to_three_closest_steps_and_two_closest_records_best_first(self):
        # Catches: a run with no hit that prints no closest roadmap step or record, so a none has no closest id to name. The contract:
        # a closest line starts `closest step:` or `closest record:`. Four steps hold a word of CLOSEST_WORDS and three print,
        # the one that holds two words first; three records hold one or two, and two print, the one that holds two first. No
        # line holds all three words, so the run has no hit, and its count is 0 with the closest lines printed.
        self.assert_tool()
        repo = closest_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        code, lines, _ = run_with(repo, self.env, "--prior-work", *CLOSEST_WORDS)
        self.assertEqual(code, 0, "a run with no hit exited %d, which reads as a failed call" % code)
        steps = [line for line in lines if line.startswith("closest step:")]
        records = [line for line in lines if line.startswith("closest record:")]
        self.assertEqual(len(steps), 3, "the run printed %d closest steps, not 3 of the 4 that hold a word: %s" % (len(steps), lines))
        self.assertIn("beta-step", steps[0], "the first closest step is not beta-step, the one that holds two words: %r" % steps[:1])
        self.assertEqual(len(records), 2, "the run printed %d closest records, not 2 of the 3 that hold a word: %s" % (len(records), lines))
        self.assertIn("feed-queue", records[0], "the first closest record is not feed-queue, the one that holds two words: %r" % records[:1])
        self.assertEqual(hit_count(lines), 0, "the closest lines changed the hit count of a run with no hit: %r" % lines[-1:])

    def test_prior_work_last_line_names_the_first_closest_step_and_tail_two_keeps_it(self):
        # Catches: a run whose first closest step id rides only on its closest line, which `tail -2` cuts, so a guard that reads the
        # two lines the tail keeps finds no step named. The last line names it and `tail -2` keeps that line. The sources lines stay
        # plain, so an older guard's sources pattern still finds them (the piped-run case holds that).
        self.assert_tool()
        repo = closest_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        _, whole = piped_run(repo, self.env, "", CLOSEST_WORDS)
        lines = whole.splitlines()
        self.assertRegex(lines[-1], r"^0 hits in .+ for %s \(closest: beta-step\)$" % re.escape(" ".join(CLOSEST_WORDS)),
                         "the last line does not name the first closest step: %r" % lines[-1])
        self.assertRegex(lines[-2], r"^sources searched: \d+/\d+$",
                         "the line before the last is not a plain sources line: %r" % lines[-2:])
        command, tail = piped_run(repo, self.env, " | tail -2", CLOSEST_WORDS)
        self.assertIn("(closest: beta-step)", tail, "`tail -2` of the run drops the closest id: %r" % tail)
        # The run printed no hit, so the none that names the closest step is allowed over the tail too: no hit id is owed.
        claim = search_claims.none_claim("none found for stale queue feed (closest: beta-step, unrelated because it holds the lanes)")
        gap = search_claims.prior_none_gap(claim, search_claims.searches(bash_transcript(command, tail)), "Stale queue feed.")
        self.assertIsNone(gap, "a none that names the closest step is refused over the `tail -2` of a run that printed no hit: %s" % gap)

    def test_prior_work_scores_a_closest_step_on_the_words_of_all_its_lines(self):
        # Catches: a closest step scored on its first line only (`in_text(lines[0])` in lint/search_claims.py `_closest`, where the
        # unit's lines are joined). split-step holds six of the eleven words on its first line and five on its second, so scored on
        # its first line it holds six, and solo-step, which holds seven on one line, prints first. Joined, split-step holds all eleven.
        self.assert_tool()
        repo = closest_repo(SPLIT_STEPS)
        self.addCleanup(shutil.rmtree, repo, True)
        code, lines, _ = run_with(repo, self.env, "--prior-work", *SPLIT_WORDS)
        self.assertEqual(code, 0, "a run with no hit exited %d, which reads as a failed call" % code)
        steps = [line for line in lines if line.startswith("closest step:")]
        self.assertTrue(steps, "the run printed no closest step, so no step names the words: %s" % lines)
        self.assertIn("split-step", steps[0], "the first closest step is not split-step, whose words sit on two of its lines: %r" % steps[:1])

    def run_found(self, rows):
        """(lines, searches) of a --prior-work run of PRIOR_WORD in the prior repo, with `rows` pull-request rows: the lines the run
        printed and the searches its transcript holds."""
        env, _, folder = stub_env(gh_rows=rows)
        self.addCleanup(shutil.rmtree, folder, True)
        command, text = piped_run(self.repo, env)
        return text.splitlines(), search_claims.searches(bash_transcript(command, text))

    def test_a_none_over_a_run_that_showed_fewer_hits_than_it_found_is_refused(self):
        # Catches: a none that rests on a --prior-work run whose printed hits stop at 100 (`showing 100 of N`): the hits not shown may
        # hold the work the none says is absent, so the none is refused. The run is the real output of 150 pull-request rows.
        self.assert_tool()
        lines, found = self.run_found(150)
        self.assertTrue(any(re.match(r"^showing 100 of \d+$", line) for line in lines),
                        "the run printed no `showing 100 of N` line, so the none is not over a cut run: %r" % lines[-3:])
        gap = search_claims.prior_none_gap(search_claims.none_claim("none found for prune"), found, "Prune.")
        self.assertIsNotNone(gap, "a none over a run that showed 100 of its hits is allowed, though its hits not shown may hold the work")

    def printed_run(self, repo, env, words):
        """(hits, found): the hit lines a --prior-work run of `words` in `repo` printed, in print order, and the searches its
        transcript holds."""
        command, text = piped_run(repo, env, "", words)
        return printed_hits(text.splitlines()), search_claims.searches(bash_transcript(command, text))

    def hit_runs(self):
        """(shape, words, brief, hits, found) for four --prior-work runs, each whose first printed hit is of its shape: a file
        (`prune` on prior_repo, no pull-request row), a pull request (`row`, one pull-request row), a commit (`zephyr`, one
        commit and no file) and a branch (`zephyr`, a branch of that name and no other hit). The first hit's shape is asserted by
        each case that reads it."""
        env, _, folder = stub_env(gh_rows=0)
        self.addCleanup(shutil.rmtree, folder, True)
        hits, found = self.printed_run(self.repo, env, (PRIOR_WORD,))
        runs = [("file", PRIOR_WORD, "Prune.", hits, found)]
        env, _, folder = stub_env(gh_rows=1)
        self.addCleanup(shutil.rmtree, folder, True)
        hits, found = self.printed_run(self.repo, env, ("row",))
        runs.append(("pull request", "row", "Row.", hits, found))
        repo = fixture_repo({"docs/decisions/new-gripe-rule.md": "# A new gripe rule\n\nThe new rule adds a check.\n"})
        self.addCleanup(shutil.rmtree, repo, True)
        git(repo, "commit", "--allow-empty", "-q", "-m", "Zephyr the lane, commit-marker-z1")
        env, _, folder = stub_env()
        self.addCleanup(shutil.rmtree, folder, True)
        hits, found = self.printed_run(repo, env, ("zephyr",))
        runs.append(("commit", "zephyr", "Zephyr.", hits, found))
        repo = fixture_repo(FILES)
        self.addCleanup(shutil.rmtree, repo, True)
        git(repo, "branch", "zephyr")
        env, _, folder = stub_env()
        self.addCleanup(shutil.rmtree, folder, True)
        hits, found = self.printed_run(repo, env, ("zephyr",))
        runs.append(("branch", "zephyr", "Zephyr.", hits, found))
        return runs

    def test_a_bare_none_over_a_run_that_printed_a_hit_is_refused_and_names_that_hit(self):
        # Catches: a bare `none found` over a --prior-work run that printed a hit passing, though the none names no hit to say why
        # the work is absent. A none over such a run names its first printed hit and says why that hit is unrelated. One subtest per
        # hit shape: a file, a pull request, a commit and a branch.
        self.assert_tool()
        for shape, words, brief, hits, found in self.hit_runs():
            with self.subTest(shape=shape):
                self.assertTrue(hits, "the %s run printed no hit line: %r" % (shape, hits))
                self.assertEqual(hit_id(hits[0])[0], shape, "the run's first printed hit is not a %s hit: %r" % (shape, hits[:1]))
                first = hit_id(hits[0])[1]
                gap = search_claims.prior_none_gap(search_claims.none_claim("none found for %s" % words), found, brief)
                self.assertIsNotNone(gap, "a bare none over a run whose first hit is %s is allowed" % first)
                self.assertIn(first, gap, "the refusal does not name the first printed hit %s: %s" % (first, gap))
                self.assertIn("unrelated because", gap, "the refusal does not ask why the hit is unrelated: %s" % gap)

    def test_a_none_naming_the_first_printed_hit_as_a_whole_token_is_allowed(self):
        # Catches: a none that names the first printed hit by part of its id passing, or that names the second hit passing. The id is
        # matched as a whole token, as the closest id is: a directory, a remote prefix or a suffix that makes a longer id is no
        # match. The none that names the first hit whole, with its why, is the control, and so is the id at a sentence end.
        self.assert_tool()
        for shape, words, brief, hits, found in self.hit_runs():
            first = hit_id(hits[0])[1]
            cases = [("the first hit whole", first, True)]
            if shape == "file":
                cases += [("the file name alone", first.rsplit("/", 1)[1], False),
                          ("the path without its extension", first.rsplit(".", 1)[0], False),
                          ("the path under a directory", "old/" + first, False),
                          ("the path with a suffix", first + ".bak", False),
                          ("the path at a sentence end", first + ".", True),
                          ("the second printed hit", hit_id(hits[1])[1], False)]
            elif shape == "pull request":
                cases += [("the number with a digit added", first + "0", False)]
            elif shape == "branch":
                cases += [("the branch under a remote", "origin/" + first, False),
                          ("the branch with a suffix", first + ".bak", False),
                          ("the branch at a sentence end", first + ".", True)]
            else:
                cases += [("the first four hex digits of the hash", first[:4], False)]
            for label, named, allowed in cases:
                with self.subTest(shape=shape, named=label):
                    text = "none found for %s (hit: %s, unrelated because it is not this lane)" % (words, named)
                    gap = search_claims.prior_none_gap(search_claims.none_claim(text), found, brief)
                    if allowed:
                        self.assertIsNone(gap, "a none that names %s is refused: %s" % (named, gap))
                    else:
                        self.assertIsNotNone(gap, "a none that names %s is allowed, though the first printed hit is %s" % (named, first))

    def test_a_none_over_a_run_with_a_closest_step_and_hits_names_both_ids(self):
        # Catches: a none over a run that printed both a closest step and a hit passing when it names only one of the two ids, or
        # names one with a suffix or a path prefix (`beta-step.json`, `old/beta-step`). Either order inside the one parenthesis
        # passes. The closest id alone, the hit alone and a longer id are each refused; the id at a sentence end passes.
        self.assert_tool()
        repo = closest_hit_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        env, _, folder = stub_env()
        self.addCleanup(shutil.rmtree, folder, True)
        command, text = piped_run(repo, env, "", CLOSEST_WORDS)
        lines = text.splitlines()
        hits = printed_hits(lines)
        self.assertTrue(hits and hit_id(hits[0])[0] == "file", "the run's first printed hit is not a file hit: %r" % hits[:1])
        self.assertTrue(any(line.startswith("closest step: beta-step:") for line in lines), "the run printed no closest step beta-step: %r" % lines)
        found = search_claims.searches(bash_transcript(command, text))
        self.assertTrue(any(s.closest == "beta-step" for s in found), "the run's last line names no closest step beta-step: %r" % lines[-1:])
        hit = hit_id(hits[0])[1]
        closest, both = "closest: beta-step", "closest: beta-step, hit: %s" % hit
        for label, qualifier, allowed in (
                ("the closest id then the hit", "%s, unrelated because it holds the lanes, not the feed" % both, True),
                ("the hit then the closest id", "hit: %s, closest: beta-step, unrelated because it holds the lanes" % hit, True),
                ("the closest id alone", "%s, unrelated because it holds the lanes" % closest, False),
                ("the hit alone", "hit: %s, unrelated because it is a stale note" % hit, False),
                ("the closest id with a suffix", "closest: beta-step.json, hit: %s, unrelated because it holds the lanes" % hit, False),
                ("the closest id under a path", "closest: old/beta-step, hit: %s, unrelated because it holds the lanes" % hit, False),
                ("the closest id at a sentence end", "closest: beta-step., hit: %s, unrelated because it holds the lanes" % hit, True)):
            with self.subTest(names=label):
                claim = search_claims.none_claim("none found for stale queue feed (%s)" % qualifier)
                gap = search_claims.prior_none_gap(claim, found, "Stale queue feed.")
                if allowed:
                    self.assertIsNone(gap, "a none that names %s is refused: %s" % (label, gap))
                else:
                    self.assertIsNotNone(gap, "a none that names %s is allowed, though the run printed both %s and %s" % (label, hit, "beta-step"))

    def test_a_none_over_a_pipe_that_cut_the_hit_lines_is_refused(self):
        # Catches: a none over a --prior-work run piped into `tail -2` passing when the tail cut the run's hit lines, so the none cannot
        # name the first printed hit. The two lines the tail keeps are the second sources line and the count line, so the run's hit is
        # not in the output at all. A bare none, and a none that names only the closest step, are both refused. The same closest none
        # unpiped names the hit it printed, which is the control.
        self.assert_tool()
        with self.subTest("a bare none over the tail -2 of a run that printed a hit"):
            env, _, folder = stub_env(gh_rows=0)
            self.addCleanup(shutil.rmtree, folder, True)
            command, tail = piped_run(self.repo, env, " | tail -2")
            found = search_claims.searches(bash_transcript(command, tail))
            gap = search_claims.prior_none_gap(search_claims.none_claim("none found for prune"), found, "Prune.")
            self.assertIsNotNone(gap, "a bare none over the tail -2 of a run that printed a hit is allowed: %r" % tail.splitlines())
            self.assertIn("first hit", gap, "the refusal does not say the run's first hit is not shown: %s" % gap)
        repo = closest_hit_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        env, _, folder = stub_env()
        self.addCleanup(shutil.rmtree, folder, True)
        closest_none = "none found for stale queue feed (closest: beta-step, unrelated because it holds the lanes)"
        with self.subTest("a none naming only the closest step over the tail -2 of a run with a hit"):
            command, tail = piped_run(repo, env, " | tail -2", CLOSEST_WORDS)
            self.assertTrue(tail.splitlines()[-1].endswith("(closest: beta-step)"), "the tail does not keep the closest id: %r" % tail)
            found = search_claims.searches(bash_transcript(command, tail))
            gap = search_claims.prior_none_gap(search_claims.none_claim(closest_none), found, "Stale queue feed.")
            self.assertIsNotNone(gap, "a none naming only the closest step is allowed over a tail that cut the hit: %r" % tail.splitlines())
            self.assertIn("first hit", gap, "the refusal does not say the run's first hit is not shown: %s" % gap)
        with self.subTest("the same none unpiped names the hit the run printed"):
            command, text = piped_run(repo, env, "", CLOSEST_WORDS)
            hits = printed_hits(text.splitlines())
            found = search_claims.searches(bash_transcript(command, text))
            gap = search_claims.prior_none_gap(search_claims.none_claim(closest_none), found, "Stale queue feed.")
            self.assertIsNotNone(gap, "the closest-only none is allowed over the unpiped run, which printed the hit %r" % hits[:1])
            self.assertIn(hit_id(hits[0])[1], gap, "the unpiped refusal does not name the hit the run printed: %s" % gap)

    def test_a_none_over_a_redirected_run_that_was_then_tailed_is_refused(self):
        # Catches: a none over `--prior-work words > f; tail -2 f` passing. The command holds no pipe, yet the output shows no
        # hit line, so the none cannot name the first printed hit. The refusal's remedy names no tail, since no tail keeps it.
        self.assert_tool()
        env, _, folder = stub_env(gh_rows=0)
        self.addCleanup(shutil.rmtree, folder, True)
        command, text = piped_run(self.repo, env, "")
        output = "\n".join(text.splitlines()[-2:])
        found = search_claims.searches(bash_transcript(command + " > run.txt; tail -2 run.txt", output))
        gap = search_claims.prior_none_gap(search_claims.none_claim("none found for prune"), found, "Prune.")
        self.assertIsNotNone(gap, "a bare none over a redirected, tailed run is allowed: %r" % output)
        self.assertIn("first hit", gap)
        self.assertIn("no pipe and no redirect", gap)
        self.assertNotIn("longer tail", gap)
        self.assertNotIn("tail long enough", gap)

    def test_a_file_hit_whose_path_begins_with_branch_is_not_read_as_a_branch(self):
        # Catches: a file hit whose path begins `branch ` and holds a space (`branch plan.md:3: ...`) read as a branch line, so its id
        # is the rest of the line and the none that names the file by its path is refused. A branch id holds no space, so a line that
        # starts `branch ` and holds a `:<line>: ` after a space is a file hit. The run is synthetic: the stores are docs paths, so no
        # real run prints such a line.
        self.assert_tool()
        text = "\n".join(["sources searched: 7/7",
                          "branch plan.md:3: Zephyr the plan, plan-marker-p1.",
                          "total: 1",
                          "sources searched: 7/7",
                          "1 hits in docs/decisions for zephyr"]) + "\n"
        found = search_claims.searches(bash_transcript("bin/item-search --prior-work zephyr", text))
        for label, claim_text, allowed in (
                ("the file hit by its path", "none found for zephyr (hit: branch plan.md, unrelated because it is a plan)", True),
                ("the bare words", "none found for zephyr", False)):
            with self.subTest(names=label):
                gap = search_claims.prior_none_gap(search_claims.none_claim(claim_text), found, "Zephyr.")
                if allowed:
                    self.assertIsNone(gap, "a none that names the file hit `branch plan.md` is refused: %s" % gap)
                else:
                    self.assertIsNotNone(gap, "a bare none over a run whose first hit is the file `branch plan.md` is allowed")
                    self.assertIn("branch plan.md", gap, "the refusal does not name the file hit `branch plan.md`: %s" % gap)

    def test_a_hit_path_with_a_parenthesis_and_spaces_is_named_whole(self):
        # Catches: a hit path holding a parenthesis and a run of spaces, cut at the parenthesis, so the none that names the whole path
        # is refused, or the bare none over that run passes. The whole path, named with its why, is the control; the part before the
        # parenthesis is refused.
        self.assert_tool()
        repo = fixture_repo({PAREN_HIT: "# Feed\n\nPrune the feed, paren-marker-q1.\n"})
        self.addCleanup(shutil.rmtree, repo, True)
        env, _, folder = stub_env()
        self.addCleanup(shutil.rmtree, folder, True)
        hits, found = self.printed_run(repo, env, (PRIOR_WORD,))
        self.assertTrue(hits and hit_id(hits[0]) == ("file", PAREN_HIT), "the run's first printed hit is not %s: %r" % (PAREN_HIT, hits[:1]))
        for label, text, allowed in (
                ("the whole path, with its why", "none found for prune (hit: %s, unrelated because it is the feed prune)" % PAREN_HIT, True),
                ("the bare words", "none found for prune", False),
                ("the part before the parenthesis", "none found for prune (hit: docs/decisions/feed, unrelated because it is the feed prune)", False)):
            with self.subTest(names=label):
                gap = search_claims.prior_none_gap(search_claims.none_claim(text), found, "Prune.")
                if allowed:
                    self.assertIsNone(gap, "a none that names the whole paren path is refused: %s" % gap)
                else:
                    self.assertIsNotNone(gap, "a none that names %s is allowed, though the first printed hit is %s" % (label, PAREN_HIT))
                    self.assertIn(PAREN_HIT, gap, "the refusal does not name the whole first hit: %s" % gap)

    def test_a_none_with_an_inner_parenthesis_over_a_run_with_no_hit_is_allowed(self):
        # Catches: a none whose closest qualifier holds an inner parenthesis being refused. The qualifier cut stops at the first `(`,
        # so the words after an inner one become search terms that no run holds, and a none the run backs is refused. The run prints
        # no hit line, so the none needs no hit id: the hit rule applies only to a run that prints a hit.
        self.assert_tool()
        with self.subTest("qualifier with an inner parenthesis over the closest run"):
            repo = closest_repo()
            self.addCleanup(shutil.rmtree, repo, True)
            command, text = piped_run(repo, self.env, "", CLOSEST_WORDS)
            found = search_claims.searches(bash_transcript(command, text))
            self.assertTrue(any(s.closest == "beta-step" for s in found),
                            "the run named no closest step beta-step, so the none has no closest id to name: %r" % text.splitlines()[-1:])
            nested = "none found for stale queue feed (closest: beta-step, unrelated because it holds the lanes (the lane step, ruling gamma))"
            gap = search_claims.prior_none_gap(search_claims.none_claim(nested), found, "Stale queue feed.")
            self.assertIsNone(gap, "the none with an inner parenthesis in its qualifier is refused: %s" % gap)

    def test_prior_work_searches_the_record_branch_the_layout_extras_name(self):
        # Catches: a --prior-work run that reads origin/roadmap only, so a checkout whose layout extras name a fork record branch
        # misses the steps and rulings that fork holds. The default branch's line must not print: the run reads the named branch.
        self.assert_tool()
        repo = record_branch_repo(FORK_BRANCH, {ROADMAP_REF: {ROADMAP_FILE: ROADMAP_TEXT}, FORK_REF: {FORK_STEP: FORK_TEXT}})
        self.addCleanup(shutil.rmtree, repo, True)
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        self.assertEqual(layout.record_branch(repo), FORK_BRANCH, "scope: the extras file does not name the fork branch")
        self.assertEqual(git_run(repo, "cat-file", "-t", "%s:%s" % (FORK_REF, FORK_STEP)).strip(), "blob",
                         "scope: the fork branch holds no step file")
        code, lines, _ = run_with(repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertRegex(lines[-1], r"^\d+ hits in .+ for prune$", "scope: the run did not end on its last line: %r" % lines[-1:])
        self.assertTrue(any("fork-marker-f1" in line and FORK_STEP in line for line in lines),
                        "the --prior-work run printed no hit from %s, the record branch the extras name: %s" % (FORK_STEP, lines))
        self.assertFalse(any("roadmap-marker-r1" in line for line in lines),
                         "the run searched origin/roadmap, not the record branch the extras name: %s" % lines)
        self.assertTrue(any("decision-marker-d1" in line for line in lines), "the decision hit is gone from the run: %s" % lines)

    def test_prior_work_prints_the_roadmap_source_as_unknown_when_the_record_branch_key_is_no_branch_name(self):
        # Catches: a run that ignores the record-branch key and reads origin/roadmap, so a key that is no branch name prints the
        # default branch's hits with no gap. The layout error must print the roadmap source as unknown, with its reason.
        self.assert_tool()
        repo = record_branch_repo("roadmap fork", {ROADMAP_REF: {ROADMAP_FILE: ROADMAP_TEXT}})
        self.addCleanup(shutil.rmtree, repo, True)
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        with self.assertRaises(layout.BranchNameError, msg="scope: layout.record_branch must reject the key"):
            layout.record_branch(repo)
        self.assertEqual(git_run(repo, "cat-file", "-t", "%s:%s" % (ROADMAP_REF, ROADMAP_FILE)).strip(), "blob",
                         "scope: the default branch holds no step file")
        code, lines, _ = run_with(repo, self.env, "--prior-work", PRIOR_WORD)
        self.assertEqual(code, 0, "a run with a bad record-branch key exited %d, so the other sources did not run" % code)
        unknown = [line for line in lines if line.startswith("unknown: %s (" % search_claims.SRC_ROADMAP)]
        self.assertTrue(unknown, "no `unknown` line names the roadmap source for a bad record-branch key: %s" % lines)
        searched, total = self.sources_line(lines)
        self.assertLess(searched, total, "the sources line reads %d/%d for a run whose roadmap source did not run" % (searched, total))


class WrappedSearchTests(unittest.TestCase):
    def test_a_search_behind_a_command_wrapper_is_read_as_the_search(self):
        # Catches: `_item_call` and `_segment_hit` read only tokens[0], so a search behind `timeout`, `env`, `nice` or
        # `verdict` is unseen and the spawn it backs is refused. The wrapper is guard_core.resolve_command's to unwrap.
        for command in ("timeout 60 bin/item-search a b", "env X=1 bin/item-search a b",
                        "nice -n 5 bin/item-search a b", "verdict bin/item-search a b"):
            with self.subTest(command=command):
                got = item_words(command)
                self.assertEqual(got, ["a", "b"], "a wrapped item-search is not read as a search of a b: %r" % (got,))
        # Catches: the same blind spot for a grep. The patterns come out of the wrapped call, as they do from a bare one.
        command = "timeout 60 grep -rn foo docs"
        hit = search_claims._segment_hit(command, search_claims._tokens(command, guard_core), guard_core)
        self.assertIsNotNone(hit, "a grep behind `timeout 60` is not read as a search")
        self.assertEqual(hit[0][0], ["foo"], "the wrapped grep's pattern is read as %r" % (hit[0][0],))

    def test_a_wrapper_around_another_command_or_no_command_is_no_search(self):
        # The control beside the wrapped rows, green on old and new code. The item-search path here is an argument of `ls`,
        # so the wrapper must not make it a search. A bare `timeout`, and `timeout 60` with no command behind it, keep the
        # fallback: the tokens as they stand, which run no item-search.
        for command in ("timeout 60 ls bin/item-search", "timeout", "timeout 60"):
            with self.subTest(command=command):
                got = item_words(command)
                self.assertIsNone(got, "%r is read as a search of %r" % (command, got))


class BackgroundSearchTests(unittest.TestCase):
    """The spawn guard's read of a --prior-work call that ran in the background (hooks/guard_brief.py spawn_search_check)."""
    BRIEF = "Build the widget gadget.\n\nPrior work: #12 (merged) widget gadget"
    BACKGROUND = "Command running in background with ID: bk1. Output is being written to: /tmp/bk1.output"
    FOREGROUND = "sources searched: 11/11\n3 hits in docs for widget gadget"

    def refusal(self, result):
        """The refusal reason (None when the spawn passes) of a Workflow agent() spawn with BRIEF, in a session whose one
        --prior-work call of `widget gadget` got `result` as its Bash result."""
        import guard_brief
        use = {"type": "tool_use", "id": "b1", "name": "Bash", "input": {"command": "bin/item-search --prior-work widget gadget"}}
        recs = [{"type": "assistant", "sessionId": "s1", "timestamp": "2026-12-22T10:00:00Z", "message": {"content": [use]}},
                {"type": "user", "sessionId": "s1", "timestamp": "2026-12-22T10:00:01Z",
                 "message": {"content": [{"type": "tool_result", "tool_use_id": "b1", "content": result}]}}]
        folder = tempfile.mkdtemp(dir=RUN)
        path = os.path.join(folder, "session.jsonl")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("".join(json.dumps(rec) + "\n" for rec in recs))
        script = "agent({prompt: %s, agentType: 'builder'})" % json.dumps(self.BRIEF)
        found = guard_brief.spawn_search_check("Workflow", {"script": script}, path, "s1")
        return None if found is None else found[0]

    def test_a_background_search_is_refused_and_the_refusal_names_it(self):
        # Catches: a refusal that never says why a `--prior-work` run in the transcript backs nothing. A background run's
        # result holds no `sources searched` line, so the spawn is still refused, but the reason must name the background
        # call and say to run it in the foreground. The old reason holds neither word.
        reason = self.refusal(self.BACKGROUND)
        self.assertIsNotNone(reason, "a spawn resting on a background --prior-work run passed")
        self.assertIn("background", reason, "the refusal does not name the background run: %s" % reason)
        self.assertIn("foreground", reason, "the refusal does not say to rerun it in the foreground: %s" % reason)

    def test_the_background_sentence_is_only_for_a_background_run(self):
        # The control beside it, green on old and new code: a full foreground run backs the spawn, and a session with a
        # foreground run that read too little is refused with no word about the background.
        self.assertIsNone(self.refusal(self.FOREGROUND), "a spawn resting on a full foreground run was refused")
        reason = self.refusal("sources searched: 3/11\nunknown: gh (no network)")
        self.assertIsNotNone(reason, "a partial foreground run backed the spawn")
        self.assertNotIn("background", reason, "the refusal blames a background run for a foreground one: %s" % reason)


class WordWeightHomeTests(unittest.TestCase):
    def weight_defs(self, path):
        """The names of the functions of the Python file `path` that call math.log: the rare-word weight is a log of counts."""
        import ast
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        return sorted(node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and any(
            isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "log"
            and isinstance(call.func.value, ast.Name) and call.func.value.id == "math" for call in ast.walk(node)))

    def test_the_word_weight_formula_is_not_kept_in_question_form(self):
        # Catches: the rare-word scorer copied, or left, in hooks/question_form.py beside its one home in lint/search_claims.py.
        path = os.path.join(HERE, "..", "hooks", "question_form.py")
        self.assertEqual(self.weight_defs(path), [], "hooks/question_form.py still holds the word-weight formula")

    def test_the_word_weight_formula_is_in_search_claims(self):
        # Catches: the scorer moved nowhere, so no one home holds it for hooks/question_form.py to call.
        path = os.path.join(HERE, "search_claims.py")
        self.assertTrue(self.weight_defs(path), "lint/search_claims.py holds no word-weight formula for hooks/question_form.py to call")


def hit_count(lines):
    """The N of a run's last line `N hits in <stores> for <words>`. Fails the case when the last line is not that line."""
    match = LAST.match(lines[-1]) if lines else None
    if match is None:
        raise AssertionError("the last line is not `N hits in ...`: %r" % (lines[-1:] or [None]))
    return int(match.group("count"))


if __name__ == "__main__":
    unittest.main()
