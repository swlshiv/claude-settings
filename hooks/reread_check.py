#!/usr/bin/env python3
"""Claude Code hook: after compaction, check the session re-read its handoff.

Modes:
- --post-compact: After compaction, sets the session's flag that its handoff is not read,
  a second flag that the handoff audit (prompt step 3) is owed, and a third that a spawn naming a pointed
  plan needs a read of it (decision precompact-handoff, item 20). An agent's compaction (`agent_id`,
  or a transcript under a `subagents` folder) sets nothing: the agent shares its parent's session_id.
- --pre-read: Before a Read of the session's handoff, adds the lines the Read covers to the flag
  file, and clears the flag once the ranges cover every line (decision precompact-handoff, "Every
  handoff and compaction check", rule 2). A Read of a checked-out pointed plan counts the same way
  (item 20). Never refuses the read. A payload with `agent_id` (the hook
  fired inside an agent) changes nothing: only the session's own Read counts.
- --stop: At Stop, while the session's flag that its handoff is not read is set and the
  handoff exists, refuses once per turn and names the handoff path. With that flag cleared
  and the audit flag still set, it refuses once per turn and names the Audit: remedy. With the audit
  flag cleared and the rewrite flag set, it runs the rewrite check: the rewritten handoff must still hold
  the ids it held at PreCompact, the audit's MISSING items and each running job or agent.

Spec: docs/decisions/precompact-handoff.md, items 9 and 16. Four flag files per session,
<config dir>/state/handoff/<session_id>.reread, .audit, .rewrite and .gone. Three modes, JSON on stdin:

  --post-compact (PostCompact)  sets both flags.
  --pre-read (PreToolUse, Read)  records the lines read when file_path is the session's own
      handoff, spelled as a full path, with forward slashes, as a short or long Windows
      name, or as ~/.claude/..., and clears the flag when they cover every line. The flag file holds
      JSON, {"ranges": [[first, last], ...], "agent": bool, "digest": sha256 of the text read}; the text `1` means no ranges.
      Never refuses the read.
  unread_handoff(payload) (import, no flag)  the guard's PreToolUse check calls it. Returns the
      handoff path while the flag is set and the handoff exists, else "".
  audit_pending(payload) (import, no flag)  the guard's PreToolUse check calls it. Returns the
      handoff path while the audit flag is set, the re-read flag is already cleared and the call is
      the main session's, else "".
  audit_spawn(payload, spawn_tools) (import)  true for a spawn from the main session whose brief's
      first non-blank line carries the audit marker (shared_names.EXPLORE_AUDIT_MARKER, `Audit:`; the second audit's brief
      starts `Audit: owner words`, shared_names.AUDIT_WORDS_MARKER) and that names
      the session's transcript path (the payload's transcript_path, compared as a string; the brief that
      `swlshiv_precompaction.py --audit-brief` prints does). A payload with no transcript_path is judged by the marker
      alone. audit_mark_sent(payload) writes `sent` into the audit flag (no transcript_path: it clears at once, as
      audit_clear does); the guard's main() calls it when judge() returns, or when a later rule crashes after the spawn
      was marked. audit_held(payload) is the hold: it judges two audits (AUDIT_KINDS: the handoff audit and the owner-words
      audit) and opens only when both are over; below, "the agent" is the agent of each audit. While the flag reads `sent` it
      reads the transcript once and either
      opens (audit_clear drops the flag and sets the rewrite flag, <sid>.rewrite), re-owes a denied spawn (or a kind
      never sent), or holds the
      call until the agent's report or its `completed` notice. It pauses (the flag reads `paused`) when the agent is silent
      for AUDIT_SILENCE_SECONDS, a TaskStop of it is in the transcript, its notice ends failed, killed or stopped with no
      report, the transcript cannot be read, or the flag refuses a write. A later `Audit:` spawn undoes no stop and no
      such end. No path ends a pause: the owner's override lifts
      one refusal and the flag stays `paused`. A Stop while it holds prints nothing; while paused it prints a systemMessage.
  --stop (Stop), with the audit flag cleared and the rewrite flag set: judges the rewritten handoff (rewrite_check).
      Required: each `#N`, `fb-`, `step:` and `lane:` id the handoff held at PreCompact (the baseline in the state file),
      each token the audit's MISSING list names, each double-quoted span of his words that the old handoff held (the state
      file's `quotes`), and each job or agent that ran when the rewrite was written (stall_watch.scan_jobs). A token
      the audit's DONE or STALE list names may go, and so may a `#N` or `fb-` id the guard proved done at the write
      (<sid>.gone: gather_proofs; REST shows the PR merged or closed, the owner-feedback inbox marks the id closed). It stays quiet while the audit agent
      itself still runs. A passing check, or a baseline that is unreadable, clears the rewrite flag. It makes no REST call.
  --stop (Stop)  with the flag set and the handoff file present, prints
      {"decision": "block", "reason": ...} naming the handoff path. Exits quietly on
      stop_hook_active, so it cannot loop. The flag stays set until the handoff is read,
      so it refuses once per turn. SessionEnd (clear) deletes both flags.

Never exits 2: bad stdin, a failed import of the sibling swlshiv_precompaction, and every
other failure exit 0. Importing this module never exits: without the sibling,
`unread_handoff` and `audit_pending` return "".
"""
import functools
import hashlib
import importlib
import json
import os
import re
import shlex
import sys
import time
from datetime import datetime, timezone

try:
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import swlshiv_precompaction as ph  # one home for the handoff and flag paths
except Exception as e:
    ph = None
    sys.stderr.write("reread_check: cannot import swlshiv_precompaction: %s\n" % e)

try:
    import cut_list  # the one home of a cut list's total line
except Exception as e:
    cut_list = None  # the rewrite check below catches the call on None and fails open
    sys.stderr.write("reread_check: cannot import cut_list: %s\n" % e)

try:
    import importlib.util
    import shared_names
    # Loaded by file path, not by a sys.path entry: a lint/ entry left on sys.path would let question_form find
    # lint/ before its own lookup runs, and hide a missing use_hooks_home call from the guard's mutant.
    _spec = importlib.util.spec_from_file_location(
        "_transcript", os.path.join(shared_names.install_root(os.path.dirname(os.path.realpath(__file__))),
                                    "lint", "_transcript.py"))
    _transcript = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_transcript)
    BLOB_TYPE = _transcript.BLOB_TYPE  # the one home of the request-blob record type
except Exception as e:
    BLOB_TYPE = None   # no skip without it; the rest of the audit read still runs
    sys.stderr.write("reread_check: cannot import _transcript: %s\n" % e)

# The names this file takes from swlshiv_precompaction. A copy that imports but lacks one is as good as no copy
# (decision install-hooks-whole): ph is None, and the guard's load check refuses it as guard-crash.
PH_NAMES = ("same_dir", "handoff_path", "reread_flag_path", "SCRIPT_NAME")
if ph is not None and any(not hasattr(ph, name) for name in PH_NAMES):
    sys.stderr.write("reread_check: swlshiv_precompaction lacks %s\n" % ", ".join(
        name for name in PH_NAMES if not hasattr(ph, name)))
    ph = None

try:
    # The audit marker's one home is shared_names.py: its first-line audit row of BRIEF_MARKERS, which the guard's
    # marker_hits reads too. This reader compiles that row, so the two cannot drift.
    from shared_names import AUDIT_WORDS_MARKER, BRIEF_MARKERS, EXPLORE_AUDIT_MARKER
    AUDIT_ROW = re.compile(next(rx for kind, rx, position in BRIEF_MARKERS
                                if kind == "audit" and position == "first-line"))
except Exception as e:
    AUDIT_ROW = EXPLORE_AUDIT_MARKER = AUDIT_WORDS_MARKER = None
    sys.stderr.write("reread_check: cannot read the audit marker from shared_names: %s\n" % e)


# The handoff's size limit and the size of a Read that counts (decision precompact-handoff, "Every handoff and
# compaction check", rules 1 and 2). The one home of both numbers. Step 4 of hooks/precompact_handoff_prompt.md says
# the limit in prose.
HANDOFF_MAX_TOKENS = 10000
READ_CAP_TOKENS = 25000   # the Read tool's own cap
READ_MAX_LINES = 2000     # the Read tool's default line count


def estimate_tokens(nbytes):
    """ceil(nbytes / 3.5), in whole numbers."""
    return (2 * nbytes + 6) // 7


def text_bytes(text):
    return len(text.encode("utf-8", "surrogatepass"))


