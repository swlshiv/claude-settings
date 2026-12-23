#!/usr/bin/env python3
"""Fails when a mutant of hooks/mutate_guard.py or janitor/mutate_sweep.py names an anchor that no longer sits exactly once where its
table entry says.

    python3 lint/check_mutant_anchors.py

The mutant table is MUTATIONS in hooks/mutate_guard.py; this script imports it and keeps no copy. A "guard" or "audit" mutant is found
by hooks/mutate_shared.py `find_anchor` across the guard modules: no match is stale, two or more is ambiguous. Any other target is
read in its own file (TARGETS), and the anchor must occur once there. The mutation run reads the same table, but its own pre-check
covers ambiguity only for guard and audit targets. A sweep row (MUTATIONS and SOURCES of janitor/mutate_sweep.py, read at call
time) names its target in SOURCES; its anchor is matched in that one file by `find_anchor`. A merge of main into a lane can move an
anchor. This read covers every anchor and case name in one pass, in a few seconds, and names each bad one.

A row's required case name must also be held by its suite: the suite file, and for hooks/test_guard.py the section files of its
SECTION_DIR (lint/rule_audit.py `section_dir`), read with the AST, never run. A name counts as held when it sits inside a string constant,
a function or class name, or the text a template renders to (`"push: %s" % what`, an f-string, `"head, " + word[:40]`) whose slots each take text built from
the suite's strings (every 3-character slice of it sits in some string). A suite that cannot be read leaves its rows' names unchecked and the run prints an `UNKNOWN` line, never a clean read.

Prints `PASS mutant anchor census: N mutants` and exits 0, or, when a suite is unread and no row is bad, only its `UNKNOWN` lines and exits 2, or one `FAIL` line per bad mutant (a row with too few fields counts) and a closing count line, naming its label, its target and the
file or folder searched, and exits 1. It does not check the mutant file names: the mutation run does.
Cost: one read of each target file and of the guard modules, and one parse of each suite file; the sweep module is imported once. No suite run, no child process, no file written.
"""
import ast
import functools
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.join(os.path.dirname(HERE), "hooks")
sys.path.insert(0, HERE)
sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "janitor"))

import mutate_guard  # noqa: E402
import mutate_shared  # noqa: E402
import mutate_sweep  # noqa: E402  imported by this name, so the table and file map are read from the one module object

SWEEP_TABLE = "janitor/mutate_sweep.py"  # the file a sweep finding names: the table the row sits in
GUARD_TABLE = "hooks/mutate_guard.py"  # the file a guard finding names: the table the row sits in
ROW_FIELDS = 3  # both tables need a label, an anchor and a replacement or target before the census can read a row


def malformed_row(entry, index, table_file):
    """-> a `FAIL ...` line when `entry` has too few fields to read, else None. It names the row's label, or `row N` (0-based) when
    the row has none, and the table, so one short row does not stop the read of the others."""
    if len(entry) >= ROW_FIELDS:
        return None
    name = "%s (row %d)" % (entry[0], index) if entry else "row %d" % index
    return "FAIL malformed row, %d fields where %d are needed, in %s: %s" % (len(entry), ROW_FIELDS, table_file, name)

# A mutant of these targets is anchored across the guard modules (mutate_guard.main), so no target file names it.
GUARD_FAMILY = ("guard", "audit")


GRAM = 3  # the slice length that `renders` reads a slot by
MIN_LITERAL = 3  # a template counts only with a literal piece this long
MIN_ANCHORED = 8  # the characters of a name that its template's literal text and whole-string slots must read
_SUITE_NAMES = {}  # suite path -> what suite_names returns, or None when the file cannot be read


def suite_files(suite):
    """-> the files whose case names a suite holds: the suite, plus the section files of hooks/test_guard.py's SECTION_DIR. None when
    the section folder cannot be read."""
    import rule_audit  # beside this file; imported on the first suite read, so a copy without it fails only there
    files = [suite]
    if os.path.basename(suite) == "test_guard.py":
        root = os.path.dirname(os.path.dirname(suite))
        try:
            folder = rule_audit.section_dir(root)
            if folder:
                full = os.path.join(root, *folder.split("/"))
                files += sorted(os.path.join(full, name) for name in os.listdir(full) if name.endswith(".py"))
        except (SyntaxError, OSError, UnicodeDecodeError):
            return None
    return files


