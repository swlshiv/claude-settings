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
  the ids it held at PreCompact, the audit's MISSING items, each running job or agent, and each pull request the
  session opened that GitHub does not show merged or closed.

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
      first non-blank line carries the audit marker (shared_names.EXPLORE_AUDIT_MARKER, `Audit:`) and that names
      the session's transcript path (the payload's transcript_path, compared as a string; the brief that
      `swlshiv_precompaction.py --audit-brief` prints does). A payload with no transcript_path is judged by the marker
      alone. audit_mark_sent(payload) writes `sent` into the audit flag (no transcript_path: it clears at once, as
      audit_clear does); the guard's main() calls it when judge() returns, or when a later rule crashes after the spawn
      was marked. audit_held(payload) is the hold: while the flag reads `sent` it reads the transcript once and either
      opens (audit_clear drops the flag and sets the rewrite flag, <sid>.rewrite), re-owes a denied spawn, or holds the
      call until the agent's report or its `completed` notice. It pauses (the flag reads `paused`) when the agent is silent
      for AUDIT_SILENCE_SECONDS, a TaskStop of it is in the transcript, its notice ends failed, killed or stopped with no
      report, the transcript cannot be read, or the flag refuses a write. A later `Audit:` spawn undoes no stop and no
      such end. No path ends a pause: the owner's override lifts
      one refusal and the flag stays `paused`. A Stop while it holds prints nothing; while paused it prints a systemMessage.
  --stop (Stop), with the audit flag cleared and the rewrite flag set: judges the rewritten handoff (rewrite_check).
      Required: each `#N`, `fb-`, `step:` and `lane:` id the handoff held at PreCompact (the baseline in the state file),
      each token the audit's MISSING list names, and each job or agent that still runs (stall_watch.scan_jobs). A token
      the audit's DONE or STALE list names may go, and so may a `#N` or `fb-` id the guard proved done at the write
      (<sid>.gone: gather_proofs; REST shows the PR merged or closed, the owner-feedback inbox marks the id closed). It stays quiet while the audit agent
      itself still runs. A passing check, or a baseline that is unreadable, clears the rewrite flag. Its one REST read is
      of each opened pull request the handoff does not name (open_opened).
  --stop (Stop)  with the flag set and the handoff file present, prints
      {"decision": "block", "reason": ...} naming the handoff path. Exits quietly on
      stop_hook_active, so it cannot loop. The flag stays set until the handoff is read,
      so it refuses once per turn. SessionEnd (clear) deletes both flags.

