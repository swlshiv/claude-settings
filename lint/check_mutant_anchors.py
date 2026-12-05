#!/usr/bin/env python3
"""Fails when a mutant of hooks/mutate_guard.py or janitor/mutate_sweep.py names an anchor that no longer sits exactly once where its
table entry says.

    python3 lint/check_mutant_anchors.py

The mutant table is MUTATIONS in hooks/mutate_guard.py; this script imports it and keeps no copy. A "guard" or "audit" mutant is found
by hooks/mutate_shared.py `find_anchor` across the guard modules: no match is stale, two or more is ambiguous. Any other target is
read in its own file (TARGETS), and the anchor must occur once there. The mutation run reads the same table, but its own pre-check
covers ambiguity only for guard and audit targets. A sweep row (MUTATIONS and SOURCES of janitor/mutate_sweep.py, read at call
time) names its target in SOURCES; its anchor is matched in that one file by `find_anchor`. A merge of main into a lane can move an
anchor. This read covers every anchor in one pass and names each bad one.

The census also reads each row's required case name (fifth field). The mutation run counts a mutant killed only when a FAIL line of its suite
holds that name, so a name no suite can print leaves the mutant unkillable and the mutate job red. The census reads the test files (TEST_FILE_GLOBS under
REPO_ROOT) once with `ast`: their string literals, f-strings, `+` and `%` and `.format` pieces, def names and test docstrings, with the module-level
constants they share filled in. A name found in a literal or a template (a `%s` or `{}` hole holds any text) is fine. A name only a computed hole could print is
`unknown:`, and so is any name no test file holds while one test file could not be parsed. A name found nowhere is a FAIL line naming the label and the name.
A row with fewer than five fields (the mutation run refuses it) is a FAIL line too.

Prints `PASS mutant anchor census: N mutants, U unknown` and exits 0 (U counts the `unknown:` lines printed above it), or one `FAIL` line per bad mutant (a row with too
few fields counts) and a closing count line, naming its label, its target and the file or folder searched or the required name, and exits 1. It does not check the
mutant file names: the mutation run does.
Cost: one read of each target file and of the guard modules, one `ast` parse of each test file, and an import of the sweep module. No suite, no child process, no
file written.
"""
import ast
import collections
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.join(os.path.dirname(HERE), "hooks")
sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "janitor"))

import mutate_guard  # noqa: E402
import mutate_shared  # noqa: E402
import mutate_sweep  # noqa: E402  imported by this name, so the table and file map are read from the one module object

SWEEP_TABLE = "janitor/mutate_sweep.py"  # the file a sweep finding names: the table the row sits in
GUARD_TABLE = "hooks/mutate_guard.py"  # the file a guard finding names: the table the row sits in
ROW_FIELDS = 5  # both tables need (label, anchor, replacement, target, required name) before the mutation run accepts a row
REPO_ROOT = os.path.dirname(HERE)  # the folder the required-name check reads test files from; a caller or a case may point it elsewhere
# The test files whose string literals the mutation suites print as case names: hooks/ (incl. the shared harnesses), tests/guard/, janitor/, lint/ and merge/.
TEST_FILE_GLOBS = ("hooks/test_*.py", "tests/guard/*.py", "janitor/test_*.py", "lint/test_*.py", "merge/test_*.py")


def malformed_row(entry, index, table_file):
    """-> a `FAIL ...` line when `entry` has too few fields to read, else None. It names the row's label, or `row N` (0-based) when
    the row has none, and the table, so one short row does not stop the read of the others."""
    if len(entry) >= ROW_FIELDS:
        return None
    name = "%s (row %d)" % (entry[0], index) if entry else "row %d" % index
    return "FAIL malformed row, %d fields where %d are needed, in %s: %s" % (len(entry), ROW_FIELDS, table_file, name)

# A mutant of these targets is anchored across the guard modules (mutate_guard.main), so no target file names it.
GUARD_FAMILY = ("guard", "audit")


def findings(mutations=None, targets=None, hooks=HOOKS):
    """-> a list of `FAIL ...` lines, one per mutant whose anchor is stale, ambiguous or aimed at an unknown target. `mutations`,
    `targets` and `hooks` default to the real table, target map and guard folder; a caller may pass others."""
    table = mutate_guard.MUTATIONS if mutations is None else mutations
    targets = mutate_guard.TARGETS if targets is None else targets
    bad = []
    for index, entry in enumerate(table):
        short = malformed_row(entry, index, GUARD_TABLE)
        if short:
            bad.append(short)
            continue
        label, old, _new, target, _required, _only_on = mutate_guard.mutation_parts(entry)
        if target not in targets:
            bad.append("FAIL unknown mutation target %r: %s" % (target, label))
        elif target in GUARD_FAMILY:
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
    return bad


