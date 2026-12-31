#!/usr/bin/env python3
"""No tracked file keeps a name that the glossary's table of retired names lists. Standard library only.

    python3 lint/check_retired_names.py [--repo DIR]     # DIR defaults to this script's repo

The names come from one place: the `## Retired names` table of GLOSSARY.md, one row per old name. A row
reads `| Old name | New name | Old name may stay in |`. The old name is a whole word, any case, in any tracked
text file, and in a path (a name with a hyphen, an underscore or a space, where no letter or digit sits next to it;
`_` and `-` are separators there, so a `test_` before the name does not hide it). An old name written `name (inside words)`
is a hit inside a longer word too, and anywhere in a path.
The third cell lists the files that may keep it, each only on a line whose comment holds
the opt-out marker of lint/check_glossary.py (a Python comment, read by the tokenizer, so a marker inside a
string marks nothing), or is a dash for none.

Two short lists stay here, in the pattern block, because a table row cannot say them: PLATFORM (Claude Code's own
names, cut from each line before the scan) and STAYS (one old spelling that one file keeps, cut from that file). The scan
skips GLOSSARY.md (its table and "Not" cells name the old words on purpose), this file's pattern block, a concept
page's generated rulings block and the ids on its member lines, and, for whole-word table names only, the generated
docs/records.md.

One `git ls-files` and one read per file. A file with a NUL byte is binary and is skipped. Exit 0: clean. Exit 1: a
name found. Exit 2: could not read (no table, an empty table, a broken row, a GLOSSARY.md that is not UTF-8, a
tracked file that cannot be read, or no git listing), never a pass.
"""
import os
import re
import sys
import tokenize
from bisect import bisect_right
from itertools import accumulate

import layout  # the one home of where records live (lint/layout.json)
import ruled_store  # the one home of the ruled store's reader (lint/ruled_store.py)
from check_glossary import NONE, OPT_OUT, cells, items  # the one home of the marker and of the table-row readers
import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py; check_glossary puts hooks/ on the path)
import cut_list  # the one home of a cut list's total line (hooks/cut_list.py)
from hook_catalog import (CONCEPT_BEGIN, CONCEPT_END, CONCEPT_MEMBER, ConceptError,  # the one home of a concept page
                          is_concept_page, lines_outside_fences, recorded_commit)  # its markers, members and commit
from stale_cites import RECORDS_PAGE  # the generated page, which CI writes from the renamed sources (records-index-at-merge)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELF = "lint/check_retired_names.py"
GLOSSARY = "GLOSSARY.md"
TABLE_HEADING = "## Retired names"
TABLE_HEAD = ("Old name", "New name", "Old name may stay in")
DECISIONS = layout.layout()["kinds"]["decisions"]["path"] + "/"  # the decision records' folder, as the layout names it
LISTED_CAP = 10  # lines of detail printed under one name  # time-pinned-ok: a print length, no wait or outsider limit

# retired-names: pattern block begins
# o13 lane B retired these names (GLOSSARY.md rows agent, mutation test, red run, command). Claude
# Code's own names stay: the hook events, `subagent_type`, the CLAUDE_CODE_* settings keys and the
# `subagents/` transcript folder. One old name stays readable until its end day, in one file:
# the `--subagent` flag of local_time.py.
PLATFORM = (r"SubagentStop|SubagentStart|subagent_type|(?:\\u0043|C)LAUDE_CODE_\w+"
            r"|[\"'/`]subagents(?=[\"'/`])|subagents/|SUBAGENT_MODEL")
