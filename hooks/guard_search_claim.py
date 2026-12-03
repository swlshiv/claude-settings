"""The guard's search-claim family: a Sheet check line in an outgoing message must rest on a search that ran.

guard.py is the only entry point, and it runs `hit(call)` for every judged call, in _FAMILY_MODULES order (decision
guard-split-by-family). Other files reach these names through `guard`.

Rule index:

  search-claim-matches-search
      deny. A send (SendMessage, mcp__ccd_session_mgmt__send_message, mcp__claude-code-remote__send_message) whose
      message holds a `Sheet check: <words> -> <result>` line (plain or bold label), when no search earlier in the
      session's transcript backs it. The judge is lint/search_claims.py, the one matcher shared with the Stop check
      (lint/report_guard.py search_claim_problem). A quoted, blockquoted or fenced line and a template line with
      <placeholders> are no claim. An unreadable transcript allows, with one stderr line. An override lifts it.
      (search-claim-matches-search)

Cost: a send with no `Sheet check:` text stops at one regex and reads nothing. A send with the line reads the session
transcript once; the transcripts of agents the session spawned are listed and read only for a line that the session's own
searches leave unbacked. No process, file, log or timer.
"""
import os
import re
import sys

import shared_names
from answered_claims import TEXT_FIELDS
from guard_core import refuse

HERE = os.path.dirname(os.path.abspath(__file__))
RULE = "search-claim-matches-search"
# The sends the rule judges: the answered-claim guard's text fields, less create_session (a start is no send).
SEND_FIELDS = {tool: field for tool, field in TEXT_FIELDS.items() if not tool.endswith("__create_session")}
SHEET_CUE = re.compile(r"sheet check", re.I)  # the cheap first test: no match, no transcript read
LISTED_MAX = 5  # most lines one refusal lists
SEARCH_CLAIM_CITE = "(decision search-claim-matches-search, a Sheet check line must rest on a search that ran)"
SEARCH_CLAIM_REASON = ("This message holds a Sheet check line that rests on no search this session over the place it "
                       "names. Run the search first: a Grep or a shell grep whose pattern holds each word of the "
                       "line's terms, over the open sheet file itself, such as `git show <ref>:ledger/<repo>-open-work.md "
                       "| grep -n <words>`, a `git grep` with that file as its pathspec, or a Grep or Read of that file. "
                       "A grep that exits 1 found nothing, which backs a none. A search a lane ran and relayed does not "
                       "count: run it in this session. Then send the message again. Lines that rest on no search:")


def unbacked_lines(text, transcript):
    """The Sheet check lines of `text` that no search in `transcript` backs, as (lines, why): `why` is a reason the
    transcript could not be judged ('' when it was). Reads the transcript once, and agent transcripts only for a line the
    session's own searches leave unbacked."""
    lint = os.path.join(shared_names.install_root(HERE), "lint")
    if lint not in sys.path:
        sys.path.append(lint)  # the guard runs with hooks/ alone on the path
    import report_guard  # lint/report_guard.py: the row reader of the Sheet check line, one home with the Stop check
    import search_claims  # lint/search_claims.py: the one matcher
    from _transcript import read_transcript
    claims = [c for c in (search_claims.sheet_check_claim(row) for row in report_guard.search_claim_rows(text)) if c]
    if not claims:
        return [], ""
    if not transcript or not os.path.isfile(transcript):
        return [], "the call has no session transcript to read"
    found = search_claims.searches(read_transcript(transcript))
    unbacked = [c for c in claims if not search_claims.backed(c, found)]
    if unbacked:
        found += search_claims.agent_searches(transcript)
        unbacked = [c for c in claims if not search_claims.backed(c, found)]
    return [c.line for c in unbacked], ""


def hit(call):
    field = SEND_FIELDS.get(call.tool)
    text = call.tool_input.get(field) if field and isinstance(call.tool_input, dict) else None
    if not isinstance(text, str) or not SHEET_CUE.search(text):
        return
    try:
        lines, why = unbacked_lines(text, call.transcript)
    except Exception as error:
        lines, why = [], "%s: %s" % (type(error).__name__, " ".join(str(error).split())[:100])
    if why:
        print("search-claim check failed open: %s" % why, file=sys.stderr)  # unknown is not clear
        return
    if lines:
        refuse(call.tool, "deny", "search-claim-matches-search",
               SEARCH_CLAIM_REASON + "".join("\n- " + line for line in lines[:LISTED_MAX]) + "\n" + SEARCH_CLAIM_CITE,
               lines[0][:120])


# INSTALL_ID = "uninstalled"
