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
  refuter-line-unread
      deny. A Bash `git commit` whose staged change adds a `Refuter: <role> <model>, <date>, <verdict> (run <agent id>)`
      line (plain or bold; lint/check_plan_refuter.py refuter_lines, run_id and date_and_verdict, the one reader of that
      form) to a plan directly in the plans home, unless the run it names rests the line: that agent id is a refuter run of
      this session that finished with a date in US Central time (hooks/local_time.py central_parts) of <date> and a report
      whose verdict word (report_verdict) is <verdict>. Nothing else picks the run: no plan name, no newest run. A line with no
      run id is refused, and so is one run id that another plan in the commit, or in HEAD's plans home (one `git grep -F` of `(run <id>`; a plan the
      change moves is no second plan), already names. The refusal prints, newest first, the line each finished refuter run
      of the session gives (at most LISTED_MAX, and how many there are), with the first words of that run's brief under it. A
      run whose every finish gives no verdict word backs a line that names it with the date of a finish and any verdict word, and
      prints no line, only its id, brief and finish dates.
      A run counts when its Agent result is not a background launch, or when its task-notification
      says completed, keyed by the notice's task id (the agent id), so a resumed refuter finishes again; the session
      transcript is the parent's when an agent commits. A line that any parent of the commit holds (HEAD, MERGE_HEAD,
      CHERRY_PICK_HEAD), in the form a rewrap leaves it (the text through its verdict word, whitespace collapsed, a verdict
      wrapped onto the next line joined back), a plan moved with its line (git's rename detection, or a plan the commit
      deletes that held it), a commit that adds no such line and a call with no `commit` word pass. A missing or unreadable
      transcript and a failed read of the layout, a staged or disk plan (a plan the commit deletes aside) or the grep pass, with
      one stderr line; a failed read of a parent's plan, a rename or MERGE_HEAD prints nothing and holds no claim (it can refuse an honest line, never pass an unbacked one). An override lifts it. (decision plan-needs-refuter)