Never exits 2: bad stdin, a failed import of the sibling swlshiv_precompaction, and every
other failure exit 0. Importing this module never exits: without the sibling,
`unread_handoff` and `audit_pending` return "".
"""
import hashlib
import importlib
import json
import os
import re
import shlex
import sys
import threading
import time
from datetime import datetime, timezone

try:
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    from shared_names import SHELL_TOOLS  # the one home of the shell tool names
except ImportError:  # as for each sibling below
    SHELL_TOOLS = ("Bash", "PowerShell")

try:
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import swlshiv_precompaction as ph  # one home for the handoff and flag paths
except Exception as e:
    ph = None
    sys.stderr.write("reread_check: cannot import swlshiv_precompaction: %s\n" % e)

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
PH_NAMES = ("same_dir", "handoff_path", "reread_flag_path", "config_dir", "SCRIPT_NAME")
if ph is not None and any(not hasattr(ph, name) for name in PH_NAMES):
    sys.stderr.write("reread_check: swlshiv_precompaction lacks %s\n" % ", ".join(
        name for name in PH_NAMES if not hasattr(ph, name)))
    ph = None

try:
    # The audit marker's one home is shared_names.py: its first-line audit row of BRIEF_MARKERS, which the guard's
    # marker_hits reads too. This reader compiles that row, so the two cannot drift.
    from shared_names import BRIEF_MARKERS, EXPLORE_AUDIT_MARKER
    AUDIT_ROW = re.compile(next(rx for kind, rx, position in BRIEF_MARKERS
                                if kind == "audit" and position == "first-line"))
except Exception as e:
    AUDIT_ROW = EXPLORE_AUDIT_MARKER = None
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
    "The handoff audit is paused: its agent was silent, stopped or lost. No time releases it, and a plain message "
    "lifts nothing. `override compaction-audit`, typed by the owner, lifts one refusal; the audit stays paused. "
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
        stall = importlib.import_module("stall_watch")   # by name, as _scan_audit does: the guard never runs it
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
    """(state, handoff path, audit agent id) for the main session's call while its audit flag reads `sent` or `paused`.
    A paused flag reads no transcript. A sent one that is gone at the read-write open (a parallel check cleared it) gives
    ("", "", None) and writes nothing. Else it reads the transcript once (audit_state) and acts on the outcome:
      reported or gone (a reply, the agent's `completed` notice, or no spawn after the last compact_boundary):
        audit_clear, and ("", "", None);
      denied (the spawn's own result is an error): the flag is written back as owed, and ("owed", path, None);
      running: ("held", path, agent) while the agent has written within AUDIT_SILENCE_SECONDS (audit_silent), else the
        flag is written `paused` and the state is ("paused", path, agent);
      lost (stopped, or ended with no report), unreadable transcript, a `sent` flag that refuses a write (a pause could
        not be recorded, so it is read as paused), or any failure here: paused (decision precompact-handoff, item 21).
      The hold has no release by time: only a report or a `completed` notice ends a running one. Nothing ends a paused
      one: an owner override lifts one refusal.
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
        outcome, spawned, agent = audit_state(path) if isinstance(path, str) and path else ("unreadable", None, None)
        if outcome == "denied":
            with open(ph.audit_flag_path(sid), "w", encoding="utf-8") as f:
                f.write("1")
            return ("owed", ph.handoff_path(sid), None)
        if outcome == "running" and not audit_silent(payload, spawned, agent):
            return ("held", ph.handoff_path(sid), agent)
        if outcome in ("running", "lost", "unreadable"):
            audit_pause(sid)
            return ("paused", ph.handoff_path(sid), agent)
        audit_clear(payload)
        return none
    except Exception:
        if isinstance(sid, str) and sid:
            audit_pause(sid)   # a hold that cannot be read stops the session: it must never release itself
            return ("paused", ph.handoff_path(sid), None)
        return none


def audit_agent(payload):
    """The background audit agent's id, read from the session transcript, else None. One transcript read. Never raises."""
    try:
        path = payload.get("transcript_path")
        return audit_state(path)[2] if isinstance(path, str) and path else None
    except Exception:
        return None


def _esc(text):
    return text.replace("%", "%%")


# The one remedy text for an owed audit. The Stop block uses it, and so does the guard's compaction-audit refusal
# (guard.COMPACTION_AUDIT_REASON), so the two cannot drift. It holds one `%s`: the handoff path.
AUDIT_OWED = "context was compacted and the handoff audit is still owed. "
# The audit helper's command, in the form the remedy prints. The guard's compaction-audit rule lets that exact text
# through, and the calls audit_helper_allows reads as the same one.
_AUDIT_NAME = getattr(ph, "SCRIPT_NAME", "")
_AUDIT_CONFIG_DIR = os.path.abspath(ph.config_dir()) if ph is not None else ""
_AUDIT_OWN_SCRIPT = os.path.join(os.path.dirname(os.path.realpath(__file__)), _AUDIT_NAME)
# The top-level installed file keeps its path across a reinstall, while this file's own folder is numbered by install.
# It is printed unresolved: its link target is numbered too.
_AUDIT_TOP_SCRIPT = os.path.join(_AUDIT_CONFIG_DIR, "hooks", _AUDIT_NAME) if ph is not None else ""
AUDIT_HELPER_SCRIPT = _AUDIT_TOP_SCRIPT if os.path.isfile(_AUDIT_TOP_SCRIPT) else _AUDIT_OWN_SCRIPT
AUDIT_HELPER_HEAD = 'python3 "' + AUDIT_HELPER_SCRIPT + '" --audit-brief --handoff "'
# The folders, under the config folder, where an install keeps its own copy of the helper. A refusal printed before a
# reinstall names one of these. `#` stands for an install id, which is all digits.
_AUDIT_INSTALL_FOLDERS = (("installs", "#", "hooks"), ("installs", "#", "hooks", "guard.d", "#"),
                          ("hooks", "guard.d", "#"))
# Any character a shell would act on outside plain words: chaining, pipes, redirects, substitution, subshells, a new line.
_AUDIT_SHELL_ACTIVE = re.compile(r"[;&|<>$`()\r\n]")


def audit_helper_command(handoff):
    """The helper command with the handoff path filled in: the exact text the remedy prints."""
    return AUDIT_HELPER_HEAD + handoff + '"'


def _audit_script_allowed(script):
    """True when `script` is an absolute path to the helper: this folder's copy, the installed top-level file, or an
    existing copy in one of the config folder's own install folders. The install folders are matched on the real path,
    so a link that leads out of them is not one."""
    if not os.path.isabs(script):
        return False
    real = os.path.normcase(os.path.realpath(script))
    if real == os.path.normcase(os.path.realpath(_AUDIT_OWN_SCRIPT)):
        return True
    if not os.path.isfile(script) or not _AUDIT_CONFIG_DIR:
        return False
    if os.path.isfile(_AUDIT_TOP_SCRIPT) and real == os.path.normcase(os.path.realpath(_AUDIT_TOP_SCRIPT)):
        return True
    root = os.path.join(os.path.normcase(os.path.realpath(_AUDIT_CONFIG_DIR)), "")
    if not real.startswith(root):
        return False
    parts = real[len(root):].split(os.sep)
    if parts[-1] != os.path.normcase(_AUDIT_NAME):
        return False
    return any(len(parts) == len(folder) + 1
               and all(part.isdigit() if want == "#" else part == want for want, part in zip(folder, parts))
               for folder in _AUDIT_INSTALL_FOLDERS)


def audit_helper_allows(command, handoff):
    """True when `command` is the remedy's helper call: the printed text, or the same four words spelled with other
    quotes, through a symlink, or naming another copy of the helper that _audit_script_allowed takes, such as the one
    an earlier install printed. Argv is exactly `python3 <script> --audit-brief --handoff <handoff>`, and the handoff is
    this session's. Beyond the printed text, no shell operator or substitution may appear anywhere, so nothing else
    runs."""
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
    return _audit_script_allowed(words[1])


AUDIT_REMEDY = (
    "Remedy: print the brief with `" + _esc(AUDIT_HELPER_HEAD) + "%s\"`. That command should run alone, in its own call: not chained, "
    "and not beside another call. Then spawn one Explore agent on Sonnet with "
    "exactly that brief, whose first line is `" + _esc(EXPLORE_AUDIT_MARKER or "Audit:") + "` (step 3 of the handoff "
    "prompt). The brief names this session's transcript path, and a spawn whose brief does not name it clears nothing. "
    "If the agent runs in the background, end your turn: its end wakes you. "
    "If its report is already in the result, rewrite the handoff from it now.")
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
    """(heading, line, tokens) for each heading line and each line under one, in the audit's reply `text`."""
    cur = None
    for line in text.splitlines():
        found = _HEADING.match(line)
        if found:
            cur = found.group(1).upper()
            yield cur, line, _item_tokens(cur, found.group("inline") or "")
        elif cur:
            yield cur, line, _item_tokens(cur, line)


def parse_audit(text):
    """{heading: [backticked tokens]} for the audit's reply: a line that is a MISSING, STALE or DONE heading (see
    _HEADING) starts a list, and each token in backticks after it, on the heading line or the lines below, joins that
    list (a MISSING line adds its first token only). None when the text has no heading."""
    lists = {}
    for heading, _line, tokens in _walk(text):
        lists.setdefault(heading, []).extend(tokens)
    return lists or None


# A word that shows the work ended, and the same word after a negation in its clause, such as `never landed`.
_LANDING = r"\b(?:merged|landed|closed|answered|withdr[ae]wn?)\b"
_LANDING_WORDS = re.compile(_LANDING, re.IGNORECASE)
_NOT_LANDED = re.compile(r"(?:\b(?:never|not|no|nothing|nor|without)\b|n't\b)[^,.;:()]*?" + _LANDING, re.IGNORECASE)


_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s")
_PR_NAMED = re.compile(r"(?:#|\bPR\s*#?|\bpull request\s*#?|/pull/)(\d+)", re.IGNORECASE)


def _names_other_pr(line, token):
    """True when `line` names a PR number that `token` does not. A backticked token with a landing word right after it is
    its own claim, not a number this line's landing names."""
    rest = re.sub(r"`[^`]*`(?=\s+%s)" % _LANDING, " ", line, flags=re.IGNORECASE)
    return bool(set(_PR_NAMED.findall(rest)) - set(_PR_NAMED.findall(token)))


def done_landed(text):
    """The first token of each of the reply's DONE list items that says in words, outside its backticks, that the work
    landed, and names no PR number but the token's own. A prose line, a heading line, a STALE line, a PR number alone, a
    negated landing word and a later token on the line count for nothing. Only such a token frees a line that quotes the
    owner (quote_freed)."""
    out = set()
    for heading, line, tokens in _walk(text):
        if heading == "DONE" and tokens and _LIST_ITEM.match(line) and not _names_other_pr(line, tokens[0]):
            rest = fold(re.sub(r"`[^`]*`", " ", line))
            if _LANDING_WORDS.search(rest) and not _NOT_LANDED.search(rest):
                out.update(tokens[:1])
    return out


def _new_scan(tu=None, spawned=None):
    return {"tu": tu, "agent": None, "texts": [], "spawned": spawned, "error": False, "answered": False,
            "noticed": False, "lost": False, "agents": set(), "stops": set(), "stopped": False}


def _parse_time(value):
    """A transcript record's timestamp as a timezone-aware datetime, None when it is missing or does not parse."""
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def last_compaction(transcript):
    """The time of the last compact_boundary record in `transcript`, None when there is none or it cannot be read.
    Reads only the lines that name the record type. Never raises."""
    found = None
    try:
        with open(transcript, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if "compact_boundary" not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict) and rec.get("type") == "system" and rec.get("subtype") == "compact_boundary":
                    found = _parse_time(rec.get("timestamp"))
    except (OSError, TypeError):
        return None
    return found


def _scan_audit(transcript, by_path, start=0):
    """One pass over `transcript`: the facts about the session's newest audit spawn after the last compact_boundary.
    {tu, agent, texts, spawned, error, answered, noticed, lost, agents, stops, stopped}: the spawn's tool_use id, the
    background agent's id (None for a foreground spawn), the reply texts, the spawn record's time, whether its own
    result is an error, whether a result arrived, and whether the agent's own first terminal notice reads `completed`
    (noticed) or not (lost; stall_watch.closed_by_notice). The last three span every audit spawn since that boundary, so
    a later spawn erases none: the background agent ids, the session's TaskStop call ids, and `stopped`, true once a
    TaskStop stopped one of those agents (stall_watch.stopped_ids) or a spawn that a later one replaced had ended lost
    with no reply. stall_watch is loaded by name, only once a line names an agent.
    `by_path` keeps audit_spawn's path test; off, the marker alone finds the spawn. None when the transcript cannot be
    read. The pass starts at byte `start`. Never raises."""
    seen = _new_scan()
    stall = None
    try:
        with open(transcript, "rb") as f:
            f.seek(start)
            for line in f:
                tu = seen["tu"]
                call = b"tool_use" in line and any(b'"%s"' % name.encode() in line for name in SPAWN_NAMES)
                if not call and b"compact_boundary" not in line \
                        and not (tu and (tu.encode() in line or any(a.encode() in line for a in seen["agents"]))):
                    continue
                try:
                    rec = json.loads(line)
                    content = rec["message"]["content"] if isinstance(rec.get("message"), dict) else None
                except Exception:
                    continue
                if BLOB_TYPE and rec.get("type") == BLOB_TYPE:   # a request blob copies the spawn and the reply text
                    continue
                if rec.get("type") == "system" and rec.get("subtype") == "compact_boundary":
                    seen = _new_scan()   # an older compaction's spawn and report do not count
                    continue
                blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
                answered = False
                for b in blocks:
                    if b.get("type") == "tool_use" and audit_spawn(
                            {"tool_name": b.get("name"), "tool_input": b.get("input"),
                             "transcript_path": transcript if by_path else None}, SPAWN_NAMES):
                        earlier = seen
                        seen = _new_scan(b.get("id"), _parse_time(rec.get("timestamp")))
                        seen["agents"], seen["stops"] = earlier["agents"], earlier["stops"]
                        seen["stopped"] = earlier["stopped"] or (earlier["lost"] and not _parsed_reply(earlier["texts"]))
                    elif seen["agents"] and b.get("type") == "tool_use" and b.get("name") == "TaskStop":
                        seen["stops"].add(b.get("id"))
                    elif b.get("type") == "tool_result" and b.get("tool_use_id") in seen["stops"]:
                        # Only the result says the stop worked. By name, as below.
                        stall = stall or importlib.import_module("stall_watch")
                        if seen["agents"].intersection(stall.stopped_ids(b.get("content"))):
                            seen["stopped"] = True
                    elif seen["tu"] and b.get("type") == "tool_result" and b.get("tool_use_id") == seen["tu"]:
                        answered = True
                        seen["answered"] = True
                        seen["error"] = seen["error"] or b.get("is_error") is True
                        seen["texts"].append(_text(b.get("content")))
                        result = rec.get("toolUseResult")
                        if isinstance(result, dict) and result.get("isAsync") is True \
                                and isinstance(result.get("agentId"), str):
                            seen["agent"] = result["agentId"]
                            seen["agents"].add(result["agentId"])
                agent = seen["agent"]
                if agent and not answered and agent.encode() in line:   # the background agent's own report
                    note = rec.get("attachment")
                    text = _text(content) or (note.get("prompt") if isinstance(note, dict) else "")
                    seen["texts"].append(text)
                    if isinstance(text, str) and text and not (seen["noticed"] or seen["lost"]):
                        try:
                            # By name, not an import statement (see rewrite_check): the guard that imports this file
                            # never runs stall_watch.
                            stall = stall or importlib.import_module("stall_watch")
                            seen["noticed"] = agent in stall.closed_by_notice(text, ends=("completed",))
                            seen["lost"] = not seen["noticed"] and agent in stall.closed_by_notice(text)
                        except Exception:
                            pass
        return seen
    except Exception:
        return None


def _reply_text(texts):
    """The newest of `texts` that parses as an audit reply, else ""."""
    return next((t for t in reversed(texts) if isinstance(t, str) and parse_audit(t)), "")


def _parsed_reply(texts):
    return parse_audit(_reply_text(texts))


def _audit_read(transcript, start=0):
    """(agent id, reply text) for the session's newest audit spawn in `transcript` after its last compact_boundary:
    the agent id when that spawn launched a background agent (else None), and its reply, taken from the spawn's own tool
    result or, for a background agent, from a later record that names the agent id. (None, "") when the transcript holds
    no such spawn or its reply cannot be read. Never raises."""
    seen = _scan_audit(transcript, True, start)
    if not seen:
        return None, ""
    return seen["agent"], _reply_text(seen["texts"])


def audit_reply(transcript, start=0):
    """(agent id, parsed lists) of _audit_read: parse_audit of the reply, None when there is none. `start` is the byte
    the read begins at, so a spawn or a reply ahead of it does not count."""
    agent, text = _audit_read(transcript, start)
    return agent, parse_audit(text)


def audit_state(transcript):
    """(outcome, spawn time, agent id) for the hold, from one read of `transcript`: its newest `Audit:` spawn after the
    last compact_boundary, found by the marker alone. Outcomes:
      denied     the spawn's own result is an error;
      lost       a TaskStop stopped an audit agent, whatever follows it, a later spawn too; or an end notice reads
                 failed, killed or stopped and no reply parses, a later spawn after it too;
      reported   the reply parses;
      gone       the agent's `completed` notice arrived, a foreground spawn ended with no report, or no spawn follows
                 the boundary;
      unreadable the transcript cannot be read;
      running    none of those. A background agent's launch result (`isAsync`) is not an end: only its own notice is.
    The spawn time is a timezone-aware datetime, None when the record has no usable timestamp. The agent id is the
    background agent's, None for a foreground spawn. Never raises."""
    seen = _scan_audit(transcript, False)
    if not seen:
        return "unreadable", None, None
    if not seen["tu"]:
        return "gone", None, None
    if seen["stopped"]:
        return "lost", seen["spawned"], seen["agent"]
    if seen["error"]:
        return "denied", seen["spawned"], seen["agent"]
    if _parsed_reply(seen["texts"]):
        return "reported", seen["spawned"], seen["agent"]
    if seen["lost"]:
        return "lost", seen["spawned"], seen["agent"]
    if seen["noticed"] or (seen["answered"] and not seen["agent"]):
        return "gone", seen["spawned"], seen["agent"]
    return "running", seen["spawned"], seen["agent"]


_FOLD = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-",
                       "\u2011": "-", "\u2212": "-", "\u00a0": " "})
