"""The guard's relay-grant family: the relay-grant-words rule on a message that relays the owner's grant.

guard.py is the only entry point, and it calls these checks in its fixed order. Other files reach
these names through `guard`.

Rule index:

  relay-grant-words
      deny. A send_message or SendMessage with a line that opens `Grant:` (any case, after markdown lead characters or a
      list lead `-`, `*`, `1.`, `>`) unless the line is `Grant: "<exact words>" (owner, <time>) covers <act>` (RELAY_FORM),
      the time reads as the receiver reads a grant line (feedback_guard.GRANT_LINE: H:MM and CST or CDT), and the quoted
      words equal a whole owner message, or one whole line of one, of the sender's own feedback log (whitespace
      collapsed, case ignored; local_time.inbox_paths, parsed by feedback_guard.parse). A `Grant:` mid-line is not judged.
      A sender with no id, and a missing or unreadable log, are refusals. A message with no such line is no relay: it
      reads no log and passes, relayed-yes prose included. The reason names the form. An override lifts it.
"""
import re

import guard_core
from guard_merge import BRIEF_TOOL
from shared_names import LANE_GRANT_MARKER


# A relayed grant that does not carry the owner's exact words from the sender's own log (rule relay-grant-words).
# Why it refuses and where it passes: decision relayed-grant-read-from-page, "What a relay message carries".
# Mistake: a session relays a grant in its own words, or quotes words its own chat never held, and the receiver acts on
# a grant the owner did not give. Harm: a merge or other act that needs the owner's yes runs without it.
# Cost: one regex pass over the message; for a message with a Grant line, one read of the sender's feedback log. No new
# file, process or timer. A log that cannot be read shows no words, so the call is refused.
# UNGUARDED GAPS (pass or refuse wrongly): the time in the line is not compared with the log heading's stamp, and the act
# is not compared with what the words cover. A relay of a relay is always refused, since the forwarder holds the words
# in no log of its own.
RELAY_FORM = 'Grant: "<exact words>" (owner, <time>) covers <act>'
# A numbered lead (`1.`) joins the markdown and list leads; guard_merge._BRIEF_LEAD takes no numbered lead.
_RELAY_LEAD = r"(?:[#*_>\-\s]|\d+\.)*"
_RELAY_LINE = re.compile(_RELAY_LEAD + re.escape(LANE_GRANT_MARKER), re.IGNORECASE)
# The time starts with a non-space and may hold a parenthesised zone, as the log heading's stamp does.
_RELAY_FORM_LINE = re.compile(
    _RELAY_LEAD + re.escape(LANE_GRANT_MARKER) + r'\s*"(?P<words>.+)"\s*\(owner,\s*(?P<time>[^()\s](?:[^()]|\([^()]*\))*?)\s*\)\s*covers\s+(?P<act>\S.*)$',
    re.IGNORECASE)
# The remote send_message tool and the built-in SendMessage carry the same text in `message`.
RELAY_TOOLS = (BRIEF_TOOL, "SendMessage")
RELAY_REASON = (
    "Rule relay-grant-words (decision relayed-grant-read-from-page, what a relay message carries): a relay of the "
    "owner's grant carries the owner's exact words, never a paraphrase. The form is {form}. {why} Copy the whole "
    "owner message, or one whole line of it, from this session's own chat, with the time of that message. Put the "
    "quoted words on one line. A message with no line that opens `Grant:` is no relay and is not judged."
)
NOT_IN_FORM = "This Grant line is not in that form."
TIME_NOT_IN_FORM = ("This Grant line is not in that form: its time needs H:MM and CST or CDT, the form the receiver "
                    "reads as a grant.")


def _collapsed(text):
    """Whitespace runs read as one space, case ignored: the form a quoted text and a logged text are compared in."""
    return " ".join(text.split()).casefold()


def _time_read_by_receiver(time):
    """True when the receiver reads a Grant line with this time. The receiver's own regex judges it, so the two never
    drift. An import that fails reads as False: a time that cannot be checked is refused."""
    try:
        from feedback_guard import GRANT_LINE
    except Exception:
        return False
    return GRANT_LINE.match(LANE_GRANT_MARKER + " " + time) is not None


def _relay_words_in_log(session_id, words):
    """None when `words` equal a whole owner message of the sender's own feedback log, or one whole line of one
    (whitespace collapsed, case ignored), else the reason they do not. The log is <config dir>/handoffs/<session id>.inbox.md
    (local_time.inbox_paths), the file feedback_guard.py reads and parses. A sender with no id, a missing or unreadable
    log, and a log that will not parse are refusals."""
    try:
        import local_time
        import feedback_guard
        paths = local_time.inbox_paths(session_id)
        if paths is None:
            return "this session's feedback log cannot be found, so the words cannot be shown in it."
        with open(paths[0], encoding="utf-8") as f:  # cost: one file read, only for a message with a Grant line
            blocks = feedback_guard.parse(f.read())
    except Exception:
        return "this session's feedback log is missing or cannot be read, so the words cannot be shown in it."
    want = _collapsed(words)
    for block in blocks:
        text = block["text"] or ""
        if want == _collapsed(text) or any(want == _collapsed(line) for line in text.splitlines()):
            return None
    return "the quoted words are not a whole owner message, or one whole line of one, in this session's own feedback log."


def relay_grant_hit(tool, tool_input, session_id):
    """Return (matched, reason) when this send_message or SendMessage holds a line that opens `Grant:` and the line is not
    a relay in RELAY_FORM, or its time is not one the receiver reads, or its quoted words are not a whole owner message,
    or one whole line of one, of the sender's own feedback log. Else None. A line with a `<` in its time or act is the
    unfilled form. Only a line that opens `Grant:` is judged: a message with none reads no log."""
    if tool not in RELAY_TOOLS or not isinstance(tool_input, dict):
        return None
    message = tool_input.get("message")
    if not isinstance(message, str):
        return None
    lines = [line.strip() for line in message.splitlines() if _RELAY_LINE.match(line)]
    for line in lines:
        found = _RELAY_FORM_LINE.match(line)
        if not found or "<" in found.group("time") or "<" in found.group("act") or not found.group("words").strip():
            return line[:120], RELAY_REASON.format(form=RELAY_FORM, why=NOT_IN_FORM)
        if not _time_read_by_receiver(found.group("time")):
            return line[:120], RELAY_REASON.format(form=RELAY_FORM, why=TIME_NOT_IN_FORM)
    for line in lines:
        words = _RELAY_FORM_LINE.match(line).group("words")
        why = _relay_words_in_log(session_id, words)
        if why:
            return line[:120], RELAY_REASON.format(form=RELAY_FORM, why="This Grant line is refused: " + why)
    return None


def hit(call):
    """Refuse a relay whose Grant line is not in the form, or whose words are not in the sender's own log."""
    found = relay_grant_hit(call.tool, call.tool_input, call.session_id)
    if found:
        guard_core.refuse(call.tool, "deny", "relay-grant-words", found[1], found[0])


# INSTALL_ID = "uninstalled"
