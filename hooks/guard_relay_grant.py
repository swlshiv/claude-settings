"""The guard's relay-grant family: the relay-grant-words rule on a message that relays the owner's grant.

guard.py is the only entry point, and it calls these checks in its fixed order. Other files reach
these names through `guard`.

Rule index:

  relay-grant-words
      deny. A send that carries a Grant line: send_message, SendMessage, or a shell `mail send` (the one reader is
      send_text.send_texts). A line is a relay when it opens `Grant:` (any case, after markdown lead characters or a list
      lead `-`, `*`, `1.`, `>`) and quotes words, carries the owner form `(owner, <time>)`, or holds a time the receiver
      reads as a grant (feedback_guard.GRANT_LINE). It must start exactly `Grant:` and be
      `Grant: "<exact words>" (owner, <time>) covers <act>` (RELAY_FORM), the time must read as the receiver reads a
      grant line (H:MM and CST or CDT), and the quoted words must equal a whole owner message, or one whole line of one,
      of the sender's own feedback log (whitespace collapsed, case ignored; local_time.inbox_paths, parsed by
      feedback_guard.parse). So `Grant: merge the PR, 13:19 CST` is refused. A `Grant:` line with no quote, no
      `(owner, <time>)` and no such time (`Grant: none for this lane.`) is a status line and passes. A `Grant:` mid-line
      is not judged. A sender with no id, and a missing or unreadable log, are refusals. A message with no relay line
      reads no log and passes, relayed-yes prose included. The reason names the form. An override lifts it.
"""
import re

import guard_core
from send_text import BODY_LIMIT, SEND_FIELDS, SHELL_TOOLS, body_unreadable, send_texts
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
# A `mail send` body the shared reader cannot give whole (piped from a producer it cannot read, a file the same command
# changes or copies from elsewhere, a missing or oversize file; hooks/send_text.py body_unreadable) is refused: the guard cannot judge
# what it says. A body that the same command writes by cat, printf or echo is read, so it is judged, not refused.
# A body that the same command writes by a script, `perl -pi`, `>|`, a subshell redirect or a `-c` string is read from
# the old disk copy, so a Grant line in the new text is not judged (debt send-text-script-written-body).
# Also unguarded, failing open: a lane start through create_session whose brief carries a `Grant: <words>, <time>` form is
# not judged; an owner pick is pending.
# Why the words only: the owner's exact words are the part of a grant a relay can fake, and the log holds them. A check
# of the time against the log block's stamp needs a read of the block heading, and the act has no source to compare with.
# A time check is easy to add: one comparison in relay_hit, which every send route already passes through.
RELAY_FORM = 'Grant: "<exact words>" (owner, <time>) covers <act>'
# Finds a Grant line under any lead or case, so a lead or lower-case relay is refused. A numbered lead (`1.`) joins the
# markdown and list leads; guard_merge._BRIEF_LEAD takes no numbered lead.
_RELAY_LEAD = r"(?:[#*_>\-\s]|\d+\.)*"
_RELAY_LINE = re.compile(_RELAY_LEAD + re.escape(LANE_GRANT_MARKER), re.IGNORECASE)
# The time starts with a non-space and may hold a parenthesised zone, as the log heading's stamp does.
_RELAY_FORM_LINE = re.compile(
    re.escape(LANE_GRANT_MARKER) + r'\s*"(?P<words>.+)"\s*\(owner,\s*(?P<time>[^()\s](?:[^()]|\([^()]*\))*?)\s*\)\s*covers\s+(?P<act>\S.*)$',
    re.IGNORECASE)
# Every tool send_text reads as a message to another session; send_texts also reads a shell `mail send`, so a shell call
# joins them. Taken from SEND_FIELDS so a send tool added there is judged with no second list to edit.
RELAY_TOOLS = tuple(SEND_FIELDS)
RELAY_REASON = (
    "Rule relay-grant-words (decision relayed-grant-read-from-page, what a relay message carries): a relay of the "
    "owner's grant carries the owner's exact words, never a paraphrase. The form is {form}. {why} Copy the whole "
    "owner message, or one whole line of it, from this session's own chat, with the time of that message. Put the "
    "quoted words on one line. The line starts exactly `Grant:`, with no list lead and in that case. A Grant line that "
    "quotes no words, names no owner and holds no time is a status line and is not judged."
)
UNREADABLE_REASON = (
    "Rule relay-grant-words (decision relayed-grant-read-from-page, what a relay message carries): the body of this "
    "`mail send` cannot be read whole here (it is piped from a command whose output is not known, copied or changed by "
    "a command this guard cannot follow, held in a variable, missing, or over {limit} bytes), so a Grant line in it "
    "cannot be judged. Send it readably: write the body file in an earlier call, then run `mail send --body-file <file>` "
    "in this one, with a full literal path to a file under {limit} bytes. A body that one command writes with a heredoc, printf or echo (with no backslash escape) and sends is read."
)
NOT_IN_FORM = "This Grant line is not in that form."
LEAD_NOT_IN_FORM = ("This Grant line does not start exactly `Grant:`: the receiver reads no list lead, markdown lead or "
                    "other case.")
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


def _read_as_grant(line):
    """True when the receiver's own GRANT_LINE finds a grant in the line (a time of H:MM and CST or CDT after `Grant:`).
    Case is ignored so a lower-case line is judged too. An import that fails reads as True: a line that cannot be checked
    is judged, not passed."""
    try:
        from feedback_guard import GRANT_LINE
    except Exception:
        return True
    return re.search(GRANT_LINE.pattern, line, re.IGNORECASE) is not None


def _is_relay(line):
    """True when a line that opens `Grant:` (any lead, any case) quotes words, carries the owner form `(owner, <time>)`,
    or is one the receiver reads as a grant. A line with none of the three is a status line, such as
    `Grant: none for this lane.` or `Grant: none yet (owner has not answered item 5).`"""
    return '"' in line or re.search(r"\(\s*owner\s*,", line, re.IGNORECASE) is not None or _read_as_grant(line)


def relay_hit(texts, session_id):
    """Return (matched, reason) when a send text holds a relay line that is not a relay in RELAY_FORM: it does not start
    exactly `Grant:`, or its time is not one the receiver reads, or its quoted words are not a whole owner message, or one
    whole line of one, of the sender's own feedback log. Else None. A line with a `<` in its time or act is the unfilled
    form. A message with no relay line reads no log."""
    lines = [line.rstrip() for text in texts for line in text.splitlines() if _RELAY_LINE.match(line) and _is_relay(line)]
    for line in lines:
        if not line.startswith(LANE_GRANT_MARKER):
            return line.strip()[:120], RELAY_REASON.format(form=RELAY_FORM, why=LEAD_NOT_IN_FORM)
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
    """Refuse a relay, sent by any route, whose Grant line is not in the form or whose words are not in the sender's own log."""
    if call.tool not in RELAY_TOOLS and call.tool not in SHELL_TOOLS:
        return
    found = relay_hit(send_texts(call.payload), call.session_id)
    if found:
        guard_core.refuse(call.tool, "deny", "relay-grant-words", found[1], found[0])
    if call.tool in SHELL_TOOLS and body_unreadable(call.payload):
        guard_core.refuse(call.tool, "deny", "relay-grant-words", UNREADABLE_REASON.format(limit=BODY_LIMIT),
                          "mail send body that cannot be read")


# INSTALL_ID = "uninstalled"
