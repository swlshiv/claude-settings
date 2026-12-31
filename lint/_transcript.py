"""Shared transcript readers for the hooks fired off a Stop event.

`lint/report_guard.py`, `hooks/decision_watch.py` and `hooks/feedback_guard.py` import this module, so the readers have one
copy. The send predicates (a send_message, an ArtifactData items write, the page writer id) live here too: the
feedback guard and the pick guard in report_guard both read them.

read_transcript / is_last_human / owner_text / tool_uses / records_after_last_human walk the JSONL
transcript and its `content` blocks. last_reply returns the text of the last assistant reply.
"""
import importlib.util
import json
import os
import re
import sys


def _shared_names():
    """hooks/shared_names.py beside this file, the one home of the page tool names and `checkin_tool`; None when it cannot
    be read. Loaded by path under a private name, with no sys.path entry: a `shared_names` this import registered would win
    over the stamped guard.d copy that report_guard puts on the path after it imports this module."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "hooks", "shared_names.py")
    try:
        spec = importlib.util.spec_from_file_location("_transcript_shared_names", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception as error:  # an older or missing copy: every reader here still loads, and reads no mcp db call and no check-in
        sys.stderr.write("_transcript: cannot read hooks/shared_names.py: %s\n" % error)
        return None


_SHARED_NAMES = _shared_names()
CLAUDE_ARTIFACTS_DB = getattr(_SHARED_NAMES, "CLAUDE_ARTIFACTS_DB", None)
DATA_TOOL = getattr(_SHARED_NAMES, "DATA_TOOL", "ArtifactData")
_PAGE_HOOK_TOOLS = getattr(_SHARED_NAMES, "PAGE_HOOK_TOOLS", ())
_PAGE_DB_READS = getattr(_SHARED_NAMES, "PAGE_DB_READS", ())
_PAGE_DB_WRITES = getattr(_SHARED_NAMES, "PAGE_DB_WRITES", ())
_page_db_method = getattr(_SHARED_NAMES, "page_db_method", lambda name: None)
# With no readable shared_names, only the desktop tool is still a page call.
is_page_call = getattr(_SHARED_NAMES, "is_page_call", lambda name, inp: name in (DATA_TOOL, "mcp__" + DATA_TOOL))
_checkin_tool = getattr(_SHARED_NAMES, "checkin_tool", lambda name: None)
_sets_wake = getattr(_SHARED_NAMES, "sets_wake", lambda short, inp: short != "update_trigger")

# The keys of shared_names.SESSION_SENDS. The literal is a copy for a missing or old shared_names.py, without which no
# send would be judged; hooks/test_shared_names.py holds it equal to the table.
SEND_TOOLS = tuple(getattr(_SHARED_NAMES, "SESSION_SENDS", ())) or (
    "mcp__claude-code-remote__send_message", "mcp__ccd_session_mgmt__send_message", "SendMessage")


def send_remedy():
    """One plain sentence for a refusal's remedy: it names every tool in SEND_TOOLS, built from the constant."""
    return "Send it with one of these tools: %s or %s." % (", ".join(SEND_TOOLS[:-1]), SEND_TOOLS[-1])


# A desktop send's tool result ends with "(delivery: <state>; message_id: ...)". The state is delivered, queued or undelivered.
DESKTOP_DELIVERY = "(delivery: "
DESKTOP_DELIVERED = DESKTOP_DELIVERY + "delivered;"  # the state that means the message reached its session
DESKTOP_QUEUED = DESKTOP_DELIVERY + "queued;"  # the state that means its session holds the message and has not run it
WRITE_VERBS = ("set", "update", "merge", "batch", "str_replace")
TOOL_WRITE_VERBS = ("write", "write_files", "str_replace")  # the claude-artifacts tool-name verbs that write: db_write stands for set, update and batch
SHAPED_TOOL_VERBS = TOOL_WRITE_VERBS + ("delete",)  # the verbs as_artifact_data reads as an ArtifactData call: db_delete stands for delete, which is no WRITE_VERBS write
SHAPED_READ_VERBS = getattr(_SHARED_NAMES, "READ_VERBS", ())  # the reads that as_artifact_data gives a url: no write reader counts one


def read_transcript_counted(path):
    """(records, bad): the transcript's records, and the number of non-blank lines that did not parse as a JSON object."""
    records, bad = [], 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                bad += 1
                continue
            if isinstance(rec, dict):
                records.append(rec)
            else:
                bad += 1
    return records, bad


def read_transcript(path):
    return read_transcript_counted(path)[0]


_BOUNDARY_MARK = b"compact_boundary"
TAIL_CHUNK = 1024 * 1024


def _is_boundary(line):
    """True when the bytes `line` are a JSON `compact_boundary` system record."""
    try:
        rec = json.loads(line)
    except ValueError:
        return False
    return isinstance(rec, dict) and rec.get("type") == "system" and rec.get("subtype") == "compact_boundary"


def _newest_boundary(block):
    """The offset in `block`, whole lines, of its newest boundary line, else None."""
    hi = len(block)
    while True:
        at = block.rfind(_BOUNDARY_MARK, 0, hi)
        if at < 0:
            return None
        start = block.rfind(b"\n", 0, at) + 1
        end = block.find(b"\n", at)
        if _is_boundary(block[start:end if end >= 0 else len(block)]):
            return start
        hi = start


def blocks_from_end(f):
    """The bytes of the binary file `f` as blocks of whole lines, newest block first, read from the end back in chunks.
    Each block is its own bytes, so no step copies what the walk already holds."""
    head = []  # the pieces of the line whose start is not read yet, last piece of the line first
    pos = f.seek(0, os.SEEK_END)
    while pos > 0:
        step = min(TAIL_CHUNK, pos)
        pos -= step
        f.seek(pos)
        chunk = f.read(step)
        first = chunk.find(b"\n") if pos else -1  # at the file's start every line is whole
        if pos and first < 0:
            head.append(chunk)
            continue
        head.append(chunk[first + 1:])
        block = b"".join(reversed(head))
        head = [chunk[:first + 1]]
        yield block


def read_transcript_tail_counted(path):
    """(records, bad): the records from the newest `compact_boundary` record (itself the first one) to the end of the
    transcript, or the whole file with no boundary, read from the end back in chunks. `bad` counts the non-blank lines
    that did not parse, as read_transcript_counted does."""
    blocks = []  # whole lines, newest block first
    with open(path, "rb") as f:
        for block in blocks_from_end(f):
            start = _newest_boundary(block)
            if start is not None:
                blocks.append(block[start:])
                break
            blocks.append(block)
    records, bad = [], 0
    for block in reversed(blocks):
        for line in block.decode("utf-8").split("\n"):  # bytes that are not UTF-8 raise, as read_transcript_counted does
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if isinstance(rec, dict):
                records.append(rec)
            else:
                bad += 1
    return records, bad


