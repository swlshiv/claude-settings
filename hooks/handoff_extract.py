#!/usr/bin/env python3
"""The owner's words for the handoff audit and the Stop quote check (decision precompact-handoff, item 16).

A script collects what a model would miss or pay many reads for: every message the owner typed in the whole session, a
typed turn, a message that reached the session while it ran (a `queued_command` attachment), and an answer to a question
box (`AskUserQuestion`). A tool result, a notice, hook text, a reminder, a check-in and a compaction summary are not his
words. override._owner_text is the one test. Every message is whole: nothing is cut and nothing is left out.
Cost: one pass over the transcript at PreCompact, a JSON parse of the lines that can hold an owner message. One file
written per compaction, as long as the owner's messages, and one more pass for each session the handoff was copied from
that holds a quoted span. No timer, no process, no log.
"""
import json
import re
import sys
from datetime import datetime, timezone

INTERRUPTED = "[Request interrupted"
INHERITED = re.compile(r"copy of the handoff of session ([A-Za-z0-9_-]+)")
# The user record's key as the transcript writes it: JSON may put white space around the colon.
_USER_TYPE = re.compile(rb'"type"\s*:\s*"user"')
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