STAYS = {  # path: the one old name it may still hold, and why
    "hooks/local_time.py": "--subagent",            # read until OLD_FLAG_ENDS; glossary-ok: the old flag
    "hooks/test_local_time.py": "--subagent",       # pins the old flag until then; glossary-ok: the old flag
    "testing/skip-locally-fail-in-ci.test.mjs": "Red proof",  # header shared with copies in other repos
    "lint/test_find_copies.py": "Red proof",        # the fixture copy of that header
    "mods/plain-diff/docs/mockup.html": "red proof",  # sample diff text
    # the writer-label alternation of OTHER_WRITER_ROW_RE: the harness writes "Subagent report:". Only this fragment
    # stays, so a bare "subagent" elsewhere in the file still fails.
    "lint/report_guard.py": "agent|subagent|",
}
# retired-names: pattern block ends
# The scan skips the paths in SKIP: an exact file, or a folder (its name ends in /) and every path under it.
SKIP = ("skills/impeccable/", GLOSSARY)  # GLOSSARY.md holds the table and the "Not" names, on purpose; impeccable is vendored
ROW_SKIP = (RECORDS_PAGE,)  # the generated page is skipped for whole-word table names only, as it was before the table
INSIDE = " (inside words)"  # ends an old-name cell whose name is a hit inside longer words too
BLOCK_BEGIN = "# retired-names: pattern block begins"  # the scan reads this file as data between the two markers
BLOCK_END = "# retired-names: pattern block ends"


def skipped(rel, entries=SKIP):
    """True for a path an entry skips: an exact file, or a path under a folder entry."""
    return any(rel == entry or (entry.endswith("/") and rel.startswith(entry)) for entry in entries)


def marked_lines(path):
    """Line numbers of the comments in a Python file that hold OPT_OUT, read by the tokenizer, so a marker inside a
    string marks nothing. A file the tokenizer cannot read has none."""
    try:
        with open(path, "rb") as handle:
            return {tok.start[0] for tok in tokenize.tokenize(handle.readline)
                    if tok.type == tokenize.COMMENT and OPT_OUT in tok.string}
    except (OSError, tokenize.TokenError, SyntaxError):
        return set()


class Unknown(Exception):
    """A read that could not run. The message is the whole reason."""


class Row(tuple):
    """(old name, new name, files that may keep it), which unpacks as that triple. `inside` is True for a name that is a hit
    inside longer words too (its cell ends in INSIDE)."""

    def __new__(cls, old, new, stays, inside=False):
        row = super().__new__(cls, (old, new, stays))
        row.inside = inside
        return row


def unknown_at(number, what, fix):
    """An Unknown that names its GLOSSARY.md line, what is wrong there and what to do."""
    return Unknown("%s:%d: %s. %s" % (GLOSSARY, number, what, fix))