def _is_peer(origin):
    return isinstance(origin, dict) and origin.get("kind") == "peer"


def _block_text(content):
    """`content` as text: a string as it is, a list of content blocks as its text blocks joined by newlines (an image or
    other block adds nothing), anything else None."""
    if isinstance(content, list):
        return "\n".join(b["text"] for b in content if isinstance(b, dict) and b.get("type") == "text"
                         and isinstance(b.get("text"), str))
    return content if isinstance(content, str) else None


def queued_prompt(rec):
    """The text of a main-session queued_command attachment's prompt (a message that reached the session while it ran: an
    owner prompt typed then, a task notice, a peer note), else None. The prompt is a string or a list of content blocks
    (_block_text: an app block and the words, or the words and an image). The one reader of this shape: owner_text,
    _record_text and last_incoming_index read it here."""
    if rec.get("type") != "attachment" or rec.get("isSidechain"):
        return None
    att = rec.get("attachment")
    if not isinstance(att, dict) or att.get("type") != "queued_command":
        return None
    return _block_text(att.get("prompt"))


def is_peer(rec):
    """True when record `rec` came from a peer session: its origin, or a queued_command attachment's own origin, says so."""
    att = rec.get("attachment")
    return _is_peer(rec.get("origin")) or (isinstance(att, dict) and _is_peer(att.get("origin")))


def is_last_human(rec):
    # A cross-session reply is type user too, but it is a peer's words, never the owner's.
    return is_incoming(rec) and not _is_peer(rec.get("origin"))


def is_incoming(rec):
    """True for a message that starts a turn: a main-session user record with text and no tool
    result, whoever sent it. A lane's input is peer messages, which is_last_human skips."""
    if rec.get("type") != "user":
        return False
    if rec.get("isSidechain"):
        return False
    msg = rec.get("message") or {}
    content = msg.get("content")
    if isinstance(content, str):
        return True
    if isinstance(content, list):
        has_text = any(isinstance(b, dict) and b.get("type") == "text" for b in content)
        has_tool_result = any(
            isinstance(b, dict) and b.get("type") == "tool_result" for b in content
        )
        return has_text and not has_tool_result
    return False


# One app block: a whole <system-reminder> block (no opener inside it) that a blank line closes, or that one newline
# separates from the next block that opens right after it. The desktop app puts its linked-sessions block ahead of the
# owner's typed words this way, and may chain a second block after one newline. An unclosed block, or one that nothing
# separates from other text, is not one.
_APP_BLOCK = r"\s*<system-reminder>(?:(?!<system-reminder>).)*?</system-reminder>[ \t]*"
APP_NOTE = re.compile(_APP_BLOCK + r"(?:(?:\r?\n[ \t]*){2,}|\r?\n[ \t]*(?=<system-reminder>))", re.S)
# An app block that one newline separates from a notice frame (a `<side-sessions-event>` element): APP_NOTE does not
# strip it, since only a blank line or another block ends one, and a frame ends it with a single newline.
_APP_NOTE_BEFORE_FRAME = re.compile(_APP_BLOCK + r"\r?\n[ \t]*", re.S)


def strip_app_notes(text, keep=None):
    """`text` without the app blocks (APP_NOTE) at its start, chained or not, so what is left is the words the owner
    typed after them; "" when nothing is left. A block that the compiled regex `keep` matches at its start is a task's,
    not the app's, and stays with everything after it. Other frames (a peer message, a relay frame, a task notice) are never stripped."""
    while True:
        note = APP_NOTE.match(text)
        if note is None or (keep is not None and keep.match(text.lstrip())):
            return text
        text = text[note.end():]


_APP_BLOCK_CLOSE = re.compile(r"</system-reminder\s*>", re.I)


def typed_after_notes(text, keep=None):
    """The words the owner typed after the app blocks at the start of `text` (strip_app_notes, `keep` as there), or `text` as it
    is when the rest still holds a closing tag of such a block: a block may quote its own closing tag, so nothing says where it
    ended, and a caller's notice check then reads the text as the app's."""
    typed = strip_app_notes(text, keep)
    return text if typed != text and _APP_BLOCK_CLOSE.search(typed) else typed


def opens_with_frame(rec, frames):
    """True when the text of message record `rec`, past the app blocks at its start (strip_app_notes), begins with one
    of `frames`. An app block that a single newline separates from a frame counts as an app block here, so a frame the
    app sends after its own block is read as the frame it is. Used for the frames that start a relay turn, never for
    the owner's words."""
    text = strip_app_notes(_record_text(rec))
    note = _APP_NOTE_BEFORE_FRAME.match(text)
    if note is not None:
        text = text[note.end():]
    return text.lstrip().startswith(tuple(frames))


# The app's element for an artifact the owner has open: app-written JSON that follows the app blocks, closed by a blank
# line ahead of the typed words, or by the end of the prompt.
VIEW_NOTE = re.compile(r"\s*<artifact-view-context(?=[\s>])(?:(?!<artifact-view-context).)*?</artifact-view-context>[ \t]*"
                       r"(?:(?:\r?\n[ \t]*){2,}|\s*\Z)", re.S)


def strip_view_note(text):
    """`text` without the view element (VIEW_NOTE) at its start. A caller passes text that strip_app_notes cut a block
    from: with no app block ahead of it, the element is read as it stands."""
    note = VIEW_NOTE.match(text)
    return text if note is None else text[note.end():]


def owner_text(rec, notice_tags=(), app_notes=None):
    """The text of an owner message record, or None for any other record.

    An owner message is a user record that is_last_human accepts, or a queued_command attachment
    (an owner message typed while the session runs; its text is attachment.prompt) with no peer
    origin. Text that starts with one of `notice_tags` (shared_names.MACHINE_TAGS) is a machine
    notice, never the owner's: the notice queued while a task runs is a queued_command too.
    A caller that passes `app_notes`, a compiled regex, reads the text after the app blocks at its start (typed_after_notes,
    which `app_notes` guards); a record that holds nothing else is no owner message.
    """
    if rec.get("type") == "user":
        text = (rec.get("message") or {}).get("content") if is_last_human(rec) else None
    elif rec.get("type") == "attachment":
        text = None if is_peer(rec) else queued_prompt(rec)
    else:
        return None
    text = _block_text(text)
    if isinstance(text, str) and app_notes is not None:
        typed = typed_after_notes(text, app_notes)
        if typed is not text and not typed.strip():
            return None
        text = typed
    if not isinstance(text, str) or (notice_tags and text.strip().startswith(tuple(notice_tags))):
        return None
    return text


# The text a refused Stop hook's feedback record starts with. The harness writes it as a user record after a refused
# report; it is the hook's order to the session, not an owner message.
STOP_FEEDBACK_PREFIX = "Stop hook feedback:"


def is_stop_feedback(rec):
    """True for the user record that carries a refused Stop hook's feedback."""
    text = owner_text(rec)
    return text is not None and text.lstrip().startswith(STOP_FEEDBACK_PREFIX)


