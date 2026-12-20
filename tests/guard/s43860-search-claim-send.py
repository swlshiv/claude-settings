# section 43860
FAMILY = "search-claim-matches-search"
# The send side of the search-claim guard. A `Sheet check:` line in an outgoing message is judged when the message is
# sent. It must rest on a search that ran earlier in this session and covers the open sheet: the same matcher as the
# Stop side (lint/search_claims.py). A quoted or blockquoted line, and a template line with <...> placeholders, is no
# claim. A send with no Sheet check line reads no transcript.
#
# Each DENY row is a send the guard must refuse on this rule. Each ALLOW row is a send it must pass with nothing printed.
# The transcripts come from the shared record builders (role_use, role_result, role_result_block, role_said), so a
# case differs from another only in its message and its transcript.
SC_RULE = "search-claim-matches-search"
SC_SESSION = "session_scsend0001"
SC_TARGET = "peer-lane"
SC_CCD = "mcp__ccd_session_mgmt__send_message"
SC_DIR = os.path.join(ROOT, "search-claim-send")
SC_SHEET_REF = "origin/ledger/sim-manager"
SC_SHEET = "ledger/claude-settings-open-work.md"
SC_GREP = 'git show %s:%s | grep -n "merge queue"' % (SC_SHEET_REF, SC_SHEET)  # a plain grep: exit 1 backs no none
SC_ITEM = 'bin/item-search "merge queue"'  # the search tool (owner, 15:03 CST Dec 2, 2026, ruling 53a)
SC_ITEM_MERGE = 'bin/item-search "merge"'  # the same tool, the one word of the queue
SC_MERGE_ZERO = "0 hits in %s for merge" % SC_SHEET  # its 0 hits line for the one word
SC_ZERO = "0 hits in %s for merge queue" % SC_SHEET  # its 0 hits line, the sheet among its stores
SC_THREE = ("%s:75: Feedback inbox has no named reader for merge queue work.\n"
            "%s:331: the merge queue trial\n"
            "%s:336: merge queue owner\n"
            "3 hits in %s for merge queue") % ((SC_SHEET,) * 4)
SC_UNSEARCHED = os.path.join(SC_DIR, "unsearched.jsonl")
SC_SEARCHED = os.path.join(SC_DIR, "searched.jsonl")
SC_HITS = os.path.join(SC_DIR, "hits.jsonl")  # the tool printed three hits for the word
SC_GREP_NONE = os.path.join(SC_DIR, "grep-none.jsonl")  # a plain grep of the sheet exited 1
SC_MERGE_SEARCHED = os.path.join(SC_DIR, "merge-searched.jsonl")  # the tool's 0 hits line for merge alone
SC_BODY = "Checking the merge queue work for the lane."
SC_MERGE_LINE = 'Sheet check: "merge queue" -> none'
SC_BOLD_LINE = '**Sheet check**: "merge queue" -> none'
SC_BLOCKQUOTE = '> Sheet check: "merge queue" -> none'
SC_QUOTED = '"Sheet check: merge queue -> none"'
SC_TEMPLATE = "Sheet check: <words> -> <lines or none>"


def sc_unsearched_lines():
    """A session's records with no search of the open sheet: a request, a git status and a Read with an offset."""
    return [
        role_said("Check the merge queue work before I report on the lane."),
        role_use("u1", "Bash", {"command": "git status --short"}),
        role_result("u1", ""),
        role_use("u2", "Read", {"file_path": "README.md", "offset": 1, "limit": 20}),
        role_result("u2", "# claude-settings"),
    ]


def sc_searched_lines():
    """The same session, after the tool's search of the open sheet: its 0 hits line backs a none."""
    return sc_unsearched_lines() + [role_use("s1", "Bash", {"command": SC_ITEM}), role_result("s1", SC_ZERO)]


def sc_hits_lines():
    """The same session, after the tool's search printed three hits: a none of the word is refused."""
    return sc_unsearched_lines() + [role_use("s2", "Bash", {"command": SC_ITEM}), role_result("s2", SC_THREE)]


