"""The keep-both reading of a JS or TS test file in a builder's merge (decision builders-cannot-edit-tests).

`hooks/guard_paths.py` `builder_merge_test_why` calls `why` for a conflicted test path that is no Python. It is a module
of its own, outside that reader, so that edits of hooks/guard_paths.py by two lanes merge cleanly. It runs no rule of its
own, so it has no `hit` or `shell_hit`. `without_conflict_hunks` there cuts hunks out and returns no sides, so the diff3
hunks are read here.

A result passes only when all three hold, and anything else is `unread`:
1. git's diff3 text of the file has at least one conflict, and each base part is empty: both sides only added.
2. Each side of each conflict is whole blocks: its first line starts at column 0, and it starts and ends at top level
   of the file as that side reads it: outside a string, template, comment and bracket, between two statements, with or
   without a `;`.
3. The result is git's text with each conflict replaced by both sides whole, in either order. Only blank lines between
   the two may differ. Line ends compare as LF.
Every doubt reads `unread`: a script the lexer (`guard_mask_script.mask_script`) cannot read cleanly, a file that is
not UTF-8, a git that prints no diff3 base marker.
"""
import os
import re

import guard_core
from guard_browser import _JS_EXT

EXTENSIONS = tuple(sorted(_JS_EXT - {".cts"}))  # the decision's list names no .cts
_MARKERS = ("<<<<<<<", "|||||||", "=======", ">>>>>>>")
# A script without semicolons ends a statement at its line. These read where it cannot: a header's `)`, a last word
# that needs more code, and a next line that starts with no word and no `;`, which may continue the one before.
_HEADER = re.compile(r"\b(?:if|for|for\s+await|while|with|switch|catch)\s*$")
_LAST_WORD = re.compile(r"[\w$]+$")
_STATEMENT_START = re.compile(r";|(?!(?:in|instanceof)\b)[A-Za-z_$]")
_OPEN_WORDS = frozenset(("else", "do", "return", "await", "new", "typeof", "void", "delete", "yield", "throw", "in", "of",
                         "instanceof", "case", "default", "const", "let", "var", "export", "import", "async",
                         "function", "class", "extends"))