_ID_PREFIXES = ("step:", "lane:", "plan:")


def fold(text):
    """`text` as two readers of it would compare it: curly quotes straight, dashes plain, and every run of white space
    one space."""
    return " ".join(text.translate(_FOLD).split())


def _places(text, token):
    """Each place where `text` holds `token` as a whole word: `#38731` does not hold `#3873`. A `step:`, `lane:` or `plan:`
    token also ends and starts at a hyphen, so `step:foo-bar` does not hold `step:foo` and `sub-step:foo` does not hold it
    either. Every other token reads as it always did (a hyphen beside it still holds it: `lease-brake` holds `lease`), on
    the folded text (fold), so a quote, a dash or a line break that differs does not hide it."""
    if token.startswith(_ID_PREFIXES):
        lead, end = r"(?<![\w-])", r"(?![\w-])"
    else:
        text, token = fold(text), fold(token)
        lead, end = "(?<!&)" if token.startswith("#") else r"(?<!\w)", r"(?!\w)"
    return re.finditer(lead + re.escape(token) + end, text)


def _held(text, token):
    """True when `text` holds `token` as a whole word (_places)."""
    return any(_places(text, token))


def _count(text, token):
    """How many times `text` holds `token` as a whole word (_places)."""
    return sum(1 for _ in _places(text, token))