Cost: a send with no `Sheet check:` text stops at one regex and reads nothing. A send with the line reads the session
transcript once; the transcripts of agents the session spawned are listed and read only for a line that the session's own
searches leave unbacked. No process, file, log or timer.
An Edit, MultiEdit or Write whose path does not hold `open-work` stops at one test: no import, no read. A sheet edit whose
new text holds no line that starts `- ` stops before any read. Otherwise the guard reads the sheet once, and the session
transcript once when the edit adds a top-level gripe. No process, log or timer (decision check-before-add).
A Bash call whose text holds no `case: new` stops at one regex. Otherwise it parses the commit message with no git call, and
reads the session transcript once only when a `Case: new: none covers` line is there.
A Bash call whose text holds no word `commit` stops at one regex. A commit costs one checkout read and one numstat of the
red-run read (`guard_merge.commit_plan_changes`), and one layout read per checkout when it adds lines anywhere. It reads
a plan only when the commit adds lines to one in the plans home: one `git show` per such plan, one more for its parent
version, one rename read when the plan is new, and one `git show` for each of MERGE_HEAD and CHERRY_PICK_HEAD that the
checkout holds (one `git rev-parse` per checkout finds them). It reads the session transcript once, and only when a plan
adds a Refuter line. No file, log or timer.
"""
import os
import re
import sys
from datetime import datetime, timezone

import cut_list  # the one home of a cut list's total line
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
    return BOX_REASON + cut_list.bulleted(lines, LISTED_MAX) + "\n" + SEARCH_CLAIM_CITE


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
               SEARCH_CLAIM_REASON + cut_list.bulleted(lines, LISTED_MAX) + "\n" + SEARCH_CLAIM_CITE,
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
        refuse(call.tool, "deny", "case-new-searched", CASE_REASON + cut_list.bulleted(behaviours, LISTED_MAX)
               + "\n" + CASE_CITE, behaviours[0][:120])
    elif searched is None:
        print("case-new-searched check failed open: the call has no session transcript to read", file=sys.stderr)


REFUTER_CUE = re.compile(r"\bcommit\b")  # the cheap first test of a command: no match, no git read
REFUTER_CITE = "(decision plan-needs-refuter, a Refuter line in a plan rests on a refuter run that finished this session)"
REFUTER_REASON = ("This commit adds a Refuter line to a plan, and a line does not rest on a refuter run that finished in this "
                  "session. A line ends `(run <agent id>)`, the id of the refuter run that vetted the plan, and gives that run's "
                  "finish date in US Central time and the verdict word its report gives. Only the run named decides. A "
                  "refuter an agent ran counts only in the session that spawned it. Lines:")
REFUTER_NO_RUN = "To fix: spawn a refuter on the plan, then write its line as the form says, then commit again."
REFUTER_SILENT = ("A finished run whose report gives no verdict word to read, at any of its finishes, backs a line that names it by "
                  "`(run <agent id>)`, with the date of a finish and any verdict word. Those runs, newest first")
REFUTER_COPY = "To fix: copy the line of the run that vetted this plan, then commit again. Finished runs, newest first:"
# The words a refuter's report gives its verdict in: agents/refuter.md, "Give one verdict". A report may say more
# (`STANDS WITH CHANGES (revise)`); only these count.
VERDICT_WORD = re.compile(r"\b(holds|revise|refuted)\b", re.I)
VERDICT_LABEL = re.compile(r"[\W\d_]*verdict\b", re.I)  # a line that starts with `Verdict`, past marks and a list marker
# The notices the harness puts ahead of a report that relays text others wrote, raw or with `<` escaped: not the report's own words.
REPORT_NOTICE = re.compile(r"\s*(?:\[harness:|(?:<|&lt;)artifact-content-authored-by-others|"
                           r"This agent read Artifact content written by people other than you)", re.I)
HEADING = re.compile(r"\s{0,3}#{1,6}\s")  # a Markdown heading line: a section of a report or a plan starts here
LIST_ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")
BRIEF_WORDS = 12  # how many words of a run's brief a refusal prints beside its line
NOTICE_RESULT = re.compile(r"<result>(.*)</result>", re.S)


def _plan_refuter():
    """lint/check_plan_refuter.py, the one home of the Refuter line's form and of the plans home test."""
    _search_claims()  # puts lint/ on the path
    import check_plan_refuter
    return check_plan_refuter


def report_verdict(text):
    """The verdict word of a refuter's report, lower-cased. The report opens with its verdict (agents/refuter.md, "Report once.
    Start with the verdict."), so only its opening is read, past the harness notices (REPORT_NOTICE). A line that starts with
    `Verdict` (past marks and a list marker) in the report before its first heading that is no such label gives the word (holds,
    revise, refuted) on that line or the next non-blank one, and none when those hold none. With no such line, the opening is the
    report's first paragraph, up to its first blank line, and the first word in it counts. '' for a report with none."""
    lines = [line for line in text.splitlines() if not REPORT_NOTICE.match(line)]
    section = []
    for line in lines:
        if HEADING.match(line) and not VERDICT_LABEL.match(line):
            break
        section.append(line)
    rows = [line for line in section if line.strip()]
    label = next((at for at, row in enumerate(rows) if VERDICT_LABEL.match(row)), None)
    if label is None:
        paragraph, started = [], False
        for line in lines:
            if line.strip():
                started = True
                paragraph.append(line)
            elif started:
                break
        rows = paragraph
    found = VERDICT_WORD.search("\n".join(rows if label is None else rows[label:label + 2]))
    return found.group(1).casefold() if found else ""


def brief_text(given):
    """A spawn's whole prompt (its description when it has no prompt), '' when it has neither."""
    text = given.get("prompt") if isinstance(given.get("prompt"), str) and given["prompt"].strip() else given.get("description")
    return text if isinstance(text, str) else ""


def brief_words(text):
    """The first BRIEF_WORDS words of a brief, so a refusal shows which subject each refuter run was given."""
    words = text.split()
    return " ".join(words[:BRIEF_WORDS]) + (" ..." if len(words) > BRIEF_WORDS else "")