def retired_rows(glossary):
    """[Row] for each row of the retired-names table of the GLOSSARY.md text, in table order. A fenced line reads as a blank one,
    so a fenced example of the heading or of a row is no table, and a fence ends the table as a blank line does. Raises Unknown for no table, no rows, a broken row, a blank or
    repeated old name, an old name that holds a backtick, a comma, an asterisk or an edge space (a cell with two names, a bold
    name, text after the name), and a row-shaped line after the table's end in its section (a blank or comment line inside the
    table). Each message names its GLOSSARY.md line, where it has one, and what to do."""
    lines = [(n, "" if line is None else line) for n, line in lines_outside_fences(glossary)]  # a fenced line reads as a blank one
    start = next((i for i, (_n, line) in enumerate(lines) if line.strip() == TABLE_HEADING), None)
    if start is None:
        raise Unknown('%s has no "%s" table. Add that heading, then the header row and one row for each retired name.'
                      % (GLOSSARY, TABLE_HEADING))
    heading = lines[start][0]
    table, tail = [], []  # table: (line number, cells); tail: the section's lines after the table's end
    for number, line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if tail or (table and cells(line) is None):  # the table ends at its first line that is no row
            tail.append((number, line))
        elif cells(line) is not None:
            table.append((number, cells(line)))
    for number, line in tail:
        if cells(line) is not None:
            raise unknown_at(number, 'a row-shaped line follows the end of the "%s" table, which ends at its first line that is no row'
                             % TABLE_HEADING, "Move it up into the table, or take out the blank or comment line above it.")
    if not table or tuple(table[0][1]) != TABLE_HEAD:
        raise unknown_at(table[0][0] if table else heading, 'the "%s" table has no header %s' % (TABLE_HEADING, "| " + " | ".join(TABLE_HEAD) + " |"),
                         "Make that the first line under the heading.")
    body = [(n, c) for n, c in table[1:] if not set("".join(c)) <= set("-: ")]  # the divider line is no row
    if not body:
        raise unknown_at(table[0][0], 'the "%s" table has no rows' % TABLE_HEADING, "Add one row for each retired name.")
    rows, seen = [], {}
    for number, (line_number, row) in enumerate(body, 1):
        if len(row) != 3:
            raise unknown_at(line_number, 'row %d of the "%s" table has %d cells, not 3' % (number, TABLE_HEADING, len(row)),
                             "Give it the three cells of the header.")
        old, new = (cell.strip("`") for cell in row[:2])
        inside = old.endswith(INSIDE)
        if inside:
            old = old[:-len(INSIDE)].strip("`")
        if not old.strip():
            raise unknown_at(line_number, 'row %d of the "%s" table has no old name' % (number, TABLE_HEADING), "Write the old name in its first cell.")
        if re.search(r"\([^()]*\)\s*$", old):  # a mistyped suffix such as "(inside word)" would match nothing, in silence
            raise unknown_at(line_number, 'row %d of the "%s" table has an old name that ends in a parenthesis other than "%s"'
                             % (number, TABLE_HEADING, INSIDE.strip()), 'Write the suffix as "%s", or take it off.' % INSIDE.strip())
        if old != old.strip() or any(c in old for c in "`,*"):  # such a name matches nothing, in silence
            raise unknown_at(line_number, "the old name of row %d, %r, holds a backtick, a comma, an asterisk or an edge space" % (number, old),
                             "Write one plain name, one row for each name.")
        if old.casefold() in seen:
            raise unknown_at(line_number, 'row %d of the "%s" table repeats the old name of row %d' % (number, TABLE_HEADING, seen[old.casefold()]),
                             "Keep one row for the name.")
        seen[old.casefold()] = number
        rows.append(Row(old, new, tuple(items(row[2])) if row[2] not in NONE else (), inside))
    return rows


def data_block(lines, begin, end, optional):
    """The line numbers a scan leaves out for one data block: its two marker lines and the lines between. A marker
    counts on its own line. Each marker stands once, begin before end. When optional, a file with neither marker has
    an empty block. Any other count, or a reversed pair, gives None, a hit, so an unpaired, reversed or doubled
    marker exempts nothing."""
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


def matcher(rows):
    """One compiled alternation of the table names, any case: a whole word (as git grep -w reads one) for a plain name, the
    bare text for a name written `(inside words)`. The group `row` is a table name."""
    whole = sorted((r[0] for r in rows if not r.inside), key=len, reverse=True)
    inner = sorted((r[0] for r in rows if r.inside), key=len, reverse=True)
    parts = [r"(?<!\w)(?:%s)(?!\w)" % "|".join(re.escape(n) for n in whole)] if whole else []
    parts += [re.escape(n) for n in inner]
    return re.compile("(?P<row>%s)" % "|".join(parts), re.IGNORECASE)


def path_word(name):
    """The pattern for name as a word of a path: a letter or a digit on either side makes it part of a longer word, and `_`,
    `-`, `.`, `/` and a space are separators. An edge that is no letter or digit (a name that starts with `_`) needs no boundary."""
    return (r"(?<![^\W_])" if re.match(r"[^\W_]", name) else "") + re.escape(name) + (r"(?![^\W_])" if re.match(r"[^\W_]", name[-1]) else "")


