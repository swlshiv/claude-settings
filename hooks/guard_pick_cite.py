"""The guard's pick-cite family: a coordinator's pick or hold sent by message cites a ruling, or says `no ruling found:`.

guard.py is the only entry point, and it runs `hit(call)` for every judged call and `shell_hit(call)` for every shell
call, in _FAMILY_MODULES order (decision guard-split-by-family). Other files reach these names through `guard`.

Rule index:

  pick-cites-ruling
      deny. A send (SendMessage, mcp__ccd_session_mgmt__send_message, mcp__claude-code-remote__send_message, or a Bash or
      PowerShell `mail send`) from a coordinator whose text states a pick or a hold and carries no cite and no
      `no ruling found: <words>` line. The text is read only through hooks/send_text.py `send_texts`, the one reader of what
      a call sends. A cite is a plan R-number, `decision`, `debt` or `step` and a record id, or `page item <number>` (a
      letter may follow). A bare `item <number>` is no cite. There is no model call: a cited pick passes unjudged. The
      sender is a coordinator when its own id (the cse_ env value, read as session_<x>) is a Coordinator row of the Standing
      sessions roster on the roadmap ref (own_session.roster_rows). A local coordinator's own id is no env value, so its
      pick passes (a known gap, pinned by a case). A sender on no row, an unset id, an unreadable roster and a cwd with no
      git pass; an unreadable roster prints one stderr line. An override lifts it. (decision pick-cites-ruling-before-send)

Two statement tests, because SendMessage carries plain prose to an agent: the send_message tools and `mail send` use the
word list (PICK_WORD), and SendMessage uses statement markers only (PICK_MARKER), so a bare `hold` there states no pick.

Cost: a send with no pick word or marker stops at one regex and reads nothing. A send that states a pick with no cite reads
the roster once: one local git process, no fetch. No process, file, log or timer beyond the refusal's own log line.
"""
import re
import sys

from guard_core import refuse
from send_text import send_texts

ROLE = "coordinator"
MARKER_TOOLS = ("SendMessage",)
SHELL_TOOLS = ("Bash", "PowerShell")
CITE = "(decision pick-cites-ruling-before-send, a coordinator's pick cites a ruling before it is sent)"
REASON = ("A coordinator's pick or hold names a past ruling to weigh, or says what it searched. Add the ruling it follows "
          "(a plan R-number, `decision <slug>`, `step <slug>`, `debt <slug>` or a page item number), or the line "
          "`no ruling found: <what was searched>`, and send it again. A message that states no pick can be reworded so "
          "it does not.")
MATCH_MAX = 120  # most characters of the sent text the refusal logs

# A word that states a pick: pick, picks, picked, picking, hold, holds, held or holding, as a whole word. Chatter states
# none: `hold on`, `on hold`, `holding company`, a word with a hyphen beside it (a hyphenated record id), and `up` after a
# pick form, holds, held or holding (`pick up`, `held up`, `The CI is holding up the merge`). Three forms still count: the
# bare `hold up`, `Holding up` at a sentence start, and `hold the call` or `hold the meeting` unless only a clock time
# follows (`hold the call at 3pm.`).
PICK_WORD = re.compile(
    r"(?<![\w-])(?<!\bon[ \t])(?:(?:pick|picks|picked|picking|holds|held|holding)(?![ \t]+up\b)|hold)(?![\w-])"
    r"(?![ \t]+(?:on|company)\b)"
    r"(?![ \t]+the[ \t]+(?:call|meeting)[ \t]+at[ \t]+(?:noon|\d{1,2}(?::\d{2})?[ \t]*(?:[ap]\.?m\.?)?)[ \t]*(?:[.!?]|$))"
    r"|(?:^|[.!?;][ \t]+)[ \t>*_`#+\d.)-]*holding[ \t]+up(?![\w-])", re.I | re.M)
# A marker: a line or clause that starts `Pick:`, `Hold:`, `Decision:`, `Coordinator pick` or `Coordinator hold` (after
# markdown lead characters), or the words `my pick`, `picked` or `the pick is`.
PICK_MARKER = re.compile(
    r"(?:^|[.!?;][ \t]+)[ \t>*_`#+\d.)-]*(?:(?:pick|hold|decision)[ \t*_`]*:|coordinator[ \t]+(?:pick|hold)(?![\w-]))"
    r"|(?<![\w-])(?:my[ \t]+pick|picked|the[ \t]+pick[ \t]+is)(?![\w-])(?![ \t]+(?:on|up)\b)", re.I | re.M)

NO_RULING = re.compile(r"\bno ruling found[ \t*_`]*:[ \t*_`]*\w", re.I)  # markdown may wrap the label and the text
PLAN_REF = re.compile(r"(?<![\w-])R\d{1,3}(?!\w)")
# One letter may follow the item number, with or without a space (`556a`, `556 a`), unless a word character or hyphen
# follows it (`3d-x` is no number).
ITEM_REF = re.compile(r"\bpage[ \t]+items?[ \t]+#?\d+(?:[ \t]?[a-z](?![\w-]))?(?!\w)", re.I)
RECORD_REF = re.compile(r"\b(?:decisions?|debts?|steps?)[ \t]+[`'\"]?\w+(?:-\w+)+", re.I)
PATH_REF = re.compile(r"(?<![\w/-])(?:decisions|debts)/[\w.-]*\w")
CITES = (PLAN_REF, ITEM_REF, RECORD_REF, PATH_REF, NO_RULING)


def states_pick(text, tool):
    return bool((PICK_MARKER if tool in MARKER_TOOLS else PICK_WORD).search(text))


def cites(text):
    return any(pattern.search(text) for pattern in CITES)


def is_coordinator(cwd):
    """True when the sender's own id is a Coordinator row of the roster on the checkout's roadmap ref. An unset or
    odd own id, a sender on no row, and a roster that cannot be read are no coordinator; the last prints one stderr
    line, because unknown is not clear."""
    import override
    own = override.remote_session_id()
    if not own:
        return False
    import own_session
    where = cwd if isinstance(cwd, str) and cwd else ""
    text = own_session.roster_record(where)
    if text is None:
        print("pick-cites-ruling check failed open: the roster of the roadmap ref could not be read", file=sys.stderr)
        return False
    return any(sid == own and role.casefold() == ROLE for role, _title, sid in own_session.roster_rows(text))


def pick_hit(call):
    """Refuse a coordinator's send that states a pick or hold and cites nothing. See the rule index."""
    uncited = [text for text in send_texts(call.payload) if states_pick(text, call.tool) and not cites(text)]
    if uncited and is_coordinator(call.cwd):
        refuse(call.tool, "deny", "pick-cites-ruling", REASON + " " + CITE,
               " ".join(uncited[0].split())[:MATCH_MAX])


def hit(call):
    if call.tool not in SHELL_TOOLS:
        pick_hit(call)


def shell_hit(call):
    pick_hit(call)


# INSTALL_ID = "uninstalled"