# The rewrite flag holds `blocked:` and a digest of the text the last Stop block judged ("1" before any).
# Only its first line is read; an older flag's second line is ignored.
def rewrite_state(flag):
    """The judged text's stamp from the rewrite flag file: its first line. Raises OSError when it cannot be read."""
    with open(flag, "r", encoding="utf-8") as f:
        return f.read().partition("\n")[0]


REWRITE_WHY = {"base": "in the handoff at compaction", "missing": "the audit lists it MISSING",
               "live": "a job or agent that still runs", "quote": "a quote of the owner's words",
               "opened": "a pull request this session opened, not shown merged or closed"}

# The drop proofs the guard gathers at a rewrite write (gather_proofs). One REST read per distinct dropped `#N`, run
# PROOF_WORKERS at a time, at most PROOF_MAX_IDS ids per write (an id past the cap is UNKNOWN and stays). No total
# time: each read stops on the hook's silence window, and the first hung read ends the group (decision hang-stop).
PROOF_WORKERS = 8
PROOF_MAX_IDS = 24
# One more read, once per write that has a `#N` to classify: the names of the repos of this repo's owner
# (`gh repo list OWNER --limit PROOF_NAMES_LIMIT --json name`, one gh call, made beside the PR reads). A bare name of another
# repo among a `#N`'s words makes the id foreign, so it is kept. A failed read, or an owner it cannot name, is UNKNOWN: a
# dropped `#N` stays. A list that is known to name no other repo frees the id as before.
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


