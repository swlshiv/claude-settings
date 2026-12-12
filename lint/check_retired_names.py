#!/usr/bin/env python3
"""No tracked file keeps a name that the glossary's table of retired names lists. Standard library only.

    python3 lint/check_retired_names.py [--repo DIR]     # DIR defaults to this script's repo

The names come from one place: the `## Retired names` table of GLOSSARY.md, one row per old name. A row
reads `| Old name | New name | Old name may stay in |`. The old name is a whole word, any case, in any tracked
text file or path. The third cell lists the files that may keep it, each only on a line whose comment holds
the opt-out marker of lint/check_glossary.py (a Python comment, read by the tokenizer, so a marker inside a
string marks nothing), or is a dash for none.

A name no table row can say stays here as a pattern (PATTERNS below), with its reason. The scan skips GLOSSARY.md
(its table and "Not" cells name the old words on purpose), this file's pattern block, a concept page's generated
rulings block and the ids on its member lines, and, for table names only, the generated docs/records.md.

One `git ls-files` and one read per file. Exit 0: clean. Exit 1: a name found. Exit 2: could
not read (no table, an empty table, a broken row, or no git listing), never a pass.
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
from hook_catalog import (CONCEPT_BEGIN, CONCEPT_END, CONCEPT_MEMBER, ConceptError,  # the one home of a concept page
                          is_concept_page, lines_outside_fences, recorded_commit)  # its markers, members and commit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELF = "lint/check_retired_names.py"
GLOSSARY = "GLOSSARY.md"
TABLE_HEADING = "## Retired names"
TABLE_HEAD = ("Old name", "New name", "Old name may stay in")
RECORDS_PAGE = "docs/records.md"  # generated; the merge tool rebuilds it from the renamed sources (records-index-at-merge)
DECISIONS = layout.layout()["kinds"]["decisions"]["path"] + "/"  # the decision records' folder, as the layout names it
LISTED_CAP = 10  # lines of detail printed under one name

# retired-names: pattern block begins
# o13 lane B retired these names (GLOSSARY.md rows agent, mutation test, red run, command). Claude
# Code's own names stay: the hook events, `subagent_type`, the CLAUDE_CODE_* settings keys and the
# `subagents/` transcript folder. One old name stays readable until its end day, in one file:
# the `--subagent` flag of local_time.py.
PATTERNS = (  # (pattern, why a whole-word table row cannot say it); read with the case ignored
    (r"sub-?agent", "matches inside longer words (subagents, Subagent...), and an optional hyphen"),
    (r"harness[-_ ]scope", "any of three separators, inside longer names; covers HARNESS_SCOPE too"),
    (r"red[- ]proof", "a hyphen or a space between the words, inside longer words"),
)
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
SKIP = ("skills/impeccable/", GLOSSARY,  # GLOSSARY.md holds the table and the "Not" names, on purpose
        "lint/test_retired_names.py")  # its fixtures plant old names to prove the check finds them
ROW_SKIP = (RECORDS_PAGE,)  # the generated page is skipped for table names only, as it was before the table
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


def retired_rows(glossary):
    """[(old name, new name, files that may keep it)] for each row of the retired-names table of the GLOSSARY.md text.
    Raises Unknown for no table, no rows, a broken row, a blank or repeated old name."""
    lines = glossary.split("\n")
    start = next((n for n, line in enumerate(lines) if line.strip() == TABLE_HEADING), None)
    if start is None:
        raise Unknown('%s has no "%s" table' % (GLOSSARY, TABLE_HEADING))
    table = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if cells(line) is not None:
            table.append(cells(line))
        elif table:  # the table ends at its first line that is no row
            break
    if not table or tuple(table[0]) != TABLE_HEAD:
        raise Unknown('the "%s" table has no header %s' % (TABLE_HEADING, "| " + " | ".join(TABLE_HEAD) + " |"))
    body = [c for c in table[1:] if not set("".join(c)) <= set("-: ")]  # the divider line is no row
    if not body:
        raise Unknown('the "%s" table has no rows' % TABLE_HEADING)
    rows, seen = [], {}
    for number, row in enumerate(body, 1):
        if len(row) != 3:
            raise Unknown('row %d of the "%s" table has %d cells, not 3' % (number, TABLE_HEADING, len(row)))
        old, new = (cell.strip("`") for cell in row[:2])
        if not old:
            raise Unknown('row %d of the "%s" table has no old name' % (number, TABLE_HEADING))
        if old.casefold() in seen:
            raise Unknown('row %d of the "%s" table repeats the old name of row %d' % (number, TABLE_HEADING, seen[old.casefold()]))
        seen[old.casefold()] = number
        rows.append((old, new, tuple(items(row[2])) if row[2] not in NONE else ()))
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
    """One compiled alternation of the table names (whole word, as git grep -w reads one, any case) and the PATTERNS.
    The group `row` is a table name; p0, p1... are the patterns."""
    names = sorted((old for old, _new, _stays in rows), key=len, reverse=True)
    parts = [r"(?P<row>(?<!\w)(?:%s)(?!\w))" % "|".join(re.escape(n) for n in names)]
    parts += ["(?P<p%d>%s)" % (i, pattern) for i, (pattern, _why) in enumerate(PATTERNS)]
    return re.compile("|".join(parts), re.IGNORECASE)


def path_matcher(rows):
    """The names a file path may not hold, as a substring in any case: each table name with a hyphen or an underscore in
    it (quotes cut), group `row`, and the PATTERNS, groups p0, p1..."""
    names = [old.strip('"') for old, _new, _stays in rows if "-" in old or "_" in old]
    parts = ["(?P<row>%s)" % "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))] if names else []
    parts += ["(?P<p%d>%s)" % (i, pattern) for i, (pattern, _why) in enumerate(PATTERNS)]
    return re.compile("|".join(parts), re.IGNORECASE)


def candidate_lines(text, lines, lowered, prefilter):
    """The numbers of the lines that may hold a name: where a lowered table name occurs, or the prefilter pattern matches, in the
    lowered text. A superset of the lines the exact match reads, found by plain substring search, which is far quicker than
    the exact match on every line of a large file."""
    low = text.lower()
    if len(low) != len(text):  # a letter that lowers to two: offsets no longer line up, so read every line
        return range(1, len(lines) + 1)
    starts = list(accumulate((len(line) + 1 for line in lines), initial=0))
    found = {bisect_right(starts, m.start()) for m in prefilter.finditer(low)}
    for name in lowered:
        pos = low.find(name)
        while pos != -1:
            found.add(bisect_right(starts, pos))
            pos = low.find(name, pos + 1)
    return sorted(found)


def listed(repo):
    """The tracked paths of repo, relative to it. Raises Unknown when git cannot list it."""
    done = _nowindow.run(["git", "-C", repo, "ls-files", "-z"], capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode != 0:
        raise Unknown("git ls-files could not list %s" % repo)
    return [p for p in done.stdout.split("\0") if p]


def scan(repo):
    """(table rows, table hits, pattern hits) of the whole-tree scan of repo. A table hit is (old name, path, line or None);
    a pattern hit is (matched text, path, line or None, why). Raises Unknown when the table or the git listing cannot be read."""
    try:
        with open(os.path.join(repo, GLOSSARY), encoding="utf-8") as handle:
            glossary = handle.read()
    except OSError:
        raise Unknown("%s cannot be read in %s" % (GLOSSARY, repo))
    rows = retired_rows(glossary)
    paths = listed(repo)
    by_name = {old.casefold(): (old, new, stays) for old, new, stays in rows}
    by_stripped = {old.strip('"').casefold(): old for old, _new, _stays in rows}
    marked = {}  # path -> its marked line numbers, read once, when a table row lets that file keep a name
    names, platform, in_path = matcher(rows), re.compile(PLATFORM), path_matcher(rows)
    lowered = [old.lower() for old, _new, _stays in rows]
    prefilter = re.compile("|".join(pattern for pattern, _why in PATTERNS), re.IGNORECASE)  # the PATTERNS, read on lowered text
    known = KnownIds(repo, set(paths))
    table_hits, pattern_hits, pattern_lines = [], [], set()

    def add(rel, number, found):
        """Record one match, unless a row lets its file keep it on a marked line."""
        text = found.group(0)
        if found.lastgroup != "row":
            if (rel, number) not in pattern_lines:  # one pattern hit a line is enough to fix it
                pattern_lines.add((rel, number))
                pattern_hits.append((text, rel, number, PATTERNS[int(found.lastgroup[1:])][1]))
            return
        if skipped(rel, ROW_SKIP):
            return
        old, _new, stays = by_name[text.casefold()]
        if rel in stays:
            if rel not in marked:
                marked[rel] = marked_lines(os.path.join(repo, rel))
            if number in marked[rel]:
                return
        table_hits.append((old, rel, number))

    for rel in paths:
        if skipped(rel):
            continue
        found = in_path.search(rel)
        if found and found.lastgroup == "row":
            table_hits.append((by_stripped[found.group(0).casefold()], rel, None))
        elif found:
            pattern_hits.append((found.group(0), rel, None, PATTERNS[int(found.lastgroup[1:])][1]))
        try:
            with open(os.path.join(repo, rel), encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        low = text.lower()
        special = rel == SELF or is_concept_page(rel)  # a page whose markers must be read even when it holds no name
        if not special and not any(n in low for n in lowered) and not prefilter.search(low):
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
        for number in candidate_lines(text, lines, lowered, prefilter):
            if number in block:
                continue
            line, found = lines[number - 1], members.get(number)
            if found and names.search(line) and known.known(recorded_store_commit(text), found.group(2)):
                line = line[:found.start(2)] + line[found.end(2):]  # the id of a stored ruling is no word of prose
            for hit in names.finditer(line):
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
        out += ["  %s%s" % (rel, "" if number is None else ":%d" % number) for rel, number in places[:LISTED_CAP]]
        if len(places) > LISTED_CAP:
            out.append("  ... %d more" % (len(places) - LISTED_CAP))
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
    print("check_retired_names: PASS: %d table names and %d patterns" % (len(rows), len(PATTERNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
