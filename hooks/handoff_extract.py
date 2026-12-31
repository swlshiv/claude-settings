#!/usr/bin/env python3
"""What the handoff audit reads, and the Stop quote check's owner words (decision precompact-handoff, items 16 and 22).

A script collects what a model would miss or pay many reads for: every message the owner typed in the whole session, a
typed turn, a message that reached the session while it ran (a `queued_command` attachment), and an answer to a question
box (`AskUserQuestion`). A tool result, a notice, hook text, a reminder, a check-in and a compaction summary are not his
words. override._owner_text is the one test. Every message is whole: nothing is cut and nothing is left out.
Cost: one pass over the transcript at PreCompact, a JSON parse of the lines that can hold an owner message. One file
written per compaction, as long as the owner's messages, and one more pass for each session the handoff was copied from
that holds a quoted span. No timer, no process, no log.

window_pages gives the audit a readable copy of the transcript from the previous compaction on: one entry a line, each
with its transcript line. No count or time limit changes a run: an entry is shortened or left out only where a mark
says so and its line number opens it, and the last window file counts by kind what has no line of its own. Cost: one
pass over the transcript per audit brief, a JSON parse of each line; the brief writes the window files and replaces them
at the next run. No timer, no process, no log.
"""
import collections
import json
import re
import sys
from datetime import datetime, timezone

INTERRUPTED = "[Request interrupted"
INHERITED = re.compile(r"copy of the handoff of session ([A-Za-z0-9_-]+)")
# The user record's key as the transcript writes it: JSON may put white space around the colon.
_USER_TYPE = re.compile(rb'"type"\s*:\s*"user"')
PAGE_CHARS = 70_000   # time-pinned-ok: only splits what the audit reads into window files; a longer entry stands alone
# The longest text each kind of entry shows. A send of the session is a CALL cut at the SAYS length, and so is the RES
# of a read of the page's data.
ENTRY_CHARS = {"USER": 4000, "PEER": 2500, "NOTICE": 2500, "SAYS": 1500, "CALL": 260, "ERR": 200, "RES": 200,
               "HOOK": 200, "SUMMARY": 20000}
# The calls whose result shows: it names something that landed, was sent or was installed.
_KEPT_CALL = re.compile(r"\bgit (push|commit|merge)|gh (pr|api)|merge |mail |lease|SendMessage|install")
_JOB_TOOLS = ("Agent", "Task", "Workflow", "CronCreate", "CronDelete", "ScheduleWakeup", "TaskStop")
# The app's text after a peer's message: it is cut only there, so a text that only quotes these words keeps them.
_PEER_END = "</cross-session-message>"
_PEER_TRAILER = "This came from another Claude session"
# What a local command printed, and the app's note ahead of it: neither is typed.
_COMMAND_OUTPUT = ("<local-command-caveat>", "<local-command-stdout>", "<local-command-stderr>")
_APP_NOTICES = "[Cross-session "
_PEER_MARKS = ("<cross-session-message", "Another Claude session")
_QUOTED = re.compile("[\"\u201c](?=\\S)([^\"\u201c\u201d\n]*?[^\\s\"\u201c\u201d])[\"\u201d]")


def _central(stamp):
    """`YYYY-MM-DD HH:MM CST` for an ISO timestamp, or "?" when it does not parse."""
    try:
        import local_time
        at = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        return local_time.central_full(at if at.tzinfo else at.replace(tzinfo=timezone.utc))
    except Exception:
        return "?"