def too_big_estimate(result, path):
    """The token estimate of a write's result when it is over HANDOFF_MAX_TOKENS and not smaller than the handoff
    is now, else 0. `result` is the guard's (before, after) pair of texts. A Write has no before (None): the file on
    disk is its before, a missing one is 0 bytes, and the stat runs only for a result over the limit. Never raises."""
    try:
        before, after = result
        size = text_bytes(after)
        tokens = estimate_tokens(size)
        if tokens <= HANDOFF_MAX_TOKENS:
            return 0
        if before is None:
            try:
                now = os.path.getsize(path)
            except OSError:
                now = 0
        else:
            now = text_bytes(before)
        return tokens if size >= now else 0
    except Exception:
        return 0


def handoff_digest(lines):
    """The sha256 of the handoff's text, from the lines `handoff_lines` returns. It names the text a flag's ranges
    were read from."""
    return hashlib.sha256(b"\n".join(lines)).hexdigest()


def read_flag(sid, digest, path=None):
    """(ranges, agent) from the session's re-read flag file, or from `path`, a plan's read file (ph.plan_read_path): the
    line ranges read so far of the text `digest` names, and whether an agent's rewrite set the flag. Ranges stored for
    other text, or with no digest (the old file shape), are ranges for text never read: none. The text `1`, or any file
    that is not that JSON, is no ranges and no agent."""
    try:
        with open(path or ph.reread_flag_path(sid), "r", encoding="utf-8") as f:
            data = json.loads(f.read())
        agent = data.get("agent") is True
        if data.get("digest") != digest:
            return [], agent
        return [(int(a), int(b)) for a, b in data["ranges"]], agent
    except Exception:
        return [], False


def write_flag(sid, digest="", ranges=(), agent=False, path=None):
    """Write the flag file, or `path` in its shape: {"ranges": [[first, last], ...], "agent": bool, "digest": sha256 of
    the text they were read from}."""
    flag = path or ph.reread_flag_path(sid)
    os.makedirs(os.path.dirname(flag), exist_ok=True)
    with open(flag, "w", encoding="utf-8") as f:
        f.write(json.dumps({"ranges": [list(r) for r in ranges], "agent": bool(agent), "digest": digest}))


def split_lines(data):
    """The lines of `data` (bytes), counted as the Read tool counts them: a final newline ends a line, it starts none."""
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    return lines


def handoff_lines(handoff):
    """The handoff's lines as bytes, counted as the Read tool counts them: a final newline ends a line, it starts none."""
    with open(handoff, "rb") as f:
        return split_lines(f.read())


def read_range(tool_input, lines):
    """(first, last), the 1-based lines a Read asked for, clipped to the file, when the range counts, else None.
    It counts when it is at most READ_MAX_LINES lines and its text estimates at most READ_CAP_TOKENS (the hook sees
    the range asked for, not the range returned). No offset and no limit is lines 1 to READ_MAX_LINES."""
    try:
        offset, limit = tool_input.get("offset"), tool_input.get("limit")
        if isinstance(offset, bool) or isinstance(limit, bool):
            return None
        first = 1 if offset is None else max(int(offset), 1)   # the Read tool starts offset 0 at line 1
        count = READ_MAX_LINES if limit is None else int(limit)
        if int(offset or 0) < 0 or count < 1:
            return None
        last = min(first + count - 1, len(lines))
        if last < first or last - first + 1 > READ_MAX_LINES:
            return None
        nbytes = sum(len(line) + 1 for line in lines[first - 1:last])
        return (first, last) if estimate_tokens(nbytes) <= READ_CAP_TOKENS else None
    except Exception:
        return None


def unread_ranges(ranges, total):
    """The (first, last) ranges of lines 1..total that `ranges` leave unread, in order."""
    gaps, at = [], 1
    for first, last in sorted(ranges):
        if first > at:
            gaps.append((at, min(first - 1, total)))
        at = max(at, last + 1)
    if at <= total:
        gaps.append((at, total))
    return [(a, b) for a, b in gaps if a <= b]


def span_text(spans):
    return ", ".join(str(a) if a == b else "%d-%d" % (a, b) for a, b in spans)


def unread_note(payload):
    """(agent, unread) for the guard's handoff-unread refusal: whether an agent's rewrite set the flag, and the lines
    still unread as text such as `11-50` ("" when they cannot be worked out). It reads the flag and the handoff, so it
    runs on a refusal only. Never raises."""
    try:
        sid = payload["session_id"]
        lines = handoff_lines(ph.handoff_path(sid))
        ranges, agent = read_flag(sid, handoff_digest(lines))
        return agent, span_text(unread_ranges(ranges, len(lines)))
    except Exception:
        return False, ""


def in_window(sid):
    """True while the post-compaction window is open: the audit flag or the rewrite flag exists. A handoff write outside
    it is the pre-compaction rewrite, which owes no read (decision precompact-handoff, rule 3). Two isfile calls."""
    return os.path.isfile(ph.audit_flag_path(sid)) or os.path.isfile(ph.rewrite_flag_path(sid))


def agent_rewrite(payload):
    """Set the session's re-read flag, marked as an agent's rewrite, when an agent's Write, Edit or MultiEdit names the
    session's handoff inside the post-compaction window (in_window). A write outside it, the pre-compaction rewrite,
    owes nothing. The flag stores no ranges, so the next read of the new text starts them. The audit flag stays as it
    is. The main session's own write owes nothing. The guard calls this once judge() has let the call through. Only a
    tool-name test runs on any other call, and two flag stats on an agent's Write, Edit or MultiEdit that names the
    handoff. Never raises."""
    try:
        if ph is None or payload.get("tool_name") not in ("Write", "Edit", "MultiEdit") or not from_agent(payload):
            return
        sid = payload.get("session_id")
        tool_input = payload.get("tool_input") or {}
        fp = tool_input.get("file_path")
        if sid and isinstance(sid, str) and isinstance(fp, str) and fp and names_handoff(fp, sid):
            if in_window(sid):
                write_flag(sid, "", (), True)
    except Exception:
        pass


def names_handoff(file_path, session_id):
    return any(ph.same_dir(os.path.expanduser(file_path), want) for want in (
        ph.handoff_path(session_id),
        os.path.expanduser("~/.claude/handoffs/%s.md" % session_id)))


def unread_handoff(payload):
    """The session's handoff path while its re-read flag is set and the handoff exists, else "".
    An agent's call (`agent_id` on the payload) and a bad payload give "". Checks the flag first,
    so a session with no flag costs one existence check. Never raises."""
    try:
        if ph is None or not isinstance(payload, dict) or payload.get("agent_id"):
            return ""
        sid = payload.get("session_id")
        if not sid or not isinstance(sid, str) or not os.path.isfile(ph.reread_flag_path(sid)):
            return ""
        handoff = ph.handoff_path(sid)
        return handoff if os.path.isfile(handoff) else ""
    except Exception:
        return ""


# The audit flag's text once an Audit: spawn passed: the audit agent may still run (decision precompact-handoff, item 16).
# Any other text, `1` as PostCompact writes it, is an owed audit. A paused hold is ph.AUDIT_PAUSED (item 21).
AUDIT_SENT = "sent"
# How long the audit agent may write nothing before the hold pauses, in seconds. The owner ruled on Dec 9, 2026 that
# ten minutes of silence pauses the hold (decision precompact-handoff, item 21). None, on a copy that cannot read the
# row, is silent at once: the hold fails closed.
try:
    import limits  # the one home of the fixed limits (hooks/limits.json)
    AUDIT_SILENCE_SECONDS = limits.limit("audit-silence-seconds")
except Exception as e:
    AUDIT_SILENCE_SECONDS = None
    sys.stderr.write("reread_check: cannot read the audit silence window from limits: %s\n" % e)
AUDIT_PAUSED_NOTICE = (
    "The handoff audit is paused: its agent was silent, stopped or lost, and no release by time follows. The session "
    "stays stopped until the owner acts. `override compaction-audit`, typed by the owner, lifts one refusal; the audit "
    "stays paused. "
    "(decision precompact-handoff, item 21)")


def audit_flag_state(sid):
    """"" with no audit flag, AUDIT_SENT when the flag reads `sent`, ph.AUDIT_PAUSED when it reads `paused`, else "owed".
    Never raises."""
    try:
        with open(ph.audit_flag_path(sid), "r", encoding="utf-8") as f:
            text = f.read().strip()
        return text if text in (AUDIT_SENT, ph.AUDIT_PAUSED) else "owed"
    except Exception:
        return ""


def audit_pause(sid):
    """Write `paused` into the audit flag: the hold stops the session. Never raises."""
    try:
        with open(ph.audit_flag_path(sid), "w", encoding="utf-8") as f:
            f.write(ph.AUDIT_PAUSED)
    except Exception:
        pass