def stored_quotes(sid):
    """(quoted spans, handoff text) that PreCompact stored: the quoted spans of the old handoff that are the owner's whole
    words, and that handoff. A part that cannot be read is empty, and says so on stderr."""
    try:
        with open(ph.state_path(sid), "r", encoding="utf-8") as f:
            state = json.load(f)
        text, quotes = state.get("text"), state.get("quotes", [])
    except (OSError, ValueError, AttributeError) as e:
        sys.stderr.write("reread_check: the stored owner quotes are unreadable, so no quote is judged: %s\n" % e)
        return [], ""
    spans = [q[0] for q in quotes if isinstance(q, list) and q and isinstance(q[0], str)] \
        if isinstance(quotes, list) else []
    if not isinstance(quotes, list) or len(spans) != len(quotes):
        sys.stderr.write("reread_check: the stored owner quotes are unreadable in part or in whole; "
                         "an unreadable quote is not judged\n")
    return spans, text if isinstance(text, str) else ""


def quote_freed(span, landed, old_text):
    """True when the rewrite may lose `span`, a quote of the owner: a token of `landed` (done_landed) occurs once in
    `old_text`, the handoff at compaction, and that one place is inside the quote."""
    return any(_count(old_text, t) == 1 and _held(span, t) for t in landed)