def finished_refuter_runs(records):
    """[(finish epoch, verdict word, agent id, model word, brief)], newest first, one per finish of a refuter run in `records`. A run
    is an Agent or Task call whose subagent_type is the role (guard_core.REFUTER_ROLE), named by the agent id its result
    carries. It finishes at its tool result, unless that result is a background launch (isAsync); a background run finishes at
    its task-notification that says completed, whose result text is the report. A notice belongs to a refuter by its task id,
    the agent id (the key pace_numbers agent_events uses), or by the spawn's tool-use id; a refuter resumed by a message
    finishes again under the same task id. One notice logged in several records counts once, at its earliest copy.
    (agent_events is not called: it drops a stop's status and report.) The model word is the launch result's resolvedModel
    family, or `<model>` when the transcript holds none. The brief is the spawn's whole prompt; a refusal cuts it with brief_words."""
    _search_claims()
    import pace_numbers
    import _transcript
    from guard_core import REFUTER_ROLE
    spawns = {use["id"]: use["input"] for rec in records for use in _transcript.tool_uses(rec)
              if use.get("name") in pace_numbers.SPAWN_TOOLS and isinstance(use.get("id"), str)
              and isinstance(use.get("input"), dict) and isinstance(use["input"].get("subagent_type"), str)
              and use["input"]["subagent_type"].casefold() == REFUTER_ROLE.casefold()}
    agent_of = pace_numbers.launches(records)[1]
    agents = {agent_of[use_id] for use_id in spawns if use_id in agent_of}
    briefs = {agent_of[use_id]: brief_text(given) for use_id, given in spawns.items() if use_id in agent_of}
    runs, notices, models = [], {}, {}
    for rec in records:
        when = pace_numbers.record_time(rec)
        if when is None:
            continue
        result = rec.get("toolUseResult")
        launched = isinstance(result, dict) and (result.get("isAsync") is True or result.get("status") not in (None, "completed"))
        family = re.match(r"(?:claude-)?([a-z]+)", result.get("resolvedModel") or "") if isinstance(result, dict) else None
        if family and isinstance(result.get("agentId"), str):
            models[result["agentId"]] = family.group(1)
        for block in _transcript.tool_results(rec):
            agent = agent_of.get(block.get("tool_use_id"))
            if block.get("tool_use_id") in spawns and agent and block.get("is_error") is not True and not launched:
                runs.append((when, report_verdict(_transcript.result_text(block)), agent))
        for text in pace_numbers.notice_texts(rec):
            task, use, status, report = (pace_numbers.TASK_ID.search(text), _transcript.TOOL_USE_ID.search(text),
                                         pace_numbers.STATUS.search(text), NOTICE_RESULT.search(text))
            agent = task.group(1) if task and task.group(1) in agents else agent_of.get(use.group(1)) if use and use.group(1) in spawns else None
            if agent and status and status.group(1) == "completed" and report:
                key = (agent, report.group(1))
                notices[key] = min(when, notices.get(key, when))
    runs += [(when, report_verdict(report), agent) for (agent, report), when in notices.items()]
    return sorted(((when, verdict, agent, models.get(agent, "<model>"), briefs.get(agent, "")) for when, verdict, agent in runs),
                  reverse=True)


def central_day(epoch):
    """The US Central calendar day (YYYY-MM-DD) of an epoch: hooks/local_time.py central_parts, the one home of the rule."""
    import local_time
    return local_time.central_parts(datetime.fromtimestamp(epoch, timezone.utc))[0].strftime("%Y-%m-%d")


def _git_run(top, *args):
    """The finished process of one git read in `top`, or None when git did not run."""
    import guard_merge
    return guard_merge._git(top, *args)


def _git_text(top, *args):
    """The text of one git read in `top`, or None when it failed (a missing blob included)."""
    done = _git_run(top, *args)
    return done.stdout if done is not None and done.returncode == 0 else None