def sweep_findings(mutations=None, sources=None):
    """-> a list of `FAIL ...` lines, one per sweep row whose anchor is stale, ambiguous or aimed at an unknown target. `mutations`
    and `sources` default to MUTATIONS and SOURCES of janitor/mutate_sweep.py, read now so a caller's patch of either is seen."""
    table = mutate_sweep.MUTATIONS if mutations is None else mutations
    sources = mutate_sweep.SOURCES if sources is None else sources
    bad = []
    for index, entry in enumerate(table):
        short = malformed_row(entry, index, SWEEP_TABLE)
        if short:
            bad.append(short)
            continue
        label, target, old = entry[0], entry[1], entry[2]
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
    return bad


# ---- required case names ----------------------------------------------------------------------------------------------------
#
# A mutant is killed only when a FAIL line of its suite holds the row's required name (`mutate_shared.names_required`: the name is a
# substring of a line). The suites print that line from string literals, from literals with `%s` or `{}` holes, from f-strings and
# from `+`-joined pieces, and unittest prints the def name and the first line of a test's docstring. So the census collects the same:
# each literal (a module, class or def docstring is no line, a def's first line is), each template as the pieces between its holes,
# each def name, and asks whether the name is a substring of one of them. A hole is a part the parser cannot read as a literal. The
# census fills a bare name with its text when every test file that assigns it at module level gives it one literal text.

HOLE = None  # a token of a template that stands for text only the run knows
Ref = collections.namedtuple("Ref", "name")  # a token that stands for a module-level name: its text once every test file is read, else a hole
PERCENT_HOLE = re.compile(r"%(?:\([^)]*\))?[-+ #0]*(?:\*|\d+)?(?:\.(?:\*|\d+))?[hlL]?[a-zA-Z]")
BRACE_HOLE = re.compile(r"\{[^{}]*\}")
SPLIT_HOLES = re.compile("(%%|\\{\\{|\\}\\}|" + PERCENT_HOLE.pattern + "|" + BRACE_HOLE.pattern + ")")
ESCAPES = {"%%": "%", "{{": "{", "}}": "}"}
DEFINITIONS = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
COMPOSITES = (ast.JoinedStr, ast.BinOp, ast.Call)  # the nodes that may build one string from literal pieces
ANCHOR = 6  # a template is looked up by the first and last ANCHOR characters of each of its pieces; a shorter piece never anchors
REPEAT_LIMIT = 100000  # the longest text a literal repeated by a count may make; a longer one is run-time text
MIN_LITERAL = 5  # literal characters of the name that a template must supply before it fits the name
OPEN_MIN_LITERAL = 12  # literal characters it must supply before its open end (computed text) makes the name unknown
LABEL_SEPARATOR = ": "  # a helper may print `<label>: <name>` where the suite wrote only `<name>`


def holes_in(tokens):
    """-> `tokens` with each `%s` or `{}` hole of a string token cut out as HOLE (the string is %-formatted or .format-ed), and the
    `%%`, `{{` and `}}` escapes read as the one character they print."""
    out = []
    for token in tokens:
        if not isinstance(token, str):
            out.append(token)
            continue
        for chunk in SPLIT_HOLES.split(token):
            if chunk in ESCAPES:
                out.append(ESCAPES[chunk])
            elif PERCENT_HOLE.fullmatch(chunk) or BRACE_HOLE.fullmatch(chunk):
                out.append(HOLE)
            else:
                out.append(chunk)
    return out


def is_format_call(node):
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format" and is_text(node.func.value)


def repeated(node):
    """-> the text of a literal repeated by a literal count (`"$(" * 70`), else None."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        for text, count in ((node.left, node.right), (node.right, node.left)):
            if (isinstance(text, ast.Constant) and isinstance(text.value, str) and isinstance(count, ast.Constant)
                    and isinstance(count.value, int) and 0 <= count.value and len(text.value) * count.value <= REPEAT_LIMIT):
                return text.value * count.value
    return None


def is_text(node):
    """True when `node` builds a string from a literal: a literal, an f-string, a `+` with one, a literal repeated by a count, or a
    literal %-formatted or .format-ed."""
    if repeated(node) is not None:
        return True
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str)
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return is_text(node.left) or is_text(node.right)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return is_text(node.left)
    return is_format_call(node)


def tokens_of(node):
    """-> the text `node` builds, as a list of str pieces, Refs (a bare name) and HOLEs; any other part that is not a literal is one HOLE."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if repeated(node) is not None:
        return [repeated(node)]
    if isinstance(node, ast.JoinedStr):
        return [part_token(part) for part in node.values]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and is_text(node):
        return tokens_of(node.left) + tokens_of(node.right)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod) and is_text(node.left):
        return holes_in(tokens_of(node.left))
    if is_format_call(node):
        return holes_in(tokens_of(node.func.value))
    return [name_token(node)]