def _lines(text):
    """The lines of `text`, each with its newline, split at newlines only."""
    parts = text.split("\n")
    return [part + "\n" for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def _decoded(data):
    """`data` as UTF-8 text with LF line ends, or None when it is not UTF-8."""
    try:
        return data.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return None


def _git_bytes(root, *args, codes=(0,)):
    answer = guard_core._git(root, *args, binary=True)
    return answer.stdout if answer is not None and answer.returncode in codes else None


def _hunks(text):
    """(contexts, sides) of a diff3 text: `sides` holds one (ours, theirs) pair per conflict, and `contexts` the text
    around them, one more than the pairs. None for a stray marker line, a base part that is not empty, or an open hunk."""
    contexts, sides, state, part = [], [], "", []
    ours = ""
    for line in _lines(text):
        marker = next((m for m in _MARKERS if line.startswith(m)), "")
        if not marker:
            if state == "base":
                return None
            part.append(line)
        elif marker == "<<<<<<<" and state == "":
            contexts.append("".join(part))
            state, part = "ours", []
        elif marker == "|||||||" and state == "ours":
            ours, state, part = "".join(part), "base", []
        elif marker == "=======" and state == "base":
            state = "theirs"
        elif marker == ">>>>>>>" and state == "theirs":
            sides.append((ours, "".join(part)))
            state, part = "", []
        else:
            return None
    if state or not sides:
        return None
    return contexts + ["".join(part)], sides


def _top_level(script):
    """A function that says whether the offset `at` of `script` is at top level, or None when the script does not lex
    cleanly. Top level is outside each string, template, comment and bracket, between two statements."""
    from guard_mask_script import mask_script
    spans = []
    mask_script(script, spans)
    code, covered, delimiters, inside = list(script), set(), set(), set()
    for start, end, kind in spans:
        if kind == "s":
            delimiters.update((start - 1, end))
            # A quoted string ends at its line, so one that runs on is a lone quote in text (JSX) paired far away.
            if script[start - 1] in "'\"" and "\n" in script[start:end].replace("\\\n", ""):
                return None
        covered.update(range(start, end))
        inside.update(range(start + 1, end + 1 if kind == "s" else end))
        for at in range(start, end):
            if code[at] != "\n":
                code[at] = " "
    for at, char in enumerate(script):
        if char in "'\"`" and at not in covered and at not in delimiters:
            return None   # a quote the lexer paired with none
    code = "".join(code)
    if "/*" in code:
        return None
    depth, stack, headers = [], [], set()
    for at, char in enumerate(code):
        depth.append(len(stack))
        if char in "([{":
            stack.append((")]}"["([{".index(char)], char == "(" and bool(_HEADER.search(code, 0, at))))
        elif char in ")]}":
            if not stack or stack[-1][0] != char:
                return None
            if stack.pop()[1]:
                headers.add(at)
    if stack:
        return None
    depth.append(0)

    def closed(at):
        """True when the code before `at` is a finished statement, with or without its `;`, and the code from `at`
        cannot continue it."""
        before, after = code[:at].rstrip(), code[at:].lstrip()
        if after and not _STATEMENT_START.match(after):
            return False
        if not before or before[-1] in ";}]'\"`":
            return True
        if before[-1] == ")":
            return len(before) - 1 not in headers
        word = _LAST_WORD.search(before)
        return word is not None and word.group() not in _OPEN_WORDS

    return lambda at: at not in inside and not depth[at] and closed(at)


def _whole_blocks(contexts, sides, index):
    """True when each `index` side (0 ours, 1 theirs) is whole blocks in the file as that side reads it."""
    view, bounds = contexts[0], []
    for pair, after in zip(sides, contexts[1:]):
        side = pair[index]
        first = next((line for line in _lines(side) if line.strip()), "")
        if first[:1].isspace():
            return False
        bounds += [len(view), len(view) + len(side)]
        view += side + after
    top = _top_level(view)
    return top is not None and all(top(at) for at in bounds)


def _after_pair(result, at, first, second):
    """The offset in `result` after `first` then `second` from `at`, with any number of blank lines between the two,
    or None when they are not there."""
    head, tail = _lines(first), _lines(second)
    while head and not head[-1].strip():
        head.pop()
    while tail and not tail[0].strip():
        tail.pop(0)
    head, tail = "".join(head), "".join(tail)
    if not head or not tail or not result.startswith(head, at):
        return None
    at += len(head)
    while True:
        end = result.find("\n", at)
        if end < 0 or result[at:end].strip():
            break
        at = end + 1
    return at + len(tail) if result.startswith(tail, at) else None


def _keeps_both(result, contexts, sides):
    """True when `result` is git's text with each conflict replaced by both sides whole, in either order."""
    ends = {len(contexts[0])} if result.startswith(contexts[0]) else set()
    for (ours, theirs), after in zip(sides, contexts[1:]):
        found = set()
        for at in ends:
            for first, second in ((ours, theirs), (theirs, ours)):
                end = _after_pair(result, at, first, second)
                if end is not None and result.startswith(after, end):
                    found.add(end + len(after))
        ends = found
    return len(result) in ends


def why(root, top, rel, parents, new=None):
    """'' when the resolution of the conflicted `rel` keeps both added sides whole, else 'unread'. `parents` are the
    two merge parents; the result is `rel` at the commit `new`, or in the working tree of `top` when `new` is None."""
    if not rel.lower().endswith(EXTENSIONS):
        return "unread"
    path = rel.replace("\\", "/")
    # The engine that made the merge, with the base parts written out. A git that ignores the setting prints no
    # `|||||||` line, so `_hunks` reads no conflict there.
    tree = _git_bytes(root, "-c", "merge.conflictStyle=diff3", "merge-tree", "--write-tree", "--no-messages",
                      "--name-only", parents[0], parents[1], codes=(0, 1))
    if not tree or not tree.split():
        return "unread"
    merged = _git_bytes(root, "cat-file", "blob", "%s:%s" % (tree.split()[0].decode("ascii", "replace"), path))
    if new is None:
        try:
            with open(os.path.join(top, rel), "rb") as handle:
                kept = handle.read()
        except OSError:
            return "unread"
    else:
        kept = _git_bytes(root, "cat-file", "blob", "%s:%s" % (new, path))
    if merged is None or kept is None:
        return "unread"
    merged, result = _decoded(merged), _decoded(kept)
    read = None if merged is None or result is None else _hunks(merged)
    if read is None:
        return "unread"
    contexts, sides = read
    if not (_whole_blocks(contexts, sides, 0) and _whole_blocks(contexts, sides, 1)):
        return "unread"
    return "" if _keeps_both(result, contexts, sides) else "unread"


# The installer swaps the next line for `INSTALL_ID = "<id>"` at copy time; guard.py compares the
# ids across the modules it loads. In the repo it stays a comment, which counts as a match.
# INSTALL_ID = "uninstalled"
