#!/usr/bin/env python3
"""Cases for lint/check_retired_names.py: the retired-names table of GLOSSARY.md and the check's patterns, read
through the check's own scan (its helpers are not copied here). Standard library only.

    python3 lint/test_retired_names.py

Each case builds its own repo in this run's folder. The contract cases run the check's CLI on it: exit 0 pass,
1 a name found, 2 could not read (no table, an empty table, a broken row, or no git listing), never a pass.
The scope cases read the check's pattern block and the concept page rules through check.scan. The real tree is
checked by the check's own CI step, `python3 lint/check_retired_names.py`, which runs before these cases.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

import _test_git  # noqa: F401  test-run signing opt-out (lint/_test_git.py), for the fixture commits below
import _test_temp  # test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import check_glossary  # the check module: the real GLOSSARY.md cases read its rows() and words()
import check_retired_names as check  # the check under test: its scan, table reader and pattern block
import layout  # the one reader of the layout file, which names the extras file that holds the record-branch key
import ruled_store  # the one home of the ruled store's reader (lint/ruled_store.py)
from hook_catalog import CONCEPT_BEGIN, CONCEPT_END, CONCEPTS_DIR  # the one home of a concept page's markers and folder

RUN_FOLDER = _test_temp.run_folder()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLOSSARY = "GLOSSARY.md"  # its "Not" cells name retired words on purpose
LANE_KIND = "Lane " "kind:"  # a retired name, split so this file's own source holds none in matchable form


def tracked(repo):
    """The tracked paths of repo, relative to it."""
    return set(subprocess.run(["git", "-C", repo, "ls-files"], capture_output=True, encoding="utf-8",
                              errors="replace").stdout.splitlines())


def make_repo(files):
    """A git repo in this run's folder that tracks `files` (path -> text). Each case makes its own."""
    repo = tempfile.mkdtemp(prefix="repo-", dir=RUN_FOLDER)
    subprocess.run(["git", "-C", repo, "init", "-q"], check=True)
    if GLOSSARY not in files:  # the check reads its table first, so a fixture without one is unknown, not clean
        files = dict(files, **{GLOSSARY: retired_table(FIXTURE_ROWS)})
    for path, text in files.items():
        full = os.path.join(repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if isinstance(text, bytes):  # raw bytes, for a file that is not UTF-8
            with open(full, "wb") as handle:
                handle.write(text)
            continue
        with open(full, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    subprocess.run(["git", "-C", repo, "add", "-A"], check=True)
    return repo


class LineScope(unittest.TestCase):
    OLD = LANE_KIND
    FILE = "hooks/test_blind_brief.py"

    def test_unmarked_old_header_line_in_its_file_is_a_hit(self):
        repo = make_repo({GLOSSARY: retired_table([(self.OLD, "Designer kind:", self.FILE)]), self.FILE: 'old = brief(header="%s blind")\n' % self.OLD})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(named_paths(repo, self.OLD), [self.FILE])

    def test_marked_old_header_line_in_its_file_is_not_a_hit(self):
        repo = make_repo({GLOSSARY: retired_table([(self.OLD, "Designer kind:", self.FILE)]), self.FILE: 'old = brief(header="%s blind")  # glossary-ok: quoted to be refused\n' % self.OLD})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(named_paths(repo, self.OLD), [])

    def test_marker_inside_a_string_on_one_line_is_not_a_marker(self):
        # A comment opener inside a string opens no comment, so the marker there marks nothing.
        repo = make_repo({GLOSSARY: retired_table([(self.OLD, "Designer kind:", self.FILE)]), self.FILE: 'old = brief(header="%s blind  # glossary-ok: quoted")\n' % self.OLD})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(named_paths(repo, self.OLD), [self.FILE])

    def test_marker_inside_a_multi_line_string_is_not_a_marker(self):
        repo = make_repo({GLOSSARY: retired_table([(self.OLD, "Designer kind:", self.FILE)]), self.FILE: 'doc = """\nold = brief(header="%s blind")  # glossary-ok: quoted\n"""\n' % self.OLD})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(named_paths(repo, self.OLD), [self.FILE])

    def test_lone_quote_in_a_comment_keeps_its_marker(self):
        # Green control: the apostrophe sits in the comment, so the comment still holds the marker.
        repo = make_repo({GLOSSARY: retired_table([(self.OLD, "Designer kind:", self.FILE)]), self.FILE: 'old = "%s blind"  # don\'t drop this glossary-ok: quoted\n' % self.OLD})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(named_paths(repo, self.OLD), [])

    def test_marker_does_not_exempt_another_file(self):
        other = "hooks/other.py"
        repo = make_repo({GLOSSARY: retired_table([(self.OLD, "Designer kind:", self.FILE)]), other: 'old = "%s blind"  # glossary-ok: quoted to be refused\n' % self.OLD})
        self.assertTrue(other in tracked(repo), "the fixture does not track %s" % other)
        self.assertEqual(named_paths(repo, self.OLD), [other])


def plural_forms(word):
    """The word with a plural `s`, `es` or `ies` taken off, so gaps, tries and claims reach gap, try and claim."""
    out = {word, word[:-1] if word.endswith("s") else word}
    if word.endswith("es"):
        out.add(word[:-2])
    if word.endswith("ies"):
        out.add(word[:-3] + "y")
    return out


class RepoGlossaryTests(unittest.TestCase):
    def test_repo_glossary_homes_resolve(self):
        """The real GLOSSARY.md: every home resolves. A path list keeps git out of it."""
        r = subprocess.run([sys.executable, check_glossary.__file__, "README.md"], cwd=ROOT,
                           capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_real_not_names_use_this_sense_only_and_keep_gap_try_claim_plain(self):
        """The real GLOSSARY.md, read through the check's own rows(): each tag is (this sense), and gap,
        try and claim are everyday words, so no "not" name may be one of them."""
        with open(os.path.join(ROOT, "GLOSSARY.md"), encoding="utf-8") as f:
            table = check_glossary.rows(f.read())
        self.assertTrue(table, "GLOSSARY.md has no rows under ## Terms")
        problems = []
        for term, _homes, names in table:
            for name in names:
                if "(" in name and not re.fullmatch(r"[^()]+ \(this sense\)", name):
                    problems.append("row '%s': not name '%s' has a tag other than (this sense)" % (term, name))
                for word in check_glossary.words(name.split(" (")[0]):
                    if plural_forms(word) & {"gap", "try", "claim"}:
                        problems.append("row '%s': not name '%s' holds '%s'; gap, try and claim are plain words"
                                        % (term, name, word))
        self.assertEqual(problems, [], "\n".join(problems))


CHECK = "lint/check_retired_names.py"  # the check: its scan, its table and its pattern block are read from this file
BLOCK_BEGIN, BLOCK_END = check.BLOCK_BEGIN, check.BLOCK_END  # the markers of the check's pattern block


def retired_hits(repo):
    """The check's hits on repo as text lines, in path and line order: `path:line: name`, or `path: text` for a hit
    with no line. Raises check.Unknown when the scan cannot read repo."""
    _rows, table, pattern = check.scan(repo)
    found = [(rel, number or 0, "%s:%d: %s" % (rel, number, name) if number is not None else "%s: %s" % (rel, name))
             for name, rel, number in table]
    found += [(rel, number or 0, "%s:%d: %s" % (rel, number, text) if number is not None else "%s: %s" % (rel, text))
              for text, rel, number, _why in pattern]
    return [line for _rel, _number, line in sorted(found, key=lambda hit: (hit[0], hit[1]))]


def named_paths(repo, name):
    """The paths the check's scan holds the name in, each once, in scan order: a table name or a pattern's text."""
    _rows, table, pattern = check.scan(repo)
    found = {rel for old, rel, _number in table if old == name}
    found |= {rel for text, rel, _number, _why in pattern if text.lower() == name.lower()}
    return sorted(found)


PLANTED = "HARNESS_" "SCOPE"  # a retired name, split so this file's own source holds none in matchable form
OLD_WORD = "sub" "agent"  # a retired word, split the same way: a ruling's text or id carried it before the rename
OLD_ASK = "ask" "_steps"  # a retired name with an underscore, split the same way: GLOSSARY.md's table holds it as a row
OLD_LOCK = "merge" "_gate"  # a retired name with an underscore, split the same way: GLOSSARY.md's table holds it as a row
FIXTURE_ROWS = [("old-row-name", "new-row-name", "—"),  # the table every scratch repo reads unless a case gives its own
                (PLANTED + " (inside words)", "CI_SCOPE", "—"), (OLD_WORD + " (inside words)", "agent", "—")]


class ScanScope(unittest.TestCase):
    """The check reads its own file outside its pattern block, and every other tracked file less its SKIP list. Each case
    plants a name in a scratch repo, so the scan's reach is shown, not assumed."""

    def this_file(self):
        with open(os.path.join(ROOT, CHECK), encoding="utf-8") as f:
            return f.read()

    def test_unplanted_copy_of_this_file_is_clean(self):
        repo = make_repo({CHECK: self.this_file()})
        self.assertIn(CHECK, tracked(repo), "the fixture does not track %s" % CHECK)
        self.assertEqual(retired_hits(repo), [])

    def test_name_planted_outside_the_pattern_block_is_named(self):
        text = self.this_file()
        repo = make_repo({CHECK: text + '\nNOTE = "%s"\n' % PLANTED})
        self.assertIn(CHECK, tracked(repo), "the fixture does not track %s" % CHECK)
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (CHECK, text.count("\n") + 2, PLANTED)])

    def test_name_planted_inside_the_pattern_block_is_not_a_hit(self):
        text = self.this_file()
        planted = text.replace(BLOCK_BEGIN + "\n", BLOCK_BEGIN + '\nNOTE = "%s"\n' % PLANTED, 1)
        self.assertNotEqual(planted, text, "the fixture did not plant the name")
        repo = make_repo({CHECK: planted})
        self.assertIn(CHECK, tracked(repo), "the fixture does not track %s" % CHECK)
        self.assertEqual(retired_hits(repo), [])

    def test_unpaired_block_marker_is_a_hit(self):
        kept = [line for line in self.this_file().splitlines() if line.strip() != BLOCK_END]
        repo = make_repo({CHECK: "\n".join(kept) + "\n"})
        self.assertEqual(retired_hits(repo),
                         ["%s: the pattern block markers are not one begin, then one end" % CHECK])

    def test_bak_sibling_of_this_file_is_scanned(self):
        repo = make_repo({CHECK + ".bak": 'NOTE = "%s"\n' % PLANTED})
        self.assertIn(CHECK + ".bak", tracked(repo), "the fixture does not track %s.bak" % CHECK)
        self.assertEqual(retired_hits(repo), ["%s.bak:1: %s" % (CHECK, PLANTED)])

    def test_this_files_own_test_file_is_scanned(self):
        """The check's own test file is not in SKIP, so a name in it is refused like a name in any other file."""
        repo = make_repo({"lint/test_retired_names.py": 'NOTE = "%s"\n' % PLANTED})
        self.assertIn("lint/test_retired_names.py", tracked(repo), "the fixture does not track the test file")
        self.assertEqual(retired_hits(repo), ["lint/test_retired_names.py:1: %s" % PLANTED])

    def test_file_with_a_nul_byte_is_skipped_and_a_text_file_is_not(self):
        """A NUL byte makes a file binary, so the scan skips it. The text file beside it, with the same name, is a hit: the
        scope is the NUL, not the name."""
        repo = make_repo({"lib/blob.py": "x = '\0%s'\n" % OLD_WORD, "lib/text.py": "x = '%s'\n" % OLD_WORD})
        self.assertIn("lib/blob.py", tracked(repo), "the fixture does not track lib/blob.py")
        self.assertEqual(retired_hits(repo), ["lib/text.py:1: %s" % OLD_WORD])

    def test_file_that_is_not_utf8_is_still_scanned(self):
        repo = make_repo({"lib/latin.py": b"x = '\xff%s'\n" % OLD_WORD.encode("ascii")})
        self.assertIn("lib/latin.py", tracked(repo), "the fixture does not track lib/latin.py")
        self.assertEqual(retired_hits(repo), ["lib/latin.py:1: %s" % OLD_WORD])

    def test_skip_entries_match_exact_paths_and_folders_only(self):
        planted = 'NOTE = "%s"\n' % PLANTED
        repo = make_repo({"GLOSSARY.md": retired_table(FIXTURE_ROWS) + planted, "GLOSSARY.md.bak": planted,
                          "skills/impeccable/a.md": planted, "skills/impeccable-old/a.md": planted})
        self.assertIn("GLOSSARY.md.bak", tracked(repo), "the fixture does not track GLOSSARY.md.bak")
        self.assertEqual(retired_hits(repo), ["GLOSSARY.md.bak:1: %s" % PLANTED,
                                              "skills/impeccable-old/a.md:1: %s" % PLANTED])

    def test_scan_of_another_repo_reads_the_given_table_the_kept_files_and_the_cut_lines(self):
        parent = make_repo({GLOSSARY: retired_table([(OLD_ASK, "new-name", "—")])})
        child = make_repo({"lib/a.py": "%s\n%s  # quoted\n" % (OLD_ASK, OLD_ASK), "docs/a.md": OLD_ASK + "\n"})
        _rows, table, _pattern = check.scan(child, table=parent, keep=lambda rel: rel.startswith("lib/"),
                                            cut=lambda line: "" if "# quoted" in line else line)
        self.assertEqual(table, [(OLD_ASK, "lib/a.py", 1)])

    def test_marker_pair_in_another_file_is_still_a_hit(self):
        """The markers exempt lines of the check's own file only. A pair around a retired name in README.md is a hit."""
        repo = make_repo({"README.md": "%s\nNOTE = \"%s\"\n%s\n" % (BLOCK_BEGIN, PLANTED, BLOCK_END)})
        self.assertIn("README.md", tracked(repo), "the fixture does not track README.md")
        self.assertEqual(retired_hits(repo), ["README.md:2: %s" % PLANTED])

    def test_pattern_block_holds_only_pattern_assignments(self):
        """The real file's pattern block assigns only the names the scan reads, so a pair wrapped round other code (a
        def, an import, a test) cannot exempt that code."""
        import ast  # local, so this edit stays inside the class
        lines = self.this_file().splitlines()
        begin = [n for n, line in enumerate(lines) if line.strip() == BLOCK_BEGIN]
        end = [n for n, line in enumerate(lines) if line.strip() == BLOCK_END]
        self.assertEqual((len(begin), len(end)), (1, 1), "the real file needs one pattern block: one begin, one end")
        reads = {name for name in check.scan.__code__.co_names if name.isupper()}
        strays = []
        for node in ast.parse("\n".join(lines[begin[0] + 1:end[0]])).body:
            names = [t.id for t in node.targets if isinstance(t, ast.Name)] if isinstance(node, ast.Assign) else []
            if not names or not all(name in reads for name in names):
                strays.append(begin[0] + 1 + node.lineno)
        self.assertEqual(strays, [], "the pattern block holds code that is not a pattern assignment, at line(s) %s"
                         % strays)


class ConceptBlock(unittest.TestCase):
    """The rulings block of a concept page (a docs/concepts/*.md file, between its two markers) is generated, so a
    retired name inside it is not a hit, by either scan. A name outside the block, an unpaired, reversed or doubled
    marker, and a block in another folder exempt nothing. Each case plants PLANTED in a scratch repo."""
    BEGIN = CONCEPT_BEGIN
    END = CONCEPT_END
    PAGE = CONCEPTS_DIR + "/merging.md"

    def block(self, body):
        return "%s\n%s\n%s\n" % (self.BEGIN, body, self.END)

    def test_name_inside_the_concept_block_is_not_a_hit(self):
        repo = make_repo({self.PAGE: "# Merge pilot\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertIn(self.PAGE, tracked(repo), "the fixture does not track %s" % self.PAGE)
        found = named_paths(repo, PLANTED)
        self.assertEqual(found, [], "a name inside the concept block is a hit for named_paths(): %r" % found)

    def test_name_inside_the_concept_block_is_not_a_retired_hit(self):
        repo = make_repo({self.PAGE: "# Merge pilot\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertIn(self.PAGE, tracked(repo), "the fixture does not track %s" % self.PAGE)
        found = retired_hits(repo)
        self.assertEqual(found, [], "a name inside the concept block is a retired hit: %r" % found)

    def test_name_outside_the_concept_block_is_a_hit(self):
        page = '# Merge pilot\n\nNOTE = "%s"\n\n%s' % (PLANTED, self.block("- owner, 2026-11-20: Ruling one. -- store r-one"))
        repo = make_repo({self.PAGE: page})
        self.assertIn(self.PAGE, tracked(repo), "the fixture does not track %s" % self.PAGE)
        self.assertEqual(named_paths(repo, PLANTED), [self.PAGE], "a name outside the concept block is not a hit for named_paths()")
        self.assertEqual(retired_hits(repo), ["%s:3: %s" % (self.PAGE, PLANTED)],
                         "a name outside the concept block is not a retired hit")

    def test_unpaired_reversed_or_doubled_marker_exempts_nothing(self):
        files = {
            "docs/concepts/begin-only.md": '%s\nNOTE = "%s"\n' % (self.BEGIN, PLANTED),
            "docs/concepts/end-only.md": 'NOTE = "%s"\n%s\n' % (PLANTED, self.END),
            "docs/concepts/reversed.md": '%s\nNOTE = "%s"\n%s\n' % (self.END, PLANTED, self.BEGIN),
            "docs/concepts/doubled.md": '%s\nNOTE = "%s"\n%s\n%s\n' % (self.BEGIN, PLANTED, self.BEGIN, self.END),
        }
        repo = make_repo(files)
        self.assertEqual({line.split(":", 1)[0] for line in retired_hits(repo)}, set(files),
                         "an unpaired, reversed or doubled marker exempted a name from retired_hits()")

    def test_block_in_the_concept_folder_readme_exempts_no_hit(self):
        """docs/concepts/README.md is not a concept page (concept_pages in lint/hook_catalog.py leaves it out), so its
        block exempts nothing from the scan."""
        readme = CONCEPTS_DIR + "/README.md"
        repo = make_repo({readme: "# Concepts\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertIn(readme, tracked(repo), "the fixture does not track %s" % readme)
        self.assertEqual(named_paths(repo, PLANTED), [readme], "a block in the concept README exempted a name from named_paths()")

    def test_block_in_the_concept_folder_readme_exempts_no_retired_hit(self):
        readme = CONCEPTS_DIR + "/README.md"
        repo = make_repo({readme: "# Concepts\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertIn(readme, tracked(repo), "the fixture does not track %s" % readme)
        self.assertEqual({line.split(":", 1)[0] for line in retired_hits(repo)}, {readme},
                         "a block in the concept README exempted a name from retired_hits()")

    def test_block_markers_outside_docs_concepts_exempt_nothing(self):
        path = "docs/decisions/merge-pilot.md"
        repo = make_repo({path: "# Merge pilot\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertEqual(named_paths(repo, PLANTED), [path], "a block in a file outside docs/concepts/ exempted a name from named_paths()")
        self.assertEqual({line.split(":", 1)[0] for line in retired_hits(repo)}, {path},
                         "a block in a file outside docs/concepts/ exempted a name from retired_hits()")

    def test_old_word_in_the_generated_block_is_not_a_retired_hit(self):
        """A store ruling's quoted text keeps the word it was written with, and the block is not read for it."""
        quote = '- owner, 2026-11-16: `"one reviewer is just another %s in the session"` — store own-review-x' % OLD_WORD
        repo = make_repo({self.PAGE: "# Merge pilot\n\n" + self.block(quote)})
        self.assertIn(self.PAGE, tracked(repo), "the fixture does not track %s" % self.PAGE)
        self.assertEqual(retired_hits(repo), [], "an old word inside the concept block is a retired hit")

    def test_old_word_in_the_hand_written_purpose_is_a_retired_hit(self):
        """The title and purpose above the block are hand-written, so an old word there is read."""
        page = "# Merge pilot\n\nThe %s note sits above the block.\n\n" % OLD_WORD + self.block("- owner, 2026-11-20: Ruling one.")
        repo = make_repo({self.PAGE: page})
        self.assertIn(self.PAGE, tracked(repo), "the fixture does not track %s" % self.PAGE)
        self.assertEqual(retired_hits(repo), ["%s:3: %s" % (self.PAGE, OLD_WORD)],
                         "an old word in the hand-written purpose is not a retired hit")


def store_entry(ident, ruling="fixture"):
    """One ruled-store entry: a JSON object with the id and the fields the store requires."""
    return {"id": ident, "at": "2026-11-16T01:44:04-06:00", "ruling": ruling, "source": "owner"}


def store_bytes(ident, ruling="fixture"):
    """The bytes git stores for store_entry(ident, ruling): the blob's content."""
    return json.dumps(store_entry(ident, ruling)).encode("utf-8")


def loose_object(repo, data):
    """The path of the loose object git keeps for blob `data` in repo, by its name (the SHA-1 of its header and bytes)."""
    name = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    return os.path.join(repo, ".git", "objects", name[:2], name[2:])


def store_commit_of(repo, ids, parent=None, ruling="fixture"):
    """A commit of the ruled store in repo, one entry per id under roadmap/rulings/. Git plumbing makes it, so no store
    file joins repo's index. Returns the commit's name."""
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

    def git(*args, data=None):
        done = subprocess.run(["git", "-C", repo, *args], input=data, capture_output=True, check=True, env=env)
        return done.stdout.decode("utf-8").strip()

    rows = "".join("100644 blob %s\t%s.json\n" % (git("hash-object", "-w", "--stdin", data=store_bytes(i, ruling)), i)
                   for i in ids)
    rulings = git("mktree", data=rows.encode())
    roadmap = git("mktree", data=("040000 tree %s\trulings\n" % rulings).encode())
    root = git("mktree", data=("040000 tree %s\troadmap\n" % roadmap).encode())
    return git("commit-tree", root, "-m", "store", *(["-p", parent] if parent else []))


def point_store(repo, commit, ref="refs/remotes/origin/roadmap"):
    """Make `ref` (origin/roadmap unless a case names one) name commit in repo: the live store that a page recording no commit
    is read against."""
    subprocess.run(["git", "-C", repo, "update-ref", ref, commit], check=True)


def ids_of(repo, commit):
    """The ids the ruled store holds at `commit`, or in the live store when `commit` is None: the ref that store_ref derives."""
    ref = commit
    if not commit:
        derive = getattr(ruled_store, "store_ref", None)
        assert callable(derive), "scope: lint/ruled_store.py holds no store_ref, the one place the store ref is derived"
        ref = derive(repo)[0]
    return {e.get("id") for e in ruled_store.read_store(repo, ref)[0]}


def write(repo, rel, text):
    """Write rel into repo and stage it, as make_repo does."""
    full = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    subprocess.run(["git", "-C", repo, "add", "-A"], check=True)


def concept_page(members, head="Purpose text.", commit=None):
    """A concept page as the generator writes it: a hand-written head, the Members list, then one marker pair around a
    block of one ruling line. `commit` is the store commit the block records, if any."""
    built = "Built from store commit %s\n\n" % commit if commit else ""
    return ("# Concept: merging\n\n%s\n\n## Members\n\n%s\n\n## Rulings\n\n%s\n%s- owner, 2026-11-20: Ruling one.\n%s\n"
            % (head, "\n".join(members), CONCEPT_BEGIN, built, CONCEPT_END))


def line_of(text, line):
    """The 1-based number of the one line of text that reads `line`."""
    assert text.split("\n").count(line) == 1, "fixture: %r is not one line of the page" % line
    return text.split("\n").index(line) + 1


class ConceptMemberIds(unittest.TestCase):
    """An id on a `- ruling:` or `- record:` member line of a concept page is left out of the scan only when the ruled
    store holds it at the commit the page records (the live store, for a page that records none), or a decision file of
    that name is tracked. Every other word on that line, and every prose line, stays scanned. Each case builds its own repo."""
    PAGE = CONCEPTS_DIR + "/merging.md"
    OTHER = "docs/notes.md"  # a page outside the concept folder
    REAL = "own-%ss-allowed-triage" % OLD_WORD  # a ruling id that holds the old word and is in the store
    MADE_UP = "own-%s-made-up-id" % OLD_WORD  # an id in neither the store nor the decisions folder
    RECORD = "lanes-%s-x" % OLD_WORD  # a record id that holds the old word, with a decision file of that name
    FORK_BRANCH = "records-fork"  # a fork's record branch, named by the record-branch key of the layout extras file
    FORK_REF = "refs/remotes/origin/" + FORK_BRANCH

    def test_real_ruling_id_on_member_line_is_not_a_hit(self):
        """The page records no store commit, so the live store is read."""
        text = concept_page(["- ruling: %s" % self.REAL])
        repo = make_repo({self.PAGE: text})
        point_store(repo, store_commit_of(repo, [self.REAL]))
        self.assertIn(self.REAL, ids_of(repo, None), "scope: the live store lacks %s" % self.REAL)
        self.assertEqual(retired_hits(repo), [], "a stored ruling id on its member line is a hit")

    def test_real_ruling_id_is_exempt_when_the_recorded_store_commit_holds_it(self):
        repo = make_repo({self.PAGE: concept_page(["- ruling: %s" % self.REAL])})
        commit = store_commit_of(repo, [self.REAL])
        write(repo, self.PAGE, concept_page(["- ruling: %s" % self.REAL], commit=commit))
        self.assertIn(self.REAL, ids_of(repo, commit), "scope: the recorded store commit lacks %s" % self.REAL)
        self.assertEqual(retired_hits(repo), [], "a ruling id that the recorded store commit holds is a hit on its member line")

    def test_real_record_id_with_a_decision_file_is_not_a_hit_on_its_member_line(self):
        decision = "docs/decisions/%s.md" % self.RECORD
        repo = make_repo({self.PAGE: concept_page(["- record: %s" % self.RECORD]), decision: "# Lanes\n"})
        self.assertIn(decision, tracked(repo), "scope: the decision file is not tracked")
        hits = retired_hits(repo)
        page_hits = [h for h in hits if h.startswith(self.PAGE + ":")]
        self.assertEqual(page_hits, [], "a record id with a decision file is a hit on its member line")
        # The exemption covers the id on the member line only: the decision file's own name is still a path hit.
        self.assertEqual([h for h in hits if h.startswith(decision)], ["%s: %s" % (decision, OLD_WORD)],
                         "the decision file's own path is not reported as a path hit")

    def test_made_up_id_on_member_line_is_a_hit(self):
        member = "- ruling: %s" % self.MADE_UP
        text = concept_page([member])
        repo = make_repo({self.PAGE: text})
        point_store(repo, store_commit_of(repo, [self.REAL]))
        self.assertNotIn(self.MADE_UP, ids_of(repo, None), "scope: the live store holds %s" % self.MADE_UP)
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (self.PAGE, line_of(text, member), OLD_WORD)],
                         "a made-up id on its member line is not a hit")

    def test_real_id_missing_from_the_recorded_store_commit_is_a_hit(self):
        """The live store holds the id, but the page records an older commit that does not: the record decides."""
        member = "- ruling: %s" % self.REAL
        repo = make_repo({self.PAGE: concept_page([member])})
        older = store_commit_of(repo, ["own-other-ruling"])
        point_store(repo, store_commit_of(repo, ["own-other-ruling", self.REAL], parent=older))
        write(repo, self.PAGE, concept_page([member], commit=older))
        self.assertNotIn(self.REAL, ids_of(repo, older), "scope: the recorded store commit holds %s" % self.REAL)
        self.assertIn(self.REAL, ids_of(repo, None), "scope: the live store lacks %s" % self.REAL)
        text = concept_page([member], commit=older)
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (self.PAGE, line_of(text, member), OLD_WORD)],
                         "an id that the recorded store commit lacks is not read as the id")

    def test_real_id_is_a_hit_when_the_recorded_store_commit_is_missing(self):
        """The page records a commit this repo does not hold. The live store holds the id, but a recorded commit that is
        missing is never replaced by the live store: the id is not known, so it is a hit."""
        missing = "f" * 40
        member = "- ruling: %s" % self.REAL
        text = concept_page([member], commit=missing)
        repo = make_repo({self.PAGE: text})
        point_store(repo, store_commit_of(repo, [self.REAL]))
        self.assertIsNone(ruled_store.store_commit(repo, missing), "scope: the repo holds the recorded commit")
        self.assertIn(self.REAL, ids_of(repo, None), "scope: the live store lacks %s" % self.REAL)
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (self.PAGE, line_of(text, member), OLD_WORD)],
                         "an id on a member line whose recorded store commit is missing is not a hit")

    def test_real_id_is_a_hit_when_the_recorded_store_commit_is_unreadable(self):
        """The page records a commit whose store file is gone from the object store, so the store reads unreadable. The
        live store holds the id, a different entry for it, and an unreadable recorded store still exempts nothing."""
        member = "- ruling: %s" % self.REAL
        repo = make_repo({self.PAGE: concept_page([member])})
        recorded = store_commit_of(repo, [self.REAL], ruling="lost")
        point_store(repo, store_commit_of(repo, [self.REAL]))
        text = concept_page([member], commit=recorded)
        write(repo, self.PAGE, text)
        lost = loose_object(repo, store_bytes(self.REAL, ruling="lost"))
        self.assertTrue(os.path.isfile(lost), "scope: the recorded store's file is not a loose object")
        os.chmod(lost, stat.S_IWRITE)  # git makes objects read-only, and Windows will not delete one otherwise
        os.remove(lost)
        self.assertEqual(ruled_store.read_store(repo, recorded)[1], "unreadable", "scope: the recorded store reads ok")
        self.assertIn(self.REAL, ids_of(repo, None), "scope: the live store lacks %s" % self.REAL)
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (self.PAGE, line_of(text, member), OLD_WORD)],
                         "an id on a member line whose recorded store commit is unreadable is not a hit")

    def test_fenced_ruling_line_in_members_is_scanned(self):
        """A `- ruling:` line inside a code fence in the Members list is not a member, so its id is read as prose."""
        member = "- ruling: %s" % self.REAL
        text = concept_page(["```", member, "```"])
        repo = make_repo({self.PAGE: text})
        point_store(repo, store_commit_of(repo, [self.REAL]))
        self.assertIn(self.REAL, ids_of(repo, None), "scope: the live store lacks %s" % self.REAL)
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (self.PAGE, line_of(text, member), OLD_WORD)],
                         "a fenced ruling line in Members is not read as a member")

    def test_retired_word_in_concept_prose_is_a_hit(self):
        head = "The %s note sits above the members." % OLD_WORD
        text = concept_page([], head=head)
        repo = make_repo({self.PAGE: text})
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (self.PAGE, line_of(text, head), OLD_WORD)],
                         "a retired word in concept-page prose is not a hit")

    def test_retired_word_after_a_real_member_id_is_a_hit(self):
        member = "- ruling: %s and the %s note" % (self.REAL, OLD_WORD)
        text = concept_page([member])
        repo = make_repo({self.PAGE: text})
        point_store(repo, store_commit_of(repo, [self.REAL]))
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (self.PAGE, line_of(text, member), OLD_WORD)],
                         "a retired word after a stored id on its member line is not a hit")

    def test_real_id_on_a_member_line_outside_the_concept_folder_is_a_hit(self):
        member = "- ruling: %s" % self.REAL
        text = concept_page([member])
        repo = make_repo({self.OTHER: text})
        point_store(repo, store_commit_of(repo, [self.REAL]))
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (self.OTHER, line_of(text, member), OLD_WORD)],
                         "a stored id on a member line outside the concept folder is not a hit")

    def test_real_ruling_id_is_exempt_when_the_fork_record_branch_the_key_names_holds_it(self):
        """The layout extras key names a fork's record branch, so the live store is that branch's origin ref. The default
        store holds other rulings, and the check must read the fork's."""
        extras = json.dumps({"kinds": {}, "record-branch": self.FORK_BRANCH})
        repo = make_repo({self.PAGE: concept_page(["- ruling: %s" % self.REAL]), layout.layout()["extras"]: extras})
        self.assertEqual(layout.record_branch(repo), self.FORK_BRANCH, "scope: the extras file does not name the fork")
        default = store_commit_of(repo, ["own-other-ruling"])
        point_store(repo, default)
        fork = store_commit_of(repo, [self.REAL])
        point_store(repo, fork, self.FORK_REF)
        self.assertNotIn(self.REAL, ids_of(repo, default), "scope: the default store holds %s" % self.REAL)
        self.assertIn(self.REAL, ids_of(repo, fork), "scope: the fork store lacks %s" % self.REAL)
        self.assertEqual(retired_hits(repo), [], "a ruling id that the fork record branch holds is a hit on its member line")