def name_token(node):
    return Ref(node.id) if isinstance(node, ast.Name) else HOLE


def part_token(part):
    """-> the token of one part of an f-string: its literal text, a bare `{name}` as a Ref, any other field as a HOLE."""
    if isinstance(part, ast.Constant):
        return part.value
    return name_token(part.value) if part.conversion == -1 and part.format_spec is None else HOLE


def constant_text(name, definitions, cache):
    """-> the text of module-level `name`, or None. A name has text when the test files that assign it at module level all give it the
    one literal text, the text of other such names it is built from included."""
    if name in cache:
        return cache[name]
    cache[name] = None  # a name built from itself has no text
    options = definitions.get(name, ())
    if len(options) != 1:
        return None
    text = ""
    for token in next(iter(options)):
        if isinstance(token, Ref):
            token = constant_text(token.name, definitions, cache)
        if token is HOLE:
            return None
        text += token
    cache[name] = text
    return text


def pieces_of(tokens, text_of=lambda name: None):
    """-> the literal pieces between holes: n holes give n + 1 pieces, an empty one where two holes touch or a hole ends the text. A Ref
    reads as its text when `text_of(name)` gives one, else as a hole."""
    pieces, current = [], ""
    for token in tokens:
        if isinstance(token, Ref):
            token = text_of(token.name)
        if token is HOLE:
            pieces.append(current)
            current = ""
        else:
            current += token
    pieces.append(current)
    return pieces


class FileNames:
    """What one test file can print. `read` collects its literals and the token lists of its composed text; `settle` turns those into
    `parts` (its plain literals, def names and test docstrings), `plain` (the parts joined by NUL, so no name spans two) and `templates`
    (the set of piece tuples of text with a hole)."""

    def __init__(self):
        self.parts = set()
        self.raw = []
        self.constants = {}
        self.rebound = set()
        self.templates = set()
        self.plain = ""

    def read(self, tree):
        nodes = list(ast.walk(tree))
        docstrings, accepted = set(), set()
        for node in nodes:
            if isinstance(node, DEFINITIONS + (ast.Module,)):
                body = node.body
                if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                    docstrings.add(id(body[0].value))
                    if isinstance(node, FUNCTIONS):
                        self.parts.add(body[0].value.value.strip().split("\n", 1)[0])  # a runner prints the first line of a test's docstring
            if isinstance(node, DEFINITIONS):
                self.parts.add(node.name)
        for statement in tree.body:
            if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name) \
                    and is_text(statement.value):
                self.constants.setdefault(statement.targets[0].id, set()).add(tuple(tokens_of(statement.value)))
                accepted.add(id(statement.targets[0]))
        for node in nodes:
            kind = type(node)
            if kind is ast.Constant:
                if isinstance(node.value, str) and id(node) not in docstrings:
                    self.parts.add(node.value)
                    if "%" in node.value or "{" in node.value:
                        cut = holes_in([node.value])
                        if HOLE in cut:
                            self.raw.append(cut)
            elif kind in COMPOSITES and is_text(node):
                self.raw.append(tokens_of(node))
            elif kind is ast.Name and isinstance(node.ctx, ast.Store) and id(node) not in accepted:
                self.rebound.add(node.id)
            elif kind is ast.arg:
                self.rebound.add(node.arg)

    def settle(self, text_of):
        for tokens in self.raw:
            pieces = pieces_of(tokens, text_of)
            if len(pieces) == 1:
                self.parts.add(pieces[0])
            elif any(pieces):
                self.templates.add(tuple(pieces))
                self.parts.update(piece for piece in pieces if piece)
        self.raw = []
        self.plain = "\0".join(self.parts)