# A resumed session stores `api-request-blob` records: copies of earlier requests, with no timestamp. Their
# calls and results are not this turn's, so neither reader yields from one.
BLOB_TYPE = "api-request-blob"


def tool_uses(rec):
    if rec.get("type") == BLOB_TYPE:
        return
    msg = rec.get("message") or {}
    content = msg.get("content")
    if not isinstance(content, list):
        return
    for b in content:
        if isinstance(b, dict) and b.get("type") == "tool_use":
            shaped = as_artifact_data(b.get("name"), b.get("input"))[1]
            yield b if shaped is b.get("input") else dict(b, input=shaped)


def tool_results(rec):
    if rec.get("type") == BLOB_TYPE:
        return
    msg = rec.get("message") or {}
    content = msg.get("content")
    if not isinstance(content, list):
        return
    for b in content:
        if isinstance(b, dict) and b.get("type") == "tool_result":
            yield b


def failed_tool_use_ids(records):
    """The tool_use ids whose result failed, read two ways. A tool_result block with is_error true: a failed
    cloud send_message (measured). Or a user record whose toolUseResult is a dict with success false: a failed
    local SendMessage, which sets no is_error (measured)."""
    failed = set()
    for r in records:
        if r.get("type") != "user":
            continue
        tur = r.get("toolUseResult")
        no_success = isinstance(tur, dict) and tur.get("success") is False
        failed.update(b["tool_use_id"] for b in tool_results(r)
                      if isinstance(b.get("tool_use_id"), str) and (b.get("is_error") is True or no_success))
    return failed


def records_after_last_human(records):
    last_human_idx = None
    for i, rec in enumerate(records):
        if is_last_human(rec):
            last_human_idx = i
    if last_human_idx is None:
        return []
    return records[last_human_idx + 1:]


def last_reply(hook):
    """The last assistant reply's text: the hook's own field, else the last text in the transcript."""
    text = hook.get("last_assistant_message")
    if text:
        return text
    path = hook.get("transcript_path")
    if not path or not os.path.exists(path):
        return ""
    text = ""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if not isinstance(rec, dict) or rec.get("type") != "assistant":
                    continue
                parts = [b.get("text", "") for b in (rec.get("message") or {}).get("content", [])
                         if isinstance(b, dict) and b.get("type") == "text"]
                if parts:
                    text = "\n".join(parts)
    except Exception:
        return ""
    return text


def parse_utc_timestamp(text):
    """Epoch seconds for a transcript `timestamp` (a trailing Z is read as UTC), or None."""
    from datetime import datetime, timezone
    text = (text or "").strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except Exception:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.timestamp()


def _lines_backwards(path, chunk=1 << 18, limit=None):
    """Yield the transcript's lines (bytes), last first, reading only as far as asked.
    `limit` caps the bytes read from the end; the line cut by the cap is dropped."""
    with open(path, "rb") as f:
        yield from lines_backwards_of(f, chunk, limit)


def lines_backwards_of(f, chunk=1 << 18, limit=None):
    """`_lines_backwards` over a binary file already open: a caller that reads the head and the tail of one file opens it once."""
    pos = f.seek(0, 2)
    stop = 0 if limit is None else max(0, pos - limit)
    carry = b""
    while pos > stop:
        n = min(chunk, pos - stop)
        pos -= n
        f.seek(pos)
        lines = (f.read(n) + carry).split(b"\n")
        carry = lines[0] if pos > 0 else b""
        for line in reversed(lines[1:] if pos > 0 else lines):
            yield line


def tail_records(path, limit):
    """Yield the transcript's records, last first, from the last `limit` bytes only."""
    for line in _lines_backwards(path, limit=limit):
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if isinstance(rec, dict):
            yield rec


def read_turn(path):
    """Return (last human record or None, the records after it), read from the END.

    The same answer as `records_after_last_human(read_transcript(path))`, for the cost of
    this turn's records alone. Raises OSError when the file cannot be read.
    """
    after = []
    for line in _lines_backwards(path):
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if not isinstance(rec, dict):
            continue
        if is_last_human(rec):
            return rec, after[::-1]
        after.append(rec)
    return None, []


def last_human_epoch(path):
    """Epoch seconds of the last human message, or None.

    None means "no human record, no timestamp, or unreadable": callers read it as "cannot tell"
    and keep running. A line is parsed only when it mentions "user", so an idle turn costs a
    few KB of reads, not the whole file.
    """
    try:
        for line in _lines_backwards(path):
            if b'"user"' not in line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if isinstance(rec, dict) and is_last_human(rec):
                value = rec.get("timestamp")
                return parse_utc_timestamp(value) if isinstance(value, str) else None
    except Exception:
        return None
    return None


def head_moved_since(cwd, base):
    """True when HEAD took a commit (or any move) after `base`, False when not, None if unknown.

    Reads HEAD's reflog mtime, with no subprocess: every commit appends to it. A checkout or
    reset also touches it, which only ever answers True, the safe side. With no reflog file
    it returns None, and the caller asks `git log` itself.
    """
    here = os.path.realpath(cwd)
    while True:
        dot = os.path.join(here, ".git")
        if os.path.isdir(dot):
            gitdir = dot
            break
        if os.path.isfile(dot):  # a linked work tree: `gitdir: <path>`
            try:
                with open(dot, encoding="utf-8") as f:
                    line = f.readline().strip()
            except OSError:
                return None
            if not line.startswith("gitdir:"):
                return None
            gitdir = os.path.join(here, line[7:].strip())
            break
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent
    reflog = os.path.join(gitdir, "logs", "HEAD")
    try:
        return os.path.getmtime(reflog) >= base - 1
    except OSError:
        return None


# The sender id in the opening tag of a desktop peer message's text.
CROSS_SESSION_FROM = re.compile(r"<cross-session-message\s[^>]*?\bfrom=\"([^\"]+)\"")


def _record_text(rec):
    queued = queued_prompt(rec)
    if queued is not None:
        return queued
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, list):
        content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else ""


def peer_sender(rec):
    """The id of the session that sent a peer message record, else None. A cloud record names it in
    origin.fromSession; a desktop record names it in the `from` attribute of its cross-session-message tag. A
    queued_command attachment carries the same origin under attachment.origin (fromSession or from) and its words in
    attachment.prompt."""
    origin, text = rec.get("origin"), None
    if not _is_peer(origin):
        att = rec.get("attachment")
        if not (isinstance(att, dict) and att.get("type") == "queued_command" and _is_peer(att.get("origin"))):
            return None
        origin, text = att["origin"], att.get("prompt")
    found = origin.get("fromSession") or origin.get("from")
    if not (isinstance(found, str) and found):
        match = CROSS_SESSION_FROM.search(text if isinstance(text, str) else _record_text(rec))
        found = match.group(1) if match else None
    return found if isinstance(found, str) and found else None


