#!/usr/bin/env python3
"""The one home that cuts a list for printing and ends it with its total.

A tool that prints part of a list hides the rest, so a reader takes the part for the whole. render() cuts the
list at a limit and always ends with one line that gives the count: `total: N` when nothing was cut,
`showing K of N` when it was, `none (total: 0)` for an empty list. The text never says "more".

Standard library only, nothing runs at import: hooks/, lint/, merge/ and janitor/ all import this file, and a
hook loads it on each tool call. lint/check_cut_lists.py fails a list cut by hand instead of through this file.
"""


def total_line(shown, total):
    """The last line of a list: how many of its items show, and how many it has."""
    if total == 0:
        return "none (total: 0)"
    if shown >= total:
        return "total: %d" % total
    return "showing %d of %d" % (shown, total)


def joined(items, limit, sep=", "):
    """The first LIMIT of ITEMS joined by SEP, then "; " and the line that gives the count, for a list in a sentence."""
    *kept, last = render(items, limit)
    return sep.join(kept) + "; " + last if kept else last


def bulleted(items, limit, indent=""):
    """The first LIMIT of ITEMS as "- " bullet lines, each led by a newline, then the count line on a line of its own,
    for a list inside a refusal text. INDENT leads every line."""
    *kept, last = render(items, limit)
    return "".join("\n%s- %s" % (indent, item) for item in kept) + "\n" + indent + last


def render(items, limit):
    """The first LIMIT of ITEMS as given, then the line that gives the count (see total_line)."""
    items = list(items)
    kept = items[:max(0, limit)]
    return kept + [total_line(len(kept), len(items))]
