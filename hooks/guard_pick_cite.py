"""The guard's pick-cite family: a coordinator's pick or hold sent by message cites a ruling, or says `no ruling found:`.

guard.py is the only entry point, and it runs `hit(call)` for every judged call and `shell_hit(call)` for every shell
call, in _FAMILY_MODULES order (decision guard-split-by-family). Other files reach these names through `guard`.

Rule index:

  pick-cites-ruling
      deny. A send (SendMessage, mcp__ccd_session_mgmt__send_message, mcp__claude-code-remote__send_message, or a Bash or
      PowerShell `mail send`) from a coordinator whose text states a labeled pick and carries no cite and no
      `no ruling found: <words>` line. The text is read only through hooks/send_text.py `send_texts`, the one reader of what
      a call sends. Each pick carries its own cite, or the first cite after it that states no pick (reason lines may sit
      between); a cite before the first pick clears that pick. A cite between two picks clears only the pick before it. A
      `no ruling found:` line covers the whole message. A cite is a plan R-number after a lead word
      (`plan`, `ruling`, `per`, ...) or in brackets, `decision`, `debt` or `step` (a colon may follow) and a record id,
      `ruling own-<slug>`, a `decisions/<slug>` or `debts/<slug>` path, or `page item <number>` (a letter may follow). A
      bare `item <number>` is no cite. There is no model call: a cited
      pick passes unjudged. The sender is a coordinator when its own id is the id of a live
      coordinator lease of its checkout (own_session.lease_rows_read, decision lease). The own id is the cse_ env value,
      read as session_<x>, or the desktop app's CLAUDE_CODE_HOST_SESSION_ID, a local_<uuid> (own_session.local_session_id). A call an agent makes
      (the payload has an agent_id) shares its session's env and is no coordinator's pick, so it passes. A sender on no
      lease, an unset id, an unreadable lease ref and a cwd with no git pass; an unreadable lease ref prints one stderr line. An
      A coordinator's mail send whose body the reader cannot give (send_text.body_unreadable) passes with one stderr line,
      because unknown is not clear. An override lifts it. (decision pick-cites-ruling-before-send)

One statement test for every send tool (PICK_STATEMENT): only a labeled or first-person pick is judged. A bare noun, a
question and an unlabeled imperative state no pick (`No pick is needed.`, `What is your pick?`, `Pick the next item`).

Cost: every send goes through send_texts, which reads the text a message tool carries, or a mail send's body (a `--body-file`
is read from disk, up to send_text's limit), then a few regex passes over each sentence. A send that states no pick, or
cites one, stops there. Only a send with an uncited pick, or a mail send with no readable body, reads the lease refs: one local git
process, no fetch. No other process, file, log or timer beyond the refusal's own log line.
"""
import os
import re
import sys

from guard_core import refuse
from send_text import body_unreadable, send_texts

ROLE = "coordinator"
SHELL_TOOLS = ("Bash", "PowerShell")
CITE = "(decision pick-cites-ruling-before-send, a coordinator's pick cites a ruling before it is sent)"
REASON = ("A coordinator's pick names a past ruling to weigh, or says what it searched. Add the ruling it follows "
          "(a plan R-number such as `per R51`, `ruling own-<slug>`, `decision <slug>`, `step <slug>`, `debt <slug>`, a "
          "decision or debt record path or a page item number), or the line `no ruling found: <what was searched>`, "
          "and send it again.")
MATCH_MAX = 120  # most characters of the sent text the refusal logs # time-pinned-ok: only sets how much of the sent text the refusal log keeps, it changes what a person reads

# A statement of a pick, in one sentence: a label (`Pick:`, `Re-pick:`, `Hold:`, `Decision:`, or `Coordinator`, `Our` or
# `Recommended` before `pick` or `hold` and a colon), or a first-person form (`I pick`, `we picked`, `my pick is`, `our pick
# is`, `the pick is`). The label and `I pick` or `we pick` must start a sentence: `If we pick B` and `when I pick` are
# conditions, not picks. Only these are judged, so a noun (`The pick list is empty`), a number (`pick 9`) and an imperative with
# no label (`Pick the next item`) pass, and so does a bare `hold`. The phrasal verb `pick up` (`I picked it up`) and `the
# pick is up to` state no pick. A question is no statement either (states_pick). A pick in other words passes.
SENTENCE_START = r"(?:^|[.!?;][ \t]+)[ \t>*_`#+\d.)-]*"
PICK_STATEMENT = re.compile(
    SENTENCE_START + r"(?:(?:(?:re-?)?pick(?:ed)?|hold|decision)"
    r"|(?:coordinator|our|recommended)[ \t]+(?:pick|hold))[ \t*_`]*:"
    r"|" + SENTENCE_START + r"(?:i|we)[ \t]+(?:re-?)?pick(?:ed)?(?![ \t]+(?:it[ \t]+)?up\b)(?![\w-])"
    r"|(?<![\w-])(?:(?:my|our|recommended)[ \t]+pick[ \t*_`]*(?::|is\b)|the[ \t]+pick[ \t]+is(?![ \t]+up\b))(?![\w-])",
    re.I | re.M)