def replied_after(records, use_id, sender):
    """True when a record after the tool call `use_id` is a peer message from `sender`, a session id or a set of them."""
    senders = {sender} if isinstance(sender, str) else set(sender)
    seen = False
    for rec in records:
        if seen and peer_sender(rec) in senders:
            return True
        seen = seen or any(u.get("id") == use_id for u in tool_uses(rec))
    return False


def one_time_checkin(use, failed, checkin_tools):
    """True for a check-in call (a tool named in `checkin_tools`, shared_names.CI_CHECKIN_TOOLS) that did not fail and
    fires once. CronCreate repeats unless its `recurring` input is false (the tool's default is true); another
    check-in tool is one-shot unless `recurring` is true."""
    name = _checkin_tool(str(use.get("name", "")))
    inp = use.get("input")
    if name not in checkin_tools or use.get("id") in failed or not isinstance(inp, dict) or not _sets_wake(name, inp):
        return False
    return inp.get("recurring") is False or (name != "CronCreate" and inp.get("recurring") is not True)


def _local_tzinfo():
    """The tzinfo of hooks/local_time.py's clock (the one home of the clock, which LOCAL_TIME_NOW replaces in tests), loaded
    by path as _db_prefix loads shared_names; None when it cannot be read."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "hooks", "local_time.py")
    try:
        spec = importlib.util.spec_from_file_location("_transcript_local_time", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.clock().tzinfo
    except Exception:  # no readable clock: an `at` with no offset has no readable time
        return None


def checkin_wait_minutes(inp, when, default_tz=None):
    """How many minutes ahead a check-in set at epoch seconds `when` asks to wake: the larger of its delay_minutes (a number
    or a string of digits), its delaySeconds / 60 and its `at` or `run_once_at` time (ISO-8601) minus `when`. `inp` is the check-in's input
    dict. An `at` with no offset reads in `default_tz`, and is skipped when that is None. None when no field reads. The home of
    this reader for transcript scans: hooks/stall_watch.py checkin_minutes_ahead calls it. hooks/guard_ci_wait.py
    ci_wait_minutes keeps its own reader, because its clock reads "now"."""
    if not isinstance(inp, dict):
        return None
    waits = []
    delay = inp.get("delay_minutes")
    if isinstance(delay, str) and re.fullmatch(r"\d+(?:\.\d+)?", delay.strip()):
        waits.append(float(delay))
    elif isinstance(delay, (int, float)) and not isinstance(delay, bool):
        waits.append(delay)
    seconds = inp.get("delaySeconds")  # a ScheduleWakeup check-in
    if isinstance(seconds, (int, float)) and not isinstance(seconds, bool):
        waits.append(seconds / 60)
    for at in (inp.get("at"), inp.get("run_once_at")):
        if not (isinstance(at, str) and when is not None):
            continue
        from datetime import datetime
        raw = at.strip()
        try:
            target = datetime.fromisoformat(raw[:-1] + "+00:00" if raw[-1:] in ("Z", "z") else raw)
        except ValueError:  # an `at` that does not read leaves the waits already read standing
            target = None
        if target is not None and target.tzinfo is None and default_tz is not None:
            target = target.replace(tzinfo=default_tz)
        if target is not None and target.tzinfo is not None:
            waits.append((target.timestamp() - when) / 60)
    return max(waits) if waits else None


def checkin_delay(use, when):
    """The seconds a check-in call set at epoch seconds `when` waits before it fires, from its own input (checkin_wait_minutes:
    delaySeconds, delay_minutes as a number or a string of digits, an `at` or `run_once_at` time), never below 0; else None. A check-in whose
    input gives none of these (a cron expression, say) has no readable fire time here; queued_send_cleared reads a one-time
    CronCreate's fire time from its result (cron_fire_time)."""
    inp = use.get("input")
    if not isinstance(inp, dict):
        return None
    minutes = checkin_wait_minutes(inp, when, _local_tzinfo() if isinstance(inp.get("at") or inp.get("run_once_at"), str) else None)
    return None if minutes is None else max(minutes, 0) * 60


def cron_fire_time(rec, pending):
    """The fire time, in epoch seconds, a tool-result record `rec` gives for a CronCreate call whose id is in `pending`: the
    record's toolUseResult.nextFireAt (epoch milliseconds), the only place a CronCreate's fire time appears. None when the
    record answers none of them, is an error result, or gives no number there."""
    res = rec.get("toolUseResult")
    content = (rec.get("message") or {}).get("content")
    if not isinstance(res, dict) or not isinstance(content, list):
        return None
    ms = res.get("nextFireAt")
    if isinstance(ms, bool) or not isinstance(ms, (int, float)):
        return None
    if any(isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in pending
           and b.get("is_error") is not True for b in content):
        return ms / 1000
    return None


def queued_send_cleared(records, use_id, failed, checkin_tools, aliases=None):
    """True when the queued desktop send `use_id` is shown to have reached a live session: a later record is a peer
    message from the send's target; or a one-time check-in set after the send has fired (a later record whose time is the
    check-in's time plus its own delay) and, in a record after that, a send that did not fail goes to a session other than
    the target and its message names the target (the escalation). A target is a session id the send's `to` or `session_id`
    names. A one-time CronCreate fires at the nextFireAt its result gives; a recurring one, or one whose result gives none,
    never fires. `aliases` maps a target that names a session by alias (@parent) to that session's id, the id its peer
    message carries. A check-in counts by its tool name (`one_time_checkin`), never by a part of it. One forward pass over
    the records; the caller asks only for a queued send."""
    def named(use):
        return {(aliases or {}).get(t, t) for t in send_targets(use)}

    targets, fire_times, fired, crons = None, [], False, set()
    for rec in records:
        if targets is None:
            send = next((u for u in tool_uses(rec) if u.get("id") == use_id), None)
            if send is not None:
                targets = named(send)
                if not targets:
                    return False
            continue
        if peer_sender(rec) in targets:
            return True
        if rec.get("isSidechain"):
            continue
        uses = list(tool_uses(rec))
        at = parse_utc_timestamp(rec.get("timestamp"))
        # The record's own time can fire a check-in set earlier, so a send in this record can be the escalation; a check-in
        # set in this record is added below, after the test, and never fires for itself.
        fired = fired or (at is not None and any(at >= t for t in fire_times))
        if fired and any(named(u) and not named(u) & targets and u.get("id") not in failed
                         and any(t in str((u.get("input") or {}).get("message") or "") for t in targets)
                         for u in uses):
            return True
        for use in uses:
            if _checkin_tool(str(use.get("name", ""))) == "CronCreate" and one_time_checkin(use, failed, checkin_tools):
                crons.add(use.get("id"))
        cron_at = cron_fire_time(rec, crons)
        if cron_at is not None:
            fire_times.append(cron_at)
        if at is None:
            continue
        for use in uses:
            delay = checkin_delay(use, at)
            # A check-in moved to a time that is not after its own call set no timer.
            if delay == 0 and _checkin_tool(str(use.get("name", ""))) == "update_trigger":
                continue
            if delay is not None and one_time_checkin(use, failed, checkin_tools):
                fire_times.append(at + delay)
    return False


