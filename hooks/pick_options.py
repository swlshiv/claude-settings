"""The one home of how a pick writes its options. `offers_pick` says whether an Input Needed item offers a pick, and
`options` gives the keys and texts of a reply's options. CHAT_OPTION_LINE is a separate reader with its own rules,
for the option lines of a question that is already on the waiting page. lint/report_guard.py and
hooks/question_form.py read from here.

A pick's numbered rule: inside numbered items, the words "option" and "way" count only in a closing question clause.
That is the text that ends the last item with "?", after its last . ! ; : , or " - ". An indented closing question
under the list counts too. Nothing else in a numbered item counts. Standard library only, so it still loads when question_form cannot import,
and the pick is still refused."""

import collections
import re

# The writer's lean, such as "(my pick)": no part of a key or of an option's name. Match with re.I.
LEAN_TAG = r"\((?:my pick|recommended|pick)\)"
PICK_TAG = re.compile(LEAN_TAG, re.I)
TAG_AFTER_KEY = re.compile(r"^([ \t>]*(?:[-*+][ \t]+)?(?:\*\*|\()?\d*[A-Za-z])[ \t]*" + LEAN_TAG, re.I)

# An option line opens with its letter as "a)", "a.", "a:", "**A**", "**A** <dash> ", "**a**)", "A <dash> " or
# "Option A:", then the text. After `)` the space may be left out ("a)Blue"). A spaced dash after a bold letter is the
# separator, not text, so "**A** \u2014 Blue" reads as "Blue".
CHAT_OPTION_LINE = re.compile(
    r"^[ \t>*-]*\**(?:[Oo]ption[ \t]+)?\(?([A-Za-z])"
    r"(?:\*\*[).:][ \t]+|\)\**[ \t]*|[.:]\**[ \t]+|\*\*[ \t]+(?:[\u2014\u2013-][ \t]+)?|[ \t]+[\u2014\u2013-][ \t]+)"
    r"(\S.*)$", re.M)

# The key of an option line in a reply's pick: the forms above, with a bullet, `(a)` and a digit prefix (`1a`)
# allowed. The line must go on with a space and text, so a sentence that opens with a one-letter word is no key.
LINE_KEY = re.compile(
    r"^[ \t]*(?P<bullet>[-*+][ \t]+)?(?:\*\*|\()?(?:[Oo]ption[ \t]+)?(?P<key>\d*[A-Za-z])"
    r"(?:(?P<close>\*\*[).:]?|[).:])(?:\*\*)?(?:[ \t]+[\u2014\u2013-](?=[ \t]))?|[ \t]+(?P<dash>[\u2014\u2013-]))"
    r"[ \t]+(?=\S)")

# A key inside a line, as in "a) keep b) remove". A bracket before the letter is prose, such as "(a)" or "f(a)".
# `:` closes a capital only: "a:" inside a line is prose.
_INLINE_KEY = re.compile(r"(?<![\w'(])(?:\*\*)?(\d*)([A-Za-z])(?:\*\*)?(\)|(?<=[A-Z]):|(?<=[A-Z]\*\*):)(?:\*\*)?")
_JOINER_END = re.compile(r"(?:[\s,;/*]|\b(?:or|and)\b)+$")

# One option: its line number, its key as written, its text, the words before the first key of an inline line, the
# mark that sets a line's key off when it is ":" or "-" (else ""), and whether it is a bullet with a colon
# (`- a: 3 files`), which reads as a list item to some readers.
Option = collections.namedtuple("Option", "line key text lead mark listed")


def _inline_run(line, start, marks):
    """The options of one run a, b, ... that begins at marks[start], else []. Each key needs its own text, so a bare
    joiner between two keys ("a) or b)") is no run."""
    first = marks[start]
    digits, letter = first.group(1), first.group(2)
    run = [first]
    for mark in marks[start + 1:]:
        if mark.group(1) == digits and mark.group(2) == chr(ord(letter) + len(run)):
            run.append(mark)
    if len(run) < 2:
        return []
    ends = [mark.start() for mark in run[1:]] + [len(line)]
    texts = [_JOINER_END.sub("", line[mark.end():end]).strip() for mark, end in zip(run, ends)]
    if not all(texts):
        return []
    return [(mark.group(1) + mark.group(2), text) for mark, text in zip(run, texts)]


def _closes_bracket(line, end):
    """True when the `)` that ends at `end` closes a bracket opened earlier on the line, as in "(option a)"."""
    depth = 0
    for char in line[:end - 1]:
        depth = depth + 1 if char == "(" else max(depth - 1, 0) if char == ")" else depth
    return depth > 0 and line[end - 1] == ")"


def _inline_options(number, line):
    marks = [m for m in _INLINE_KEY.finditer(line) if not _closes_bracket(line, m.end(3))]
    for start, mark in enumerate(marks):
        if mark.group(2) in "aA":
            run = _inline_run(line, start, marks)
            if run:
                lead = line[:mark.start()]
                return [Option(number, key, text, lead, "", False) for key, text in run]
    return []


