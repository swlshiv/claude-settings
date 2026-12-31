"""The patterns that read a pick: the options a question offers. Standard library only.

Two readers live here, and they differ. Do not merge one into the other. A change to one is no change to the other.

- The report's reader (lint/report_guard.py, the Pick guard): OPTION_LINE_RE, OPTION_INLINE_RE, OPTION_TAG_RE,
  OPTION_BARE_RE, OPTION_OR_RE, OPTION_NUM_RE, PICK_WORD_RE and section_offers_a_pick. Its letters are A to F, and
  lower-case a to f before ")" at a line start. It reads inline letters too. It counts distinct letters and numbers.
- The question form's reader (hooks/question_form.py): OPTION_KEY, CHAT_OPTION_LINE, LABEL_TAG, _TAG_AFTER_KEY and
  _PICK_TAG. Its letters are any letter. OPTION_KEY and CHAT_OPTION_LINE read at a line start only. It does its
  own counting (question_form.offers_options, reply_option_texts).

report_guard imports this module directly, so its reader still works when question_form cannot import.
"""
import re

# ------------------------------------------------------------------ the report's reader

# decisions-reach-a-clickable-pick: "a pick with options" in the Input Needed item is either two or
# more distinct option markers, or the phrase "A or B". A marker is a lettered or numbered item at
# a line start (`A:`, `A)`, `A.`, `A (my pick):`, `1.`, `2)`), or an inline letter A to F followed by
# `:`, `)` or a "(my pick)" / "(recommended)" tag. A lowercase `a)` line is a marker too: it is the chat form's
# option line (option-keys-are-letters). Once a letter carries such a tag, another bare
# capital letter A to F counts too, so "A (my pick) ... B ..." reads as two options. One marker alone
# ("You picked A on Oct 26") is a quoted answer, never a pick.
OPTION_LINE_RE = re.compile(r"^\s*(?:[-*+]\s+)?(?:\*\*)?([A-F](?=[:).]|\s*\()|[a-f](?=\)))", re.M)
OPTION_INLINE_RE = re.compile(r"(?<![\w'(])([A-F])(?::|\))")
OPTION_TAG_RE = re.compile(r"(?<![\w'])([A-F])\s*\((?i:my pick|recommended|pick)\)")
OPTION_BARE_RE = re.compile(r"(?<![\w'(])([A-F])(?![\w'.])")
OPTION_OR_RE = re.compile(r"(?<![\w'])[A-F] or [A-F](?![\w'])")
# Numbered items are often separate asks, and "A or B" is often plain text, so both count only
# with pick context: a tag, a lettered marker, or one of these words in the same item.
OPTION_NUM_RE = re.compile(r"(?:^|(?<=\s))(?:[-*+]\s+)?(\d{1,2})[.)](?=\s)", re.M)
PICK_WORD_RE = re.compile(r"\b(?:pick|options?|ways?|choose|recommended)\b", re.I)


def section_offers_a_pick(section):
    if not section.strip():
        return False
    letters = {x.upper() for x in OPTION_LINE_RE.findall(section)} | set(OPTION_INLINE_RE.findall(section))
    tagged = set(OPTION_TAG_RE.findall(section))
    letters |= tagged
    if tagged:
        letters |= set(OPTION_BARE_RE.findall(section))
    if len(letters) >= 2:
        return True
    numbers = set(OPTION_NUM_RE.findall(section))
    context = bool(tagged or letters or PICK_WORD_RE.search(section))
    if OPTION_OR_RE.search(section) and (context or numbers):
        return True
    return len(numbers) >= 2 and context


# ------------------------------------------------------------------ the question form's reader

# The key of an option line: `a)`, `(a)`, `a.`, `a:`, `**a**`, `**a)**`, with a bullet and a digit prefix (`1a`)
# allowed. The line must go on with text, so a sentence that opens with a one-letter word is no key. A bullet with
# a colon (`- a: 3 files`) is a list item, never a key.
OPTION_KEY = re.compile(r"^[ \t]*(?P<bullet>[-*+][ \t]+)?(?:\*\*|\()?(?P<key>\d*[A-Za-z])(?P<close>\)|\.|:|\*\*)"
                        r"(?:\*\*)?[ \t]+\S", re.M)

# A label's opening letter tag. Incident, Nov 1 16:12 CST: options keyed a-d carried the labels "B: ...",
# "D: ...", "A: ...", "C: ...", so the owner's answer letter named two options. Only an opening tag counts:
# `X:` `X)` `X.` `X]` before a space or end, `(X)`, `[X]`, a spaced dash after X, or the words "Option X". A
# letter word ("A rail"), "A/B", "AI-first", "B2B" and "E.g." are text, not tags.
LABEL_TAG = re.compile(r"""^\s*(?:\*\*)?(?:
    (?i:option)\s+(?P<word>[A-Za-z])(?![\w-])
    |\((?P<paren>[A-Za-z])\)
    |\[(?P<square>[A-Za-z])\]
    |(?P<plain>[A-Za-z])(?:\*\*)?(?:[:).\]](?=[\s*]|$)|\s[\u2014\u2013-]\s)
    )""", re.X)

# An option line opens with its letter as "a)", "a.", "a:", "**A**", "**A** <dash> ", "**a**)", "A <dash> " or
# "Option A:", then the text. After `)` the space may be left out ("a)Blue"). A spaced dash after a bold letter is the
# separator, not text, so "**A** \u2014 Blue" reads as "Blue".
CHAT_OPTION_LINE = re.compile(
    r"^[ \t>*-]*\**(?:[Oo]ption[ \t]+)?\(?([A-Za-z])"
    r"(?:\*\*[).:][ \t]+|\)\**[ \t]*|[.:]\**[ \t]+|\*\*[ \t]+(?:[\u2014\u2013-][ \t]+)?|[ \t]+[\u2014\u2013-][ \t]+)"
    r"(\S.*)$", re.M)

# A `(my pick)` or `(recommended)` tag: right after an option key, and anywhere in a label.
_TAG_AFTER_KEY = re.compile(r"^([ \t>]*(?:[-*+][ \t]+)?(?:\*\*|\()?\d*[A-Za-z])[ \t]*\((?:my pick|recommended|pick)\)", re.I)
_PICK_TAG = re.compile(r"\((?:my pick|recommended|pick)\)", re.I)  # the writer's lean, no part of an option's name