def suite_names(suite):
    """-> a namespace read from the suite's files by the AST: `strings` (every string constant, a set), `blob` (those strings joined by
    NUL, so a find is one scan), `grams` (every GRAM-long slice of the blob), `names` (every function and class name, NUL joined) and
    `templates` (each rendered-text template as a tuple of pieces, rule_audit.label_pieces). None when `suite` is not a readable file."""
    if suite not in _SUITE_NAMES:
        _SUITE_NAMES[suite] = None
        if suite and os.path.isfile(suite):
            import rule_audit
            strings, names, templates, operands = [], [], [], set()
            files = suite_files(suite)
            if files is None:
                return None
            trees = []
            try:
                for path in files:
                    with open(path, encoding="utf-8") as handle:
                        trees.append(ast.parse(handle.read()))
            except (SyntaxError, OSError, UnicodeDecodeError):
                return None  # one unreadable file leaves the whole suite unread, so no row of it is half checked
            for tree in trees:
                for node in ast.walk(tree):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        strings.append(node.value)
                    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        names.append(node.name)
                    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
                        inside = node in operands  # a link of a `+` chain already read whole from its top
                        operands.update((node.left, node.right))  # the nodes, not their ids: an id is reused once a tree is freed
                        if inside:
                            continue
                    pieces = rule_audit.label_pieces(node, concat=True)
                    # A template with no literal text of its own would read any text the suite holds as a name.
                    if pieces is not None and None in pieces and any(p and len(p) >= MIN_LITERAL for p in pieces):
                        templates.append(pieces)
            blob = "\0".join(strings)
            _SUITE_NAMES[suite] = types.SimpleNamespace(
                strings=set(strings), blob=blob, names="\0".join(names), templates={tuple(t) for t in templates},
                grams={blob[i:i + GRAM] for i in range(len(blob) - GRAM + 1)})
    return _SUITE_NAMES[suite]


def renders(pieces, text, held):
    """True when `text` sits inside a rendering of the template `pieces` of the suite `held` (suite_names). A slot renders a string of
    the suite or, after literal text of the name, text built from them; a name wholly inside one slot is no template's name. The match
    must also be anchored: the literal text it reads, plus each slot it fills with a whole string of the suite, adds up to MIN_ANCHORED
    characters. Else `cp %s %s` would take any two words. Known limit: text added after the last literal still reads as a slot's."""
    @functools.lru_cache(maxsize=None)
    def fill(visible, whole):
        """-> the characters of `visible` that count as anchored, or None when the suite cannot build it. `whole`: only a whole string of
        the suite fills the slot, since the name opens inside it and no literal text before it says which template it is."""
        if not visible:
            return 0
        if visible in held.strings:
            return len(visible)
        if whole:
            return None
        # Text built at run time (`"head, " + word[:40]`, a cut or a join of strings) is read as text whose every GRAM-long slice some
        # string of the suite holds. A looser read than a whole string, and a cheap one.
        return 0 if all(visible[i:i + GRAM] in held.grams for i in range(len(visible) - GRAM + 1)) else None

    @functools.lru_cache(maxsize=None)
    def walk(index, at, pos, left):
        """-> the most anchored characters of any read of `text[pos:]` from offset `at` of piece `index`, or None when none reads it.
        `left`: a literal of the template bounds the read on the left."""
        piece = pieces[index]
        rest = text[pos:]
        if piece is not None:
            piece = piece[at:]
            if len(rest) <= len(piece):
                return len(rest) if piece.startswith(rest) else None
            if not rest.startswith(piece) or index + 1 == len(pieces):
                return None
            more = walk(index + 1, 0, pos + len(piece), True)
            return None if more is None else more + len(piece)
        best = fill(rest, False) if left else None  # the read ends inside this slot
        if index + 1 == len(pieces):
            return best
        following = pieces[index + 1]
        for size in range(len(rest) + 1):
            if following is None or rest.startswith(following, size) or following.startswith(rest[size:]):
                more, part = walk(index + 1, 0, pos + size, True), fill(rest[:size], not left)
                if more is not None and part is not None and (best is None or more + part > best):
                    best = more + part
        return best

    return any((walk(index, at, 0, False) or 0) >= MIN_ANCHORED
               for index, piece in enumerate(pieces) for at in range(len(piece) if piece is not None else 1))


def case_held(suite, required):
    """-> True when the suite holds the case name `required`, False when it does not, None when the suite cannot be read."""
    held = suite_names(suite)
    if held is None:
        return None
    return (required in held.blob or required in held.names
            or any(renders(pieces, required, held) for pieces in held.templates))


def case_finding(label, suite, required, table_file, unread):
    """-> a `FAIL ...` line when the suite does not hold `required`, else None. A suite that cannot be read adds its path to `unread`."""
    if not required:
        return None
    held = case_held(suite, required)
    if held is None:
        unread.add(suite)
        return None
    if held:
        return None
    return "FAIL no case named %r in %s (table %s): %s" % (required, suite, table_file, label)