def _is_notice(rec, notice_frames=()):
    """True for a queued message that is a machine's or a peer's, never the owner's typed words: a peer note, or text that opens
    with one of `notice_frames` (shared_names MACHINE_TAGS and NOTICE_FRAMES, which the caller passes), past the app blocks at
    its start."""
    return is_peer(rec) or (bool(notice_frames) and opens_with_frame(rec, tuple(notice_frames)))


def _holds_tool_result(rec):
    """True when the user record `rec` carries a tool_result block."""
    content = (rec.get("message") or {}).get("content")
    return isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content)


def last_incoming_index(records, acks=None, queued=False, after_reply=False, notice_frames=()):
    """Index of the last incoming message (is_incoming), or None when the transcript has none. With `queued` true, a
    queued_command attachment (queued_prompt) counts as incoming too: the message that reached the session while it ran.
    With `after_reply` true, a queued notice or peer note (_is_notice, which reads `notice_frames`) counts only when it follows an
    assistant's closing reply: one that arrives between two tool calls (the last main-session assistant or user record before it holds a tool call
    or a tool result) joins the turn it arrives in and starts none. The owner's queued prompt always starts a turn. A user
    message record starts a turn as before, except a Stop hook's feedback record, which starts none: the correction answers
    the turn the hook refused.

    `acks` maps a sender id to the send targets that reach it (a `mail send` shown `sent` targets its address,
    mail_targets). A peer message from that sender, after a
    send of the same turn to one of those targets, is the ack of that send: it starts no turn, and the
    sends before it stay in the turn. The ack uses up that sender's targets, so only its first reply is an
    ack; a later message from it starts a turn.

    With `acks` given, a mail reply is an ack too: a `mail wait` task notice (is_mail_wait_notice) whose turn start listing
    names, as `re`, a mail this turn sent, and holds no request that no earlier listing held, starts no turn. It names no
    sender, so the `re` id is its proof. Each mail is acked once."""
    found, sent, between_calls = None, set(), False
    mails = None  # mail_sends, read only once a send or a reply line needs it
    waits, requested = None, set()  # mail_wait_ids, read at the first notice; the request mail listed so far
    uses, before, acked = [], None, set()  # this turn's tool_use ids, and the turn a task notice just ended
    for i, rec in enumerate(records):
        queued_here = queued and queued_prompt(rec) is not None
        if is_incoming(rec) or queued_here:
            if after_reply and ((queued_here and between_calls and _is_notice(rec, notice_frames)) or is_stop_feedback(rec)):
                continue
            reach = acks.get(peer_sender(rec), set()) if acks else set()
            if reach & sent:
                sent -= reach
                continue
            if acks is not None and waits is None:
                waits = mail_wait_ids(records)
            notice = acks is not None and is_mail_wait_notice(rec, waits)
            before = (found, sent, uses) if notice else None
            found, sent, uses = i, set(), []
        elif acks is not None and not rec.get("isSidechain"):
            for use in tool_uses(rec):
                uses.append(use.get("id"))
                sent |= send_targets(use)
                if acks:
                    mails = mail_sends(records) if mails is None else mails
                    for _, addr in mails.get(use.get("id"), ()):
                        sent |= mail_targets(addr)
            listing = _turn_start_listing(rec)
            requests = set(MAIL_REQUEST_LINE_RE.findall(listing))
            replies = MAIL_REPLY_LINE_RE.findall(listing) if before and requests <= requested else []
            requested |= requests
            if replies:
                mails = mail_sends(records) if mails is None else mails
                answered = {mid for use_id in before[2] for mid, _ in mails.get(use_id, ())} - acked
                if answered.intersection(replies):
                    acked |= answered.intersection(replies)
                    found, sent, uses = before[0], before[1] | sent, before[2] + uses
                    before = None
        if rec.get("isSidechain") or rec.get("type") == BLOB_TYPE:
            continue
        if rec.get("type") == "assistant":
            before = None  # the turn start's lines come before the first answer
            between_calls = any(True for _ in tool_uses(rec))
        elif rec.get("type") == "user":
            between_calls = _holds_tool_result(rec)
    return found


def _in_items(d):
    return (d.get("collection") == "items"
            or any(isinstance(d.get(k), str) and d[k].startswith("items/") for k in ("doc_id", "path")))


def tool_verb(name):
    """The method in any server's db tool name (db_get gives get, db_write gives write), else None.
    read_artifact and every other tool name give None."""
    return _page_db_method(name)


def as_artifact_data(name, inp):
    """(name, input) of a call read as the ArtifactData call it stands for: the one home of this mapping, for every reader of
    a tool call. A db_write of any server (`slug` and `ops`, each op `{op, path, data, ifVersion}`) is the batch of those
    ops, each split into collection and doc_id from its `path` (`collection/doc_id`); an op `merge` reads as `update`, the
    write it does to an item's fields. A db_write_files (`slug` and `files`, each `{op, path, file_path, ifVersion}`) is the
    same batch with no data: the data sits in the files. A db_str_replace (`slug`, `path`,
    `field`, `old_str`, `new_str`, `ifVersion`) is a str_replace on that doc; a db_delete (`slug`, `path`) is a delete of that doc. The page's url comes from the slug, and the
    slug stays in the input, which marks a call that named its page by id alone. The returned name is ArtifactData; tool_uses keeps the call's own name, whose verb the readers use.
    A db_get, db_list or db_query (`slug`, and a db_get's `path` or the others' `collection`) keeps its name and keys and
    gains the url, and a db_get the collection and doc_id of its `path`: it gets no action. Any other
    call, and a call that already carries a url or an action, comes back as it is, save that
    mcp__ArtifactData is named ArtifactData. It never raises."""
    if name == "mcp__" + DATA_TOOL:
        return DATA_TOOL, inp
    verb = tool_verb(name)
    if (verb not in SHAPED_TOOL_VERBS + SHAPED_READ_VERBS or not isinstance(inp, dict) or not isinstance(inp.get("slug"), str)
            or "url" in inp or "action" in inp):
        return name, inp
    import layout  # lazy: only a db call needs it
    slug = inp["slug"]  # a db_write_files slug may be the page's link
    shaped = {"url": slug if slug.startswith("https://") else layout.ARTIFACT_LINK[1] + slug, "slug": slug}
    if verb in SHAPED_READ_VERBS:
        named = _split_path(inp["path"]) if verb == "get" and isinstance(inp.get("path"), str) else {}
        return name, {**inp, **shaped, **named}
    if verb in ("write", "write_files"):
        ops = inp.get("ops" if verb == "write" else "files")
        ops = ops if isinstance(ops, list) else []
        shaped["action"] = "batch"
        # the server takes a db_write_files document from its file, so an inline `data` there is never judged in its place
        dropped = ("path",) if verb == "write" else ("path", "data")
        shaped["writes"] = [dict({k: v for k, v in op.items() if k not in dropped}, **_split_path(op.get("path")))
                            for op in ops if isinstance(op, dict)]
        for write in shaped["writes"]:
            if write.get("op") == "merge":  # the server's merge writes fields as an update does: readers know update
                write["op"] = "update"
    else:
        shaped.update({k: v for k, v in inp.items() if k not in ("slug", "path")},
                      action="str_replace" if verb == "str_replace" else "delete", **_split_path(inp.get("path")))
    return DATA_TOOL, shaped