def audit_pending(payload):
    """The session's handoff path while its audit flag is set, its re-read flag is already cleared (the
    handoff-unread check speaks first) and the call is the main session's, else "". An agent's call
    (`agent_id` on the payload) and a bad payload give "". Checks the audit flag first, so a session
    with no flag costs one existence check. Never raises."""
    try:
        if ph is None or not isinstance(payload, dict) or payload.get("agent_id"):
            return ""
        sid = payload.get("session_id")
        if not sid or not isinstance(sid, str) or not os.path.isfile(ph.audit_flag_path(sid)):
            return ""
        if audit_flag_state(sid) == ph.AUDIT_PAUSED:
            return ""   # a paused audit is the hold's too
        if os.path.isfile(ph.reread_flag_path(sid)) or audit_flag_state(sid) == AUDIT_SENT:
            return ""   # a sent audit is the hold's to judge (audit_held), not an owed one
        return ph.handoff_path(sid)
    except Exception:
        return ""


def audit_spawn(payload, spawn_tools):
    """True when the call is a spawn (its tool is in `spawn_tools`, the guard's SPAWN_TOOLS) from the
    main session whose brief's first non-blank line carries the audit marker, as the one home reads it
    (shared_names.BRIEF_MARKERS, the first-line audit row: case-sensitive, text or markup may stand ahead of it),
    and whose brief names the payload's transcript_path as a string. That path rule enforces the brief that
    `swlshiv_precompaction.py --audit-brief` prints; a payload with no transcript_path skips it, since no remedy could
    satisfy it. A line quoted further down does not count. Never raises."""
    try:
        if not isinstance(payload, dict) or payload.get("agent_id") or payload.get("tool_name") not in spawn_tools:
            return False
        tool_input = payload.get("tool_input")
        prompt = tool_input.get("prompt") if isinstance(tool_input, dict) else None
        if not isinstance(prompt, str):
            return False
        path = payload.get("transcript_path")
        if isinstance(path, str) and path and path not in prompt:
            return False   # a stray `Audit:` brief: the helper's brief names the session's transcript
        first = next((line for line in prompt.split("\n") if line.strip()), "")   # the guard's brief_first_line pick
        return AUDIT_ROW is not None and AUDIT_ROW.search(first) is not None
    except Exception:
        return False


def audit_clear(payload):
    """Drop the session's audit flag and set its rewrite flag: the next Stop judges the rewritten handoff. Never raises."""
    try:
        os.remove(ph.audit_flag_path(payload["session_id"]))
    except Exception:
        pass
    try:
        flag = ph.rewrite_flag_path(payload["session_id"])
        os.makedirs(os.path.dirname(flag), exist_ok=True)
        with open(flag, "w", encoding="utf-8") as f:
            f.write("1")
    except Exception:
        pass


def audit_mark_sent(payload):
    """The Audit: spawn passed: write `sent` into the audit flag, so the hold (audit_held) keeps the session until the
    audit agent ends. A payload with no transcript_path has no record to read later, so it clears at once, as audit_clear
    does. Never raises."""
    try:
        path = payload.get("transcript_path")
        if not (isinstance(path, str) and path):
            audit_clear(payload)
            return
        with open(ph.audit_flag_path(payload["session_id"]), "w", encoding="utf-8") as f:
            f.write(AUDIT_SENT)
    except Exception:
        pass


def audit_silent(payload, spawned, agent):
    """True when the audit agent has written nothing for AUDIT_SILENCE_SECONDS: the clock (local_time.clock, which
    LOCAL_TIME_NOW replaces in tests) against the later of the spawn time and the agent's own transcript mtime
    (stall_watch.agent_transcripts; a foreground spawn or a missing file has the spawn time alone). A time that cannot
    be read at all is silent: the hold fails closed."""
    import local_time
    last = spawned
    if agent:
        stall = importlib.import_module("stall_watch")   # by name, as _scan_audits does: the guard never runs it
        for path in stall.agent_transcripts(payload.get("transcript_path"), agent, None):
            try:
                at = datetime.fromtimestamp(os.stat(path).st_mtime, timezone.utc)
            except (OSError, ValueError, OverflowError):
                continue
            last = at if last is None else max(last, at)
            break
    return (AUDIT_SILENCE_SECONDS is None or last is None
            or (local_time.clock() - last).total_seconds() >= AUDIT_SILENCE_SECONDS)


def audit_held(payload):
    """(state, handoff path, audit agent ids) for the main session's call while its audit flag reads `sent` or `paused`.
    The ids are a tuple: the background agents of the running audits (of every audit, for a paused one that read the
    transcript), None for a state with no read. A paused flag reads no transcript. A sent one that is gone at the
    read-write open (a parallel check cleared it) gives ("", "", None) and writes nothing. Else it reads the transcript
    once (audit_state) and acts on the outcome:
      reported or gone (the replies, or the agents' `completed` notices, of both audits, or no spawn after the last
        compact_boundary): audit_clear, and ("", "", None);
      denied (a spawn's own result is an error, or a kind was never sent and no audit runs): the flag is written back as
        owed, and ("owed", path, None);
      running: ("held", path, agents) while every running audit agent has written within AUDIT_SILENCE_SECONDS
        (audit_silent), else the flag is written `paused` and the state is ("paused", path, agents);
      lost (stopped, or ended with no report), unreadable transcript, a `sent` flag that refuses a write (a pause could
        not be recorded, so it is read as paused), or any failure here: paused (decision precompact-handoff, item 21).
      The hold has no release by time: only the reports or `completed` notices of both audits end a running one. Nothing
      ends a paused one: an owner override lifts one refusal.
    An agent's call, a bad payload and any other flag text give ("", "", None) before any transcript open. Never raises."""
    none = ("", "", None)
    sid = None
    try:
        if ph is None or not isinstance(payload, dict) or payload.get("agent_id"):
            return none
        sid = payload.get("session_id")
        state = audit_flag_state(sid) if sid and isinstance(sid, str) else ""
        if state == ph.AUDIT_PAUSED:
            return ("paused", ph.handoff_path(sid), None)
        if state != AUDIT_SENT:
            return none
        try:
            with open(ph.audit_flag_path(sid), "r+b"):
                pass   # raises on a flag that refuses a write: audit_pause could not record a pause there, so fail closed
        except FileNotFoundError:
            return none   # a parallel check cleared the flag, so there is no hold: a pause write would recreate it
        path = payload.get("transcript_path")
        outcome, jobs = audit_state(path) if isinstance(path, str) and path else ("unreadable", ())
        agents = tuple(a for _spawned, a in jobs if a)
        if outcome == "denied":
            with open(ph.audit_flag_path(sid), "w", encoding="utf-8") as f:
                f.write("1")
            return ("owed", ph.handoff_path(sid), None)
        if outcome == "running" and not any(audit_silent(payload, spawned, agent) for spawned, agent in jobs):
            return ("held", ph.handoff_path(sid), agents)
        if outcome in ("running", "lost", "unreadable"):
            audit_pause(sid)
            return ("paused", ph.handoff_path(sid), agents)
        audit_clear(payload)
        return none
    except Exception:
        if isinstance(sid, str) and sid:
            audit_pause(sid)   # a hold that cannot be read stops the session: it must never release itself
            return ("paused", ph.handoff_path(sid), None)
        return none


def audit_agent(payload):
    """The ids of the session's background audit agents (a tuple), read from the session transcript, else (). One
    transcript read. Never raises."""
    try:
        path = payload.get("transcript_path")
        return tuple(a for _spawned, a in audit_state(path)[1] if a) if isinstance(path, str) and path else ()
    except Exception:
        return ()


def _esc(text):
    return text.replace("%", "%%")


# The one remedy text for an owed audit. The Stop block uses it, and so does the guard's compaction-audit refusal
# (guard.COMPACTION_AUDIT_REASON), so the two cannot drift. It holds one `%s`: the handoff path.
AUDIT_OWED = "context was compacted and the handoff audit is still owed. "
# The audit helper's command, in the form the remedy prints. The guard's compaction-audit rule lets that exact text
# through, and the spellings audit_helper_allows reads as the same call.
AUDIT_HELPER_SCRIPT = os.path.join(os.path.dirname(os.path.realpath(__file__)), getattr(ph, "SCRIPT_NAME", ""))
AUDIT_HELPER_HEAD = 'python3 "' + AUDIT_HELPER_SCRIPT + '" --audit-brief --handoff "'
# Any character a shell would act on outside plain words: chaining, pipes, redirects, substitution, subshells, a new line.
_AUDIT_SHELL_ACTIVE = re.compile(r"[;&|<>$`()\r\n]")


def audit_helper_command(handoff):
    """The helper command with the handoff path filled in: the exact text the remedy prints."""
    return AUDIT_HELPER_HEAD + handoff + '"'


