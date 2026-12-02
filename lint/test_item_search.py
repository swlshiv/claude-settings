#!/usr/bin/env python3
"""The item-search tool, bin/item-search (body in lint/search_claims.py), of decision search-claim-matches-search.

The tool takes plain words, matches case-blind, and matches a word form whose root is four letters or more ("pruned"
finds "prune" and "pruning"). It prints each hit as `path:line: text`, and its last line is always
`N hits in <stores> for <words>`, which reads `0 hits in ...` when nothing matched. "need" must not match "new".

The contract these cases assume (the builder matches it):
- `bin/item-search <words...>`, run in a repo; the repo is the one that holds the working directory.
- The stores of a repo with no stores file are docs/decisions, docs/debts, docs/notes and docs/todo.md.
- Exit 0 on hits and on none. The guard reads the last line; a non-zero exit would read as a failed call.

Each case runs the tool in a fixture repo built in a folder of this run's run folder (lint/_test_temp.py). The user's
config and home are set to that run folder, so no run reads a real stores list or the real ledger. The first assertion
of every case is that the tool exists, so a checkout without it fails on the missing tool, and no crash counts as the red.

Run with:

    python3 lint/test_item_search.py -v
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  the commit-signing opt-out, imported before any fixture that commits (one home)
import _test_temp  # noqa: E402  the run folder of this run, swept of old siblings (lint/_test_temp.py)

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


def git(repo, *args):
    subprocess.run(["git", "-C", repo, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", *args],
                   check=True, capture_output=True, env=ENV)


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
    return repo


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


if __name__ == "__main__":
    unittest.main()