DESKTOP_ACTIONS = _PAGE_DB_READS + ("set", "update", "str_replace", "delete", "batch")
WRITE_OPS = ("set", "merge", "update", "delete")


def page_call_is_read(name, inp):
    """True for a page database call that is a known read."""
    method = _page_db_method(name)
    if method is None:
        return isinstance(inp, dict) and inp.get("action") in _PAGE_DB_READS
    return method in _PAGE_DB_READS


def written_docs(inp):
    """The `collection/doc_id` paths that a page write's input names, mapped or as sent."""
    entries = next((inp[key] for key in ("writes", "ops", "files") if isinstance(inp.get(key), list)), [inp])
    return {str(e.get("path") or "%s/%s" % (e.get("collection"), e.get("doc_id"))) for e in entries if isinstance(e, dict)}


def _path_problem(path):
    parts = path.split("/") if isinstance(path, str) else []
    return "" if len(parts) >= 2 and all(parts) else "a `path` that is not `collection/doc_id`"


def page_call_problem(name, inp):
    """"" or the short text of what the checks cannot read in a page database call (rule page-call-unread). A known
    read, a call that is no page database call and an unknown extra key are never a problem. The Stop readers never
    call it: they read old transcripts."""
    if not isinstance(inp, dict) or not is_page_call(name, inp):
        return ""
    method = _page_db_method(name)
    if method is None:
        action = inp.get("action")
        if action not in DESKTOP_ACTIONS:
            return "the action %.40r is unknown" % (action,)
        writes = inp.get("writes")
        if action == "batch" and not (isinstance(writes, list) and all(isinstance(w, dict) for w in writes)):
            return "`writes` is no list of objects"
        return ""
    if method in _PAGE_DB_READS:
        return ""
    if method not in _PAGE_DB_WRITES:
        return "the method db_%.40s is unknown" % method
    if not (isinstance(inp.get("slug"), str) and inp["slug"]):
        return "no `slug`"
    for key in ("url", "action"):
        if key in inp:
            return "a stray `%s` key" % key
    if method in ("str_replace", "delete"):
        if method == "str_replace" and not all(isinstance(inp.get(k), str) for k in ("field", "new_str")):
            return "`field` or `new_str` is no string"
        return _path_problem(inp.get("path"))
    key = "ops" if method == "write" else "files"
    entries = inp.get(key)
    if not isinstance(entries, list):
        return "`%s` is not a list" % key
    for entry in entries:
        if not isinstance(entry, dict):
            return "an entry of `%s` is no object" % key
        op = entry.get("op")
        if op not in WRITE_OPS:
            return "the op %.40r is unknown" % (op,)
        problem = _path_problem(entry.get("path"))
        if problem:
            return problem
        if method == "write" and op != "delete" and not isinstance(entry.get("data"), dict):
            return "`data` is no object"
    return ""


def _split_path(path):
    """{collection, doc_id} of a db path `collection/doc_id`; a path with no slash names a collection alone."""
    collection, _, doc_id = path.partition("/") if isinstance(path, str) else ("", "", "")
    return dict(collection=collection, **({"doc_id": doc_id} if doc_id else {}))


def _named_collections(d):
    """The collections a write dict names: its `collection`, else the `<collection>` head of a `doc_id` or `path`
    of the form `<collection>/...`."""
    if isinstance(d.get("collection"), str):
        return [d["collection"]]
    return [d[k].partition("/")[0] for k in ("doc_id", "path") if isinstance(d.get(k), str) and "/" in d[k]]


def exported_write(inp, collections, verb=None):
    """True when an ArtifactData input writes (set, update, batch, str_replace or delete) a collection the waiting
    copy exports: named by `collection`, or by a `doc_id` or `path` of the form `<collection>/...`. A batch names
    its collections in its `writes`, one per op. A write that names no collection is no write, since the schema
    requires one outside a batch. `delete` is counted here and in no shared list.
    A db tool `verb` wins over the input's action: db_write, db_write_files, db_str_replace and db_delete
    count, db_get, db_list and db_query do not. The one home of the test, for the export check and session_lists.py."""
    if verb is not None:
        if verb not in SHAPED_TOOL_VERBS:
            return False
    else:
        action = inp.get("action", inp.get("op"))
        if isinstance(action, str) and action not in WRITE_VERBS + ("delete",):
            return False
    named = _named_collections(inp)
    for op in inp["writes"] if isinstance(inp.get("writes"), list) else ():
        named += _named_collections(op) if isinstance(op, dict) else []
    return any(c in collections for c in named)


def is_write(d, verb=None):
    """False for a dict whose action or op is a verb other than a WRITE_VERBS one. A tool-name `verb`
    (see tool_verb) wins over the input's action: only a TOOL_WRITE_VERBS verb is a write, whatever the input says."""
    if verb is not None:
        return verb in TOOL_WRITE_VERBS
    verb = d.get("action", d.get("op"))
    return not isinstance(verb, str) or verb in WRITE_VERBS


def is_n(v, n):
    """True when the field value v is the item number n: an int (not a bool) or a digit string."""
    return (isinstance(v, int) and not isinstance(v, bool) and v == int(n)) or (
        isinstance(v, str) and v.isdigit() and int(v) == int(n))


def _has_n(node, n, verb=None):
    if isinstance(node, dict):
        if not is_write(node, verb):
            return False
        if is_n(node.get("n"), n):
            return True
        return any(_has_n(c, n) for c in node.values()) or _file_has_n(node, n)
    return isinstance(node, list) and any(_has_n(c, n) for c in node)


def _file_has_n(write, n):
    """True when a write with no inline `data` names a `file_path` whose document holds n. The transcript keeps the path
    alone, so the file is read as it stands now; one that is gone, changed or unreadable proves nothing."""
    path = write.get("file_path")
    if "data" in write or not isinstance(path, str) or not path:
        return False
    try:
        with open(path, encoding="utf-8") as f:
            document = json.load(f)
    except (OSError, ValueError):
        return False
    return isinstance(document, dict) and is_n(document.get("n"), n)