class TestNames:
    """What the test files can print, one FileNames for each: `files`, and `unreadable`, the test files that could not be read or
    parsed. `plain` joins every file's `parts`, and `anchors` indexes the templates (see `finish`)."""

    def __init__(self):
        self.files = []
        self.unreadable = []
        self.parts = set()
        self.plain = ""
        self.anchors = {}
        self.by_id = {}

    def read(self, path):
        try:
            with open(path, encoding="utf-8") as handle:
                tree = ast.parse(handle.read(), filename=path)
        except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):
            self.unreadable.append(path)
            return
        names = FileNames()
        try:
            names.read(tree)
        except RecursionError:  # a literal chain nested deeper than the interpreter reads
            self.unreadable.append(path)
            return
        self.files.append(names)

    def finish(self):
        """Give each module-level constant its text (the suites share their constants across files: a case name like
        `"cat " + ENV + ".local"` needs ENV), settle every file, join the literals of all files, and index each template by the first and
        last ANCHOR characters of each of its pieces: a name fits a template only by sharing such a stretch with one of its pieces."""
        definitions, cache = {}, {}
        for names in self.files:
            for name, options in names.constants.items():
                definitions.setdefault(name, set()).update(options)
        for names in self.files:
            names.settle(lambda name: None if name in names.rebound else constant_text(name, definitions, cache))
        self.parts = set().union(*(names.parts for names in self.files))
        self.plain = "\0".join(self.parts)
        for names in self.files:
            self.by_id[id(names)] = names
            for pieces in names.templates:
                for piece in pieces:
                    if len(piece) >= ANCHOR:
                        for key in (piece[:ANCHOR], piece[-ANCHOR:]):
                            self.anchors.setdefault(key, set()).add((id(names), pieces))
        return self

    def candidates(self, name):
        """-> the (file, template) pairs one of whose pieces starts or ends with a stretch of ANCHOR characters that the name holds."""
        found = set()
        for start in range(len(name) - ANCHOR + 1):
            found |= self.anchors.get(name[start:start + ANCHOR], set())
        return found

    def fit(self, name):
        """-> FOUND when a template fits `name` with the text of each hole a string of the same file, OPEN when it fits only with
        run-time text at the template's own first or last hole, else None. See `template_fits`."""
        best = None
        for file_id, pieces in self.candidates(name):
            result = template_fits(pieces, name, self.by_id[file_id].plain)
            if result == FOUND:
                return FOUND
            best = best or result
        return best


def ends_after(pieces, name, position, hole, covered):
    """-> (covered, back hole, back) for each way `name` can end, once it has read up to `position`, which lies inside hole number `hole`
    (the hole before piece `hole`): `back` is the text that ends inside a hole, "" when the name ends inside a piece or at its end."""
    rest = name[position:]
    if not rest:
        yield covered, 0, ""
        return
    if hole >= len(pieces):  # the template ended: the name cannot run past it
        return
    yield covered, hole, rest
    piece = pieces[hole]
    if not piece:  # two holes touch: the text goes on into the next
        yield from ends_after(pieces, name, position, hole + 1, covered)
        return
    for size in range(1, min(len(piece), len(rest)) + 1):
        if rest.endswith(piece[:size]):
            yield covered + size, 0, ""
    at = rest.find(piece)  # the hole text is free, so the piece's first place in the rest keeps the most of the rest
    if at >= 0:
        yield from ends_after(pieces, name, position + at + len(piece), hole + 1, covered + len(piece))


def starts_in(pieces, name):
    """-> (front hole, front, covered, position, next hole) for each way `name` can begin in the template: inside the tail of a piece
    (no front), or inside the text of a hole, where `front` is the text before the piece that follows the hole."""
    last = len(pieces) - 1
    for index in range(last):  # a hole follows this piece
        piece = pieces[index]
        cut = piece.find(name[0])
        while cut >= 0:
            tail = piece[cut:]
            if len(tail) < len(name) and name.startswith(tail):
                yield 0, "", len(tail), len(tail), index + 1
            cut = piece.find(name[0], cut + 1)
    for index in range(1, last + 1):
        piece = pieces[index]
        if not piece:
            continue
        at = name.find(piece, 1)
        while at > 0:
            yield index, name[:at], len(piece), at + len(piece), index + 1
            at = name.find(piece, at + 1)
        at = name.find(piece[0], max(1, len(name) - len(piece) + 1))  # the name may end inside this piece
        while at > 0:
            if piece.startswith(name[at:]):
                yield index, name[:at], len(name) - at, len(name), index + 1
            at = name.find(piece[0], at + 1)