def sc_grep_none_lines():
    """The same session, after a plain grep of the sheet that exited 1: a valid grep none, which backs no none."""
    return sc_unsearched_lines() + [
        role_use("s3", "Bash", {"command": SC_GREP}),
        role_result_block("s3", is_error=True, content=[{"type": "text", "text": "Exit code 1"}]),
    ]


def sc_merge_searched_lines():
    """The same session, after the tool's search of the word merge alone over the sheet: its 0 hits line backs a none of
    merge, and of every term that holds merge too."""
    return sc_unsearched_lines() + [role_use("s4", "Bash", {"command": SC_ITEM_MERGE}), role_result("s4", SC_MERGE_ZERO)]


def write_sc_transcripts():
    os.makedirs(SC_DIR, exist_ok=True)
    for path, lines in ((SC_UNSEARCHED, sc_unsearched_lines()), (SC_SEARCHED, sc_searched_lines()),
                        (SC_HITS, sc_hits_lines()), (SC_GREP_NONE, sc_grep_none_lines()),
                        (SC_MERGE_SEARCHED, sc_merge_searched_lines())):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([SC_UNSEARCHED, SC_SEARCHED, SC_HITS, SC_GREP_NONE, SC_MERGE_SEARCHED], write_sc_transcripts)


def sc_fields(tool, text):
    """The tool input of a send: SendMessage names its peer in `to`, the two MCP send tools name it in `session_id`."""
    if tool == "SendMessage":
        return {"to": SC_TARGET, "message": text}
    return {"session_id": SC_SESSION, "message": text}


def sc_refuse(name, text, tool="SendMessage", transcript=SC_UNSEARCHED):
    """A send the rule refuses: its line rests on no search this session, or on one that backs no none. The reason says how to pass."""
    add("search-claim-send: " + name, "deny", rule=SC_RULE, carries=(("search", "grep"),), tool=tool,
        cwd=NOGIT, transcript=transcript, **sc_fields(tool, text))


def sc_allow(name, text, transcript=SC_UNSEARCHED, tool="SendMessage"):
    """A send the rule passes: its line is backed by a search that ran, or is a quote or a template, so nothing prints."""
    add("search-claim-send: " + name, "allow", silent=True, tool=tool, cwd=NOGIT, transcript=transcript,
        **sc_fields(tool, text))


sc_refuse("a SendMessage Sheet check line with no search before it is refused", SC_BODY + "\n" + SC_MERGE_LINE)
sc_refuse("the same line through mcp__ccd_session_mgmt__send_message is refused", SC_BODY + "\n" + SC_MERGE_LINE,
          tool=SC_CCD)
sc_refuse("a bold Sheet check label with no search before it is refused", SC_BODY + "\n" + SC_BOLD_LINE)
# The tool's none is the only backing (owner, 15:03 CST Dec 2, 2026, ruling 53a): a plain grep that exited 1 (the Dec 2
# incident's search) and three printed hits both refuse a none. A prose none in a send is not judged (owner, 20:14 CST Dec 2,
# 2026, ruling 56a, prose check off for sends): only a none on a Sheet check line is.
sc_refuse("a plain grep that exited 1 backs no none in a send (the Dec 2 incident)", SC_BODY + "\n" + SC_MERGE_LINE,
          transcript=SC_GREP_NONE)
sc_refuse("a none with three hits printed by the tool is refused", SC_BODY + "\n" + SC_MERGE_LINE, transcript=SC_HITS)
sc_allow("a prose none with no search, sent to a lane, is allowed (ruling 56a, 20:14 CST Dec 2, 2026)",
         SC_BODY + "\nNo inbox cleanup item found. Should I add one?")
sc_allow("a prose none after a lone apostrophe is allowed (ruling 56a, 20:14 CST Dec 2, 2026)",
         "Owner's note: the repo has no merge queue.")
sc_refuse("a Sheet check none after a lone apostrophe is still refused", "Owner's note: checking the merge queue.\n" + SC_MERGE_LINE)

sc_allow("the same line after the sheet search that ran is allowed", SC_BODY + "\n" + SC_MERGE_LINE,
         transcript=SC_SEARCHED)