def writes_n(node, n, verb=None):
    """True when a write dict that names the items collection holds key n == n at any depth below it.
    A tool-name `verb` (see tool_verb) governs the top dict only; nested dicts read their own action."""
    if isinstance(node, dict):
        if not is_write(node, verb):
            return False
        return (_in_items(node) and _has_n(node, n, verb)) or any(writes_n(c, n) for c in node.values())
    return isinstance(node, list) and any(writes_n(c, n) for c in node)


def items_write(node, verb=None):
    """True when a write call writes under the items collection at any depth: the page writer's own write
    of an item. A get, a list or another collection is no write to items. A tool-name `verb` (see
    tool_verb) governs the top dict only, so a db_get with no action is no write."""
    if isinstance(node, dict):
        if not is_write(node, verb):
            return False
        return _in_items(node) or any(items_write(c) for c in node.values())
    return isinstance(node, list) and any(items_write(c) for c in node)


# A shell command that runs the store writer: an interpreter, then a path whose last part is store_write.py. An echo, a
# grep or cat of a file, and test_store_write.py are no run.
STORE_WRITE_RUN = re.compile(r"(?:^|[\s;&|(])(?:python3?|py)(?:\.exe)?\s+(?:-\S+\s+)*[\"']?(?:\S*[/\\])?"
                             r"store_write\.py(?=[\"'\s]|$)")
_STORE_PREFIX = getattr(_SHARED_NAMES, "STORE_WRITE_PREFIX", None)  # None with an older shared_names: no line is read
STORE_WRITE_LINE = _STORE_PREFIX and re.compile(
    "^" + re.escape(_STORE_PREFIX) + r"(set|update|str_replace|delete) ([^/\s]+)/(\S+)(?: n=(\d+))?[ \t\r]*$", re.M)


def store_writes(records):
    """{tool_use id: the ArtifactData batch input it stands for} of each successful run of the store writer in the main
    session, read from the write lines it printed. A run that failed, or has no result yet, writes nothing. The input
    names no page url: the writer writes the page of the checkout it runs in."""
    runs, found = set(), {}
    for rec in records:
        if rec.get("isSidechain") or not STORE_WRITE_LINE:
            continue
        for use in tool_uses(rec):
            inp = use.get("input")
            if isinstance(inp, dict) and STORE_WRITE_RUN.search(str(inp.get("command", ""))):
                runs.add(use.get("id"))
        for block in tool_results(rec):
            use_id = block.get("tool_use_id")
            if use_id not in runs or block.get("is_error"):
                continue
            writes = [dict({"op": op, "collection": collection, "doc_id": doc_id},
                           **({"data": {"n": int(n)}} if n else {}))
                      for op, collection, doc_id, n in STORE_WRITE_LINE.findall(result_text(block))]
            if writes:
                found[use_id] = {"action": "batch", "writes": writes}
    return found


def send_targets(use):
    """The ids a send_message / SendMessage tool_use names (session_id and to), else an empty set."""
    inp = use.get("input")
    if use.get("name") not in SEND_TOOLS or not isinstance(inp, dict):
        return set()
    return {v for v in (inp.get("session_id"), inp.get("to")) if isinstance(v, str)}


# `mail send` and `mail status` as a shell call runs them, and the lines bin/mail prints for them (decision
# session-messages, "Receipt").
MAIL_SEND_CMD_RE = re.compile(r"\bmail(?:\.cmd)?[\"']?\s+send\b")
MAIL_STATUS_CMD_RE = re.compile(r"\bmail(?:\.cmd)?[\"']?\s+status\b")
MAIL_SENT_LINE_RE = re.compile(r"^sent ([0-9a-f]{12}) to (\S+)", re.M)
# A turn start's line for a mail that is a reply (hooks/mail.py `render`): group 1 is the mail id it answers.
MAIL_REPLY_LINE_RE = re.compile(r"^mail: [0-9a-f]{12} from \S+ kind reply re ([0-9a-f]{12}),", re.M)
# A take of a mail request, and the line bin/mail prints for it (decision session-messages, "An owed answer").
MAIL_TAKE_CMD_RE = re.compile(r"\bmail(?:\.cmd)?[\"']?\s+take\b")
MAIL_OWED_LINE_RE = re.compile(r"^request ([0-9a-f]{12}) is owed an answer\b", re.M)
MAIL_WAIT_CMD_RE = re.compile(r"\bmail(?:\.cmd)?[\"']?\s+wait\b")
# A turn start's line for a mail that is a new piece of work: group 1 is its id.
MAIL_REQUEST_LINE_RE = re.compile(r"^mail: ([0-9a-f]{12}) from \S+ kind request\b", re.M)
# The call that started the job a task notice ends. The notice names the job's description, never its command.
TOOL_USE_ID = re.compile(r"<tool-use-id>\s*([^<\s]+)\s*</tool-use-id>")
# With no readable shared_names no record is a task notice, so no mail reply is an ack.
_TASK_NOTICE = tuple(t for t in [getattr(_SHARED_NAMES, "TASK_NOTIFICATION_TAG", None)] if t)
MAIL_TAKEN_LINE_RE = re.compile(r"^([0-9a-f]{12}) taken\b", re.M)
# With no readable shared_names no shell call is read, so no mail counts.
_SHELL_TOOLS = getattr(_SHARED_NAMES, "SHELL_TOOLS", ())


def _shell_calls(records, command_re):
    """{tool_use id: use} of each main-session shell call whose command matches `command_re`."""
    return {u.get("id"): u for r in records if not r.get("isSidechain") for u in tool_uses(r)
            if u.get("name") in _SHELL_TOOLS and isinstance(u.get("input"), dict)
            and command_re.search(str(u["input"].get("command", "")))}


def _shell_results(records, command_re):
    """(use, output) of each main-session shell call whose command matches `command_re` and that did not fail, in result
    order."""
    calls = _shell_calls(records, command_re)
    if not calls:
        return []
    failed = failed_tool_use_ids(records)
    return [(calls[b["tool_use_id"]], result_text(b)) for r in records if r.get("type") == "user"
            for b in tool_results(r) if b.get("tool_use_id") in calls and b.get("tool_use_id") not in failed]


def mail_sends(records):
    """{tool_use id: [(mail id, address)]} for the mail each call of `records` sent: the call did not fail, is from no
    sidechain, and its result holds the `sent <id> to <addr>` line. What a mail says is read from the stored mail
    (hooks/mail.py `stored_body`), never from the call. Cost: one pass over the records, a second when one holds a
    `mail send`; no file, no process."""
    sends = {}
    for use, out in _shell_results(records, MAIL_SEND_CMD_RE):
        lines = MAIL_SENT_LINE_RE.findall(out)
        if lines:
            sends[use.get("id")] = lines
    return sends


def mail_owed_ids(records):
    """The mail requests a take in `records` left owed an answer, in take order."""
    return [mid for _, out in _shell_results(records, MAIL_TAKE_CMD_RE) for mid in MAIL_OWED_LINE_RE.findall(out)]


