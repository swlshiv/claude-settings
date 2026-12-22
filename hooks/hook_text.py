#!/usr/bin/env python3
"""Fits a hook message to the size cap of the field it goes in, and prints it.

A caller passes its parts, so its remedy and override line (the head) and its closing lines (the tail)
survive. fit() cuts only the items between them, and only when hooks/limits.json has an enforced, verified
row for the field (hooks/limits.py field_cap). The items kept are the first ones. A cut list ends with its
total (hooks/cut_list.py) and the pointer to the full list. Standard library only.

This is the third cutter in the repo, and it differs from the other two. hooks/daily_note.py fit swaps one
line for a shorter one and cuts no list. guard_core.cap_safe cuts a text at a number its caller passes and
marks the cut. This one is keyed by field, reads its number from the limits home, and ends a cut list with its total.

Whenever it cannot cut safely it prints the text whole and notes why on stderr: a limits reader or a size count
that fails, or a head and tail that alone pass the cap. A refusal must never lose its remedy to a cut.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)  # a runner other than `python hook_text.py` still finds limits beside this file
import limits  # noqa: E402  the one reader of the fixed limits

JOIN = "\n"


def _size(text):
    """The text's length in UTF-16 units, which is how the app counts characters (an emoji is two)."""
    return len(text.encode("utf-16-le")) // 2


def _note(message):
    sys.stderr.write("hook_text: %s\n" % message)


def _join(parts):
    return JOIN.join(part for part in parts if part)


def _total(kept, count, pointer):
    """The line that ends a cut list: its total from cut_list, then the pointer to the full list. cut_list loads here,
    not at import: the prompt path imports this file on every prompt and cuts a list on few (hooks/test_shared_names.py
    case h pins that no guard-family module loads there). fit() calls this inside its try, so a failed import prints uncut."""
    import cut_list
    return cut_list.total_line(kept, count) + (": " + pointer if pointer else "")


def fit(head, items, tail, pointer, field, printed="", share=1):
    """The text for `field`: HEAD, the ITEMS, then TAIL, one part per line.

    PRINTED is the text the same output already holds ahead of this one, newlines included. Plain stdout is capped as
    a whole, so its size in UTF-16 units comes off the cap before the cut. A field with one string needs none.
    SHARE is how many parts that can grow still have to print, this one included. This part keeps one share of the room
    PRINTED leaves, so the first of two cannot take it all and the sum of the parts stays under the cap.

    Under the field's cap, or with no cap, the text is whole. Over it, the first items that fit stay, a last line
    "showing K of N: POINTER" ends the list, and HEAD and TAIL stay whole. No cut is made, and a
    note goes to stderr, when the limits reader or the size count fails or when PRINTED, HEAD, TAIL and that line alone pass the cap.
    """
    items = list(items)
    whole = _join([head] + items + [tail])
    try:
        cap = limits.field_cap(field)
        if cap is None:
            return whole
        budget = (cap - _size(printed)) // max(1, int(share))
        if _size(whole) <= budget:
            return whole
        for kept in range(len(items) - 1, -1, -1):
            text = _join([head] + items[:kept] + [_total(kept, len(items), pointer), tail])
            if _size(text) <= budget:
                return text
    except Exception as error:  # a limits reader or a size count that fails: a refusal must not fail open into a cut
        _note("cannot fit the text for %s (%s: %s); printing it uncut" % (field, type(error).__name__, error))
        return whole
    _note("the head and tail of %s, with the %d units already printed, pass its cap of %d; printing it uncut"
          % (field, _size(printed), cap))
    return whole


def emit(event, text):
    """Prints `text` as the additionalContext of the hook event. It never cuts: fit() does that."""
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}))