# A none backs only a term at least as narrow as its 0 hits search. A 0 hits line for "merge queue" says no line holds both
# words, so it says nothing of a line that holds merge alone. A 0 hits line for "merge" says no line holds merge at all,
# so it backs a none of "merge queue" too.
sc_refuse("a 0-hit search for merge queue backs no none of merge alone", SC_BODY + '\nSheet check: "merge" -> none',
          transcript=SC_SEARCHED)
sc_allow("a 0-hit search for merge backs a none of merge queue", SC_BODY + '\nSheet check: "merge queue" -> none',
         transcript=SC_MERGE_SEARCHED)
sc_allow("a blockquoted relayed Sheet check line is no claim", SC_BODY + "\n" + SC_BLOCKQUOTE)
sc_allow("a quoted Sheet check line is no claim", SC_BODY + "\n" + SC_QUOTED)
sc_allow("a template Sheet check line with placeholders is no claim", SC_BODY + "\n" + SC_TEMPLATE)
sc_allow("a none of a PR in a send is no claim: the PR has no conflicts", SC_BODY + "\nThe PR has no conflicts.")


# Counts the opens of one transcript that the guard makes, and the child processes it starts, with both open functions and
# subprocess.Popen wrapped. The starts go to their own log, so the open count never counts a start. It has the shape of
# OPEN_PROBE in hooks/test_guard_protected.py, which this family does not import: importing that module opens a run folder
# of its own at import time.
SC_READ_PROBE = r"""
import builtins, io, os, runpy, subprocess, sys
guard, log, target, starts = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, os.path.dirname(guard))
real = builtins.open
def counting(file, *args, **kwargs):
    if isinstance(file, (str, bytes, os.PathLike)) and os.fsdecode(file).replace("\\", "/").endswith(target):
        with real(log, "a", encoding="utf-8") as handle:
            handle.write(os.fsdecode(file) + "\n")
    return real(file, *args, **kwargs)
builtins.open = counting
io.open = counting
real_popen = subprocess.Popen
class CountingPopen(real_popen):
    def __init__(self, args, *rest, **kwargs):
        with real(starts, "a", encoding="utf-8") as handle:
            handle.write(str(args) + "\n")
        real_popen.__init__(self, args, *rest, **kwargs)
subprocess.Popen = CountingPopen
sys.argv = [guard]
runpy.run_path(guard, run_name="__main__")
"""


def _probe_lines(path):
    """How many lines a probe log holds: 0 when the guard wrote none."""
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as handle:
        return len(handle.read().splitlines())


def guard_probe(tool_name, tool_input, transcript, config=None, cwd=None, env_extra=None):
    """(verdict, reason, opens, starts) of one call of `tool_name` with `tool_input`, whose transcript_path is `transcript`,
    under the config folder `config` (CFG when None): the guard's verdict, how many times the guard opened that transcript,
    and how many child processes it started, during one run. The call's cwd is `cwd` (NOGIT when None) and its environment
    adds `env_extra`. The send family, the gripe family (check-before-add) and the prior-work family all read it, so one
    probe serves them."""
    cwd = cwd or NOGIT
    materialize_for({"cwd": cwd, "transcript": transcript, "tool_input": tool_input, "config": config})
    folder = tempfile.mkdtemp(dir=ROOT)
    os.makedirs(CFG, exist_ok=True)
    log = os.path.join(folder, "opens.txt")
    starts = os.path.join(folder, "starts.txt")
    payload = json.dumps({"tool_name": tool_name, "tool_input": tool_input, "cwd": cwd, "transcript_path": transcript})
    env = dict(os.environ)
    for name in ("CLAUDE_CODE_SESSION_ID", "CS_SESSION_ROLE", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_PROJECT_DIR",
                 "CLAUDE_SCRATCHPAD_BASE", "CLAUDE_CODE_REMOTE"):
        env.pop(name, None)
    env.update(env_extra or {})
    env["CLAUDE_CONFIG_DIR"] = config or CFG
    env["CLAUDE_GUARD_ROOT_PID"] = str(os.getpid())
    done = subprocess.run([sys.executable, "-c", SC_READ_PROBE, GUARD, log, os.path.basename(transcript), starts],
                          input=payload, capture_output=True, text=True, env=env, timeout=120)
    if done.returncode:
        return "error", "exit %d: %s" % (done.returncode, done.stderr.strip()[-200:]), 0, 0
    verdict, reason = read_decision(done.stdout)
    return verdict, reason, _probe_lines(log), _probe_lines(starts)