NO_RULING = re.compile(r"\bno ruling found[ \t*_`]*:[ \t*_`]*\w", re.I)  # markdown may wrap the label and the text
# A plan R-number is a cite only after a lead word, in brackets, at the start of a sentence, or before `point`: `route R2`
# names a route, not a ruling. No file lists the ruled R-numbers, so an id is checked by form only.
PLAN_REF = re.compile(
    r"(?:(?<![\w-])(?:^|[(\[])[ \t]*|(?<!\w)(?:plan|ruling|rulings|rule|per|see|under|by|cf)[ \t]+)R\d{1,3}(?!\w)"
    r"|(?<![\w-])R\d{1,3}[ \t]+points?\b", re.I)
# One letter may follow the item number, with or without a space (`556a`, `556 a`), unless a word character or hyphen
# follows it (`3d-x` is no number).
ITEM_REF = re.compile(r"\bpage[ \t]+items?[ \t]+#?\d+(?:[ \t]?[a-z](?![\w-]))?(?!\w)", re.I)
RECORD_REF = re.compile(r"\b(?:decisions?|debts?|steps?)[ \t]*:?[ \t]+[`'\"]?\w+(?:-\w+)+", re.I)
PATH_REF = re.compile(r"(?<![\w-])(?:decisions|debts)/[\w.-]*\w")  # `docs/decisions/<slug>.md` counts: `/` may precede
OWN_REF = re.compile(r"\brulings?[ \t]*:?[ \t]+[`'\"(]?own-\w+(?:-\w+)*", re.I)  # a ruling record's id
LABEL = re.compile(r"^[ \t>*_`#+\d.)-]*decision[ \t*_`]*:", re.I)  # the `Decision:` label is no cite of a decision
CITES = (PLAN_REF, ITEM_REF, RECORD_REF, PATH_REF, OWN_REF)
SENTENCE_END = re.compile(r"(?<=[.!?;])[ \t]+|\n+")


def states_pick(text):
    return not text.rstrip().endswith("?") and bool(PICK_STATEMENT.search(text))


def cites(text):
    text = LABEL.sub("", text, count=1)
    return any(pattern.search(text) for pattern in CITES)


def uncited_pick(text):
    """The first sentence of `text` that states a pick and carries no cite, or None. A pick is cleared by a cite in its own
    sentence, or by the first cite after it in a sentence that states no pick (reason lines may sit between). A cite
    before the first pick clears that pick. A cite between two picks clears only the pick before it, so `Pick: A. Pick: B,
    per R51.` and `Pick: A. Per R51. Pick: B.` both refuse. A `no ruling found:` line covers the whole message, being a
    statement about the search for all of it."""
    if NO_RULING.search(text):
        return None
    parts = [part for part in SENTENCE_END.split(text) if part.strip()]
    bad = []  # picks nothing has cleared yet, in order
    last_open = None  # the latest pick, while it is still uncleared
    early_cite = False  # a cite that came before any pick and has cleared nothing yet
    seen_pick = False
    for part in parts:
        cited = cites(part)
        if states_pick(part):
            seen_pick = True
            if cited or early_cite:
                last_open = None
            else:
                last_open = part
                bad.append(part)
            early_cite = False
        elif cited:
            if last_open is not None:
                bad.remove(last_open)
                last_open = None
            elif not seen_pick:
                early_cite = True
    return bad[0] if bad else None


def is_coordinator(cwd):
    """True when the sender's own id is the id of a live coordinator lease in the checkout (own_session.lease_rows_read,
    decision lease). The own id is the cse_ env value (read as session_<x>) or the desktop app's local_<uuid>
    (own_session.local_session_id). An unset or odd own id, a sender on no row, and a lease ref that cannot be read are no
    coordinator; the last prints one stderr line, because unknown is not clear."""
    import override
    import own_session
    own = {sid for sid in (override.remote_session_id(), own_session.local_session_id(os.environ)) if sid}
    if not own:
        return False
    rows = own_session.lease_rows_read(cwd if isinstance(cwd, str) and cwd else "")
    if rows is None:
        print("pick-cites-ruling check failed open: the lease refs of the checkout could not be read", file=sys.stderr)
        return False
    return any(sid in own and role.casefold() == ROLE for role, _title, sid in rows)


def pick_hit(call):
    """Refuse a coordinator's send that states a pick or hold and cites nothing. See the rule index."""
    texts = send_texts(call.payload)
    if isinstance(call.payload, dict) and call.payload.get("agent_id"):
        return
    if not texts and body_unreadable(call.payload) and is_coordinator(call.cwd):
        print("pick-cites-ruling check failed open: a mail send body could not be read, so its pick was not judged", file=sys.stderr)
        return
    uncited = [part for part in (uncited_pick(text) for text in texts) if part]
    if not uncited:
        return
    if is_coordinator(call.cwd):
        refuse(call.tool, "deny", "pick-cites-ruling", REASON + " " + CITE, " ".join(uncited[0].split())[:MATCH_MAX])


def hit(call):
    if call.tool not in SHELL_TOOLS:
        pick_hit(call)


def shell_hit(call):
    pick_hit(call)


# INSTALL_ID = "uninstalled"