def _moved_from(top, ref, path):
    """The paths whose parent version `path` may carry its lines from: the path the change read at `ref` renames it from
    (git's rename detection), and each .md file the change deletes (a plan moved and rewritten past that detection)."""
    names = _git_text(top, "-c", "core.quotepath=off", "diff", "--no-ext-diff", "-M", "--name-status", "-z", ref)
    parts = (names or "").split("\0")
    found, at = [], 0
    while at < len(parts) and parts[at]:
        width = 3 if parts[at][:1] in "RC" else 2
        if width == 3 and at + 2 < len(parts) and parts[at + 2] == path:
            found.append(parts[at + 1])
        elif parts[at][:1] == "D" and at + 1 < len(parts) and parts[at + 1].endswith(".md"):
            found.append(parts[at + 1])
        at += width
    return found


PENDING_PARENTS = ("MERGE_HEAD", "CHERRY_PICK_HEAD")  # the other side of a merge or cherry-pick that a `git commit` closes


def _other_parents(top, cache):
    """The names in PENDING_PARENTS that `top` holds now, one `git rev-parse` per checkout, kept in `cache`."""
    if top not in cache:
        paths = _git_text(top, "rev-parse", *[arg for name in PENDING_PARENTS for arg in ("--git-path", name)])
        cache[top] = [name for name, found in zip(PENDING_PARENTS, (paths or "").splitlines())
                      if os.path.isfile(os.path.join(top, found))]
    return cache[top]


def refuter_claims(plan, text):
    """[(claim, whole)] for the Refuter lines of `text` (plan.refuter_lines, the one reader of the form). `whole` is the line
    with the lines after it joined on until it holds a date, a verdict and a run id, since a rewrap may carry them onto the next
    lines. A wrapped line runs to the next blank line, list item, heading or Refuter line, and no further. The claim is `whole` through its verdict word, whitespace collapsed, so text after the verdict
    is no part of it. A line with no `, <date>, <verdict>` stays whole."""
    rows, found, at = text.splitlines(), [], 0
    for line in plan.refuter_lines(text):
        at = rows.index(line, at)
        joined = " ".join(line.split())
        for more in rows[at + 1:]:
            if ((plan.date_and_verdict(joined) and plan.run_id(joined)) or not more.strip() or LIST_ITEM.match(more)
                    or HEADING.match(more) or plan.REFUTER.match(more)):
                break
            joined += " " + " ".join(more.split())
        label = plan.REFUTER.match(joined)
        fields = plan.FIELDS.search(label.group(1))
        found.append((joined[:label.start(1) + fields.end()] if fields else joined, joined))
        at += 1
    return found


def added_refuter_lines(top, ref, path, plan, others):
    """The Refuter lines (the `whole` of `refuter_claims`) the commit adds to `path`: those of its new text (the index for a
    plain commit, else the file on disk) whose claim no parent holds. The parents are HEAD (or, for a plan new here, the plans it was moved from) and the other
    side of a merge or cherry-pick the commit closes. `others` is the per-call cache of `_other_parents`."""
    if ref == "--cached":
        new = _git_text(top, "show", ":" + path)
        if new is None:
            raise OSError("cannot read the staged plan %s" % path)
    else:
        try:
            with open(os.path.join(top, path), encoding="utf-8", errors="replace") as handle:
                new = handle.read()
        except FileNotFoundError:
            return []  # a plan the commit deletes adds no line; any other read error reaches the caller's one stderr line
        except OSError as error:
            # Opening a folder (or a link to one) raises IsADirectoryError on POSIX but PermissionError on Windows: name the cause
            # the same on both, so the stderr line does not depend on the platform.
            if os.path.isdir(os.path.join(top, path)):
                raise IsADirectoryError("the plan is a folder, not a file: %s" % path) from error
            raise
    found = refuter_claims(plan, new)
    if not found:
        return []
    texts = [_git_text(top, "show", "HEAD:" + path)]
    if texts[0] is None:
        texts = [_git_text(top, "show", "HEAD:" + old) for old in _moved_from(top, ref, path)]
    texts += [_git_text(top, "show", name + ":" + path) for name in _other_parents(top, others)]
    held = {claim for text in texts for claim, _ in refuter_claims(plan, text or "")}
    return [whole for claim, whole in found if claim not in held]