def template_fits(pieces, name, plain):
    """-> FOUND, OPEN or None for `name` against the template `pieces` of a file whose literals are `plain`. The name reads as literal
    pieces with free text for each hole between them, and may begin and end inside a hole. Such a front or back text is filled from the
    file's own tables when it is a stretch of one of its literals (the suites build their case names from tables and loops): FOUND.
    The one place left open is the template's own first or last hole, when the template begins or ends with it: that text may be
    computed, so the name is OPEN. A name that begins or ends in another hole, or in a hole of text no literal holds, fits nothing.
    The literal pieces must cover MIN_LITERAL characters of the name (OPEN_MIN_LITERAL when OPEN), so a template that is nearly all
    hole fits nothing."""
    last = len(pieces) - 1
    best = None
    for front_hole, front, covered, position, hole in starts_in(pieces, name):
        for total, back_hole, back in ends_after(pieces, name, position, hole, covered):
            open_front = front_hole == 1 and not pieces[0]
            open_back = back_hole == last and not pieces[last]
            held = [not text or text in plain for text in (front, back)]
            if total < MIN_LITERAL or not ((held[0] or open_front) and (held[1] or open_back)):
                continue
            if all(held):
                return FOUND
            if total >= OPEN_MIN_LITERAL:
                best = OPEN
    return best


def read_test_names(root):
    """-> TestNames for every test file under `root`, each parsed once."""
    names = TestNames()
    for pattern in TEST_FILE_GLOBS:
        for path in sorted(glob.glob(os.path.join(root, *pattern.split("/")))):
            names.read(path)
    return names.finish()


def name_variants(name):
    """-> the name, then the name with its leading `<label>: ` cut off: a helper adds that label when it prints the line."""
    if LABEL_SEPARATOR in name:
        rest = name.split(LABEL_SEPARATOR, 1)[1]
        if rest:
            return [name, rest]
    return [name]


FOUND, OPEN = "found", "open"  # name_resolution: some literal or template prints the name, or only a template's run-time end could


def name_resolution(names, name):
    """-> FOUND when some literal, template, def name or test docstring prints `name`, by the substring rule of the mutation run; OPEN
    when only run-time text at the end of a template could, so no scan can say; None when nothing can print it."""
    result = None
    for variant in name_variants(name):
        if variant in names.parts or mutate_shared.names_required([names.plain], variant):  # a whole literal first: no scan of all text
            return FOUND
        fit = names.fit(variant)
        if fit == FOUND:
            return FOUND
        result = result or fit
    return result


def name_findings(rows, names):
    """-> (FAIL lines, unknown lines) for `rows`, a list of (label, required name, table file). A name that resolves is silent. A name
    nothing can print is a FAIL line. A name only a template's run-time end could print, or a name nothing can print while a test file
    could not be read (that file may hold it), is an unknown line."""
    bad, unknown = [], []
    for label, required, table_file in rows:
        if not required:
            bad.append("FAIL no required case name in %s: %s" % (table_file, label))
            continue
        resolution = name_resolution(names, required)
        if resolution == FOUND:
            continue
        if resolution == OPEN:
            unknown.append("unknown: required case name %r is built from run-time text at one end, so no scan judges it: %s" % (required, label))
        elif names.unreadable:
            unread = ", ".join(sorted(os.path.relpath(path, REPO_ROOT) for path in names.unreadable))
            unknown.append("unknown: required case name %r may sit in an unread test file (%s): %s" % (required, unread, label))
        else:
            bad.append("FAIL required case name found in no test file under %s: %r: %s" % (REPO_ROOT, required, label))
    return bad, unknown


def required_rows():
    """-> (label, required name, table file) for each row of both tables that has the five fields; a short row is reported elsewhere."""
    rows = []
    for entry in mutate_guard.MUTATIONS:
        if len(entry) >= ROW_FIELDS:
            label, _old, _new, _target, required, _only_on = mutate_guard.mutation_parts(entry)
            rows.append((label, required, GUARD_TABLE))
    for entry in mutate_sweep.MUTATIONS:
        if len(entry) >= ROW_FIELDS:
            rows.append((entry[0], entry[4], SWEEP_TABLE))
    return rows


def main() -> int:
    bad = findings() + sweep_findings()
    names_bad, unknown = name_findings(required_rows(), read_test_names(REPO_ROOT))
    bad += names_bad
    total = len(mutate_guard.MUTATIONS) + len(mutate_sweep.MUTATIONS)
    for line in bad + unknown:
        print(line)
    if bad:
        print("mutant anchor census failed: %d of %d mutants have a bad row or anchor" % (len(bad), total))
        return 1
    print("PASS mutant anchor census: %d mutants, %d unknown" % (total, len(unknown)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