def newly_quoted(token, old_text, new_text):
    """True when a double-quoted span of `new_text` that `old_text` does not hold holds `token`. A token with a double
    quote of its own cannot sit inside a span, so it must stand whole between a new pair of quotes."""
    if '"' in fold(token):
        whole = '"%s"' % fold(token)
        return whole in fold(new_text) and whole not in fold(old_text)
    spans = importlib.import_module("handoff_extract").quoted_spans   # by name: the guard never runs it
    return any(_held(span, token) for span in spans(new_text) - spans(old_text))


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


def read_pr_states(numbers, cwd, max_ids=PROOF_MAX_IDS, repo=None):
    """{number: OPEN, CLOSED, MERGED, NOTPR or None (unknown)} from one REST read of each number, run PROOF_WORKERS at a
    time, by swlshiv_precompaction's one PR read with a cache of its own (no state file). A number past `max_ids` is None.
    `repo` ("OWNER/NAME") names the repo to read; with none, gh fills it from GH_REPO or the checkout. The first hung read
    ends the group: no later read starts, and its numbers are None. A failed read ends nothing. Never raises."""
    return _read_group(numbers, cwd, max_ids, repo, threading.Event())


def _read_group(numbers, cwd, max_ids, repo, hung, cache=None):
    """read_pr_states, under `hung`: the threading.Event a caller with more than one repo shares between its calls.
    `cache`, a dict when the caller wants each open PR's head, takes _goal_pr_state's entries."""
    numbers = list(dict.fromkeys(numbers))
    out = {n: None for n in numbers}
    todo = numbers[:max_ids]
    if not todo:
        return out
    try:
        importlib.import_module("ci_wake")   # by name, and before the threads: one import, no race
        from concurrent.futures import ThreadPoolExecutor
        cache, now = {} if cache is None else cache, time.time()

        def read(number):
            if hung.is_set():
                return number, None
            try:
                return number, ph._goal_pr_state(number, cwd, cache, now, repo, hung)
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
            ["repo", "list", own[0], "--limit", str(PROOF_NAMES_LIMIT), "--json", "name"], cwd,
            hang=importlib.import_module("git_reads").silence_window())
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


# An owner/name pair right before a `#N`: the `#N` is that repository's.
_REPO_BEFORE = re.compile(r"[\w.-]+/[\w.-]+$")