def path_matcher(rows):
    """The names a file path may not hold, in any case, group `row`: as a substring, each name written `(inside words)`; as a word
    of the path (path_word), each other plain name with a hyphen, an underscore or a space in it (quotes cut). A plain one-word
    name is no path hit: it would hold a common word. A path word that only ends or starts a longer word is no hit."""
    sub = sorted((r[0].strip('"') for r in rows if r.inside), key=len, reverse=True)
    word = sorted((r[0].strip('"') for r in rows if not r.inside and any(c in r[0] for c in "-_ ")), key=len, reverse=True)
    parts = [re.escape(n) for n in sub] + [path_word(n) for n in word]
    return re.compile("(?P<row>%s)" % "|".join(parts), re.IGNORECASE) if parts else None


def candidate_lines(text, lines, lowered):
    """The numbers of the lines that may hold a name: where a lowered table name occurs in the lowered text. A superset of the lines the exact match reads, found by plain substring search, which is far quicker than
    the exact match on every line of a large file."""
    low = text.lower()
    if len(low) != len(text):  # a letter that lowers to two: offsets no longer line up, so read every line
        return range(1, len(lines) + 1)
    starts = list(accumulate((len(line) + 1 for line in lines), initial=0))
    found = set()
    for name in lowered:
        pos = low.find(name)
        while pos != -1:
            found.add(bisect_right(starts, pos))
            pos = low.find(name, pos + 1)
    return sorted(found)


def listed(repo):
    """The tracked paths of repo, relative to it. Raises Unknown when git cannot list it."""
    try:
        done = _nowindow.run(["git", "-C", repo, "ls-files", "-z"], capture_output=True, encoding="utf-8", errors="replace")
    except OSError as why:
        raise Unknown("git could not start in %s: %s" % (repo, why))
    if done.returncode != 0:
        raise Unknown("git ls-files could not list %s" % repo)
    return [p for p in done.stdout.split("\0") if p]


def read_text(repo, rel):
    """The text of the tracked file rel, decoded as UTF-8 with bad bytes replaced, as git grep read it. None for a binary file
    (a NUL in its first 8000 bytes, git's own rule) and for a tracked path with no file or a folder there (a deleted file, a
    submodule). Raises Unknown for any other read that fails, so an unread file is never a pass."""
    try:
        with open(os.path.join(repo, rel), "rb") as handle:
            data = handle.read()
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
        return None
    except OSError as why:
        raise Unknown("%s cannot be read: %s" % (rel, why))
    if b"\0" in data[:8000]:
        return None
    return data.decode("utf-8", errors="replace")


def mid_word(text, start):
    """True when a match at `start` begins inside a word, as `red` does in `shared`. A capital starts a camel-case word."""
    return start > 0 and text[start - 1].isalpha() and text[start].islower()


