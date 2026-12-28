"""One-pass reader of Swift source: the spans of its comments and the text of its string literals.

lint/check_comment_narration.py reads the comments, and lint/ste_lint.py reads the strings as screen text.
Standard library only, so it needs no Swift toolchain. A `//` or `/*` inside a string is text, and a quote
inside a comment opens no string. A regex literal is skipped, so a quote or `/*` inside one is neither.
"""
import re

PLACEHOLDER = None  # the piece that stands for one `\(...)` interpolation

# The dotted name a `(` belongs to, such as `print` or `Self.logger.error`.
_CALLEE = re.compile(r"((?:[A-Za-z_]\w*[?!]?\s*\.\s*)*[A-Za-z_]\w*)\s*$")
# The argument label right before a string: `systemImage: "..."`.
_LABEL = re.compile(r"([A-Za-z_]\w*)\s*:\s*$")
_ESCAPES = {"n": " ", "t": " ", "r": " ", "0": " "}
# A bare regex literal: one line, with no space or tab inside either slash.
_REGEX = re.compile(r"/(?![ \t/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+(?<![ \t])/")
# A `/` can open a regex literal only where an operand can stand: after these, or at the start of a line.
_BEFORE_REGEX = re.compile(r"(?:^|[(,=:\[{};!&|?+\-*~^%<>]|\b(?:return|in|case|where|try|await|throw|else))[ \t]*$", re.M)
_UNICODE = re.compile(r"u\{([0-9a-fA-F]{1,8})\}")


class Literal:
    """One string literal. `pieces` holds (offset, text) runs in order, where the text of an interpolation is
    PLACEHOLDER. `spans` are the (start, end) of each text run in the source, so no interpolation. `calls` are the callee names of the parentheses around it, and `label` its argument label."""

    def __init__(self, calls, label):
        self.pieces, self.spans, self.calls, self.label = [], [], calls, label


def block_end(src, i):
    """Index after the nested block comment that opens at i; the end of the file when it never closes."""
    depth, j = 0, i
    while j < len(src):
        if src.startswith("/*", j):
            depth += 1
            j += 2
        elif src.startswith("*/", j):
            depth -= 1
            j += 2
            if depth == 0:
                return j
        else:
            j += 1
    return j


def _string_end(src, i, hashes, triple, comments, strings, literal):
    """Index after the string whose body starts at i, filling `literal`. An interpolation inside it is code, so it
    may hold comments and strings of its own. A raw string takes `#` marks on its escapes."""
    close = ('"' * (3 if triple else 1)) + "#" * hashes
    escape = "\\" + "#" * hashes
    start, text = i, []

    def cut():
        literal.spans.append((start, i))
        if text:
            literal.pieces.append((start, "".join(text)))
            del text[:]

    while i < len(src):
        if src.startswith(close, i):
            cut()
            return i + len(close)
        if src.startswith(escape, i):
            i += len(escape)
            if src.startswith("(", i):
                cut()
                literal.pieces.append((i, PLACEHOLDER))
                i = _code_end(src, i + 1, comments, strings, literal.calls, True)
                start = i
                continue
            code = _UNICODE.match(src, i)
            if code:
                point = int(code.group(1), 16)
                char = chr(point) if point <= 0x10FFFF else "?"
                text.append(" " if char in "\r\n" else char)
                i = code.end()
            elif src.startswith("\n", i):  # a line continuation: keep the break, so line numbers hold
                text.append("\n")
                i += 1
            else:
                text.append(_ESCAPES.get(src[i:i + 1], src[i:i + 1]))
                i += 1
        elif src[i] == "\n" and not triple:
            cut()
            return i + 1
        else:
            text.append(src[i])
            i += 1
    cut()
    return i


def _code_end(src, i, comments, strings, calls, in_interpolation):
    """Scan code from i. In an interpolation, stop after its `)`."""
    stack = []
    closed = {}  # the index of each `)` to the name of its call, so `Logger(...).error` keeps its receiver
    while i < len(src):
        if src.startswith("//", i):
            end = src.find("\n", i)
            end = len(src) if end < 0 else end
            comments.append((i, end))
            i = end
        elif src.startswith("/*", i):
            end = block_end(src, i)
            comments.append((i, end))
            i = end
        elif src[i] == "/" and _BEFORE_REGEX.search(src, src.rfind("\n", 0, i) + 1, i) and _REGEX.match(src, i):
            i = _REGEX.match(src, i).end()
        elif src[i] in '"#':
            k = i
            while k < len(src) and src[k] == "#":
                k += 1
            if k < len(src) and src[k] == '"':
                triple = src.startswith('"""', k)
                label = _LABEL.search(src, max(0, i - 80), i)
                literal = Literal(calls + tuple(stack), label.group(1) if label else None)
                strings.append(literal)
                i = _string_end(src, k + (3 if triple else 1), k - i, triple, comments, strings, literal)
            elif k > i and src.startswith("/", k):  # an extended regex literal, `#/.../#`, which may span lines
                close = "/" + "#" * (k - i)
                end = src.find(close, k + 1)
                i = k + 1 if end < 0 else end + len(close)
            else:
                i = k + 1  # a `#if` or `#warning` directive, not a raw string
        elif src[i] == "(":
            name = _CALLEE.search(src, max(0, i - 120), i)
            dotted = re.sub(r"[\s?!]", "", name.group(1)) if name else ""
            if name:  # a receiver that is itself a call, whatever brackets its arguments hold
                j = name.start()
                while j and src[j - 1] in " \t\n?!.":
                    j -= 1
                if j - 1 in closed and "." in src[j:name.start()]:
                    dotted = closed[j - 1] + "." + dotted
            stack.append(dotted)
            i += 1
        elif src[i] == ")":
            if stack:
                closed[i] = stack.pop()
            elif in_interpolation:
                return i + 1
            i += 1
        else:
            i += 1
    return i


def scan(src):
    """(comments, strings) of a Swift source whose line breaks are `\\n`: each comment as (start, end), and each
    string literal as a Literal, in the order they open."""
    comments, strings = [], []
    _code_end(src, 0, comments, strings, (), False)
    return comments, strings