def _names_opened(text, number, repo, ours):
    """True when `text` names pull request `number` (a string) of `repo` ("OWNER/NAME" or None): by its full URL, or as
    OWNER/NAME#N. One of this repo's (`ours`) is named by `#N` too, one with no owner/name pair right before it."""
    stall = importlib.import_module("stall_watch")   # by name, as in rewrite_check
    want, text = stall.repo_key(repo), fold(text)
    if any(m.group(4) == number and (want is None or stall.repo_key("%s/%s" % m.group(2, 3)) == want)
           for m in stall.PR_FULL_URL.finditer(text)):
        return True
    if want and any(stall.repo_key(m.group(1)) == want
                    for m in re.finditer(r"(?<![\w./-])([\w.-]+/[\w.-]+)#%s(?!\w)" % number, text)):
        return True
    return ours and any(not _REPO_BEFORE.search(text[:m.start()].rpartition(" ")[2])
                        for m in _places(text, "#" + number))


def open_opened(opened, text, required, cwd):
    """The token of each pull request of `opened` ((number, repo) pairs, stall_watch.OpenedPRs.made) that `text` does not
    name (_names_opened) and that GitHub does not show merged or closed: `#N` for one of this repo's, OWNER/NAME#N for
    another's. An unknown own repo makes each named repo another's, which only keeps more. A failed or unknown read keeps
    it. One REST read per such pull request, in its own repo, and none for one `text` names or `required` already holds.
    Every one is read, with no count cap. The first hung read ends the reads of every repo (decision hang-stop)."""
    if not opened:
        return []
    stall = importlib.import_module("stall_watch")
    pair = ph.own_repo(cwd)
    own = stall.repo_key("%s/%s" % pair) if pair else None
    by_repo = {}
    for number, repo in opened:
        ours = stall.repo_key(repo) in (None, own)
        token = "#" + number if ours else "%s#%s" % (repo, number)
        if token not in required and not _names_opened(text, number, repo, ours):
            by_repo.setdefault(repo, []).append((int(number), token))
    found, hung = [], threading.Event()
    for repo, rows in by_repo.items():   # one call per repo: read_pr_states keys its answers by number alone
        states = _read_group([n for n, _ in rows], cwd, len(rows), repo, hung)
        found += [token for n, token in rows if states.get(n) not in ("MERGED", "CLOSED")]
    return found


def _remove(path):
    """Delete one file; a file that is already gone, or cannot be removed, is no error here."""
    try:
        os.remove(path)
    except OSError:
        pass


