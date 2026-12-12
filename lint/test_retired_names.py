#!/usr/bin/env python3
"""No tracked file keeps a name that plan o13 retired (one word per meaning). Standard library only.

    python3 lint/test_retired_names.py [--repo DIR]     # DIR defaults to this script's repo

Each name below is an exact old file name, record slug, rule anchor, identifier, log value or
message of groups 1 and 5 to 9 of the plan: guard and check, grant and override, record, finding and
safety hole, refuse, round.
Each is distinctive, so a whole-word match in a tracked file is the old name coming back. This
file, GLOSSARY.md, whose "Not" cells list them, and the generated docs/records.md are the exceptions. A HISTORY
file may keep its name only on a line whose comment holds the opt-out marker. A retired word in plain
prose ("the test will pass") is a reviewer's call, not this test's. The widened glossary check will replace this list.
RepoRetiredNamesTests scans each tracked text file for the names in RETIRED_PATTERN, so a retired name cannot return
in any file. RepoGlossaryTests checks the real GLOSSARY.md. The ready check runs both, from this file.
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
import tokenize
import unittest

import _test_git  # noqa: F401  test-run signing opt-out (lint/_test_git.py), for the fixture commits below
import _test_temp  # test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import check_glossary  # the check module: the real GLOSSARY.md cases read its rows() and words()
import layout  # the one home of where records live (lint/layout.json)
import ruled_store  # the one home of the ruled store's reader (lint/ruled_store.py)
from check_glossary import OPT_OUT  # the one home of the opt-out marker, a line that holds it is skipped
from hook_catalog import (CONCEPT_BEGIN, CONCEPT_END, CONCEPT_MEMBER, CONCEPTS_DIR, ConceptError,  # the one home of a concept page
                          is_concept_page, lines_outside_fences, recorded_commit)  # its markers, folder, members and commit

RUN_FOLDER = _test_temp.run_folder()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELF = "lint/test_retired_names.py"
GLOSSARY = "GLOSSARY.md"  # its "Not" cells name retired words on purpose
RECORDS_PAGE = "docs/records.md"  # generated; the merge tool rebuilds it from the renamed sources (records-index-at-merge)
DECISIONS = layout.layout()["kinds"]["decisions"]["path"] + "/"  # the decision records' folder, as the layout names it

# old name -> the name that replaced it
RETIRED = {
    "outcomes-word-covers-named-act": "outcomes-grant-covers-named-act",
    "git-one-entry-per-question": "git-one-record-per-question",
    "verification-never-dry-run-blocklist": "verification-never-dry-run-refusal-list",
    "roles-holes-are-debts": "roles-findings-are-debts-or-notes",
    "owner-override-pass": "owner-override",
    "cite-by-id-blocks-unread-file": "cite-by-id-refuses-unread-file",
    "reply-judge-samples-never-blocks": "reply-judge-samples-never-refuses",
    "git-env-set-denied": "git-env-set-refused",
    "settled-question-check-gap": "settled-question-unchecked",
    "override_pass": "override",
    "set_pass_context": "set_override_context",
    "set_pass_veto": "set_override_veto",
    "_pass_who": "_override_who",
    "never_passed": "never_lifted",
    "OPUS_PASSED": "OPUS_LIFTED",
    '"opus-pass"': '"opus-override"',
    "Override pass:": "Override:",
    "override pass": "override",
    "owner's word": "owner's grant",
    "recovery-must-not-gate-on-its-own-state": "recovery-independent-of-state",
    "gates-job-near-timeout": "checks-job-near-timeout",
    "verification-recovery-not-gated-on-own-state": "verification-recovery-independent-of-state",
    "roles-third-try-steps-up": "roles-third-round-steps-up",
    "merge_gate": "merge_check",
    "outcomes-tests-are-claims": "outcomes-tests-are-statements",
    "ux-claims-are-true": "ux-statements-are-true",
    "measured-claims-no-home": "measured-statements-no-home",
    "roles-sonnet-is-the-default": "roles-model-per-role-table",
    "running_lane_hit": "running_agent_hit",
    "RUNNING_LANE_TOOLS": "RUNNING_AGENT_TOOLS",
    "LANE_TOOLS": "START_TOOLS",
    "Lane kind:": "Designer kind:",
}

# old name -> the tracked file that may keep it, on each line whose comment holds the opt-out marker. The one home of
# the marker is lint/check_glossary.py, which skips the same line. The fixtures quote the old header to refuse it.
# Any other file, or an unmarked line, that holds a retired name is a hit.
HISTORY = {
    "Lane kind:": ("hooks/test_blind_brief.py",),
}


def marked_lines(path):
    """Line numbers of the comments in a Python file that hold OPT_OUT, read by the tokenizer, so a marker inside a
    string marks nothing. A file the tokenizer cannot read has none."""
    try:
        with open(path, "rb") as handle:
            return {tok.start[0] for tok in tokenize.tokenize(handle.readline)
                    if tok.type == tokenize.COMMENT and OPT_OUT in tok.string}
    except (OSError, tokenize.TokenError, SyntaxError):
        return set()


def hits(repo, name):
    """Tracked files that hold name as a whole word, any case, less the exceptions. None when git
    cannot run. A HISTORY file's line is not a hit when its comment holds OPT_OUT."""
    run = subprocess.run(["git", "-C", repo, "grep", "-n", "-i", "-w", "-F", "-e", name, "--", ".", ":!" + SELF,
                          ":!" + GLOSSARY, ":!" + RECORDS_PAGE],
                         capture_output=True, encoding="utf-8", errors="replace")
    if run.returncode not in (0, 1):  # 1 means no match; anything else is no reading
        return None
    marks, blocks, found = {}, {}, []
    for line in run.stdout.split("\n"):  # path:number:text; numbers count "\n" alone, as git grep does
        if not line:
            continue
        path, _, rest = line.partition(":")
        number = rest.partition(":")[0]
        if path in HISTORY.get(name, ()):
            if path not in marks:
                marks[path] = marked_lines(os.path.join(repo, path))
            if number.isdigit() and int(number) in marks[path]:
                continue
        if is_concept_page(path) and number.isdigit():
            if path not in blocks:
                lines = read_lines(os.path.join(repo, path))
                blocks[path] = None if lines is None else block_of(path, lines)
            if blocks[path] is not None and int(number) in blocks[path]:
                continue
        if path not in found:
            found.append(path)
    return found