def _result_text(block):
    content = block.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def owner_messages(transcript):
    """[(line number, Central time, kind, text)] for every message the owner typed in the whole transcript. Kind is
    `typed`, `mid-turn` (a queued_command attachment) or `question-box` (the non-error result of an AskUserQuestion
    call). Raises OSError when the transcript cannot be read."""
    import override  # the one test of what is the owner's own typed turn (lint/_transcript.py owner_text inside)
    found, asked = [], set()
    with open(transcript, "rb") as f:
        for n, raw in enumerate(f, 1):
            waits = bool(asked) and any(i.encode() in raw for i in asked)
            if not (_USER_TYPE.search(raw) or b"queued_command" in raw or b"AskUserQuestion" in raw or waits):
                continue
            try:
                rec = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(rec, dict) or rec.get("isSidechain") or rec.get("type") == "api-request-blob":
                continue
            content = (rec.get("message") or {}).get("content") if isinstance(rec.get("message"), dict) else None
            for b in [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []:
                if b.get("type") == "tool_use" and b.get("name") == "AskUserQuestion" and isinstance(b.get("id"), str):
                    asked.add(b["id"])
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in asked and b.get("is_error") is not True:
                    text = _result_text(b)
                    if text.strip() and not text.startswith("PreToolUse:"):
                        found.append((n, _central(rec.get("timestamp") or ""), "question-box", text))
            att = rec.get("attachment")
            if rec.get("type") == "attachment" and isinstance(att, dict) and att.get("type") == "queued_command":
                origin = att.get("origin")
                if isinstance(origin, dict) and origin.get("kind", "human") != "human":
                    continue
                kind = "mid-turn"
            elif rec.get("type") == "user":
                kind = "typed"
            else:
                continue
            text = override._owner_text(rec)
            if text is None or not text.strip() or text.lstrip().startswith(("Stop hook feedback:", INTERRUPTED)):
                continue
            found.append((n, _central(rec.get("timestamp") or ""), kind, text))
    return found


def quoted_spans(text):
    """The double-quoted spans of `text`, folded, as a set. A span may wrap over the lines of one list item or
    paragraph, never past a blank line, a list mark or a heading."""
    import reread_check   # the one fold of quotes, dashes and white space
    blocks = re.split(r"\n(?=[ \t]*(?:\r?\n|[-*+][ \t]|\d+[.)][ \t]|#{1,6}[ \t]))", text)
    return {m.group(1) for block in blocks for m in _QUOTED.finditer(reread_check.fold(block))}


def inherited_ids(text):
    """The session ids that `text` says it was copied from, once each, in order."""
    return list(dict.fromkeys(INHERITED.findall(text)))


def owner_quotes(messages, handoff_text, parents=()):
    """[(span, line)] for each double-quoted span on a line of `handoff_text` that reads, folded, as whole words of one
    owner message: of `messages` (owner_messages), or of a transcript of `parents` (the sessions this handoff was copied
    from, after /clear or a fork). Each span is as the handoff writes it. The rewrite check keeps each one. A parent that
    cannot be read is skipped, with a stderr line."""
    import reread_check   # the one fold of quotes, dashes and white space
    quoted = list(dict.fromkeys((m.group(1), line) for line in handoff_text.splitlines()
                                for m in _QUOTED.finditer(line)))
    if not quoted:
        return []
    said = [reread_check.fold(text) for _n, _when, _kind, text in messages]
    for parent in parents:
        try:
            said += [reread_check.fold(text) for _n, _when, _kind, text in owner_messages(parent)]
        except OSError as e:
            sys.stderr.write("handoff_extract: a parent transcript cannot be read, so its quotes go unstored: %s\n" % e)
    found = []
    for span, line in quoted:
        words = reread_check.fold(span)
        whole = re.compile(r"(?<!\w)%s(?!\w)" % re.escape(words))
        if any(words in text and whole.search(text) for text in said):
            found.append((span, line))
    return found


def extract_text(session_id, transcript, messages):
    """The extract: a head, then every message of `messages` (owner_messages), whole."""
    head = ["# Every message the owner typed in session %s, from its start: %d. A script wrote this from the transcript."
            % (session_id, len(messages)),
            "# Transcript: %s" % transcript,
            "# Each message: L<transcript line> <Central time> <kind>: <his words>", ""]
    return "\n".join(head + ["L%d %s %s: %s" % message for message in messages]) + "\n"


def _squash(text):
    return re.sub(r"\s+", " ", text).strip()


def _when(stamp):
    """`DD HH:MM` Central, or "--" for a record with no readable time."""
    full = _central(stamp) if isinstance(stamp, str) else "?"
    return "--" if full == "?" else full[8:16]


def _images(count):
    return "%d image%s" % (count, "" if count == 1 else "s")


def _image_count(content):
    return sum(isinstance(b, dict) and b.get("type") == "image" for b in content) if isinstance(content, list) else 0


def _entry(n, rec, kind, text, limit=None, left_out=0, images=0):
    """One entry line, or None when there is nothing to show."""
    text = _squash(text)
    limit = limit or ENTRY_CHARS[kind]
    marks = " [cut, %d more characters]" % (len(text) - limit) if len(text) > limit else ""
    if left_out > 0:
        marks += " [app text left out, %d characters]" % left_out
    if images:
        marks += " [%s left out]" % _images(images)
    if not (text or marks):
        return None
    return "L%d %s %s: %s%s" % (n, _when(rec.get("timestamp")), kind, text[:limit], marks)


def _without_trailer(text):
    body, end, tail = text.rpartition(_PEER_END)
    return body + end if end and tail.lstrip().startswith(_PEER_TRAILER) else text


def _message_entry(n, rec, text, images=0):
    """The entry of a message that reached the session: a user record's text, or a queued prompt. It is USER only for
    what the owner typed; every doubt goes to another kind."""
    import override   # the one test of what is the owner's own words
    from shared_names import TASK_NOTIFICATION_TAG
    lib = override._transcript_module()
    attachment = rec.get("attachment") if isinstance(rec.get("attachment"), dict) else {}
    message = rec.get("message") if isinstance(rec.get("message"), dict) else {}
    content = message.get("content")
    beside_result = isinstance(content, list) and any(
        isinstance(b, dict) and b.get("type") == "tool_result" for b in content)
    origin = rec.get("origin") or attachment.get("origin")
    origin = origin.get("kind", "human") if isinstance(origin, dict) else "human"
    head = text.lstrip()
    queued_meta = bool(attachment) and bool(rec.get("isMeta") or attachment.get("isMeta"))
    not_typed = queued_meta or head.startswith(_COMMAND_OUTPUT + (_APP_NOTICES,))
    owned = None
    if origin == "human" and not (not_typed or rec.get("isCompactSummary")):
        owned = override._owner_text(rec)
    if owned is not None and owned.lstrip().startswith(_PEER_MARKS + (lib.STOP_FEEDBACK_PREFIX, INTERRUPTED)):
        owned = None
    if rec.get("isCompactSummary"):
        kind = "SUMMARY"
    elif lib.is_peer(rec):
        kind = "PEER"
    elif not_typed:
        kind = "PEER" if head.startswith(_PEER_MARKS) else "NOTICE"
    elif owned is not None:
        kind = "USER"
    elif origin == TASK_NOTIFICATION_TAG.strip("<>") or TASK_NOTIFICATION_TAG in text:
        kind = "NOTICE"
    elif any(mark in text for mark in _PEER_MARKS):
        kind = "PEER"
    elif rec.get("isMeta") or head.startswith(lib.STOP_FEEDBACK_PREFIX) or "hook feedback" in head[:80]:
        kind = "HOOK"
    elif (beside_result or origin != "human" or rec.get("turnOrigin") not in (None, "human")
          or rec.get("promptSource") == "system"
          or head.startswith(("<", INTERRUPTED)) and not head.startswith(override.COMMAND_RECORDS + ("<!--",))):
        kind = "NOTICE"
    else:
        kind = "USER"
    shown = owned if kind == "USER" and owned is not None else _without_trailer(text)
    return _entry(n, rec, kind, shown, left_out=len(_squash(text)) - len(_squash(shown)), images=images)


def _call(lib, name, inp):
    """(the text of a tool call, the limit of its CALL line, what its result shows: None to leave it out, else the
    limit of its RES line)."""
    shown = (inp.get("command") or inp.get("message") or inp.get("prompt") or inp.get("file_path")
             or json.dumps(inp, ensure_ascii=False))
    text = "%s %s | %s" % (name, inp.get("description") or inp.get("summary") or "", shown)
    shell = name in lib._SHELL_TOOLS
    send = name in lib.SEND_TOOLS or (shell and lib.MAIL_SEND_CMD_RE.search(str(inp.get("command") or "")))
    limit = ENTRY_CHARS["SAYS" if send else "CALL"]
    if name == "AskUserQuestion":   # the extract holds the answer whole
        result = None
    elif lib.is_page_call(name, inp) and lib.page_call_is_read(name, inp):
        result = ENTRY_CHARS["SAYS"]
    elif name in _JOB_TOOLS or (shell and inp.get("run_in_background")) or _KEPT_CALL.search(text):
        result = ENTRY_CHARS["RES"]
    else:
        result = None
    return text, limit, result


def _undelivered(queued, delivered, lib):
    """The queued messages that no record delivers: [(line, record, text)]. `queued` holds [line, record, text,
    enqueued, removed], `delivered` holds (line, stripped text). The app writes a delivery ahead of a `remove`, so a
    message with no `enqueue` in the window matches a record on any line."""
    used, missing = set(), []
    for line, rec, text, enqueued, _removed in queued:
        words = text.strip()
        for at, got in delivered:
            if (enqueued and at < line) or (at, words) in used:
                continue
            # A short message counts only as a record's whole words: "go" is inside many others.
            if got == words or (words in got and (len(words) >= 40 or lib.strip_app_notes(got).strip() == words)):
                used.add((at, words))
                break
        else:
            missing.append((line, rec, text))
    return missing


def _paged(entries):
    """The entries joined into window files of at most PAGE_CHARS, none split."""
    pages, page = [], ""
    for entry in entries:
        line = entry + "\n"
        if page and len(page) + len(line) > PAGE_CHARS:
            pages.append(page)
            page = ""
        page += line
    return pages + [page] if page else pages


def window_pages(transcript, start):
    """The transcript from line `start` (1-based) to its end, as a list of window files' texts, one entry a line:
    `L<line> <DD HH:MM Central> <KIND>: <text>`. A result or image that does not show is marked. Every other record or
    block with no line of its own is counted by kind on the last line, `NOT SHOWN: <kind> <count>, ...`. Raises OSError
    when the transcript cannot be read."""
    import override
    lib = override._transcript_module()
    entries, calls, queued, delivered = [], {}, [], []
    unshown = collections.Counter()

    def add(n, entry, kind):
        if entry is None:
            unshown[kind] += 1
        else:
            entries.append((n, entry))

    with open(transcript, "rb") as f:
        for n, raw in enumerate(f, 1):
            if n < start:
                continue
            try:
                rec = json.loads(raw)
            except ValueError:
                rec = None
            if not isinstance(rec, dict):
                unshown["unreadable"] += 1
                continue
            kind = rec.get("type")
            if rec.get("isSidechain") or kind == lib.BLOB_TYPE:
                unshown["record/%s" % ("sidechain" if rec.get("isSidechain") else kind)] += 1
                continue
            message = rec.get("message") if isinstance(rec.get("message"), dict) else {}
            content = message.get("content")
            if kind == "queue-operation":
                text = rec.get("content")
                if not (isinstance(text, str) and text.strip()):
                    unshown["record/queue-operation"] += 1
                    continue
                removed = rec.get("operation") == "remove"
                waiting = next((q for q in queued if removed and q[2] == text and q[3] and not q[4]), None)
                if waiting:
                    waiting[4] = True
                    unshown["record/queue-operation"] += 1
                else:
                    queued.append([n, rec, text, not removed, removed])
            elif kind == "attachment":
                attachment = rec.get("attachment") if isinstance(rec.get("attachment"), dict) else {}
                name, entry = attachment.get("type"), None
                text = lib.queued_prompt(rec)
                if text is not None:
                    delivered.append((n, text.strip()))
                    entry = _message_entry(n, rec, text, _image_count(attachment.get("prompt")))
                elif name == "hook_blocking_error":
                    error = attachment.get("blockingError")
                    error = error.get("blockingError") if isinstance(error, dict) else error
                    entry = _entry(n, rec, "HOOK", error) if isinstance(error, str) else None
                add(n, entry, "attachment/%s" % name)
            elif kind in ("user", "assistant") and content:
                blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
                blocks = blocks if isinstance(blocks, list) else []
                texts = images = 0
                results = False
                for b in blocks:
                    b = b if isinstance(b, dict) else {}
                    block = b.get("type")
                    label = "block/%s" % block
                    if kind == "assistant" and block == "text":
                        add(n, _entry(n, rec, "SAYS", b.get("text") or ""), label)
                    elif kind == "assistant" and block in ("tool_use", "server_tool_use") and b.get("id") not in calls:
                        inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                        text, limit, result = _call(lib, b.get("name") or "", inp)
                        calls[b.get("id")] = (n, result)
                        add(n, _entry(n, rec, "CALL", text, limit), label)
                    elif kind == "assistant" and str(block).endswith("_tool_result"):
                        body = b.get("content")
                        size = len(body if isinstance(body, str) else json.dumps(body, ensure_ascii=False))
                        add(n, "L%d RES: [left out, %d characters, %s]" % (n, size, block), label)
                    elif block == "tool_result":
                        results = True
                        at, limit = calls.get(b.get("tool_use_id"), (None, None))
                        text, held = _result_text(b), _image_count(b.get("content"))
                        if b.get("is_error"):
                            shown = text if text.strip() else "[empty result]"
                            add(n, _entry(n, rec, "ERR", shown, images=held), label)
                        elif limit and text.strip():
                            add(n, _entry(n, rec, "RES", text, limit, images=held), label)
                        else:
                            call = "the call at L%d" % at if at else "a call before L%d" % start
                            size = "%d characters" % len(text) + (" and %s" % _images(held) if held else "")
                            add(n, "L%d RES: [left out, %s, of %s]" % (n, size, call), label)
                    elif kind == "user" and block == "text":
                        texts += 1
                    elif kind == "user" and block == "image":
                        images += 1
                    else:
                        unshown[label] += 1
                if kind == "user" and (texts or images):
                    text = lib._block_text(content) or ""
                    entry = None
                    # An image beside a tool result and no text is no message.
                    if text.strip() or images and not results:
                        delivered.append((n, text.strip()))
                        entry = _message_entry(n, rec, text, images)
                    if entry is None:
                        unshown["block/text"] += texts
                        unshown["block/image"] += images
                    else:
                        entries.append((n, entry))
            else:
                unshown["record/%s" % kind] += 1
    missing = _undelivered(queued, delivered, lib)
    unshown["record/queue-operation"] += len(queued) - len(missing)
    for n, rec, text in missing:
        prompt = {"type": "attachment", "timestamp": rec.get("timestamp"),
                  "attachment": {"type": "queued_command", "prompt": text}}
        add(n, _message_entry(n, prompt, text), "record/queue-operation")
    lines = [entry for _n, entry in sorted(entries, key=lambda e: e[0])]
    counts = ["%s %d" % (name, count) for name, count in sorted(unshown.items()) if count]
    if counts:
        lines.append("NOT SHOWN: " + ", ".join(counts))
    return _paged(lines)