def audit_helper_allows(command, handoff):
    """True when `command` is the remedy's helper call: the printed text, or the same four words spelled with other
    quotes or through a symlink to the helper. Argv is exactly `python3 <script> --audit-brief --handoff <handoff>`, the
    script's real path is this folder's SCRIPT_NAME, and the handoff is this session's. No shell operator or
    substitution may appear anywhere in the text, so nothing else runs."""
    if not isinstance(command, str) or not isinstance(handoff, str) or not handoff:
        return False
    if command == audit_helper_command(handoff):
        return True
    if _AUDIT_SHELL_ACTIVE.search(command):
        return False
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    if len(words) != 5 or words[0] != "python3" or words[2:4] != ["--audit-brief", "--handoff"] or words[4] != handoff:
        return False
    return os.path.isabs(words[1]) and os.path.realpath(words[1]) == os.path.realpath(AUDIT_HELPER_SCRIPT)


AUDIT_REMEDY = (
    "Remedy: print the brief with `" + _esc(AUDIT_HELPER_HEAD) + "%s\"`. That command should run alone, in its own call: not chained, "
    "and not beside another call. It prints brief 1, a divider line and brief 2. Then spawn two Explore agents on Sonnet in one "
    "message, one with each brief exactly as printed (the second spawn sets effort `high`). Each brief's first line is `" + _esc(EXPLORE_AUDIT_MARKER or "Audit:") + "` (step 3 of the handoff "
    "prompt). Each brief names this session's transcript path, and a spawn whose brief does not name it clears nothing. "
    "Both spawns are needed: the hold ends when both agents have reported. Then repeat the call.")
# The cite closes each message that prints the remedy. The guard's refusal spells it as a literal, because the
# refusal-cite scan reads literals only.
AUDIT_CITE = " (decision precompact-handoff, item 16)"


def audit_reason(handoff):
    """The Stop block's text for an owed audit."""
    return AUDIT_OWED[0].upper() + AUDIT_OWED[1:] + AUDIT_REMEDY % handoff + AUDIT_CITE


# The spawn tools. guard.SPAWN_TOOLS names the same two; this file cannot import the guard, which imports it.
SPAWN_NAMES = ("Agent", "Task")
# A heading is MISSING, STALE or DONE in any case, then an optional count or title, then a colon with items after it, or
# the end of the line. A count or title in brackets may end the line: `MISSING`, `MISSING (2 items)`. A title after a
# space needs the colon: `Missing items:`. A prose line such as `Done reading the transcript` is no heading.
_HEADING = re.compile(r"^[\s#*_>`-]*(MISSING|STALE|DONE)\b(?:"
                      r"(?:\s*\([^)\n]{0,30}\)|\s+[A-Za-z][A-Za-z ]{0,30}?)?[\s*_`]*:[\s*_]*(?P<inline>.*)"
                      r"|(?:\s*\([^)\n]{0,30}\))?[\s:*_`]*)$", re.IGNORECASE)
_TICKS = re.compile(r"`([^`\n]+)`")


def _text(content):
    """The text of a message content or a tool result: a string, or the text of a list's blocks, nested."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(_text(b.get("text") if b.get("type") == "text" else b.get("content"))
                         for b in content if isinstance(b, dict))
    return ""


def _item_tokens(heading, line):
    """The backticked tokens one item line adds to its list. The audit brief asks for exactly one token per item, so a
    MISSING item requires its first token only: a second span is prose, not a required token."""
    tokens = [t.strip() for t in _TICKS.findall(line) if t.strip()]
    return tokens[:1] if heading == "MISSING" else tokens


def _walk(text):
    """(heading, line, tokens) for each line of an audit reply under a heading, the heading line included. A leading
    `<result>` tag of the agent's notice is no part of the line."""
    cur = None
    for line in text.splitlines():
        line = re.sub(r"^\s*<result>", "", line)
        found = _HEADING.match(line)
        if found:
            cur = found.group(1).upper()
            line = found.group("inline") or ""
        if cur:
            yield cur, line, _item_tokens(cur, line)


def parse_audit(text):
    """{heading: [backticked tokens]} for the audit's reply: a line that is a MISSING, STALE or DONE heading (see
    _HEADING) starts a list, and each token in backticks after it, on the heading line or the lines below, joins that
    list (a MISSING line adds its first token only). None when the text has no heading."""
    lists = {}
    for heading, _line, tokens in _walk(text):
        lists.setdefault(heading, []).extend(tokens)
    return lists or None


# A DONE line that shows the work ended: a pull request, a feedback id, or a word for landed, closed or withdrawn.
_LANDING = re.compile(r"#\d{1,6}\b|\bfb-\d+(?:-\d+)+\b|\b(?:merged|landed|closed|answered|withdr[ae]w[n]?)\b", re.IGNORECASE)


def done_landed(text, headings=("DONE",)):
    """The tokens of an audit reply's `headings` lines (DONE by default) whose line, with the token itself left out, names
    the landing pull request, the closed item or the withdrawal (_LANDING). Only such a line frees a token that the other
    audit lists MISSING (DONE), and a line that quotes the owner (DONE and STALE: quote_freed)."""
    return {t for heading, line, tokens in _walk(text) if heading in headings for t in tokens
            if _LANDING.search(line.replace("`%s`" % t, " "))}


def audit_landed(scans, headings=("DONE", "STALE")):
    """done_landed of each audit's reply in `scans` (_scan_audits), joined. Empty when `scans` is empty or None."""
    out = set()
    for scan in (scans or {}).values():
        text = _reply_text(scan["texts"])
        out |= done_landed(text, headings) if text else set()
    return out


# The text of a background launch's own result, which names the agent: the one source when the record has no toolUseResult.
_LAUNCHED = re.compile(r"Async agent launched successfully\.[^\n]*\nagentId: ([\w-]+)")


def _new_shared():
    """What every audit spawn since the last compact_boundary shares (item 21): the background agent ids, the session's
    TaskStop call ids, and `stopped`, true once a TaskStop stopped one of those agents or a spawn that a later spawn of
    its kind replaced had ended lost with no reply. A later spawn erases none of it."""
    return {"agents": set(), "stops": set(), "stopped": False}


def _new_scan(tu=None, spawned=None, shared=None):
    return {"tu": tu, "agent": None, "texts": [], "spawned": spawned, "error": False, "answered": False,
            "noticed": False, "lost": False, "shared": shared if shared is not None else _new_shared()}


# The two audits of a compaction (decision precompact-handoff, item 16): the handoff audit, and the owner-words audit whose
# brief's first line carries AUDIT_WORDS_MARKER. The hold and the rewrite check need a spawn of each.
AUDIT_KINDS = ("handoff", "words")


def audit_kind(prompt):
    """`words` for a brief whose first non-blank line carries AUDIT_WORDS_MARKER, else `handoff`."""
    first = next((line for line in prompt.split("\n") if line.strip()), "") if isinstance(prompt, str) else ""
    return "words" if AUDIT_WORDS_MARKER and AUDIT_WORDS_MARKER in first else "handoff"