class RetiredNames(unittest.TestCase):
    repo = ROOT

    def test_no_retired_name(self):
        found = {}
        for name in RETIRED:
            paths = hits(self.repo, name)
            self.assertIsNotNone(paths, "git grep could not read %s" % self.repo)
            if paths:
                found[name] = paths
        self.assertEqual(found, {}, "retired names still in use (old -> new: %s)" %
                         "; ".join("%s -> %s in %s" % (n, RETIRED[n], ", ".join(p)) for n, p in found.items()))

    def test_no_retired_file_path(self):
        files = subprocess.run(["git", "-C", self.repo, "ls-files"], capture_output=True, encoding="utf-8").stdout
        old = [p for p in files.splitlines() if any(n.strip('"') in p for n in RETIRED if "-" in n or "_" in n)]
        self.assertEqual(old, [], "files still under a retired name")


def tracked(repo):
    """The tracked paths of repo, relative to it."""
    return set(subprocess.run(["git", "-C", repo, "ls-files"], capture_output=True, encoding="utf-8",
                              errors="replace").stdout.splitlines())


def make_repo(files):
    """A git repo in this run's folder that tracks `files` (path -> text). Each case makes its own."""
    repo = tempfile.mkdtemp(prefix="repo-", dir=RUN_FOLDER)
    subprocess.run(["git", "-C", repo, "init", "-q"], check=True)
    for path, text in files.items():
        full = os.path.join(repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    subprocess.run(["git", "-C", repo, "add", "-A"], check=True)
    return repo


class History(unittest.TestCase):
    def test_every_history_path_is_a_tracked_file(self):
        files = tracked(ROOT)
        for name, paths in HISTORY.items():
            for path in paths:
                self.assertTrue(path in files, "HISTORY exempts %s for %r, and no such file is tracked" % (path, name))


class LineScope(unittest.TestCase):
    OLD = "Lane kind:"
    FILE = "hooks/test_blind_brief.py"

    def test_unmarked_old_header_line_in_its_file_is_a_hit(self):
        repo = make_repo({self.FILE: 'old = brief(header="Lane kind: blind")\n'})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(hits(repo, self.OLD), [self.FILE])

    def test_marked_old_header_line_in_its_file_is_not_a_hit(self):
        repo = make_repo({self.FILE: 'old = brief(header="Lane kind: blind")  # glossary-ok: quoted to be refused\n'})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(hits(repo, self.OLD), [])

    def test_marker_inside_a_string_on_one_line_is_not_a_marker(self):
        # A comment opener inside a string opens no comment, so the marker there marks nothing.
        repo = make_repo({self.FILE: 'old = brief(header="Lane kind: blind  # glossary-ok: quoted")\n'})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(hits(repo, self.OLD), [self.FILE])

    def test_marker_inside_a_multi_line_string_is_not_a_marker(self):
        repo = make_repo({self.FILE: 'doc = """\nold = brief(header="Lane kind: blind")  # glossary-ok: quoted\n"""\n'})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(hits(repo, self.OLD), [self.FILE])

    def test_lone_quote_in_a_comment_keeps_its_marker(self):
        # Green control: the apostrophe sits in the comment, so the comment still holds the marker.
        repo = make_repo({self.FILE: 'old = "Lane kind: blind"  # don\'t drop this glossary-ok: quoted\n'})
        self.assertTrue(self.FILE in tracked(repo), "the fixture does not track %s" % self.FILE)
        self.assertEqual(hits(repo, self.OLD), [])

    def test_marker_does_not_exempt_another_file(self):
        other = "hooks/other.py"
        repo = make_repo({other: 'old = "Lane kind: blind"  # glossary-ok: quoted to be refused\n'})
        self.assertTrue(other in tracked(repo), "the fixture does not track %s" % other)
        self.assertEqual(hits(repo, self.OLD), [other])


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


# retired-names: pattern block begins
# o13 lane B retired these names (GLOSSARY.md rows agent, mutation test, red run, command). Claude
# Code's own names stay: the hook events, `subagent_type`, the CLAUDE_CODE_* settings keys and the
# `subagents/` transcript folder. One old name stays readable until its end day, in one file:
# the `--subagent` flag of local_time.py.
RETIRED_PATTERN = (r"(?i)sub-?agent|harness[-_ ]scope|HARNESS_SCOPE|mutation harness|AUTHOR_HARNESS"
                   r"|ask-steps-run-alone|\b(?:ask|count|harmless|background)_steps?\b|\b(?:ask|harmless|chained) steps?\b"
                   r"|roles-one-role-per-worker|output-never-echo-worker-report|worker_transcript"
                   r"|WORKER_FOLDED_KEYS|(?i:red[- ]proof)")
PLATFORM = (r"SubagentStop|SubagentStart|subagent_type|(?:\\u0043|C)LAUDE_CODE_\w+"
            r"|[\"'/`]subagents(?=[\"'/`])|subagents/|SUBAGENT_MODEL")
STAYS = {  # path: the one old name it may still hold, and why
    "hooks/local_time.py": "--subagent",            # read until OLD_FLAG_ENDS
    "hooks/test_local_time.py": "--subagent",       # pins the old flag until then
    "testing/skip-locally-fail-in-ci.test.mjs": "Red proof",  # header shared with copies in other repos
    "lint/test_find_copies.py": "Red proof",        # the fixture copy of that header
    "mods/plain-diff/docs/mockup.html": "red proof",  # sample diff text
    # the writer-label alternation of OTHER_WRITER_ROW_RE: the harness writes "Subagent report:". Only this fragment
    # stays, so a bare "subagent" elsewhere in the file still fails.
    "lint/report_guard.py": "agent|subagent|",
}
# retired-names: pattern block ends
# The scan skips the paths in SKIP: an exact file, or a folder (its name ends in /) and every path under it.
SKIP = ("skills/impeccable/", "GLOSSARY.md")  # GLOSSARY.md names the retired words in its "Not" cells, on purpose
BLOCK_BEGIN = "# retired-names: pattern block begins"  # the scan reads this file as data between the two markers
BLOCK_END = "# retired-names: pattern block ends"


def skipped(rel):
    """True for a path the whole-tree scan skips: an exact SKIP file, or a path under a SKIP folder."""
    return any(rel == entry or (entry.endswith("/") and rel.startswith(entry)) for entry in SKIP)


def read_lines(path):
    """The lines of a file, split on "\\n" alone as git grep numbers them. None when the file cannot be read."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read().split("\n")
    except OSError:
        return None


def data_block(lines, begin, end, optional):
    """The line numbers a scan leaves out for one data block: its two marker lines and the lines between. A marker
    counts on its own line. Each marker stands once, begin before end. When optional, a file with neither marker has
    an empty block. Any other count, or a reversed pair, gives None, a hit, so an unpaired, reversed or doubled marker
    exempts nothing."""
    begins = [n for n, line in enumerate(lines, 1) if line.strip() == begin]
    ends = [n for n, line in enumerate(lines, 1) if line.strip() == end]
    if optional and not begins and not ends:
        return set()
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        return None
    return set(range(begins[0], ends[0] + 1))


def block_of(rel, lines):
    """The line numbers the scan leaves out of rel: this file's pattern block (markers required), or a concept page's
    rulings block (markers optional). Every other file leaves out none. None when the markers are wrong."""
    if rel == SELF:
        return data_block(lines, BLOCK_BEGIN, BLOCK_END, optional=False)
    if is_concept_page(rel):
        return data_block(lines, CONCEPT_BEGIN, CONCEPT_END, optional=True)
    return set()


def scanned_lines(rel, lines):
    """(number, text) for each line the scan reads in a tracked file, less the block_of lines. None when the markers
    are wrong, a hit, so an unpaired marker cannot exempt the rest of the file."""
    block = block_of(rel, lines)
    if block is None:
        return None
    return [(n, line) for n, line in enumerate(lines, 1) if n not in block]


def recorded_store_commit(text):
    """The store commit a concept page records, or None for a page that records none (the old form)."""
    try:
        return recorded_commit(text)
    except ConceptError:  # no marker pair, so the page records no commit
        return None


def member_matches(text):
    """{line number: CONCEPT_MEMBER match} for each `- ruling:` or `- record:` line in the Members list of a concept page,
    read as hook_catalog.concept_members reads them: under `## Members`, up to the block or the next heading."""
    matches, inside = {}, False
    for number, line in lines_outside_fences(text):
        if line is None:
            continue
        if line.startswith("## "):
            inside = line.strip() == "## Members"
        elif CONCEPT_BEGIN in line:
            inside = False
        elif inside and line.startswith("- "):
            found = CONCEPT_MEMBER.match(line)
            if found:
                matches[number] = found
    return matches


class KnownIds:
    """The ids a concept page may read as ids. A stored id is known when the ruled store holds it at the commit the page
    records, or the live store when it records none. A decision file of that name, tracked in the scanned tree, is known
    too. A recorded commit this repo does not hold reads as an empty store: nothing is fetched, nothing is known."""

    def __init__(self, repo, tracked_paths):
        self.repo, self.tracked, self.stores = repo, tracked_paths, {}

    def stored(self, commit):
        if commit not in self.stores:
            if commit is None:
                entries = ruled_store.read_store(self.repo)[0]
            elif ruled_store.store_commit(self.repo, commit):
                entries = ruled_store.read_store(self.repo, commit)[0]
            else:
                entries = []
            self.stores[commit] = {entry.get("id") for entry in entries if isinstance(entry, dict)}
        return self.stores[commit]

    def known(self, commit, ident):
        return ident in self.stored(commit) or DECISIONS + ident + ".md" in self.tracked


def member_ids_cut(text, lines, known, commit):
    """The scanned lines with the id token cut out of each member line whose id `known` accepts. The member match takes
    the whole line, so no other text on that line is cut: a word after the id, or any prose line, is still scanned."""
    matches = member_matches(text)
    cut = []
    for number, line in lines:
        found = matches.get(number)
        if found and known.known(commit, found.group(2)):
            line = line[:found.start(2)] + line[found.end(2):]
        cut.append((number, line))
    return cut


def retired_hits(repo):
    """The hits of the whole-tree scan of repo, one text line each: a path, or a numbered line, that holds a retired
    name. None when git cannot list repo."""
    listed = subprocess.run(["git", "-C", repo, "ls-files"], capture_output=True, encoding="utf-8")
    if listed.returncode != 0:
        return None
    retired, platform = re.compile(RETIRED_PATTERN), re.compile(PLATFORM)
    known = KnownIds(repo, set(listed.stdout.splitlines()))
    found = []
    for rel in listed.stdout.splitlines():
        if skipped(rel):
            continue
        if retired.search(rel):
            found.append("%s: the path" % rel)
        try:
            with open(os.path.join(repo, rel), encoding="utf-8") as f:
                text = f.read()
        except (OSError, UnicodeDecodeError):
            continue
        text = platform.sub("", text)
        if rel in STAYS:
            text = text.replace(STAYS[rel], "")
        lines = scanned_lines(rel, text.split("\n"))
        if lines is None:
            kind = "pattern block" if rel == SELF else "concept block"
            found.append("%s: the %s markers are not one begin, then one end" % (rel, kind))
            continue
        if is_concept_page(rel):
            lines = member_ids_cut(text, lines, known, recorded_store_commit(text))
        for number, line in lines:
            hit = retired.search(line)
            if hit:
                found.append("%s:%d: %s" % (rel, number, hit.group(0)))
    return found


class RepoRetiredNamesTests(unittest.TestCase):
    def test_no_retired_name_in_tracked_files(self):
        """Every tracked path and text file, less the SKIP paths and this file's pattern block: no name o13 lane B
        retired, outside the platform's own."""
        found = retired_hits(ROOT)
        self.assertIsNotNone(found, "git ls-files could not list %s" % ROOT)
        self.assertEqual(found, [], "\n".join(found[:40]))


PLANTED = "HARNESS_" "SCOPE"  # a retired name, split so this file's own source holds none in matchable form
OLD_WORD = "sub" "agent"  # a retired word, split the same way: a ruling's text or id carried it before the rename


class ScanScope(unittest.TestCase):
    """retired_hits reads this file outside its pattern block, and every other tracked file less SKIP. Each case
    plants a name in a scratch repo, so the scan's reach is shown, not assumed."""

    def this_file(self):
        with open(os.path.join(ROOT, SELF), encoding="utf-8") as f:
            return f.read()

    def test_unplanted_copy_of_this_file_is_clean(self):
        repo = make_repo({SELF: self.this_file()})
        self.assertIn(SELF, tracked(repo), "the fixture does not track %s" % SELF)
        self.assertEqual(retired_hits(repo), [])

    def test_name_planted_outside_the_pattern_block_is_named(self):
        text = self.this_file()
        repo = make_repo({SELF: text + '\nNOTE = "%s"\n' % PLANTED})
        self.assertIn(SELF, tracked(repo), "the fixture does not track %s" % SELF)
        self.assertEqual(retired_hits(repo), ["%s:%d: %s" % (SELF, text.count("\n") + 2, PLANTED)])

    def test_name_planted_inside_the_pattern_block_is_not_a_hit(self):
        text = self.this_file()
        planted = text.replace(BLOCK_BEGIN + "\n", BLOCK_BEGIN + '\nNOTE = "%s"\n' % PLANTED, 1)
        self.assertNotEqual(planted, text, "the fixture did not plant the name")
        repo = make_repo({SELF: planted})
        self.assertIn(SELF, tracked(repo), "the fixture does not track %s" % SELF)
        self.assertEqual(retired_hits(repo), [])

    def test_unpaired_block_marker_is_a_hit(self):
        kept = [line for line in self.this_file().splitlines() if line.strip() != BLOCK_END]
        repo = make_repo({SELF: "\n".join(kept) + "\n"})
        self.assertEqual(retired_hits(repo),
                         ["%s: the pattern block markers are not one begin, then one end" % SELF])

    def test_bak_sibling_of_this_file_is_scanned(self):
        repo = make_repo({SELF + ".bak": 'NOTE = "%s"\n' % PLANTED})
        self.assertIn(SELF + ".bak", tracked(repo), "the fixture does not track %s.bak" % SELF)
        self.assertEqual(retired_hits(repo), ["%s.bak:1: %s" % (SELF, PLANTED)])

    def test_skip_entries_match_exact_paths_and_folders_only(self):
        planted = 'NOTE = "%s"\n' % PLANTED
        repo = make_repo({"GLOSSARY.md": planted, "GLOSSARY.md.bak": planted,
                          "skills/impeccable/a.md": planted, "skills/impeccable-old/a.md": planted})
        self.assertIn("GLOSSARY.md.bak", tracked(repo), "the fixture does not track GLOSSARY.md.bak")
        self.assertEqual(retired_hits(repo), ["GLOSSARY.md.bak:1: %s" % PLANTED,
                                              "skills/impeccable-old/a.md:1: %s" % PLANTED])

    def test_marker_pair_in_another_file_is_still_a_hit(self):
        """The markers exempt lines of this file only. A pair around a retired name in README.md is a hit."""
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
        reads = {name for name in retired_hits.__code__.co_names if name.isupper()}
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
        found = hits(repo, PLANTED)
        self.assertEqual(found, [], "a name inside the concept block is a hit for hits(): %r" % found)

    def test_name_inside_the_concept_block_is_not_a_retired_hit(self):
        repo = make_repo({self.PAGE: "# Merge pilot\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertIn(self.PAGE, tracked(repo), "the fixture does not track %s" % self.PAGE)
        found = retired_hits(repo)
        self.assertEqual(found, [], "a name inside the concept block is a retired hit: %r" % found)

    def test_name_outside_the_concept_block_is_a_hit(self):
        page = '# Merge pilot\n\nNOTE = "%s"\n\n%s' % (PLANTED, self.block("- owner, 2026-11-20: Ruling one. -- store r-one"))
        repo = make_repo({self.PAGE: page})
        self.assertIn(self.PAGE, tracked(repo), "the fixture does not track %s" % self.PAGE)
        self.assertEqual(hits(repo, PLANTED), [self.PAGE], "a name outside the concept block is not a hit for hits()")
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
        self.assertEqual(sorted(hits(repo, PLANTED)), sorted(files),
                         "an unpaired, reversed or doubled marker exempted a name from hits()")
        self.assertEqual({line.split(":", 1)[0] for line in retired_hits(repo)}, set(files),
                         "an unpaired, reversed or doubled marker exempted a name from retired_hits()")

    def test_block_in_the_concept_folder_readme_exempts_no_hit(self):
        """docs/concepts/README.md is not a concept page (concept_pages in lint/hook_catalog.py leaves it out), so its
        block exempts nothing from hits()."""
        readme = CONCEPTS_DIR + "/README.md"
        repo = make_repo({readme: "# Concepts\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertIn(readme, tracked(repo), "the fixture does not track %s" % readme)
        self.assertEqual(hits(repo, PLANTED), [readme], "a block in the concept README exempted a name from hits()")

    def test_block_in_the_concept_folder_readme_exempts_no_retired_hit(self):
        readme = CONCEPTS_DIR + "/README.md"
        repo = make_repo({readme: "# Concepts\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertIn(readme, tracked(repo), "the fixture does not track %s" % readme)
        self.assertEqual({line.split(":", 1)[0] for line in retired_hits(repo)}, {readme},
                         "a block in the concept README exempted a name from retired_hits()")

    def test_block_markers_outside_docs_concepts_exempt_nothing(self):
        path = "docs/decisions/merge-pilot.md"
        repo = make_repo({path: "# Merge pilot\n\n" + self.block('NOTE = "%s"' % PLANTED)})
        self.assertEqual(hits(repo, PLANTED), [path], "a block in a file outside docs/concepts/ exempted a name from hits()")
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


def point_store(repo, commit):
    """Make origin/roadmap name commit in repo: the live store that a page recording no commit is read against."""
    subprocess.run(["git", "-C", repo, "update-ref", "refs/remotes/origin/roadmap", commit], check=True)


def ids_of(repo, commit):
    """The ids the ruled store holds at `commit`, or in the live store when `commit` is None."""
    return {e.get("id") for e in ruled_store.read_store(repo, commit or ruled_store.STORE_REF)[0]}


def write(repo, rel, text):
    """Write rel into repo and stage it, as make_repo does."""
    full = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as handle:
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
        self.assertEqual([h for h in hits if h.startswith(decision)], ["%s: the path" % decision],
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


TABLE_HEADING = "## Retired names"  # GLOSSARY.md's table of old names: one heading, one table, one row per old name
TABLE_HEAD = "| Old name | New name | Old name may stay in |"


def retired_table(rows):
    """GLOSSARY.md text whose retired-names table holds `rows`, each (old name, new name, where the old one may stay)."""
    lines = ["# Glossary", "", TABLE_HEADING, "", TABLE_HEAD, "|---|---|---|"]
    lines += ["| %s | %s | %s |" % row for row in rows]
    return "\n".join(lines) + "\n"


class RetiredTableContract(unittest.TestCase):
    """The names in GLOSSARY.md's retired-names table are what the check enforces, with no code change. The command
    under test is this file's own CLI, `--repo DIR RetiredNames`, which runs the scan the check will hold. Exit codes:
    0 pass, 1 a name found, 2 could not read (no table, an empty table, a broken row, or no git listing). Each case
    builds its own repo; the controls are green on the old tree, the others are its reds."""

    def run_check(self, repo):
        """(exit code, first line of stdout, git grep starts) for one run of the command on repo."""
        fd, trace = tempfile.mkstemp(dir=RUN_FOLDER, suffix=".trace")
        os.close(fd)
        env = dict(os.environ, GIT_TRACE=trace)  # git writes one "built-in: git <verb>" line per process it starts
        done = subprocess.run([sys.executable, os.path.join(ROOT, SELF), "--repo", repo, "RetiredNames"], cwd=ROOT,
                              env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        with open(trace, encoding="utf-8", errors="replace") as handle:
            greps = sum("built-in: git grep" in line for line in handle)
        return done.returncode, done.stdout.split("\n", 1)[0], greps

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
        repo = self.repo_with(retired_table([("Lane kind:", "Designer kind:", "hooks/test_blind_brief.py")]),
                              {"lib/a.py": 'old = brief(header="Lane kind: blind")\n'})
        code, _, _ = self.run_check(repo)
        self.assertEqual(code, 1, "a name in a file its row does not name: exit %d, expected 1" % code)

    def test_name_may_stay_in_the_file_its_row_names_on_a_marked_line(self):  # green control: HISTORY carried over
        repo = self.repo_with(retired_table([("Lane kind:", "Designer kind:", "hooks/test_blind_brief.py")]),
                              {"hooks/test_blind_brief.py": 'old = brief(header="Lane kind: blind")  # glossary-ok: quoted\n'})
        code, _, _ = self.run_check(repo)
        self.assertEqual(code, 0, "a marked name in the file its row names: exit %d, expected 0" % code)

    def test_missing_table_is_unknown_not_a_pass(self):
        repo = make_repo({"GLOSSARY.md": "# Glossary\n\nNo table here.\n", "lib/a.py": "x = 1\n"})
        code, first, _ = self.run_check(repo)
        self.assertEqual((code, first), (2, 'check_retired_names: UNKNOWN: GLOSSARY.md has no "## Retired names" table'),
                         "a glossary with no retired-names table: (exit, first line) differs")

    def test_table_with_no_rows_is_unknown_not_a_pass(self):  # the empty state
        repo = make_repo({"GLOSSARY.md": retired_table([]), "lib/a.py": "x = 1\n"})
        code, first, _ = self.run_check(repo)
        self.assertEqual((code, first), (2, 'check_retired_names: UNKNOWN: the "## Retired names" table has no rows'),
                         "a retired-names table with no rows: (exit, first line) differs")

    def test_broken_row_is_unknown_not_a_pass(self):
        glossary = retired_table([]).replace("|---|---|---|\n", "|---|---|---|\n| old-row-name | new-row-name |\n")
        repo = make_repo({"GLOSSARY.md": glossary, "lib/a.py": "x = 1\n"})
        code, first, _ = self.run_check(repo)
        self.assertEqual((code, first), (2, 'check_retired_names: UNKNOWN: row 1 of the "## Retired names" table has 2 cells, not 3'),
                         "a row of two cells in the retired-names table: (exit, first line) differs")

    def test_unreadable_repo_is_unknown_not_a_finding(self):
        folder = tempfile.mkdtemp(prefix="not-git-", dir=RUN_FOLDER)
        with open(os.path.join(folder, "GLOSSARY.md"), "w", encoding="utf-8") as handle:
            handle.write(retired_table([("old-row-name", "new-row-name", "—")]))
        code, first, _ = self.run_check(folder)
        self.assertEqual((code, first), (2, "check_retired_names: UNKNOWN: git ls-files could not list %s" % folder),
                         "a folder git cannot list: (exit, first line) differs")

    def test_one_scan_of_the_tree_for_all_names(self):  # the full size: 32 rows, as RETIRED holds today
        rows = [("old-name-%02d" % i, "new-name-%02d" % i, "—") for i in range(32)]
        repo = self.repo_with(retired_table(rows))
        code, _, greps = self.run_check(repo)
        self.assertLessEqual(greps, 1, "the scan of one tree started %d git grep processes for 32 names; one scan starts at most 1"
                             % greps)


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


if __name__ == "__main__":
    if "--repo" in sys.argv:
        i = sys.argv.index("--repo")
        RetiredNames.repo = sys.argv[i + 1]
        del sys.argv[i:i + 2]
    unittest.main()