def mail_answered_ids(records):
    """The mail ids that a `mail send --re <id>` of `records` answered: the call printed its `sent` line."""
    return {mid for use, out in _shell_results(records, MAIL_SEND_CMD_RE) if MAIL_SENT_LINE_RE.search(out)
            for mid in re.findall(r"--re[= ][\"']?([0-9a-f]{12})", str(use["input"].get("command", "")))}


def mail_taken_ids(records):
    """The mail ids a `mail status` result in `records` shows taken."""
    return {mid for _, out in _shell_results(records, MAIL_STATUS_CMD_RE) for mid in MAIL_TAKEN_LINE_RE.findall(out)}


def mail_wait_ids(records):
    """The tool_use ids of the `mail wait` calls in `records`."""
    return set(_shell_calls(records, MAIL_WAIT_CMD_RE))


def is_mail_wait_notice(rec, waits):
    """True when the message record `rec` is the task notice of a call in `waits` (mail_wait_ids). Another job's notice
    is not."""
    if not (_TASK_NOTICE and opens_with_frame(rec, _TASK_NOTICE)):
        return False
    named = TOOL_USE_ID.search(_record_text(rec))
    return bool(named) and named.group(1) in waits


def _turn_start_listing(rec):
    """The text of `rec` when it is a UserPromptSubmit hook's output, else "". Its content is a string, or a list of
    strings for the hook's `additionalContext`."""
    att = rec.get("attachment") if rec.get("type") == "attachment" and not rec.get("isSidechain") else None
    if not isinstance(att, dict) or att.get("hookEvent") != "UserPromptSubmit":
        return ""
    content = att.get("content")
    if isinstance(content, list):
        content = "\n".join(c for c in content if isinstance(c, str))
    return content if isinstance(content, str) else ""


def mail_targets(addr):
    """What a mail address names, to compare with a send_message target: the address itself, and for a session's own
    address (`cloud/<id>`, `pc/<host>/<repo>/<id>`) its last part, the id."""
    return {addr, addr.rsplit("/", 1)[1]} if addr.startswith(("cloud/", "pc/")) else {addr}


def result_text(block):
    body = block.get("content")
    if isinstance(body, list):
        body = "".join(b.get("text", "") for b in body if isinstance(b, dict))
    return body if isinstance(body, str) else ""


def delivered_tool_use_ids(records, include_failed=False):
    """The tool_use ids of sends that reached their session, with no failure by `failed_tool_use_ids`: a
    tool_result whose text parses as the cloud send_message body {"status": "delivered"}, or a desktop result
    whose text holds DESKTOP_DELIVERED. Only the result counts, never the send's input. A queued or undelivered
    desktop result, and any other shape, fails closed. `include_failed` also reads a failed send whose text reports
    delivery, so a caller can tell an error with no delivery text from one that carries it."""
    failed = set() if include_failed else failed_tool_use_ids(records)
    delivered = set()
    for r in records:
        if r.get("type") != "user":
            continue
        for b in tool_results(r):
            use_id = b.get("tool_use_id")
            if not isinstance(use_id, str) or use_id in failed:
                continue
            text = result_text(b)
            if DESKTOP_DELIVERED in text:
                delivered.add(use_id)
                continue
            try:
                body = json.loads(text)
            except ValueError:
                continue
            if isinstance(body, dict) and body.get("status") == "delivered":
                delivered.add(use_id)
    return delivered


def undelivered_tool_use_ids(records):
    """The tool_use ids of desktop sends whose result carries a delivery state other than delivered (queued or
    undelivered). A send with no result, or a result with no delivery state, is not read here. The send's input
    never counts, only its result."""
    undelivered = set()
    for r in records:
        if r.get("type") != "user":
            continue
        for b in tool_results(r):
            text = result_text(b)
            if isinstance(b.get("tool_use_id"), str) and DESKTOP_DELIVERY in text and DESKTOP_DELIVERED not in text:
                undelivered.add(b["tool_use_id"])
    return undelivered


def queued_tool_use_ids(records, failed=None):
    """The tool_use ids of desktop sends whose result carries the queued state and is no failure (by
    `failed_tool_use_ids`, which a caller that has it passes as `failed`). Only the result counts, never the send's
    input."""
    failed = failed_tool_use_ids(records) if failed is None else failed
    queued = set()
    for r in records:
        if r.get("type") != "user":
            continue
        queued.update(b["tool_use_id"] for b in tool_results(r)
                      if isinstance(b.get("tool_use_id"), str) and b["tool_use_id"] not in failed
                      and DESKTOP_QUEUED in result_text(b))
    return queued


def inactive_tool_use_ids(records):
    """The tool_use ids of sends that failed because the target session is inactive: a failed result (by
    `failed_tool_use_ids`) whose text holds the cloud error code `session_inactive` (measured: "Cannot send
    events to inactive session ... (session_inactive)"). Any other failure is not read here."""
    failed = failed_tool_use_ids(records)
    inactive = set()
    for r in records:
        if r.get("type") != "user":
            continue
        for b in tool_results(r):
            use_id = b.get("tool_use_id")
            if use_id in failed and "session_inactive" in result_text(b):
                inactive.add(use_id)
    return inactive


def _finds_writer(node):
    if isinstance(node, dict):
        if isinstance(node.get("writer"), str) and node["writer"]:
            return node["writer"]
        for child in node.values():
            found = _finds_writer(child)
            if found:
                return found
    elif isinstance(node, list):
        for child in node:
            found = _finds_writer(child)
            if found:
                return found
    return None


def _page_reads(records):
    """(ran, writer): whether the main session ran an ArtifactData get or a db_get of meta/page, and the `writer` string
    in the newest such result, else None."""
    pending, writer, ran = set(), None, False
    for rec in records:
        if rec.get("isSidechain"):
            continue
        for use in tool_uses(rec):
            inp = use.get("input")
            if (is_page_call(use.get("name"), inp) and isinstance(inp, dict)
                    and (tool_verb(use.get("name")) or inp.get("action")) == "get"
                    and (inp.get("path") == "meta/page"
                         or (inp.get("collection") == "meta" and inp.get("doc_id") == "page"))):
                pending.add(use.get("id"))
                ran = True
        content = (rec.get("message") or {}).get("content")
        for block in content if isinstance(content, list) else ():
            if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("tool_use_id") in pending:
                text = result_text(block)
                try:
                    found = _finds_writer(json.loads(text))
                except ValueError:
                    m = re.search(r'"writer"\s*:\s*"([^"]+)"', text)
                    found = m.group(1) if m else None
                if found:
                    writer = found
    return ran, writer


def page_writer_id(records):
    """The `writer` string in the newest result of an ArtifactData get or a db_get of meta/page in the main session,
    else None."""
    return _page_reads(records)[1]


def page_read_ran(records):
    """True when the main session ran an ArtifactData get or a db_get of meta/page, whatever its result named."""
    return _page_reads(records)[0]