def _parse_time(value):
    """A transcript record's timestamp as a timezone-aware datetime, None when it is missing or does not parse."""
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _scan_audits(transcript, by_path):
    """One pass over `transcript`: {kind: scan} for the newest audit spawn of each kind (audit_kind) after the last
    compact_boundary. A scan is {tu, agent, texts, spawned, error, answered, noticed, lost, shared}: the spawn's tool_use
    id, the background agent's id (None for a foreground spawn), the reply texts, the spawn record's time, whether its
    own result is an error, whether a result arrived, whether the agent's own first terminal notice reads `completed`
    (noticed) or not (lost; stall_watch.closed_by_notice), and the dict every scan shares (_new_shared): the background
    agent ids of every audit spawn since that boundary, the session's TaskStop call ids, and `stopped`, true once a
    TaskStop stopped one of those agents (stall_watch.stopped_ids) or a spawn that a later one of its kind replaced had
    ended lost with no reply, so a later spawn erases none of it. stall_watch is loaded by name, only once a line names
    an agent. `by_path` keeps audit_spawn's path test; off, the marker alone finds the spawn. None when the transcript
    cannot be read. Never raises."""
    scans, shared = {}, _new_shared()
    stall = None
    try:
        with open(transcript, "rb") as f:
            for line in f:
                call = b"tool_use" in line and any(b'"%s"' % name.encode() in line for name in SPAWN_NAMES)
                if not call and b"compact_boundary" not in line and not any(
                        s["tu"] and s["tu"].encode() in line for s in scans.values()) \
                        and not any(a.encode() in line for a in shared["agents"]):
                    continue
                try:
                    rec = json.loads(line)
                    content = rec["message"]["content"] if isinstance(rec.get("message"), dict) else None
                except Exception:
                    continue
                if BLOB_TYPE and rec.get("type") == BLOB_TYPE:   # a request blob copies the spawn and the reply text
                    continue
                if rec.get("type") == "system" and rec.get("subtype") == "compact_boundary":
                    scans, shared = {}, _new_shared()   # an older compaction's spawns and reports do not count
                    continue
                blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
                answered = set()
                for b in blocks:
                    if b.get("type") == "tool_use" and audit_spawn(
                            {"tool_name": b.get("name"), "tool_input": b.get("input"),
                             "transcript_path": transcript if by_path else None}, SPAWN_NAMES):
                        prompt = b["input"].get("prompt") if isinstance(b.get("input"), dict) else None
                        kind = audit_kind(prompt)
                        earlier = scans.get(kind)
                        if earlier and earlier["lost"] and not _parsed_reply(earlier["texts"]):
                            shared["stopped"] = True
                        scans[kind] = _new_scan(b.get("id"), _parse_time(rec.get("timestamp")), shared)
                    elif shared["agents"] and b.get("type") == "tool_use" and b.get("name") == "TaskStop":
                        shared["stops"].add(b.get("id"))
                    elif b.get("type") == "tool_result" and b.get("tool_use_id") in shared["stops"]:
                        # Only the result says the stop worked. By name, as below.
                        stall = stall or importlib.import_module("stall_watch")
                        if shared["agents"].intersection(stall.stopped_ids(b.get("content"))):
                            shared["stopped"] = True
                    elif b.get("type") == "tool_result":
                        for scan in scans.values():
                            if scan["tu"] and b.get("tool_use_id") == scan["tu"]:
                                answered.add(id(scan))
                                scan["answered"] = True
                                scan["error"] = scan["error"] or b.get("is_error") is True
                                text = _text(b.get("content"))
                                scan["texts"].append(text)
                                result = rec.get("toolUseResult")
                                launched = _LAUNCHED.match(text)   # two launches in one message share one record
                                if launched:
                                    scan["agent"] = launched.group(1)
                                elif isinstance(result, dict) and result.get("isAsync") is True \
                                        and isinstance(result.get("agentId"), str):
                                    scan["agent"] = result["agentId"]
                                if scan["agent"]:
                                    shared["agents"].add(scan["agent"])
                for scan in scans.values():
                    agent = scan["agent"]
                    if agent and id(scan) not in answered and agent.encode() in line:   # the agent's own report
                        note = rec.get("attachment")
                        text = _text(content) or (note.get("prompt") if isinstance(note, dict) else "")
                        scan["texts"].append(text)
                        if isinstance(text, str) and text and not (scan["noticed"] or scan["lost"]):
                            try:
                                # By name, not an import statement (see rewrite_check): the guard that imports this file
                                # never runs stall_watch.
                                stall = stall or importlib.import_module("stall_watch")
                                scan["noticed"] = agent in stall.closed_by_notice(text, ends=("completed",))
                                scan["lost"] = not scan["noticed"] and agent in stall.closed_by_notice(text)
                            except Exception:
                                pass
        return scans
    except Exception:
        return None


def _reply_text(texts):
    """The newest of an audit's texts that parses as a reply, else None."""
    return next((t for t in reversed(texts) if isinstance(t, str) and parse_audit(t)), None)


def _parsed_reply(texts):
    text = _reply_text(texts)
    return parse_audit(text) if text else None


def audit_reply(transcript, scans=None):
    """(agent id, parsed lists) for the session's audit spawns in `transcript` after its last compact_boundary (`scans` is
    that read, _scan_audits(transcript, True), when the caller has it). The lists are parse_audit of each spawn's reply
    (its own tool result or, for a background agent, a later record that names the agent id), joined: a token that either
    audit lists MISSING, STALE or DONE counts. A MISSING token that the other audit's DONE line shows landed (done_landed)
    is not in the MISSING list. The agent id is that of an audit that has not reported, else that of the newest background
    agent (None for a foreground spawn). (None, None) when the transcript holds no such spawn or no reply can be read.
    Never raises."""
    scans = _scan_audits(transcript, True) if scans is None else scans
    if not scans:
        return None, None
    lists, agent = {}, None
    for scan in scans.values():
        text = _reply_text(scan["texts"])
        parsed = parse_audit(text) if text else None
        for heading, tokens in (parsed or {}).items():
            lists.setdefault(heading, []).extend(tokens)
        if scan["agent"] and (agent is None or not parsed):
            agent = scan["agent"]
    if "MISSING" in lists:
        landed = audit_landed(scans, ("DONE",))
        lists["MISSING"] = [t for t in lists["MISSING"] if t not in landed]
    return agent, lists or None


def _scan_outcome(seen):
    """One audit's own state: reported (its reply parses), lost (its first end notice reads failed, killed or stopped, and
    no reply parses), gone (its `completed` notice arrived, or a foreground spawn ended with no report), else running. A
    background agent's launch result (`isAsync`) is not an end: only its own notice is."""
    if _parsed_reply(seen["texts"]):
        return "reported"
    if seen["lost"]:
        return "lost"
    if seen["noticed"] or (seen["answered"] and not seen["agent"]):
        return "gone"
    return "running"


def _state_of(scans):
    """(outcome, jobs) for the scans of audit_state: see there. `scans` is not None."""
    if not scans:
        return "gone", ()
    pair = lambda s: (s["spawned"], s["agent"])
    newest = tuple(pair(s) for s in scans.values())
    if next(iter(scans.values()))["shared"]["stopped"]:
        return "lost", newest
    if any(s["error"] for s in scans.values()):
        return "denied", newest
    outcomes = {kind: _scan_outcome(s) for kind, s in scans.items()}
    if "lost" in outcomes.values():
        return "lost", newest
    running = tuple(pair(s) for kind, s in scans.items() if outcomes[kind] == "running")
    if running:
        return "running", running
    if any(kind not in scans for kind in AUDIT_KINDS):
        return "denied", newest
    return ("reported" if "reported" in outcomes.values() else "gone"), newest


def audit_state(transcript):
    """(outcome, jobs) for the hold, from one read of `transcript`: its newest `Audit:` spawn of each kind (AUDIT_KINDS)
    after the last compact_boundary, found by the marker alone. `jobs` are the (spawn time, agent id) pairs of the audits
    that the outcome names: the running ones for `running`, else the newest spawn of each kind. The spawn time is a
    timezone-aware datetime, None when the record has no usable timestamp. The agent id is the background agent's, None
    for a foreground spawn. Outcomes:
      lost       a TaskStop stopped an audit agent, whatever follows it, a later spawn too; or an end notice reads
                 failed, killed or stopped and no reply parses for that audit, a later spawn of the other kind too;
      denied     a spawn's own result is an error, or every audit has ended and a kind was never sent;
      running    an audit is not over, and none is lost. A background agent's launch result (`isAsync`) is not an end:
                 only its own notice is;
      reported   every kind was sent, none runs, and a reply parses;
      gone       every kind was sent and none runs, with no reply that parses: the agents' `completed` notices arrived,
                 a foreground spawn ended with no report; or no spawn follows the boundary;
      unreadable the transcript cannot be read.
    Never raises."""
    scans = _scan_audits(transcript, False)
    if scans is None:
        return "unreadable", ()
    return _state_of(scans)


_FOLD = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-",
                       "\u2011": "-", "\u2212": "-", "\u00a0": " "})


@functools.lru_cache(maxsize=8)
def fold(text):
    """`text` as two readers of it would compare it: curly quotes straight, dashes plain, the extract's `<nl>` marker and
    every run of white space one space."""
    return " ".join(text.translate(_FOLD).replace("<nl>", " ").split())


def _held(text, token):
    """True when `text` holds `token` as a whole word: `#38731` does not hold `#3873`. A `step:`, `lane:` or `plan:` token
    also ends and starts at a hyphen, so `step:foo-bar` does not hold `step:foo` and `cs-step:foo` does not hold it either.
    Every other token reads as it always did (a hyphen beside it still holds it: `lease-brake` holds `lease`), on the
    folded text (fold), so a quote, a dash or a line break that differs does not hide it."""
    if token.startswith(("step:", "lane:", "plan:")):
        lead, end = r"(?<![\w-])", r"(?![\w-])"
    else:
        lead, end = "(?<!&)" if token.startswith("#") else r"(?<!\w)", r"(?!\w)"
        text, token = fold(text), fold(token)
    return re.search(lead + re.escape(token) + end, text) is not None


# The rewrite flag holds `blocked:` and a digest of the text the last Stop block judged ("1" before any).
# Only its first line is read; an older flag's second line is ignored.
def rewrite_state(flag):
    """The judged text's stamp from the rewrite flag file: its first line. Raises OSError when it cannot be read."""
    with open(flag, "r", encoding="utf-8") as f:
        return f.read().partition("\n")[0]