def findings(mutations=None, targets=None, hooks=HOOKS, unread=None):
    """-> a list of `FAIL ...` lines, one per mutant whose anchor is stale, ambiguous or aimed at an unknown target. `mutations`,
    `targets` and `hooks` default to the real table, target map and guard folder; a caller may pass others. The set `unread`, when given,
    collects the suites whose case names could not be read."""
    table = mutate_guard.MUTATIONS if mutations is None else mutations
    targets = mutate_guard.TARGETS if targets is None else targets
    unread = set() if unread is None else unread
    bad = []
    for index, entry in enumerate(table):
        short = malformed_row(entry, index, GUARD_TABLE)
        if short:
            bad.append(short)
            continue
        label, old, _new, target, required, _only_on = mutate_guard.mutation_parts(entry)
        if target not in targets:
            bad.append("FAIL unknown mutation target %r: %s" % (target, label))
            continue
        before = len(bad)
        if target in GUARD_FAMILY:
            try:
                mutate_shared.find_anchor(hooks, old)
            except mutate_shared.StaleMutant:
                bad.append("FAIL stale anchor, text not found in the guard modules of %s: %s" % (hooks, label))
            except mutate_shared.AmbiguousMutant as error:
                bad.append("FAIL ambiguous anchor, %s: %s" % (error, label))
        else:
            path = targets[target][0]
            with open(path, encoding="utf-8") as handle:
                count = handle.read().count(old)
            if count != 1:
                bad.append("FAIL %s anchor, text found %d times in %s (target %s): %s"
                           % ("stale" if count == 0 else "ambiguous", count, path, target, label))
        if len(bad) == before:
            missing = case_finding(label, targets[target][1], required, GUARD_TABLE, unread)
            if missing:
                bad.append(missing)
    return bad


def sweep_findings(mutations=None, sources=None, unread=None):
    """-> a list of `FAIL ...` lines, one per sweep row whose anchor is stale, ambiguous or aimed at an unknown target. `mutations`
    and `sources` default to MUTATIONS and SOURCES of janitor/mutate_sweep.py, read now so a caller's patch of either is seen. The suite of
    a row is SUITE_FOR_TARGET of its target, in the folder of that module."""
    table = mutate_sweep.MUTATIONS if mutations is None else mutations
    sources = mutate_sweep.SOURCES if sources is None else sources
    unread = set() if unread is None else unread
    bad = []
    for index, entry in enumerate(table):
        short = malformed_row(entry, index, SWEEP_TABLE)
        if short:
            bad.append(short)
            continue
        label, target, old = entry[0], entry[1], entry[2]
        required = entry[4] if len(entry) > 4 else None
        if target not in sources:
            bad.append("FAIL unknown mutation target %r in %s: %s" % (target, SWEEP_TABLE, label))
            continue
        folder, name = os.path.split(sources[target])
        try:
            mutate_shared.find_anchor(folder, old, [name])
        except mutate_shared.StaleMutant:
            bad.append("FAIL stale anchor, text not found in %s (sweep target %s, table %s): %s" % (sources[target], target, SWEEP_TABLE, label))
        except mutate_shared.AmbiguousMutant as error:
            bad.append("FAIL ambiguous anchor, %s in %s (sweep target %s, table %s): %s" % (error, sources[target], target, SWEEP_TABLE, label))
        else:
            if not required:  # the mutation runner refuses a row with no case name (janitor/mutate_sweep.py mutation_parts)
                bad.append("FAIL no required case name in %s (sweep target %s, table %s): %s" % (sources[target], target, SWEEP_TABLE, label))
                continue
            suite = os.path.join(os.path.dirname(os.path.abspath(mutate_sweep.__file__)), mutate_sweep.SUITE_FOR_TARGET[target])
            missing = case_finding(label, suite, required, SWEEP_TABLE, unread)
            if missing:
                bad.append(missing)
    return bad


def main() -> int:
    unread = set()
    bad = findings(unread=unread) + sweep_findings(unread=unread)
    total = len(mutate_guard.MUTATIONS) + len(mutate_sweep.MUTATIONS)
    for line in bad:
        print(line)
    for suite in sorted(unread):
        print("UNKNOWN case names not checked, suite cannot be read: %s" % suite)
    if bad:
        print("mutant anchor census failed: %d of %d mutants have a bad row or anchor" % (len(bad), total))
        return 1
    if unread:
        return 2  # UNKNOWN exits 2 as in lint/check_hook_dup_names.py: a read with an unread suite is never clean
    print("PASS mutant anchor census: %d mutants" % total)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