def other_plan_with_run(top, ref, path, plan, agent):
    """The plan other than `path` that HEAD's plans home already gives the run id `agent` on a Refuter line, or None. One
    `git grep -F`; the plans the change moves `path` from (`_moved_from`) are the same plan, no second one. Raises OSError when
    the grep fails (exit 1 is no match)."""
    done = _git_run(top, "grep", "-n", "-F", "-e", "(run " + agent, "HEAD", "--", plan.layout.path(top, "plans"))
    if done is None or done.returncode not in (0, 1):
        raise OSError("cannot grep HEAD for the run id")
    prefix = len("HEAD:")
    found = set()
    for row in done.stdout.splitlines():
        name, _, rest = row[prefix:].partition(":")
        text = rest.partition(":")[2]
        if plan.REFUTER.match(text) and plan.run_id(text) == agent and plan.in_plans_home(name, plan.layout.path(top, "plans")):
            found.add(name)
    found -= {path, *_moved_from(top, ref, path)} if found else set()
    return min(found) if found else None


def refuter_line_hit(call):
    """Refuse a `git commit` that adds a Refuter line to a plan when the line does not name a finished refuter run of the
    session whose date (US Central) and verdict it gives, or names a run that another plan in the commit, or in HEAD, names.
    See the rule index."""
    raw = getattr(call, "raw", None)
    if not raw or not REFUTER_CUE.search(raw):
        return
    try:
        import guard_merge
        plan = _plan_refuter()
        homes, others = {}, {}

        def in_home(top, rel):
            if top not in homes:
                homes[top] = plan.layout.path(top, "plans")
            return plan.in_plans_home(rel, homes[top])

        added = [(path, line, top, ref) for top, ref, paths in guard_merge.commit_plan_changes(call.stripped, call.cwd, in_home)
                 for path in paths for line in added_refuter_lines(top, ref, path, plan, others)]
        if not added:
            return
        if not call.transcript or not os.path.isfile(call.transcript):
            print("refuter-line-unread check failed open: the call has no session transcript to read", file=sys.stderr)
            return
        from _transcript import read_transcript
        runs = [(central_day(when), verdict, agent, model, brief) for when, verdict, agent, model, brief
                in finished_refuter_runs(read_transcript(call.transcript))]
        plans_of = {}
        for path, line, _, _ in added:
            plans_of.setdefault(plan.run_id(line), set()).add(path)
        unbacked = []
        for path, line, top, ref in added:
            agent, said = plan.run_id(line), plan.date_and_verdict(line)
            gives = [(day, verdict) for day, verdict, who, _, _ in runs if who == agent]
            # A run whose every finish gives no verdict word backs any verdict word on the date of a finish.
            backs = said is not None and (said in gives or not any(verdict for _, verdict in gives)
                                          and said[0] in {day for day, _ in gives})
            if agent is None:
                cause = "it names no run"
            elif not gives:
                cause = "run %s is no finished refuter run of this session" % agent
            elif not backs:
                cause = "run %s gives %s" % (agent, "; ".join(", ".join(filter(None, pair)) for pair in gives))
            elif len(plans_of[agent]) > 1:
                cause = "run %s is named by %s as well" % (agent, ", ".join(sorted(plans_of[agent] - {path})))
            else:
                held = other_plan_with_run(top, ref, path, plan, agent)
                if held is None:
                    continue
                cause = "run %s is already named by %s" % (agent, held)
            unbacked.append((path, line, cause))
    except Exception as error:
        print("refuter-line-unread check failed open: %s: %s" % (type(error).__name__, " ".join(str(error).split())[:100]),
              file=sys.stderr)
        return
    if unbacked:
        refuse(call.tool, "deny", "refuter-line-unread",
               REFUTER_REASON + cut_list.bulleted(["%s: %s: %s" % (path, line.strip(), cause) for path, line, cause in unbacked], LISTED_MAX)
               + "\n" + refuter_remedy(runs) + "\n" + REFUTER_CITE, unbacked[0][1].strip()[:120])