REWRITE_WHY = {"base": "in the handoff at compaction", "missing": "the audit lists it MISSING",
               "live": "a job or agent that still runs", "quote": "a line that quotes the owner"}
REWRITE_SHOWN = 12

# The drop proofs the guard gathers at a rewrite write (gather_proofs). One REST read per distinct dropped `#N`, run
# PROOF_WORKERS at a time, at most PROOF_MAX_IDS ids per write (an id past the cap is UNKNOWN and stays), all within
# PROOF_BUDGET seconds. The PreToolUse guard's own timeout is the command-hook-timeout row (hooks/limits.json), so the
# budget leaves it room.
PROOF_WORKERS = 8
PROOF_MAX_IDS = 24
PROOF_BUDGET = 30
# One more read, once per write that has a `#N` to classify: the names of the repos of this repo's owner
# (`gh repo list OWNER --limit PROOF_NAMES_LIMIT --json name`, one gh call, made beside the PR reads). A bare name of another
# repo among a `#N`'s words makes the id foreign, so it is kept. A failed read, or an owner it cannot name, is UNKNOWN: a
# dropped `#N` stays. A list that is known to name no other repo frees the id as before.
PROOF_NAMES_TIMEOUT = 10
PROOF_NAMES_LIMIT = 1000   # gh lists 30 repos unless told more
def baseline(sid):
    """(tokens, foreign, words) PreCompact stored for the session: the ids the handoff held, the `#N` ids with a line that
    names another repository, and {`#N`: words} for the other `#N` ids that fit the caps (an id with no entry is UNKNOWN).
    None when the state file is missing, unreadable or not a good run."""
    try:
        with open(ph.state_path(sid), "r", encoding="utf-8") as f:
            state = json.load(f)
        base = state["tokens"] if state.get("ok") is True else None
        base = base if isinstance(base, list) and all(isinstance(t, str) for t in base) else None
        foreign = state.get("foreign")
        foreign = foreign if isinstance(foreign, list) and all(isinstance(t, str) for t in foreign) else []
        words = state.get("words")
        words = {k: {x for x in v if isinstance(x, str)} for k, v in words.items() if isinstance(v, list)} \
            if isinstance(words, dict) else {}
        return None if base is None else (base, foreign, words)
    except Exception:
        return None


def read_quotes(sid):
    """[(span, [kept tokens of its line])] that PreCompact stored: the quoted spans of the old handoff that are verbatim
    words of the owner (handoff_extract.owner_quotes). [] when the state file has none or cannot be read."""
    try:
        with open(ph.state_path(sid), "r", encoding="utf-8") as f:
            found = json.load(f).get("quotes")
        return [(q[0], q[1]) for q in found if isinstance(q, list) and len(q) == 2 and isinstance(q[0], str)
                and isinstance(q[1], list) and all(isinstance(t, str) for t in q[1])] if isinstance(found, list) else []
    except Exception:
        return []


def quote_freed(span, ids, text, gone, kept):
    """True when the rewrite may lose a line that quotes the owner (`span`, on a line that held `ids`): a token of an
    audit's DONE or STALE line that names the landing reads inside it or holds it (`gone`, 12 or more characters), or
    every id of its line has gone from `text` with a proof (it is none of `kept`, the baseline items the rewrite may not
    drop): the work landed, or he withdrew it. The caller passes the landed tokens only (audit_landed) as `gone`, and
    judges `kept` against them, so an audit line that names no landing frees neither path."""
    fs = fold(span)
    if any(len(ft) >= 12 and (ft in fs or fs in ft) for ft in map(fold, gone)):
        return True
    return bool(ids) and all(t not in kept and not _held(text, t) for t in ids)


def absent_items(base, after_text, gone=()):
    """The baseline tokens `after_text` lacks and `gone` does not free, in baseline order."""
    return [t for t in base if t not in gone and not _held(after_text, t)]


def judge_items(base, after_text, gone, resolve):
    """The baseline tokens a rewrite may not drop, in baseline order: those `after_text` lacks that neither `gone` (the
    audit's DONE and STALE tokens) nor a proof frees. `resolve(absent)` returns the subset of the absent tokens that a
    proof frees; it is called only when something is absent. The one judge: Stop calls it with the proofs the guard
    gathered at the write (read_proofs)."""
    absent = absent_items(base, after_text, gone)
    freed = resolve(absent) if absent else set()
    return [t for t in absent if t not in freed]


def read_proofs(sid):
    """The set of tokens the session's .gone file holds: ids a proof frees. Empty when the file is missing or unreadable."""
    try:
        with open(ph.gone_path(sid), "r", encoding="utf-8") as f:
            found = json.load(f)
        return {t for t in found if isinstance(t, str)} if isinstance(found, list) else set()
    except Exception:
        return set()


def write_proofs(sid, tokens):
    """Write the .gone file, a JSON list of `tokens`, through a temp file."""
    path = ph.gone_path(sid)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(sorted(tokens), f)
    os.replace(tmp, path)


def read_pr_states(numbers, cwd, max_ids=PROOF_MAX_IDS, budget=PROOF_BUDGET, repo=None):
    """{number: OPEN, CLOSED, MERGED, NOTPR or None (unknown)} from one REST read of each number, run PROOF_WORKERS at a
    time and within `budget` seconds, by swlshiv_precompaction's one PR read with a cache of its own (no state file). A
    number past `max_ids` is None. `repo` ("OWNER/NAME") names the repo to read; with none, gh fills it from GH_REPO or the
    checkout. Never raises."""
    numbers = list(dict.fromkeys(numbers))
    out = {n: None for n in numbers}
    todo = numbers[:max_ids]
    if not todo:
        return out
    try:
        importlib.import_module("ci_wake")   # by name, and before the threads: one import, no race
        from concurrent.futures import ThreadPoolExecutor
        cache, now, deadline = {}, time.time(), time.monotonic() + budget

        def read(number):
            try:
                return number, ph._goal_pr_state(number, cwd, cache, now, deadline, repo)
            except Exception:
                return number, None

        with ThreadPoolExecutor(max_workers=min(PROOF_WORKERS, len(todo))) as pool:
            out.update(dict(pool.map(read, todo)))
    except Exception as e:
        sys.stderr.write("reread_check: cannot read PR states: %s\n" % e)
    return out


def inbox_closed(sid, tokens):
    """The `fb-` ids of `tokens` that the session's owner-feedback inbox marks closed, on every line that holds them: an
    id with an open twin, one the inbox lacks, and an unreadable inbox free none. "Closed" is feedback_guard.item's reading."""
    try:
        paths = importlib.import_module("local_time").inbox_paths(sid)
        item = importlib.import_module("feedback_guard").item
        with open(paths[0], "r", encoding="utf-8") as f:
            text = f.read()
    except Exception:
        return set()
    state = {}
    for line in text.split("\n"):
        line = line.rstrip("\r")
        if not line.startswith("- fb-"):
            continue
        found = item(line)
        ids = [found[0]] if found else re.findall(r"\bfb-\d+(?:-\d+)+\b", line)
        for each in ids:
            state[each] = state.get(each, True) and bool(found and found[3])
    return {t for t in tokens if state.get(t) is True}


def repo_names(own, cwd):
    """The lowercase bare names of the repos of `own`'s owner (an (owner, repo) pair), minus `own`'s own, from one gh read:
    a set, empty when the list names no other repo. None (UNKNOWN) when `own` is unknown or the read fails. Never raises."""
    try:
        if not own:
            return None
        rc, out, _err = importlib.import_module("ci_wake").gh(
            ["repo", "list", own[0], "--limit", str(PROOF_NAMES_LIMIT), "--json", "name"], cwd, PROOF_NAMES_TIMEOUT)
        if rc != 0:
            return None
        found = json.loads(out)
        names = {each["name"].lower() for each in found if isinstance(each, dict) and isinstance(each.get("name"), str)}
        return names - {own[1].lower()}
    except Exception:
        return None


def names_a_repo(words, names):
    """True when `words` (swlshiv_precompaction.line_words of a line, or the words PreCompact stored) hold the bare name of a repo
    in `names` (repo_names). A repo named like a common word keeps a `#N` on a line that holds it: the doubt keeps."""
    return not names.isdisjoint(words)