TABLE_HEADING = "## Retired names"  # GLOSSARY.md's table of old names: one heading, one table, one row per old name
TABLE_HEAD = "| Old name | New name | Old name may stay in |"


def retired_table(rows, before=(), after=()):
    """GLOSSARY.md text whose retired-names table holds `rows`, each (old name, new name, where the old one may stay).
    `before` lines stand between the heading and the table, and `after` lines follow its last row."""
    lines = ["# Glossary", "", TABLE_HEADING, ""] + list(before) + [TABLE_HEAD, "|---|---|---|"]
    lines += ["| %s | %s | %s |" % row for row in rows] + list(after)
    return "\n".join(lines) + "\n"


class RetiredTableContract(unittest.TestCase):
    """The names in GLOSSARY.md's retired-names table are what the check enforces, with no code change. The command
    under test is the check's CLI, `check_retired_names.py --repo DIR`. Exit codes:
    0 pass, 1 a name found, 2 could not read (no table, an empty table, a broken row, or no git listing). Each case
    builds its own repo; the controls are green on the old tree, the others are its reds."""

    def run_check(self, repo):
        """(exit code, first line of stdout, git grep starts) for one run of the command on repo."""
        fd, trace = tempfile.mkstemp(dir=RUN_FOLDER, suffix=".trace")
        os.close(fd)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}  # the caller's GIT_* stay out, as check_run strips them
        env.update(GIT_TRACE=trace,  # git writes one "built-in: git <verb>" line per process it starts
                   GIT_CEILING_DIRECTORIES=os.path.dirname(RUN_FOLDER))  # a fixture never finds a repo above it
        done = subprocess.run([sys.executable, os.path.join(ROOT, CHECK), "--repo", repo], cwd=ROOT,
                              env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        with open(trace, encoding="utf-8", errors="replace") as handle:
            gits = sum("built-in: git" in line for line in handle)
        return done.returncode, done.stdout.split("\n", 1)[0], gits

    def repo_with(self, glossary, files=None):
        """A tracked repo: its GLOSSARY.md, one clean file, and `files`."""
        tree = {"GLOSSARY.md": glossary, "lib/a.py": "x = 1\n"}
        tree.update(files or {})
        return make_repo(tree)

    def test_clean_tree_with_a_table_passes(self):  # green control
        repo = self.repo_with(retired_table([("old-row-name", "new-row-name", "—")]))
        code, _, _ = self.run_check(repo)
        self.assertEqual(code, 0, "a tree that holds no name of the table: exit %d, expected 0" % code)

    def test_row_added_to_the_table_is_enforced_with_no_code_change(self):
        repo = self.repo_with(retired_table([("old-row-name", "new-row-name", "—")]), {"lib/a.py": 'x = "old-row-name"\n'})
        code, first, _ = self.run_check(repo)
        self.assertEqual((code, first), (1, "check_retired_names: FAIL: old-row-name -> new-row-name in lib/a.py"),
                         "a name of a table row in a file is not a finding: (exit, first line) differs")

    def test_name_outside_its_stays_file_is_a_finding(self):  # green control: the stays column is per file
        repo = self.repo_with(retired_table([(LANE_KIND, "Designer kind:", "hooks/test_blind_brief.py")]),
                              {"lib/a.py": 'old = brief(header="%s blind")\n' % LANE_KIND})
        code, _, _ = self.run_check(repo)
        self.assertEqual(code, 1, "a name in a file its row does not name: exit %d, expected 1" % code)

    def test_name_may_stay_in_the_file_its_row_names_on_a_marked_line(self):  # green control: the stays column carries the marked name
        repo = self.repo_with(retired_table([(LANE_KIND, "Designer kind:", "hooks/test_blind_brief.py")]),
                              {"hooks/test_blind_brief.py": 'old = brief(header="%s blind")  # glossary-ok: quoted\n' % LANE_KIND})
        code, _, _ = self.run_check(repo)
        self.assertEqual(code, 0, "a marked name in the file its row names: exit %d, expected 0" % code)

    def test_missing_table_is_unknown_not_a_pass(self):
        repo = make_repo({"GLOSSARY.md": "# Glossary\n\nNo table here.\n", "lib/a.py": "x = 1\n"})
        code, first, _ = self.run_check(repo)
        self.assertEqual((code, first), (2, 'check_retired_names: UNKNOWN: GLOSSARY.md has no "## Retired names" table. Add that '
                                            "heading, then the header row and one row for each retired name."),
                         "a glossary with no retired-names table: (exit, first line) differs")

    def test_table_with_no_rows_is_unknown_not_a_pass(self):  # the empty state
        repo = make_repo({"GLOSSARY.md": retired_table([]), "lib/a.py": "x = 1\n"})
        code, first, _ = self.run_check(repo)
        self.assertEqual((code, first), (2, 'check_retired_names: UNKNOWN: GLOSSARY.md:5: the "## Retired names" table has no rows. '
                                            "Add one row for each retired name."),
                         "a retired-names table with no rows: (exit, first line) differs")

    def test_broken_row_is_unknown_not_a_pass(self):
        """A row the check cannot read is UNKNOWN, with its cause and its line named, never a pass: a row of two cells, an old
        name that ends in a parenthesis other than "(inside words)", a cell with two names, a name in asterisks or with an edge
        space, and a blank or comment line that ends the table early, so a later row is no longer read. Each would match nothing
        and so pass in silence. The file holds the later row's name, so a row the check drops shows as a hit it misses."""
        after = "other-row-name"
        end_of_table = ('GLOSSARY.md:9: a row-shaped line follows the end of the "## Retired names" table, which ends at its first '
                        "line that is no row. Move it up into the table, or take out the blank or comment line above it.")
        one_name = "Write one plain name, one row for each name."
        rows = [("| old-row-name | new-row-name |",
                 'GLOSSARY.md:7: row 1 of the "## Retired names" table has 2 cells, not 3. Give it the three cells of the header.',
                 "a row of two cells"),
                ("| old-row-name (inside word) | new-row-name | — |",
                 'GLOSSARY.md:7: row 1 of the "## Retired names" table has an old name that ends in a parenthesis other than '
                 '"(inside words)". Write the suffix as "(inside words)", or take it off.',
                 "an old name that ends in a mistyped inside suffix"),
                ("| old-row-name, %s | new-row-name | — |" % after,
                 "GLOSSARY.md:7: the old name of row 1, 'old-row-name, %s', holds a backtick, a comma, an asterisk or an edge space. %s"
                 % (after, one_name), "a cell with two names"),
                ("| *old-row-name* | new-row-name | — |",
                 "GLOSSARY.md:7: the old name of row 1, '*old-row-name*', holds a backtick, a comma, an asterisk or an edge space. %s"
                 % one_name, "a name in asterisks"),
                ("| `old-row-name ` | new-row-name | — |",
                 "GLOSSARY.md:7: the old name of row 1, 'old-row-name ', holds a backtick, a comma, an asterisk or an edge space. %s"
                 % one_name, "a name with a trailing space"),
                ("| old-row-name | new-row-name | — |\n\n| %s | new-name | — |" % after, end_of_table,
                 "a blank line inside the table"),
                ("| old-row-name | new-row-name | — |\n<!-- a note -->\n| %s | new-name | — |" % after, end_of_table,
                 "a comment line inside the table")]
        for row, why, cause in rows:
            with self.subTest(cause=cause):
                glossary = retired_table([]).replace("|---|---|---|\n", "|---|---|---|\n" + row + "\n")
                repo = make_repo({"GLOSSARY.md": glossary, "lib/a.py": "x = '%s'\n" % after})
                code, first, _ = self.run_check(repo)
                self.assertEqual((code, first), (2, "check_retired_names: UNKNOWN: " + why),
                                 "%s in the retired-names table: (exit, first line) differs" % cause)

    def test_row_after_a_closed_fence_that_touches_the_table_is_unknown(self):
        """A fence right under the table's last row ends the table, so a row after the closed fence is outside the table and
        is UNKNOWN at its own line. The fence lines are dropped before the table is read, so the row must not join the table."""
        after = "other-row-name"
        for fence in ("```", "~~~"):
            with self.subTest(fence=fence):
                row = "| %s | new-name | — |" % after
                glossary = retired_table([("old-row-name", "new-row-name", "—")],
                                         after=[fence, "| example-row-name | new-example | — |", fence, row])
                repo = make_repo({"GLOSSARY.md": glossary, "lib/a.py": "x = '%s'\n" % after})
                code, first, _ = self.run_check(repo)
                where = "check_retired_names: UNKNOWN: GLOSSARY.md:%d: a row-shaped line follows the end of the " % line_of(glossary, row)
                self.assertEqual(code, 2, "a row after a closed %s fence, touching the table, is not UNKNOWN: exit %d, expected 2"
                                 % (fence, code))
                self.assertTrue(first.startswith(where), "a row after a closed %s fence, touching the table, is not UNKNOWN at its own "
                                "line: first line %r" % (fence, first))

    def fenced_example(self, fence):
        """A fenced example of the table: its header, its divider and one row, between two lines of `fence`."""
        return [fence, TABLE_HEAD, "|---|---|---|", "| example-row-name | new-example | — |", fence]

    def test_fenced_example_above_the_table_is_not_read(self):
        """A fenced example of the header and a row, above the real table, is no table. The real row is read, and the example's
        row is not. Each fence kind gets its own pass. The scope comes first: the example stands above the real row."""
        for fence in ("```", "~~~"):
            with self.subTest(fence=fence):
                glossary = retired_table([("real-row-name", "new-real", "—")], before=self.fenced_example(fence) + [""])
                self.assertLess(glossary.index("| example-row-name |"), glossary.index("| real-row-name |"),
                                "scope: the example does not stand above the real row")
                repo = self.repo_with(glossary, {"lib/a.py": 'x = "real-row-name"\n'})
                code, first, _ = self.run_check(repo)
                self.assertEqual((code, first), (1, "check_retired_names: FAIL: real-row-name -> new-real in lib/a.py"),
                                 "a %s fenced example above the table hides the real row: (exit, first line) differs" % fence)
                repo = self.repo_with(glossary, {"lib/b.py": 'x = "example-row-name"\n'})
                code, _, _ = self.run_check(repo)
                self.assertEqual(code, 0, "a %s fenced example above the table is read as a row: exit %d, expected 0" % (fence, code))

    def below_the_table(self, fence):
        """A repo whose table is followed, after a blank line, by a fenced example of it: the example's row is in lib/a.py."""
        glossary = retired_table([("real-row-name", "new-real", "—")], after=[""] + self.fenced_example(fence))
        self.assertGreater(glossary.index("| example-row-name |"), glossary.index("| real-row-name |"),
                           "scope: the example does not stand below the real row")
        return self.repo_with(glossary, {"lib/a.py": 'x = "example-row-name"\n'})

    def test_backtick_example_below_the_table_is_not_read(self):  # green control: the old reader already skipped a backtick fence
        code, _, _ = self.run_check(self.below_the_table("```"))
        self.assertEqual(code, 0, "a backtick fenced example below the table is read as a row: exit %d, expected 0" % code)

    def test_tilde_example_below_the_table_is_not_read(self):
        code, _, _ = self.run_check(self.below_the_table("~~~"))
        self.assertEqual(code, 0, "a tilde fenced example below the table is read as a row: exit %d, expected 0" % code)

    def test_unreadable_repo_is_unknown_not_a_finding(self):
        folder = tempfile.mkdtemp(prefix="not-git-", dir=RUN_FOLDER)
        with open(os.path.join(folder, "GLOSSARY.md"), "w", encoding="utf-8", newline="\n") as handle:
            handle.write(retired_table([("old-row-name", "new-row-name", "—")]))
        code, first, _ = self.run_check(folder)
        self.assertEqual((code, first), (2, "check_retired_names: UNKNOWN: git ls-files could not list %s" % folder),
                         "a folder git cannot list: (exit, first line) differs")

    def test_unreadable_file_is_unknown_not_a_pass(self):
        """A tracked file that cannot be read is UNKNOWN, named by its path, never a clean tree. A process that reads a file
        with no read bit (root, or Windows) cannot make one unreadable, so that run skips."""
        repo = self.repo_with(retired_table([("old-row-name", "new-row-name", "—")]), {"lib/locked.py": "x = 1\n"})
        locked = os.path.join(repo, "lib", "locked.py")
        self.addCleanup(os.chmod, locked, stat.S_IREAD | stat.S_IWRITE)
        os.chmod(locked, 0)
        if os.access(locked, os.R_OK):
            self.skipTest("this run reads a file with no read bit (root, or Windows), so no file can be made unreadable")
        code, first, _ = self.run_check(repo)
        self.assertEqual(code, 2, "an unreadable tracked file: exit %d, expected 2: %s" % (code, first))
        self.assertTrue(first.startswith("check_retired_names: UNKNOWN: lib/locked.py cannot be read: "),
                        "an unreadable tracked file is not named as UNKNOWN: %r" % first)

    def test_glossary_that_is_not_utf8_is_unknown_not_a_pass(self):
        repo = make_repo({"lib/a.py": "x = 1\n"})  # make_repo gives it a default GLOSSARY.md, replaced below
        with open(os.path.join(repo, GLOSSARY), "wb") as handle:
            handle.write(retired_table([("old-row-name", "new-row-name", "—")]).encode("utf-8") + b"\xff\n")
        subprocess.run(["git", "-C", repo, "add", "-A"], check=True)
        code, first, _ = self.run_check(repo)
        self.assertEqual(code, 2, "a GLOSSARY.md that is not UTF-8: exit %d, expected 2: %s" % (code, first))
        self.assertTrue(first.startswith("check_retired_names: UNKNOWN: GLOSSARY.md is not UTF-8: "),
                        "a GLOSSARY.md that is not UTF-8 is not named as UNKNOWN: %r" % first)

    def test_one_scan_of_the_tree_for_all_names(self):  # the full size: 32 rows, as the table held before the move
        small = self.repo_with(retired_table([("old-name-00", "new-name-00", "—")]))
        full = self.repo_with(retired_table([("old-name-%02d" % i, "new-name-%02d" % i, "—") for i in range(32)]))
        _code, _first, few = self.run_check(small)
        _code, _first, many = self.run_check(full)
        self.assertGreater(few, 0, "the trace holds no git process: the count below proves nothing")
        self.assertEqual(many, few, "the scan starts %d git processes for 32 names and %d for one: one scan of the tree "
                         "should start the same number for any table" % (many, few))

class RealTable(unittest.TestCase):
    def test_every_stays_path_is_a_tracked_file(self):
        """The real table: each path its third column lets keep a name is a tracked file."""
        with open(os.path.join(ROOT, GLOSSARY), encoding="utf-8") as handle:
            rows = check.retired_rows(handle.read())
        if not os.path.exists(os.path.join(ROOT, ".git")):  # a red-run copy holds no git, so no tracked list to read
            self.skipTest("no .git in %s: the tracked paths are read from git" % ROOT)
        files = tracked(ROOT)
        for old, _new, stays in rows:
            for path in stays:
                self.assertIn(path, files, "the table lets %s keep %r, and no such file is tracked" % (path, old))


class WholeWordNames(unittest.TestCase):
    """A table name is a hit as a whole word, any case: inside a longer identifier it is not. Each case builds its
    own repo; the plain name is the green control."""
    OLD, NEW = "worker" "_transcript", "agent_transcript"  # OLD split, as LANE_KIND is, so this file holds no matchable form

    def scan_of(self, text):
        return check.scan(make_repo({GLOSSARY: retired_table([(self.OLD, self.NEW, "—")]), "lib/a.py": text}))

    def test_plain_name_is_a_hit(self):  # green control
        _rows, table, _pattern = self.scan_of("x = %s\n" % self.OLD)
        self.assertEqual(table, [(self.OLD, "lib/a.py", 1)])

    def test_name_inside_a_longer_identifier_is_not_a_hit(self):
        _rows, table, _pattern = self.scan_of("x_%s = 1\n" % self.OLD)
        self.assertEqual(table, [], "a table name inside a longer identifier was a hit")

    def test_name_in_the_generated_records_page_is_not_a_hit(self):
        # A repo that still tracks the page CI writes (check.RECORDS_PAGE): its text comes from the records, which are scanned themselves.
        text = "x = %s\n" % self.OLD
        _rows, table, _pattern = check.scan(make_repo({GLOSSARY: retired_table([(self.OLD, self.NEW, "—")]),
                                                       "lib/a.py": text, check.RECORDS_PAGE: text}))
        self.assertEqual(table, [(self.OLD, "lib/a.py", 1)], "a table name in the generated records page was a hit, or the scan read no file")


class InsideWordsAndPaths(unittest.TestCase):
    """A name written `(inside words)` is a hit inside a longer word, in text and in a path. A plain name with a space is a
    hit in a path as a whole word. Each case builds its own repo with the one table row it names."""

    def scan_with(self, cell, files):
        return check.scan(make_repo(dict(files, **{GLOSSARY: retired_table([(cell, "new-name", "—")])})))

    def test_inside_words_name_is_a_hit_inside_a_longer_word(self):
        _rows, table, _pattern = self.scan_with(OLD_WORD + " (inside words)", {"lib/a.py": "x = 'my%sx'\n" % OLD_WORD})
        self.assertEqual(table, [(OLD_WORD, "lib/a.py", 1)], "an inside-words name inside a longer word is not a hit")

    def test_inside_words_name_is_a_hit_in_a_path(self):
        path = "lib/my%s_tool.py" % OLD_WORD
        _rows, table, _pattern = self.scan_with(OLD_WORD + " (inside words)", {path: "x = 1\n"})
        self.assertEqual(table, [(OLD_WORD, path, None)], "an inside-words name inside a longer path word is not a hit")

    def test_scan_of_another_repo_skips_an_inside_words_name_that_starts_inside_a_word(self):
        """With the table of another folder, a name that starts inside a word is no hit. A capital starts a camel-case word."""
        inside, camel = "my" + OLD_WORD, "my" + OLD_WORD.capitalize()
        repo = make_repo({"lib/a.py": "x = '%s'\ny = '%s'\n" % (inside, camel), "lib/%s.py" % inside: "z = 1\n"})
        _rows, own, _pattern = check.scan(repo)
        self.assertEqual(len(own), 3, "control: the repo's own scan counts each of the three: %r" % own)
        _rows, table, _pattern = check.scan(repo, table=repo)
        self.assertEqual(table, [(OLD_WORD, "lib/a.py", 2)], "a name that starts inside a word was counted")

    def test_plain_name_is_a_path_hit_only_as_a_whole_word(self):
        """A plain name (a space, a hyphen or an underscore in it) is a path hit where no letter or digit sits next to it. In a
        path `_`, `-`, `.`, `/` and a space separate words: a name after `test_` or before `_x` is a hit, and a name with a
        letter after it or before it (`task_steps`, `merge_gates`) is no hit. Each row is its own repo: (name, path, want, cause)."""
        spaced = "old " + "thing"
        rows = [(spaced, "lib/an old thing.py", [(spaced, "lib/an old thing.py", None)],
                 "a plain name with a space is not a path hit as a whole word"),
                (OLD_ASK, "lib/%s.py" % OLD_ASK, [(OLD_ASK, "lib/%s.py" % OLD_ASK, None)],
                 "a plain name with an underscore is not a path hit as a whole word"),
                (OLD_LOCK, "lib/test_%s.py" % OLD_LOCK, [(OLD_LOCK, "lib/test_%s.py" % OLD_LOCK, None)],
                 "a name after an underscore in a path is not a path hit"),
                (OLD_LOCK, "lib/%s_x.py" % OLD_LOCK, [(OLD_LOCK, "lib/%s_x.py" % OLD_LOCK, None)],
                 "a name before an underscore in a path is not a path hit"),
                (OLD_LOCK, "a/%ss.py" % OLD_LOCK, [],
                 "a name with a letter after it in a path is a path hit"),
                (OLD_ASK, "lint/task_steps.py", [],
                 "a plain name that ends a longer path word is a path hit")]
        for name, path, want, cause in rows:
            with self.subTest(cause=cause):
                _rows, table, _pattern = self.scan_with(name, {path: "x = 1\n"})
                self.assertEqual(table, want, cause)


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


if __name__ == "__main__":
    unittest.main()