def refuter_remedy(runs):
    """The refusal's remedy for `runs` (the finished refuter runs, newest first): the line of each run whose report gives a
    verdict word, with the first words of its brief under it, at most LISTED_MAX of them and how many there are; the runs whose
    report gives none, which back a line that names them with any verdict word; or, with no finished run, to spawn one."""
    lines = {}
    for day, verdict, agent, model, brief in runs:
        if verdict:
            lines.setdefault("Refuter: refuter %s, %s, %s (run %s)" % (model, day, verdict, agent), brief_words(brief))
    silent = {agent: (brief_words(brief), sorted({d for d, _, who, _, _ in runs if who == agent}))
              for _, verdict, agent, _, brief in runs if not any(v for _, v, who, _, _ in runs if who == agent)}
    if not runs:
        return REFUTER_NO_RUN
    rows = list(lines.items())
    text = ""
    if rows:
        text = REFUTER_COPY + cut_list.bulleted(["%s\n    brief: %s" % (line, brief or "none") for line, brief in rows], LISTED_MAX)
    if silent:
        text += ("\n" if text else "To fix: ") + REFUTER_SILENT + ":" + cut_list.bulleted(
            ["run %s\n    brief: %s\n    finished: %s" % (agent, brief or "none", ", ".join(days))
             for agent, (brief, days) in silent.items()], LISTED_MAX)
    return text


CONSULT_RULE = "consult-before-ask"
CONSULT_CITE = "(decision plan-refuter, a question with options reaches the owner after a refuter run or a send to the consultant read it)"
CONSULT_FACT = ("holds no finished refuter run that read it and passed it, cited or holding every option, and no delivered "
                "send to the consultant")
CONSULT_REMEDY = ("Spawn a refuter, or send to the consultant, with the question, its options and your lean, word for word. "
                  "Read the report, cite the refuter's agent id on a `Refuter: <agent id>` line inside the Based on or Problem "
                  "line, then ask again. The run is one this session spawned, and its report opens with its verdict word. On `revise` or `refuted`, fix the question and "
                  "spawn a new refuter on the fixed one. On `refuted`, run another round or cut the option. Only a `revise` may "
                  "be disputed, as `Refuter objects: <objection>` inside a labelled line. A question that only the owner can "
                  "answer says so with `Owner-only: meaning` or `Owner-only: test` (a test only he can run); a grant is no "
                  "reason.")
# The Stop refusal's facts. CONSULT_REMEDY holds orders, so only the question box refusal (consult_refusal) carries it
# (decision guard-remedy-not-to-owner: a Stop refusal states facts only).
CONSULT_STOP_FACTS = ("A run counts when its brief holds the question's Problem sentence and every option label. The newest "
                      "such run decides: it backs the question when its report opens with `holds`, or with `revise` when the "
                      "question holds a `Refuter objects:` line. A report with `refuted` or no verdict word backs nothing. A question that declares `Owner-only: meaning` or `Owner-only: test` is exempt; "
                      "a grant is no reason.")


def consultant_sent(records, where):
    """True when `records` hold a delivered send, by the session itself, to the consultant's lease id in the checkout `where`
    (own_session.lease_send_id, `_transcript.send_targets`, `_transcript.delivered_tool_use_ids`), or a mail to that id or
    to the repo's consultant role address (mail.role_addrs) that a `mail status` result shows taken
    (`_transcript.mail_sends`, `mail_taken_ids`). Cost: one local `git for-each-ref`, no network, and with a taken mail one
    read of the git config; the records are held already."""
    import own_session
    import _transcript
    sid = own_session.lease_send_id(where, "consultant")
    delivered = _transcript.delivered_tool_use_ids(records) if sid else set()
    if any(use.get("id") in delivered and sid in _transcript.send_targets(use)
           for rec in records if not rec.get("isSidechain") for use in _transcript.tool_uses(rec)):
        return True
    taken = _transcript.mail_taken_ids(records)
    if not taken:
        return False
    import mail
    roles = {addr for addr in mail.role_addrs(where) if addr.endswith("/consultant")}
    return any(mid in taken and (addr in roles or sid in _transcript.mail_targets(addr))
               for sends in _transcript.mail_sends(records).values() for mid, addr in sends)