def rewrite_check(payload):
    """Judge the rewritten handoff once the audit spawn has set the rewrite flag. Returns the Stop block's reason, or
    "" to pass. Required in the handoff: the `#N`, `fb-`, `step:`, `lane:` and `plan:` ids it held at PreCompact (the
    state file's baseline), the tokens the audit's MISSING list names, the jobs and agents that still run
    (stall_watch.scan_jobs), each quote of the owner's words the old handoff held (stored_quotes; quote_freed says
    when one may go), and each pull request the session opened that GitHub does not show merged or closed
    (stall_watch.OpenedPRs, filled by the scan_jobs pass; open_opened): no audit list frees one. A quote is met only inside a double-quoted span. A MISSING token is met only inside a new double-quoted span (newly_quoted) when it
    holds white space (the owner's words), or when the old handoff held it and it is no id (ph.kept_tokens, a running job or
    an agent id). Any other MISSING token is met only when the rewrite holds it, and more times than the old handoff did. A baseline token may go when the audit's DONE or STALE list names it, when the guard's proof
    at the write frees it (the .gone file; judge_items is the one judge), or, for a `plan:` id, when the record branch no
    longer gives the plan. An audit reply the transcript cannot give leaves the baseline and the
    live jobs, and no token may go on the audit's word. It stays quiet while the audit agent itself runs. A state file with no usable
    baseline passes and clears the flag, with one line on stderr. A pass clears the flag and the .gone file. A block stamps the flag with
    the handoff's hash, and a Stop with stop_hook_active true on that same text passes. So it blocks once per Stop
    chain: a Stop without stop_hook_active judges the text again, and a changed text blocks again. Its only REST reads
    are open_opened's. Never raises."""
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
        agent, reply, live, agent_id, opened = None, "", [], None, []
        jobs = {}
        if isinstance(path, str) and path:
            agent, reply = _audit_read(path)
            try:
                # By name, not an import statement: only this Stop process reads the jobs, and the guard that imports
                # this file never runs stall_watch (hooks/test_guard.py's macOS arm check follows import statements).
                stall = importlib.import_module("stall_watch")
                prs = stall.OpenedPRs()
                agent_id, jobs = stall.AGENT_ID, stall.scan_jobs(path, prs=prs)[0]
                live = list(jobs)
                opened = [(number, repo) for (number, _), repo in prs.made.items()]
                try:
                    written = os.path.getmtime(ph.handoff_path(sid))
                except OSError:
                    written = None
                # An agent that began after the rewrite was written was not there to keep. Only a write after the last
                # compaction is a rewrite. The audit agent stays, so the quiet rule below still sees it.
                compacted = last_compaction(path)
                rewritten = written is not None and compacted is not None and written > compacted.timestamp()
                live = [j for j, info in jobs.items()
                        if j == agent or not info[4] or not rewritten or info[3] is None or info[3] <= written]
            except Exception as e:
                sys.stderr.write("reread_check: cannot read the running jobs and opened pull requests: %s\n" % e)
        if agent and agent in live:
            return ""   # the audit has not reported: nothing to judge against yet
        parsed = parse_audit(reply)
        audit_gone = {t for key in ("DONE", "STALE") for t in (parsed or {}).get(key, [])}
        need = [(t, "base") for t in judge_items(
            base, text, audit_gone, lambda absent: read_proofs(sid) | gone_plans(absent, payload.get("cwd")))]
        later = set(jobs) - set(live)   # running agents that began after the handoff was written; an ended one is not here
        need += [(t, "missing") for t in (parsed or {}).get("MISSING", []) if t not in later]
        need += [(t, "live") for t in live if t != agent]
        quotes, old_text = stored_quotes(sid)
        landed = done_landed(reply)
        need += [(q, "quote") for q in quotes if not quote_freed(q, landed, old_text)]
        new_spans = importlib.import_module("handoff_extract").quoted_spans(text)   # by name: the guard never runs it
        lacking = {}
        for t, kind in need:
            why = REWRITE_WHY[kind]
            if kind == "quote":   # his words outside double quotes are no quote
                if not any(_held(span, fold(t)) for span in new_spans):
                    lacking[(t, why)] = None
                continue
            is_id = t in live or ph.kept_tokens(t) == [t] or bool(agent_id and agent_id.fullmatch(t))
            if kind == "missing" and (" " in fold(t) or (not is_id and _held(old_text, t))):
                if not newly_quoted(t, old_text, text):
                    why += "; put it inside double quotes that the handoff at compaction did not hold"
                    lacking[(t, why)] = None
                continue
            old = _count(old_text, t) if kind == "missing" else 0
            if _count(text, t) <= old:
                if old:
                    why += "; the handoff at compaction held it %d time(s), so write it %d time(s)" % (old, old + 1)
                lacking[(t, why)] = None
        lacking = list(lacking)
        unnamed = open_opened(opened, text, {t for t, _ in lacking}, payload.get("cwd"))
        lacking += [(t, REWRITE_WHY["opened"]) for t in unnamed]
        if not lacking:
            os.remove(flag)
            _remove(ph.gone_path(sid))
            return ""
        with open(flag, "w", encoding="utf-8") as f:
            f.write(seen)
        shown = "; ".join("`%s` (%s)" % pair for pair in lacking)   # every one: a hidden token cannot be kept
        why_none = "" if parsed else " (the audit's reply could not be read, so none may go on its account)"
        quoted = (" A quote of the owner stays in his words inside double quotes, never cut or reworded. It may go only when a list item "
                  "under the audit's DONE list says its work landed, names no other PR, and has as its first token one "
                  "that the old handoff held once, inside that quote."
                  ) if any(why == REWRITE_WHY["quote"] for _, why in lacking) else ""
        ours = (" A pull request this session opened goes only when GitHub shows it merged or closed: no DONE or STALE "
                "line frees it.") if unnamed else ""
        return ("The handoff you rewrote after compaction leaves out %d item(s) that must stay: %s. "
                "Remedy: write the whole handoff again and keep each token, in a few words on its line. A token may go "
                "only when the audit's DONE or STALE list names it%s, when the guard proved it done at your write (GitHub "
                "shows its pull request merged or closed, or the owner-feedback inbox marks it closed), when it is a "
                "`plan:` pointer whose plan the record branch no longer holds, or when it is a job that no longer runs. "
                "If none of that holds, keep the token for this one rewrite. If the size limit leaves no room, summarize "
                "text, never drop a token.%s%s (decision precompact-handoff)"
                % (len(lacking), shown, why_none, quoted, ours))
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
        if payload.get("tool_name") not in SHELL_TOOLS or not isinstance(command, str):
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
            if (not payload.get("stop_hook_active") and os.path.isfile(flag)
                    and os.path.isfile(ph.handoff_path(sid))):
                print(json.dumps({"decision": "block", "reason": (
                    "Context was compacted and you have not re-read your handoff. Read %s "
                    "now, then continue. (decision precompact-handoff)" % ph.handoff_path(sid))}))
            elif not payload.get("stop_hook_active") and audit_pending(payload):
                print(json.dumps({"decision": "block", "reason": audit_reason(ph.handoff_path(sid))}))
            elif not from_agent(payload):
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
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