def gather_proofs(sid, after_text, cwd):
    """Called by the guard on a write to the session's handoff, only while the rewrite flag exists. Looks up each baseline
    `#N` the text drops (a REST read, in parallel) and each `fb-` id (the inbox), and keeps the ids a proof frees in the
    .gone file, which Stop reads (judge_items). A `#N` with a line that names another repository is not freed: by an
    owner/repo pair or a URL (PreCompact's `foreign` list), or by the bare name of another of the owner's repos (the
    repo_names read, made once beside the PR reads). Returns the
    warnings for the write: each distinct `#N` the text keeps under the stand section that REST shows merged. Cost: 0 gh
    calls when nothing is dropped and the stand section holds no `#N`; else one REST read per distinct `#N` dropped or
    kept under the stand section (none for an id already proved, at most PROOF_MAX_IDS), plus one repo_names read. A
    failed read frees nothing and warns of nothing. Never raises."""
    try:
        if ph is None or not os.path.isfile(ph.rewrite_flag_path(sid)):
            return []
        base, foreign, words = baseline(sid) or ([], [], {})
        known = read_proofs(sid)
        dropped = [t for t in absent_items(base, after_text) if t not in known]
        prs = [t for t in dropped if t.startswith("#") and t not in foreign]
        fbs = [t for t in dropped if t.startswith("fb-")]
        own = ph.own_repo(cwd)
        stand, name = {}, ph.stand_section()
        for line in ph.section_lines(after_text, name) if name else []:
            if not ph.names_other_repo(line, own):
                for m in ph._KEPT_PR.finditer(line):
                    stand.setdefault(m.group(0), []).append(line)
        numbers = [int(t[1:]) for t in prs + list(stand)]
        if numbers:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=1) as one:
                asked = one.submit(repo_names, own, cwd)   # beside the PR reads, so it adds no wait of its own
                states = read_pr_states(numbers, cwd)
                names = asked.result()
        else:
            states, names = {}, None
        done = [t for t in prs if states.get(int(t[1:])) in ("MERGED", "CLOSED")]
        merged = [t for t in stand if states.get(int(t[1:])) == "MERGED"]

        def foreign_words(found):
            return names_a_repo(found, names)

        # A dropped `#N` is freed only when the names are known and the words PreCompact stored for it name no other repo.
        # No names (a failed read, an unknown owner) or no stored words (past a cap) is UNKNOWN: the id stays.
        proven = {t for t in done if names is not None and t in words and not foreign_words(words[t])}
        proven |= inbox_closed(sid, fbs) if fbs else set()
        if proven:
            write_proofs(sid, known | proven)
        return ["%s shows merged on GitHub, yet the handoff still keeps it under `%s`. Move it to what is done, or say it "
                "is merged." % (t, name) for t in merged
                if names is None or not any(foreign_words(ph.line_words(line)) for line in stand[t])]
    except Exception as e:
        sys.stderr.write("reread_check: drop proofs: %s\n" % e)
        return []


def _remove(path):
    """Delete one file; a file that is already gone, or cannot be removed, is no error here."""
    try:
        os.remove(path)
    except OSError:
        pass