def line_key(line):
    """The option of one line that opens with a key, else None."""
    found = LINE_KEY.match(line)
    if not found:
        return None
    mark = "-" if found.group("dash") else ":" if ":" in found.group("close") else ""
    return Option(0, found.group("key"), line[found.end():], "", mark, bool(found.group("bullet")) and mark == ":")


def options(lines, listed=False):
    """The options of `lines`, in order. An inline run on a line stands for that line. A colon or dash key counts only
    when keys a and b are both there, so lone `Q:` and `A:` lines are no options. `listed` keeps the bullets with a
    colon."""
    found = []
    for number, line in enumerate(lines):
        inline = _inline_options(number, line)
        one = None if inline else line_key(line)
        if inline:
            found += inline
        elif one and (listed or not one.listed):
            found.append(one._replace(line=number))
    if {"a", "b"} <= {option.key[-1].lower() for option in found}:
        return found
    return [option for option in found if not option.mark]


# A pick in an Input Needed item (decision decisions-reach-a-clickable-pick). A capital before `)`, `.` or a
# parenthesis, or a lowercase letter before `)`, is a key even with no text after it.
_BARE_LINE_KEY = re.compile(r"^\s*(?:[-*+]\s+)?(?:\*\*)?([A-F](?=[).]|\s*\()|[a-f](?=\)))", re.M)
# Once a letter carries a lean tag, another bare capital counts too: "A (my pick) ... B ..." is two options.
_TAGGED = re.compile(r"(?<![\w'])([A-F])\s*(?i:%s)" % LEAN_TAG)
_BARE = re.compile(r"(?<![\w'(])([A-F])(?![\w'.])")
_OR = re.compile(r"(?<![\w'])[A-F] or [A-F](?![\w'])")
# Numbered items are often separate asks, and "A or B" is often plain text, so both count only with pick context: a
# tag, a lettered key, or one of the pick words in the same item.
_NUMBER = re.compile(r"(?:^|(?<=\s))(?:[-*+]\s+)?(\d{1,2})[.)](?=\s)")
_PICK_WORD = re.compile(r"\b(?:pick|options?|ways?|choose|recommended)\b", re.I)
# Inside a numbered step these name a thing on a screen ("Click Options"), not a choice.
_STEP_WORD = re.compile(r"\b(?:options?|ways?)\b", re.I)
# What starts a new clause. The mark needs a space after it, so "v1.2" and "a:b" are not split.
_CLAUSE_END = re.compile(r"[.!;:,](?=\s)| - ")


def _outside_steps(lines):
    """`lines` with the step words taken out of each numbered item. An item starts at a number at a line start, or at
    a number inside a line that is 1 or follows the item before, so "PR 5. Two ways" starts none. A line indented
    under an item is part of it. The step words count in one place only: a closing question clause. That is the text
    that ends the last item with "?", after its last . ! ; : , or " - ". An indented question that closes the list is
    part of the last item."""
    kept, last, indent = list(lines), 0, None
    final = []  # the text of each line of the last item
    for row, line in enumerate(lines):
        depth = len(line) - len(line.lstrip(" \t>"))
        starts = []
        for mark in _NUMBER.finditer(line):
            number = int(mark.group(1))
            if not line[:mark.start()].strip(" \t>") or number in (1, last + 1):
                starts.append(mark)
                last = number
        if starts:
            indent, begin = depth, starts[0].start()
            final = [line[starts[-1].end():]]
        elif indent is not None and depth > indent:
            begin = 0
            final.append(line[depth:])
        else:
            indent = None
            continue
        kept[row] = line[:begin] + _STEP_WORD.sub(" ", line[begin:])
    closing = " ".join(final).rstrip(" \t*_")
    if closing.endswith("?"):
        kept.append(_CLAUSE_END.split(closing)[-1])
    return "\n".join(kept)


def offers_pick(section):
    """True when `section` offers a pick: two distinct letters a to f as keys, two numbered items with pick context,
    or "A or B" with pick context or a number."""
    if not section.strip():
        return False
    lines = [TAG_AFTER_KEY.sub(r"\1", line) for line in section.splitlines()]
    letters = {o.key.upper() for o in options(lines, listed=True) if o.key.lower() in "abcdef"}
    letters |= {key.upper() for key in _BARE_LINE_KEY.findall(section)}
    tagged = set(_TAGGED.findall(section))
    letters |= tagged
    if tagged:
        letters |= set(_BARE.findall(section))
    if len(letters) >= 2:
        return True
    numbers = {number for line in section.splitlines() for number in _NUMBER.findall(line)}
    words = _outside_steps(section.splitlines()) if len(numbers) >= 2 else section
    context = bool(tagged or letters or _PICK_WORD.search(words))
    if _OR.search(section) and (context or numbers):
        return True
    return len(numbers) >= 2 and context