def scan(repo, table=None, keep=None, cut=None):
    """(table rows, table hits, pattern hits) of the whole-tree scan of repo. A table hit is (old name, path, line or None);
    a pattern hit is (text, path, line or None, why or None), here a block whose markers are wrong. Raises Unknown when the
    table, the git listing or a tracked file cannot be read.

    For a scan of another repo: `table` is the folder whose GLOSSARY.md holds the names, `keep(path)` picks the files,
    `cut(line)` drops what a line may hold, and a name written `(inside words)` then does not count where it starts
    inside a word (mid_word), and no name counts that runs on with a hyphen."""
    try:
        with open(os.path.join(table or repo, GLOSSARY), "rb") as handle:
            glossary = handle.read().decode("utf-8")
    except OSError as why:
        raise Unknown("%s cannot be read in %s: %s" % (GLOSSARY, table or repo, why))
    except UnicodeDecodeError as why:
        raise Unknown("%s is not UTF-8: %s" % (GLOSSARY, why))
    rows = retired_rows(glossary)
    paths = listed(repo)
    by_name = {r[0].casefold(): r for r in rows}
    by_stripped = {r[0].strip('"').casefold(): r[0] for r in rows}
    marked = {}  # path -> its marked line numbers, read once, when a table row lets that file keep a name
    names, platform, in_path = matcher(rows), re.compile(PLATFORM), path_matcher(rows)
    lowered = [r[0].lower() for r in rows]
    known = KnownIds(repo, set(paths))
    table_hits, pattern_hits, seen = [], [], set()

    def add(rel, number, found):
        """Record one match, unless a row lets its file keep it on a marked line. One hit a name a line is enough to fix it."""
        row = by_name[found.group(0).casefold()]
        if (row[0], rel, number) in seen:
            return
        if not row.inside and skipped(rel, ROW_SKIP):
            return
        if rel in row[2]:
            if rel not in marked:
                marked[rel] = marked_lines(os.path.join(repo, rel))
            if number in marked[rel]:
                return
        seen.add((row[0], rel, number))
        table_hits.append((row[0], rel, number))

    for rel in paths:
        if skipped(rel) or (keep and not keep(rel)):
            continue
        found = in_path.search(rel) if in_path else None
        if found and not (table and mid_word(rel, found.start())):
            table_hits.append((by_stripped[found.group(0).casefold()], rel, None))
        text = read_text(repo, rel)
        if text is None:
            continue
        low = text.lower()
        special = rel == SELF or is_concept_page(rel)  # a page whose markers must be read even when it holds no name
        if not special and not any(n in low for n in lowered):
            continue  # the cheap prefilter: the exact match below is slow, and almost every file holds no name
        text = platform.sub("", text)
        if rel in STAYS:
            text = text.replace(STAYS[rel], "")
        lines = text.split("\n")
        block = block_of(rel, lines)
        if block is None:
            kind = "pattern block" if rel == SELF else "concept block"
            pattern_hits.append(("the %s markers are not one begin, then one end" % kind, rel, None, None))
            continue
        members = member_matches(text) if is_concept_page(rel) else {}
        for number in candidate_lines(text, lines, lowered):
            if number in block:
                continue
            line, found = lines[number - 1], members.get(number)
            if found and names.search(line) and known.known(recorded_store_commit(text), found.group(2)):
                line = line[:found.start(2)] + line[found.end(2):]  # the id of a stored ruling is no word of prose
            if cut:
                line = cut(line)
            for hit in names.finditer(line):
                # nor, in another repo, a name that runs on with a hyphen: "word-forms" is another word
                if not (table and (mid_word(line, hit.start()) or re.match(r"-\w", line[hit.end():]))):
                    add(rel, number, hit)
    return rows, table_hits, pattern_hits


def report(rows, table_hits, pattern_hits):
    """The lines the check prints for its hits, one FAIL line for each old name or pattern text, then its places."""
    out, new_of = [], {old: new for old, new, _stays in rows}
    order = [old for old, _new, _stays in rows]
    for old in sorted({h[0] for h in table_hits}, key=order.index):
        places = [(rel, number) for name, rel, number in table_hits if name == old]
        files = list(dict.fromkeys(rel for rel, _ in places))
        out.append("check_retired_names: FAIL: %s -> %s in %s" % (old, new_of[old], ", ".join(files)))
        shown = ["%s%s" % (rel, "" if number is None else ":%d" % number) for rel, number in places]
        out += ["  " + line for line in cut_list.render(shown, LISTED_CAP)]
    for text, rel, number, why in pattern_hits:
        out.append("check_retired_names: FAIL: %s in %s%s%s" % (text, rel, "" if number is None else ":%d" % number,
                                                                 "" if why is None else " (pattern: %s)" % why))
    return out


def main(args):
    repo = ROOT
    if args[:1] == ["--repo"] and len(args) == 2:
        repo = args[1]
    elif args:
        print("check_retired_names: UNKNOWN: usage: check_retired_names.py [--repo DIR]")
        return 2
    try:
        rows, table_hits, pattern_hits = scan(repo)
    except Unknown as why:
        print("check_retired_names: UNKNOWN: %s" % why)
        return 2
    if table_hits or pattern_hits:
        print("\n".join(report(rows, table_hits, pattern_hits)))
        return 1
    print("check_retired_names: PASS: %d table names" % len(rows))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
