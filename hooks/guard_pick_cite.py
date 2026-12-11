"""The guard's pick-cite family: a coordinator's pick or hold sent by message cites a ruling, or says `no ruling found:`.

guard.py is the only entry point, and it runs `hit(call)` for every judged call and `shell_hit(call)` for every shell
call, in _FAMILY_MODULES order (decision guard-split-by-family). Other files reach these names through `guard`.

Rule index:

  pick-cites-ruling
      deny. A send (SendMessage, mcp__ccd_session_mgmt__send_message, mcp__claude-code-remote__send_message, or a Bash or
      PowerShell `mail send`) from a coordinator whose text states a pick or a hold and carries no cite and no
      `no ruling found: <words>` line. The text is read only through hooks/send_text.py `send_texts`, the one reader of what
      a call sends. Each sentence that states a pick carries its own cite, or sits beside a sentence that states no pick
      and carries one; a `no ruling found:` line covers the whole message. A cite is a plan R-number after a lead word
      (`plan`, `ruling`, `per`, ...) or in brackets, `decision`, `debt` or `step` (a colon may follow) and a record id, or
      `page item <number>` (a letter may follow). A bare `item <number>` is no cite. There is no model call: a cited
      pick passes unjudged. The sender is a coordinator when its own id is a Coordinator row of the Standing sessions
      roster on the roadmap ref (own_session.roster_rows). The own id is the cse_ env value, read as session_<x>, or the
      desktop app's CLAUDE_CODE_HOST_SESSION_ID, a local_<uuid> (own_session.local_session_id). A call an agent makes
      (the payload has an agent_id) shares its session's env and is no coordinator's pick, so it passes. A sender on no
      row, an unset id, an unreadable roster and a cwd with no git pass; an unreadable roster prints one stderr line. An
      override lifts it. (decision pick-cites-ruling-before-send)

Two statement tests, because SendMessage carries plain prose to an agent: the send_message tools and `mail send` use the
word list (PICK_WORD), and SendMessage uses statement markers only (PICK_MARKER), so a bare `hold` there states no pick.

Cost: a send with no pick word or marker stops at one regex and reads nothing. A send that states a pick with no cite reads
the roster once: one local git process, no fetch. No process, file, log or timer beyond the refusal's own log line.
"""
import os
import re
import sys

from guard_core import refuse
from send_text import send_texts

ROLE = "coordinator"
MARKER_TOOLS = ("SendMessage",)
SHELL_TOOLS = ("Bash", "PowerShell")
CITE = "(decision pick-cites-ruling-before-send, a coordinator's pick cites a ruling before it is sent)"
REASON = ("A coordinator's pick or hold names a past ruling to weigh, or says what it searched. Add the ruling it follows "
          "(a plan R-number after `plan`, `ruling` or `per`, `decision <slug>`, `step <slug>`, `debt <slug>` or a page item "
          "number), or the line `no ruling found: <what was searched>`, and send it again.")
MATCH_MAX = 120  # most characters of the sent text the refusal logs

# A word that states a pick: pick, picked or hold (and re-pick, repick, re-picked), as a whole word. Chatter states none:
# `hold on`, `on hold`, a word with a hyphen beside it (a hyphenated record id), and `up` after pick or picked (`pick up`,
# `picked up`). `hold the call` or `hold the meeting` still counts unless only a clock time follows (`hold the call at
# 3pm.`), and so does the bare `hold up`. `picks`, `picking`, `holds`, `held` and `holding` are no statement here: they
# name a thing or say what a thing does (`The picks page lists five items`, `The PR is held by the red main`).
PICK_WORD = re.compile(
    r"(?<![\w-])(?<!\bon[ \t])(?:(?:re-?)?pick(?:ed)?(?![ \t]+up\b)|hold)(?![\w-])"
    r"(?![ \t]+on\b)"
    r"(?![ \t]+the[ \t]+(?:call|meeting)[ \t]+at[ \t]+(?:noon|\d{1,2}(?::\d{2})?[ \t]*(?:[ap]\.?m\.?)?)[ \t]*(?:[.!?]|$))",
    re.I | re.M)