def rewrite_check(payload):
    """Judge the rewritten handoff once the audit spawn has set the rewrite flag. Returns the Stop block's reason, or
    "" to pass. Required in the handoff: the `#N`, `fb-`, `step:`, `lane:` and `plan:` ids it held at PreCompact (the
    state file's baseline), the tokens the audit's MISSING list names, the quoted spans of his words that the old handoff
    held (read_quotes; quote_freed says when one may go), and the jobs and agents that ran when the rewrite was written
    (stall_watch.scan_jobs, minus the audit agents). A baseline token may go when the audit's DONE or STALE list names it, when the guard's proof
    at the write frees it (the .gone file; judge_items is the one judge), or, for a `plan:` id, when the record branch no
    longer gives the plan. An audit reply the transcript cannot give leaves the baseline and the
    live jobs, and no token may go on the audit's word. It stays quiet while an audit agent itself runs. A state file with no usable
    baseline passes and clears the flag, with one line on stderr. A pass clears the flag and the .gone file. A block stamps the flag with
    the handoff's hash, and a Stop with stop_hook_active true on that same text passes. So it blocks once per Stop
    chain: a Stop without stop_hook_active judges the text again, and a changed text blocks again. Makes no REST call.
    Never raises."""
    try:
        sid = payload["session_id"]
        flag = ph.rewrite_flag_path(sid)
        try:
            with open(ph.handoff_path(sid), "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            return ""
        seen = "blocked:" + hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()
        if payload.get("stop_hook_active"):
            try:
                if rewrite_state(flag) == seen:
                    return ""   # one block per chain: this handoff is the one the last block judged
            except OSError:
                pass
        found = baseline(sid)
        if found is None:
            os.remove(flag)
            sys.stderr.write("reread_check: the handoff baseline that PreCompact stores is unreadable, "
                             "so the rewrite is not judged\n")
            return ""
        base = found[0]
        path = payload.get("transcript_path")
        parsed, agents, live, scans = None, set(), [], None
        if isinstance(path, str) and path:
            scans = _scan_audits(path, True)
            parsed = audit_reply(path, scans)[1] if scans else None
            agents = {s["agent"] for s in (scans or {}).values() if s["agent"]}
            try:
                # By name, not an import statement: only this Stop process reads the jobs, and the guard that imports
                # this file never runs stall_watch (hooks/test_guard.py's macOS arm check follows import statements).
                jobs = importlib.import_module("stall_watch").scan_jobs(path)[0]
                try:
                    written = os.path.getmtime(ph.handoff_path(sid))
                except OSError:
                    written = None
                # A job that began after the rewrite was written was not there to keep: only the ones that ran then count.
                live = [j for j, info in jobs.items() if j in agents
                        or written is None or info[3] is None or info[3] <= written]
            except Exception as e:
                sys.stderr.write("reread_check: cannot read the running jobs: %s\n" % e)
        if any(a in live for a in agents):
            return ""   # an audit has not reported: nothing to judge against yet
        audit_gone = {t for key in ("DONE", "STALE") for t in (parsed or {}).get(key, [])}
        kept = judge_items(base, text, audit_gone, lambda absent: read_proofs(sid) | gone_plans(absent, payload.get("cwd")))
        need = [(t, "base") for t in kept]
        need += [(t, "missing") for t in (parsed or {}).get("MISSING", [])]
        need += [(t, "live") for t in live if t not in agents]
        quotes = read_quotes(sid)
        if quotes:
            # A quote goes only when its work landed or he withdrew it, so an audit token on a line that names none
            # frees neither the span nor its ids: the ids are judged again against the landed tokens alone.
            landed = audit_landed(scans)
            kept_quotes = judge_items(base, text, landed,
                                      lambda absent: read_proofs(sid) | gone_plans(absent, payload.get("cwd")))
            need += [(q, "quote") for q, ids in quotes if not quote_freed(q, ids, text, landed, kept_quotes)]
        lacking = list(dict.fromkeys((t, REWRITE_WHY[why]) for t, why in need if not _held(text, t)))
        if not lacking:
            os.remove(flag)
            _remove(ph.gone_path(sid))
            return ""
        with open(flag, "w", encoding="utf-8") as f:
            f.write(seen)
        shown = cut_list.joined(["`%s` (%s)" % pair for pair in lacking], REWRITE_SHOWN, "; ")
        why_none = "" if parsed else " (the audit's reply could not be read, so none may go on its account)"
        return ("The handoff you rewrote after compaction leaves out %d item(s) that must stay: %s. "
                "Remedy: write the whole handoff again and keep each token, in a few words on its line. A token may go "
                "only when the audit's DONE or STALE list names it%s, when the guard proved it done at your write (GitHub "
                "shows its pull request merged or closed, or the owner-feedback inbox marks it closed), when it is a "
                "`plan:` pointer whose plan the record branch no longer holds, or when it is a job that no longer runs. "
                "A line that quotes the owner stays in his words, never cut or reworded, until its work landed or he "
                "withdrew it. If none of that holds, keep the token for this one rewrite. If the size limit leaves no room, "
                "summarize text, never drop a token. (decision precompact-handoff)"
                % (len(lacking), shown, why_none))
    except Exception as e:
        sys.stderr.write("reread_check: rewrite check: %s\n" % e)
        return ""


# Plan pointers (decision precompact-handoff, item 20). A plan's read file holds the {ranges, digest} that the handoff's
# re-read flag holds, so a changed plan is unread again by the same digest test.
def plan_lines(data):
    """A plan's lines, as split_lines counts them, with CRLF read as LF so a Windows checkout of the plan matches."""
    return split_lines(data.replace(b"\r\n", b"\n"))


def plans_owed(payload):
    """The session id when this is the main session's event after a compaction, else ""."""
    sid = payload.get("session_id")
    if ph is None or not sid or not isinstance(sid, str) or from_agent(payload):
        return ""
    return sid if os.path.isfile(ph.plans_flag_path(sid)) else ""


def mark_plan_read(sid, slug, data):
    """Record a read of the whole plan whose text is `data`."""
    lines = plan_lines(data)
    write_flag(sid, handoff_digest(lines), [(1, len(lines))], path=ph.plan_read_path(sid, slug))


def note_plan_copy_read(payload):
    """A Read of a checked-out copy of a pointed plan (`.../plans/<slug>.md`): add the lines it covers, under the digest
    of the copy read. A stale copy has another digest than the record branch's text, so it reads nothing there."""
    sid = plans_owed(payload)
    tool_input = payload.get("tool_input") or {}
    path = tool_input.get("file_path")
    if not sid or not isinstance(path, str):
        return
    folder, name = os.path.split(path)
    slug = name[:-len(".md")]
    if os.path.basename(folder) != "plans" or not name.endswith(".md") or slug not in ph.plan_pointers(sid):
        return
    with open(os.path.join(payload.get("cwd") or "", path), "rb") as f:
        lines = plan_lines(f.read())
    digest, kept = handoff_digest(lines), ph.plan_read_path(sid, slug)
    got = read_range(tool_input, lines)
    if got:
        write_flag(sid, digest, read_flag(sid, digest, kept)[0] + [got], path=kept)


def note_plan_show(payload):
    """The main session's bare `git [-C <dir>] show origin/<record branch>:plans/<slug>.md` reads that plan: no pipe,
    redirect, chain, substitution or background run. The guard calls this once the call is allowed. Never raises."""
    try:
        tool_input = payload.get("tool_input")
        command = tool_input.get("command") if isinstance(tool_input, dict) else None
        if payload.get("tool_name") not in ("Bash", "PowerShell") or not isinstance(command, str):
            return
        command = command.strip()
        if _AUDIT_SHELL_ACTIVE.search(command) or tool_input.get("run_in_background"):
            return
        sid = plans_owed(payload)
        if not sid:
            return
        from guard_core import layout_module
        # The record branch keeps plans in the layout's legacy folder, whether or not the checkout has rolled out.
        folder = layout_module().legacy("plans") + "/"
        if folder not in command:
            return
        words, where = shlex.split(command), payload.get("cwd") or os.getcwd()
        if words[:2] == ["git", "-C"] and len(words) > 3:
            where, words = os.path.join(where, words[2]), ["git"] + words[3:]
        if len(words) != 3 or words[:2] != ["git", "show"]:
            return
        asked = re.fullmatch(r"(?:refs/remotes/)?(origin/[^:]+):%s([\w-]+)\.md" % re.escape(folder), words[2])
        if not asked or asked.group(2) not in ph.plan_pointers(sid):
            return
        ref, texts = ph.record_plans([asked.group(2)], where)
        if asked.group(1) == ref and asked.group(2) in texts:
            mark_plan_read(sid, asked.group(2), texts[asked.group(2)])
    except Exception as e:
        sys.stderr.write("reread_check: plan read: %s\n" % e)


def unread_plans(payload):
    """(record ref, slugs): the pointed plans that this spawn's brief names, by `plan:<slug>` or `plans/<slug>.md`, and
    whose current text on the record branch the main session has not read since the compaction. A plan the branch does
    not give owes nothing. At most one git start, and none when the brief names no pointed plan. Never raises."""
    try:
        sid = plans_owed(payload)
        prompt = (payload.get("tool_input") or {}).get("prompt") if sid else None
        if not isinstance(prompt, str):
            return "", []
        named = [slug for slug in ph.plan_pointers(sid) if _held(prompt, "plan:" + slug)
                 or re.search(r"(?<![\w-])plans/%s\.md(?!\w)" % re.escape(slug), prompt)]
        if not named:
            return "", []
        ref, texts = ph.record_plans(named, payload.get("cwd"))
        unread = []
        for slug, data in texts.items():
            lines = plan_lines(data)
            if unread_ranges(read_flag(sid, handoff_digest(lines), ph.plan_read_path(sid, slug))[0], len(lines)):
                unread.append(slug)
        return ref, unread
    except Exception as e:
        sys.stderr.write("reread_check: plan check: %s\n" % e)
        return "", []


def gone_plans(tokens, cwd):
    """The `plan:` tokens of `tokens` whose plan the record branch does not hold: a rewrite may drop them. A failed git
    read proves nothing gone, so it frees none. One git start, and none when `tokens` holds no `plan:` token."""
    slugs = [t[len("plan:"):] for t in tokens if t.startswith("plan:")]
    ref, texts = ph.record_plans(slugs, cwd) if slugs else ("", {})
    return {"plan:" + slug for slug in slugs if ref and slug not in texts}


def from_agent(payload):
    """True when the hook fired inside an agent: `agent_id` on the payload, or a transcript_path with a `subagents`
    folder segment (the agent's own file, own_session.agent_transcript_dir). An agent shares its parent's
    session_id, so only the main session's own events may touch the session's flags. Never raises."""
    try:
        if payload.get("agent_id"):
            return True
        tp = payload.get("transcript_path")
        return isinstance(tp, str) and "subagents" in re.split(r"[\\/]+", tp)
    except Exception:
        return False


def note_read(sid, flag, tool_input):
    """Add the lines this Read covers to the flag file, and remove the flag once the ranges cover every line. A handoff
    that cannot be read clears the flag: there is nothing left to read."""
    try:
        lines = handoff_lines(ph.handoff_path(sid))
        digest = handoff_digest(lines)
        ranges, agent = read_flag(sid, digest)   # a rewrite changed the text: earlier reads count for none of it
        got = read_range(tool_input, lines)
        if got:
            ranges.append(got)
        if not unread_ranges(ranges, len(lines)):
            os.remove(flag)
        else:
            write_flag(sid, digest, ranges, agent)
    except OSError:
        if os.path.isfile(flag):
            os.remove(flag)


def main():
    if ph is None:
        return 0
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except Exception:   # bad JSON, or a read that fails
        return 0
    sid = payload.get("session_id") if isinstance(payload, dict) else None
    if not sid or not isinstance(sid, str):
        return 0
    args = sys.argv[1:]
    try:
        flag = ph.reread_flag_path(sid)
        audit_flag = ph.audit_flag_path(sid)   # inside the try: a stale sibling without it must still exit 0
        if "--post-compact" in args:
            if from_agent(payload):
                return 0
            os.makedirs(os.path.dirname(flag), exist_ok=True)
            with open(flag, "w", encoding="utf-8") as f:
                f.write("1")
            if audit_flag_state(sid) != ph.AUDIT_PAUSED:   # PostCompact keeps a pause
                with open(audit_flag, "w", encoding="utf-8") as f:
                    f.write("1")
            with open(ph.plans_flag_path(sid), "w", encoding="utf-8") as f:
                f.write("1")
            for stale in (ph.rewrite_flag_path(sid), ph.gone_path(sid)):
                try:   # the last compaction's rewrite flag would judge against a baseline this compaction replaces
                    os.remove(stale)
                except OSError:
                    pass
        elif "--pre-read" in args:
            if from_agent(payload):
                return 0
            tool_input = payload.get("tool_input") or {}
            fp = tool_input.get("file_path")
            if isinstance(fp, str) and fp and names_handoff(fp, sid):
                if os.path.isfile(flag):
                    note_read(sid, flag, tool_input)
            else:
                note_plan_copy_read(payload)
        elif "--stop" in args:
            if from_agent(payload):
                return 0   # an agent's Stop shares its parent's session_id and flags: the parent's orders are not its own
            if (not payload.get("stop_hook_active") and os.path.isfile(flag)
                    and os.path.isfile(ph.handoff_path(sid))):
                print(json.dumps({"decision": "block", "reason": (
                    "Context was compacted and you have not re-read your handoff. Read %s "
                    "now, then continue. (decision precompact-handoff)" % ph.handoff_path(sid))}))
            elif not payload.get("stop_hook_active") and audit_pending(payload):
                print(json.dumps({"decision": "block", "reason": audit_reason(ph.handoff_path(sid))}))
            else:
                # A sent audit: the turn may end while its agent runs (its end wakes the session). A report or an end
                # notice opens the hold and the rewrite check below judges the rewrite; a denied spawn owes the audit again.
                state, handoff, _agent = audit_held(payload)
                if state == "owed":
                    print(json.dumps({"decision": "block", "reason": audit_reason(handoff)}))
                elif state == "paused":
                    print(json.dumps({"systemMessage": AUDIT_PAUSED_NOTICE}))
                elif state != "held" and os.path.isfile(ph.rewrite_flag_path(sid)):
                    reason = rewrite_check(payload)
                    if reason:
                        print(json.dumps({"decision": "block", "reason": reason}))
    except Exception as e:
        sys.stderr.write("reread_check: %s\n" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
