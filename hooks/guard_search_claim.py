"""The guard's search-claim family: a Sheet check line in an outgoing message must rest on a search that ran.

guard.py is the only entry point, and it runs `hit(call)` for every judged call, in _FAMILY_MODULES order (decision
guard-split-by-family). Other files reach these names through `guard`.

Rule index:

  search-claim-matches-search
      deny. A send (SendMessage, mcp__ccd_session_mgmt__send_message, mcp__claude-code-remote__send_message) whose
      message holds a `Sheet check: <words> -> <result>` line (plain or bold label), when no search earlier in the
      session's transcript backs it. A line that says none is backed only by an item-search call whose last line is
      `0 hits` (bin/item-search). The judge is lint/search_claims.py, the one matcher shared with the Stop check
      (lint/report_guard.py search_claim_problem). A quoted, blockquoted or fenced line and a template line with
      <placeholders> are no claim. An unreadable transcript allows, with one stderr line. An override lifts it.
      (search-claim-matches-search)
  check-before-add
      deny. An Edit, MultiEdit or Write of a sheet file (`ledger/<repo>-open-work.md`) that adds a top-level bullet
      under its `## Open gripes` heading, unless the bullet states `Check: new`, `Check: fits <id>` or `Check: changes
      <id>` and an item-search ran earlier in this session whose printed stores line names that sheet and whose words
      share a root with the gripe's first line. The guard proves the search ran and a result is stated. It never judges
      whether the gripe is new. A nested bullet, a bullet under another heading or inside a fence, an edit of an old
      bullet and a file that is not a sheet pass. A transcript that
      cannot be read allows, with one stderr line, when every added bullet states a result. An override lifts it.
      (check-before-add)
  case-new-searched
      deny. A Bash `git commit` whose message holds a `Case: new: none covers <behaviour>` line (lint/check_red_run.py
      CASE_NEW), unless an item-search ran earlier in this session, or in an agent it spawned, whose printed stores line
      names a test folder (guard_paths.is_test_rel), or a folder (`lint`, `.`) whose printed hit lines name a test file
      (when the tool capped its hit lines, a folder whose tree holds one), and whose words share a root with
      <behaviour>. The guard proves a
      related suite search ran. It never judges whether the case is new. A message from `-F`, an editor or a script, a
      `Case: extended` line and a call with no transcript to read pass; the last prints one stderr line. An override lifts
      it. (decision test-practices, P12)

Cost: a send with no `Sheet check:` text stops at one regex and reads nothing. A send with the line reads the session
transcript once; the transcripts of agents the session spawned are listed and read only for a line that the session's own
searches leave unbacked. No process, file, log or timer.
An Edit, MultiEdit or Write whose path does not hold `open-work` stops at one test: no import, no read. A sheet edit whose
new text holds no line that starts `- ` stops before any read. Otherwise the guard reads the sheet once, and the session
transcript once when the edit adds a top-level gripe. No process, log or timer (decision check-before-add).
A Bash call whose text holds no `case: new` stops at one regex. Otherwise it parses the commit message with no git call, and
reads the session transcript once only when a `Case: new: none covers` line is there.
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
                       "names. Run the search first. A line that says none needs the tool: `bin/item-search <words>` "
                       "with the stores that name the open sheet, and its last line must read `0 hits in <stores> for "
                       "<words>`. A grep that found nothing backs no none, and a none stands against any hit the tool "
                       "printed. A line that names a found line is backed by a Grep or a shell grep whose pattern holds "
                       "each word, over the open sheet file itself, such as `git show <ref>:ledger/<repo>-open-work.md "
                       "| grep -n <words>`, or by a Grep or Read of that file. A search a lane ran and relayed does not "
                       "count: run it in this session. Then send the message again. Lines that rest on no search:")


BOX_REASON = ("This question box says none of the open sheet, the ledger, open work or the repo, or holds a Sheet check "
              "line, and that none rests on no item-search this session. Run `bin/item-search <words>` with the stores "
              "that name the open sheet. A `0 hits in <stores> for <words>` last line backs the none: then add the line "
              "`Sheet check: <words> -> none` under the Problem line. A grep that found nothing backs no none, and a "
              "none stands against any hit the tool printed. Lines that rest on no search:")


def _search_claims():
    """lint/search_claims.py alone. The guard runs with hooks/ alone on the path."""
    lint = os.path.join(shared_names.install_root(HERE), "lint")
    if lint not in sys.path:
        sys.path.append(lint)
    import search_claims
    return search_claims


def _lint_modules():
    """lint/search_claims.py, and lint/report_guard.py (the row reader of the Sheet check line, one home with the Stop
    check)."""
    search_claims = _search_claims()
    import report_guard
    return report_guard, search_claims


def unbacked_lines(text, transcript, box=False):
    """The Sheet check lines of `text` that no search in `transcript` backs, as (lines, why): `why` is a reason the
    transcript could not be judged ('' when it was). Reads the transcript once, and agent transcripts only for a line the
    session's own searches leave unbacked. `box`: `text` is a question box, so a none of the open sheet, the ledger, open
    work or the repo (report_guard.armed_none_sentences) that no Sheet check line saying none of the same words covers
    (search_claims.covers_sentence) is a line too: a Sheet check none clears the prose none of its own terms only."""
    report_guard, search_claims = _lint_modules()
    from _transcript import read_transcript
    rows = report_guard.search_claim_rows(text)
    claims = [c for c in (search_claims.sheet_check_claim(row) for row in rows) if c]
    armed = report_guard.armed_none_sentences(rows, labelled=True) if box else []
    bare = [s for s in armed if not any(search_claims.covers_sentence(c, s) for c in claims)]
    if not claims:
        return bare, ""
    if not transcript or not os.path.isfile(transcript):
        return bare, "the call has no session transcript to read"
    found = search_claims.searches(read_transcript(transcript))
    unbacked = [c for c in claims if not search_claims.backed(c, found)]
    if unbacked:
        found += search_claims.agent_searches(transcript)
        unbacked = [c for c in claims if not search_claims.backed(c, found)]
    return [c.line for c in unbacked] + bare, ""


def box_refusal(text, transcript):
    """The refusal text for a question box (call_judge reaches it after the form check, before the model), or ''. A box
    with no cue (a Sheet check line, or the word no or none) stops at one regex. An unreadable transcript allows, with one
    stderr line: unknown is not clear."""
    _, search_claims = _lint_modules()
    if not search_claims.CUE_RE.search(text):
        return ""
    try:
        lines, why = unbacked_lines(text, transcript, box=True)
    except Exception as error:
        lines, why = [], "%s: %s" % (type(error).__name__, " ".join(str(error).split())[:100])
    if why and not lines:
        print("search-claim check failed open: %s" % why, file=sys.stderr)
        return ""
    if not lines:
        return ""
    return BOX_REASON + "".join("\n- " + line for line in lines[:LISTED_MAX]) + "\n" + SEARCH_CLAIM_CITE


PRIOR_BOX_RULE = "prior-work-at-answer"
PRIOR_BOX_CITE = "(decision shared-savings-every-surface, slice S4: the question box reads the prior-work run before the owner is asked)"
PRIOR_BOX_REASON = ("This question box rests on no prior-work run this session over its words, so a pull request, a branch, a "
                    "commit or a ruling that already settles it was not looked for. Run `bin/item-search --prior-work <the "
                    "question's own words>`, read the hits, and ask again only if none settles it. The run must share two "
                    "roots with the box's words (its Goal, Problem, Based on and option text, less the form's labels) and "
                    "read every source. Missing:")


def prior_box_refusal(texts, transcript, session=""):
    """The refusal text when the session transcript holds no --prior-work run that backs one of the questions of a box, else ''.
    `texts` is the words of each question (a string is one question): each is checked alone, so a run that backs one question
    covers no other. The one reader is search_claims.prior_run_gap, the spawn guard's own, with the question's text as `named`,
    so a run that left a source unknown backs a question that names that source. Cost: one read of the transcript from its end
    per question, each stopping at the first run that backs (the agents' transcripts only when the session's own leave it
    unbacked). A missing or unreadable transcript allows, with one stderr line: unknown is not clear."""
    texts = [texts] if isinstance(texts, str) else list(texts)
    if not isinstance(transcript, str) or not os.path.isfile(transcript):
        print("prior-work box check skipped (unknown, not refused): no readable session transcript", file=sys.stderr)
        return ""
    try:
        search_claims = _search_claims()
        for text in texts:
            words = search_claims.without_form_labels(text)
            gap = search_claims.prior_gap_in_transcript(
                transcript, lambda runs: search_claims.prior_run_gap(runs, [words], text), session)
            if gap:
                return "%s %s. %s" % (PRIOR_BOX_REASON, gap, PRIOR_BOX_CITE)
    except Exception as error:
        print("prior-work box check failed open (unknown, not refused): %s: %s" % (type(error).__name__, " ".join(str(error).split())[:100]),
              file=sys.stderr)
    return ""


GRIPE_TOOLS = ("Edit", "MultiEdit", "Write")
GRIPE_CUE = "open-work"  # the cheap first test of a path: the sheet's file name holds it, so a file without it reads nothing
GRIPE_CITE = ("(decision check-before-add, a new gripe states its check and rests on an item-search of the sheet that "
              "ran this session)")
GRIPE_REASON = ("This edit adds a top-level gripe to the open sheet without the check that comes before it. Run "
                "`bin/item-search --in <the sheet being edited> <words of the gripe>`, read the hits, and add "
                "one of `Check: new`, `Check: fits <id>` or `Check: changes <id>` to the gripe's line. The search must "
                "run by this session or an agent it spawned: a grep does not count. The guard never judges whether the "
                "gripe is new. Then make the edit again. Missing:")


def _gripe_texts(call, full):
    """(before, after): the sheet as it is on disk and as the call leaves it, or None when the call cannot be read: an
    Edit or MultiEdit whose old string is not found is none, and a Write of a file that does not exist yet adds to an empty
    sheet. A call whose new text holds no line that starts `- ` adds no bullet, so it reads nothing."""
    data = call.tool_input
    if call.tool == "Write":
        text = data.get("content")
        if not isinstance(text, str):
            return None
        try:
            with open(full, encoding="utf-8") as handle:
                return handle.read(), text
        except FileNotFoundError:
            return "", text
        except (OSError, ValueError) as error:
            print("check-before-add check failed open: the sheet could not be read: %s" % type(error).__name__,
                  file=sys.stderr)  # unknown is not clear
            return None
    edits = data.get("edits") if isinstance(data.get("edits"), list) else [data]
    news = [e.get("new_string") for e in edits if isinstance(e, dict)]
    if not any(isinstance(n, str) and re.search(r"(?m)^- ", n) for n in news):
        return None
    import guard_paths  # a later family, read at call time: the one home of an edit's before and after text
    return guard_paths.write_result_texts(data, full)


def _searched(call, covered, label):
    """True when `covered(found)` holds over the item-searches of this session's transcript, False when it does not,
    None when the call has no transcript to read or the read failed (one stderr line for a failed read: unknown is
    not clear). The session's own searches are judged first; the agents it spawned are read only when they leave
    `covered` false."""
    try:
        if call.transcript and os.path.isfile(call.transcript):
            from _transcript import read_transcript
            search_claims = _search_claims()
            found = search_claims.searches(read_transcript(call.transcript))
            searched = covered(found)
            if not searched:
                searched = covered(found + search_claims.agent_searches(call.transcript))
            return searched
    except Exception as error:
        print("%s check failed open: %s: %s" % (label, type(error).__name__, " ".join(str(error).split())[:100]),
              file=sys.stderr)
    return None


def gripe_hit(call):
    """Refuse a sheet edit that adds a top-level gripe with no stated check, or with no item-search of that sheet run this
    session. See the rule index."""
    data = call.tool_input
    path = data.get("file_path") if isinstance(data, dict) else None
    if call.tool not in GRIPE_TOOLS or not isinstance(path, str) or GRIPE_CUE not in path.lower():
        return
    search_claims = _search_claims()
    full = os.path.expanduser(path)
    full = full if os.path.isabs(full) else os.path.join(call.cwd or "", full)
    if not search_claims.SHEET_FILE_RE.search(full.replace("\\", "/")):
        return
    texts = _gripe_texts(call, full)
    added = search_claims.added_gripes(*texts) if texts else []
    if not added:
        return
    missing = []
    if any(not search_claims.CHECK_MARK_RE.search(bullet) for bullet in added):
        missing.append("a gripe that states no `Check: new`, `Check: fits <id>` or `Check: changes <id>`")
    firsts = [bullet.splitlines()[0] for bullet in added]
    searched = _searched(call, lambda found: all(search_claims.covers_sheet_file(found, full, first) for first in firsts),
                         "check-before-add")
    if searched is False:
        missing.append("no item-search this session over %s whose words share a root with the gripe's first line"
                       % os.path.basename(full))
    elif searched is None and not missing:
        print("check-before-add check failed open: the call has no session transcript to read", file=sys.stderr)
    if missing:
        refuse(call.tool, "deny", "check-before-add",
               GRIPE_REASON + "".join("\n- " + line for line in missing) + "\n" + GRIPE_CITE,
               added[0].splitlines()[0][:120])


def hit(call):
    gripe_hit(call)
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


CASE_CUE = re.compile(r"case: new", re.I)  # the cheap first test of a command: no match, no parse and no transcript read
CASE_CITE = "(decision test-practices, P12: search the suite before a new case)"
CASE_REASON = ("This commit message says no case covers a behaviour, and no item-search of a test folder ran this session "
               "for it. Run `bin/item-search --in <test folder> <words of the behaviour>`, read the hits, and remold the "
               "case that covers it. Keep `Case: new` only when none does. The search must run by this session or an agent "
               "it spawned: a grep does not count. The guard never judges whether the case is new. Then make the commit "
               "again. Behaviour with no such search:")


def case_new_hit(call):
    """Refuse a `git commit` whose message holds a `Case: new: none covers <behaviour>` line (check_red_run.CASE_NEW, the one
    pattern) when no item-search over a test folder ran this session whose words share a root with <behaviour>. A message
    the guard cannot read (`-F`, an editor, a script, a substitution) and a call with no transcript to read let it through;
    the second prints one stderr line. See the rule index."""
    raw = getattr(call, "raw", None)
    if not raw or not CASE_CUE.search(raw):
        return
    import guard_merge  # an earlier family: the one reader of a commit's message
    try:
        pattern = guard_merge._red_run_module().CASE_NEW
    except ImportError:  # a copy of the hooks with no lint folder beside it
        return
    behaviours = []
    for message in guard_merge.commit_messages(call.stripped, raw):
        behaviours += [found.group(1) for found in map(pattern.match, message.splitlines()) if found]
    if not behaviours:
        return
    import guard_paths  # a later family, read at call time: the one home of what a test path is
    search_claims = _search_claims()
    root = search_claims._repo_of(call.cwd) if call.cwd and os.path.isabs(call.cwd) else None
    searched = _searched(call, lambda found: all(search_claims.covers_store(found, guard_paths.is_test_rel, b, True, root)
                                                 for b in behaviours), "case-new-searched")
    if searched is False:
        refuse(call.tool, "deny", "case-new-searched", CASE_REASON + "".join("\n- " + b for b in behaviours[:LISTED_MAX])
               + "\n" + CASE_CITE, behaviours[0][:120])
    elif searched is None:
        print("case-new-searched check failed open: the call has no session transcript to read", file=sys.stderr)


def shell_hit(call):
    case_new_hit(call)


# INSTALL_ID = "uninstalled"