# A marker: a line or clause that starts `Pick:`, `Hold:`, `Decision:`, `Coordinator pick`, `Our pick`, `Recommended pick`
# or `Coordinator hold` (after markdown lead characters), or the words `my pick`, `our pick`, `recommended pick`, `picked`
# or `the pick is`.
PICK_MARKER = re.compile(
    r"(?:^|[.!?;][ \t]+)[ \t>*_`#+\d.)-]*(?:(?:pick|hold|decision)[ \t*_`]*:"
    r"|(?:coordinator|our|recommended)[ \t]+(?:pick|hold)(?![\w-]))"
    r"|(?<![\w-])(?:(?:my|our|recommended)[ \t]+pick|(?:re-?)?picked|the[ \t]+pick[ \t]+is)(?![\w-])(?![ \t]+(?:on|up)\b)",
    re.I | re.M)

NO_RULING = re.compile(r"\bno ruling found[ \t*_`]*:[ \t*_`]*\w", re.I)  # markdown may wrap the label and the text
# A plan R-number is a cite only after a lead word, in brackets, at the start of a sentence, or before `point`: `route R2`
# names a route, not a ruling. No file lists the ruled R-numbers, so an id is checked by form only.
PLAN_REF = re.compile(
    r"(?<![\w-])(?:(?:^|[(\[])[ \t]*|(?:plan|ruling|rulings|rule|per|see|under|by|cf)[ \t]+)R\d{1,3}(?!\w)"
    r"|(?<![\w-])R\d{1,3}[ \t]+points?\b", re.I)
# One letter may follow the item number, with or without a space (`556a`, `556 a`), unless a word character or hyphen
# follows it (`3d-x` is no number).
ITEM_REF = re.compile(r"\bpage[ \t]+items?[ \t]+#?\d+(?:[ \t]?[a-z](?![\w-]))?(?!\w)", re.I)
RECORD_REF = re.compile(r"\b(?:decisions?|debts?|steps?)[ \t]*:?[ \t]+[`'\"]?\w+(?:-\w+)+", re.I)
PATH_REF = re.compile(r"(?<![\w/-])(?:decisions|debts)/[\w.-]*\w")
CITES = (PLAN_REF, ITEM_REF, RECORD_REF, PATH_REF)
SENTENCE_END = re.compile(r"(?<=[.!?;])[ \t]+|\n+")


def states_pick(text, tool):
    return bool((PICK_MARKER if tool in MARKER_TOOLS else PICK_WORD).search(text))


def cites(text):
    return any(pattern.search(text) for pattern in CITES)


def uncited_pick(text, tool):
    """The first sentence of `text` that states a pick and carries no cite, or None. A cite covers the sentence it is in,
    or a neighbouring sentence that states no pick, so `Pick: B. Per R51.` passes and `Pick: A. Pick: B, per R51.` does
    not: one cite never clears two picks. A `no ruling found:` line covers the whole message, being a statement about
    the search for all of it."""
    if NO_RULING.search(text):
        return None
    parts = [part for part in SENTENCE_END.split(text) if part.strip()]
    picks = [states_pick(part, tool) for part in parts]
    cited = [cites(part) for part in parts]
    for i, part in enumerate(parts):
        if picks[i] and not cited[i] and not any(
                0 <= j < len(parts) and not picks[j] and cited[j] for j in (i - 1, i + 1)):
            return part
    return None


def is_coordinator(cwd):
    """True when the sender's own id is a Coordinator row of the roster on the checkout's roadmap ref. The own id is the
    cse_ env value (read as session_<x>) or the desktop app's local_<uuid> (own_session.local_session_id). An unset or odd
    own id, a sender on no row, and a roster that cannot be read are no coordinator; the last prints one stderr line,
    because unknown is not clear."""
    import override
    import own_session
    own = {sid for sid in (override.remote_session_id(), own_session.local_session_id(os.environ)) if sid}
    if not own:
        return False
    where = cwd if isinstance(cwd, str) and cwd else ""
    text = own_session.roster_record(where)
    if text is None:
        print("pick-cites-ruling check failed open: the roster of the roadmap ref could not be read", file=sys.stderr)
        return False
    return any(sid in own and role.casefold() == ROLE for role, _title, sid in own_session.roster_rows(text))


def pick_hit(call):
    """Refuse a coordinator's send that states a pick or hold and cites nothing. See the rule index."""
    uncited = [part for part in (uncited_pick(text, call.tool) for text in send_texts(call.payload)) if part]
    if not uncited or (isinstance(call.payload, dict) and call.payload.get("agent_id")):
        return
    if is_coordinator(call.cwd):
        refuse(call.tool, "deny", "pick-cites-ruling", REASON + " " + CITE, " ".join(uncited[0].split())[:MATCH_MAX])


def hit(call):
    if call.tool not in SHELL_TOOLS:
        pick_hit(call)


def shell_hit(call):
    pick_hit(call)


# INSTALL_ID = "uninstalled"