def guard_opens(tool_name, tool_input, transcript):
    """(verdict, reason, opens) of one call, as guard_probe reads it: the search-claim family's view, without the starts."""
    verdict, reason, opened, _ = guard_probe(tool_name, tool_input, transcript)
    return verdict, reason, opened


def sc_opens(text, transcript=SC_UNSEARCHED):
    """(verdict, reason, opens) of one SendMessage of `text` whose transcript_path is `transcript`."""
    return guard_opens("SendMessage", sc_fields("SendMessage", text), transcript)


def sc_control_check():
    """Scope before subject: the probe sees the transcript open on a send that carries a Sheet check line. Without that
    read, the no-read pin below proves nothing."""
    verdict, reason, opened = sc_opens(SC_BODY + "\n" + SC_MERGE_LINE)
    if verdict == "error":
        return False, "the guard run failed under the open counter: %s" % reason
    if opened == 0:
        return False, ("a send with a Sheet check line opened its transcript 0 times, so the probe sees no "
                       "transcript read on the send side")
    return True, "a send with a Sheet check line opened its transcript %d time(s)" % opened


def sc_pin_check():
    """Cost pin: a send with no Sheet check line is allowed, and opens its transcript 0 times."""
    verdict, reason, opened = sc_opens(SC_BODY)
    if verdict == "error":
        return False, "the guard run failed under the open counter: %s" % reason
    if verdict != "allow":
        return False, "a send with no Sheet check line was not allowed: %s" % reason[:100]
    if opened:
        return False, "a send with no Sheet check line opened its transcript %d time(s), not 0" % opened
    return True, "a send with no Sheet check line opens its transcript 0 times"


def sc_fixture_check():
    """The two transcripts hold what the cases say: the matcher backs the line only on the searched transcript, reads the
    bold label as a claim, and reads the blockquoted, quoted and template forms as no claim."""
    import search_claims  # lint/search_claims.py: the one matcher of the Sheet check line
    from _transcript import read_transcript
    materialize(SC_UNSEARCHED)
    materialize(SC_SEARCHED)
    claim = search_claims.sheet_check_claim(SC_MERGE_LINE)
    if claim is None:
        return False, "the matcher reads %r as no claim" % SC_MERGE_LINE
    if search_claims.backed(claim, search_claims.searches(read_transcript(SC_UNSEARCHED))):
        return False, "the unsearched transcript backs the merge queue line, so it is no fixture of a missing search"
    if not search_claims.backed(claim, search_claims.searches(read_transcript(SC_SEARCHED))):
        return False, "the searched transcript does not back the merge queue line, so its allow case proves nothing"
    if search_claims.sheet_check_claim(SC_BOLD_LINE) is None:
        return False, "the matcher reads the bold Sheet check label as no claim"
    for line in (SC_BLOCKQUOTE, SC_QUOTED, SC_TEMPLATE):
        if search_claims.sheet_check_claim(line) is not None:
            return False, "the matcher reads %r as a claim" % line
    return True, "the searched transcript backs the line, the unsearched one does not, and the quoted forms are no claim"


# LOG_CHECKS_EXTRA was joined in an earlier section, so these checks join LOG_CHECKS directly, as the later sections do.
SC_CONTROL_LABEL = "search-claim-send: the probe sees a transcript open on a send with a Sheet check line"
SC_PIN_LABEL = "search-claim-send: a send with no Sheet check line opens no transcript"
SC_FIXTURE_LABEL = "search-claim-send: the fixture transcripts hold what the cases say"
LOG_FAMILY[SC_CONTROL_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((SC_CONTROL_LABEL, sc_control_check),)
LOG_FAMILY[SC_PIN_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((SC_PIN_LABEL, sc_pin_check),)
LOG_FAMILY[SC_FIXTURE_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((SC_FIXTURE_LABEL, sc_fixture_check),)