def consult_gap(records, questions, where=""):
    """The first line of each question of `questions` that no consult backs: [] when each is backed. A question is (text,
    option labels). Any one of these backs it: a line `Owner-only: <reason>` with a listed reason
    (question_form.CONSULT_EXEMPT_REASONS); a finished refuter run of the session (finished_refuter_runs: a background run
    counts once it finished) whose whole brief holds every option label, compared folded; for a question with no label, a
    `Refuter: <agent id>` that names the run. The newest such run decides, and only a `holds` (or a disputed `revise`)
    backs: a report that opens with no verdict word backs nothing. A run counts only when its brief holds the question's Problem sentence (question_form.read_by), its last finish gives no `refuted` (a weak or missing
    option, which no line lifts), and no `revise` unless the question states the objection on a `Refuter objects:` line. A
    delivered send or a taken mail to the
    consultant, which backs every question. Cost: `records` are held; the one local git read of the consultant lease starts only when
    a refuter run leaves a question unbacked, and once for the call."""
    _search_claims()
    import question_form
    unbacked = [(text, labels) for text, labels in questions if not question_form.owner_only_reason(text)]
    if not unbacked:
        return []
    runs = finished_refuter_runs(records)
    latest = {}  # one row per run, its last finish: `runs` is newest first
    for _, verdict, agent, _, brief in runs:
        latest.setdefault(agent, (verdict, brief))

    def backs(text, labels):
        """The newest run that read this card decides it, so an older `holds` cannot outvote a later `refuted`."""
        for agent, (verdict, brief) in latest.items():  # newest first
            if not question_form.read_by(brief, text):
                continue
            if labels:  # a cite does not excuse an option the run never read
                if not all(question_form.folded_in(brief, label) for label in labels):
                    continue
            elif agent not in question_form.refuter_cites(text):
                continue
            return verdict == "holds" or (verdict == "revise" and bool(question_form.OBJECTION_LINE.search(text)))
        return False

    unbacked = [(text, labels) for text, labels in unbacked if not backs(text, labels)]
    if unbacked and where and consultant_sent(records, where):
        return []
    return [" ".join(text.split())[:100] for text, _ in unbacked]


def consult_refusal(questions, transcript, where=""):
    """The box's refusal text when the session transcript leaves a question of `questions` without a consult, else ''.
    `questions` is [(text, option labels)] (question_form.consult_units). One read of the whole transcript. A missing or
    unreadable transcript allows, with one stderr line: unknown is not clear."""
    if not questions:
        return ""
    if not isinstance(transcript, str) or not os.path.isfile(transcript):
        print("%s check skipped (unknown, not refused): no readable session transcript" % CONSULT_RULE, file=sys.stderr)
        return ""
    try:
        from _transcript import read_transcript
        gap = consult_gap(read_transcript(transcript), questions, where)
    except Exception as error:
        print("%s check failed open (unknown, not refused): %s: %s" % (CONSULT_RULE, type(error).__name__,
                                                                       " ".join(str(error).split())[:100]), file=sys.stderr)
        return ""
    if not gap:
        return ""
    return "This question %s. %s Without a consult: %s %s" % (CONSULT_FACT, CONSULT_REMEDY, cut_list.bulleted(gap, LISTED_MAX),
                                                           CONSULT_CITE)


def shell_hit(call):
    case_new_hit(call)
    refuter_line_hit(call)


# INSTALL_ID = "uninstalled"
