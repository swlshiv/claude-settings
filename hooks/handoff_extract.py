#!/usr/bin/env python3
"""The extract the second handoff audit reads (decision precompact-handoff, item 16).

After a compaction a second Explore agent audits the owner's words and the handoff's own history. A script finds the two
lists a model would miss or pay many reads for, and writes them to one file the agent reads:
  1. every message the owner typed in the whole session: a typed turn, a message that reached the session while it ran
     (a `queued_command` attachment), and an answer to a question box (`AskUserQuestion`). A tool result, a notice, hook
     text, a reminder, a check-in and a compaction summary are not his words. override._owner_text is the one test.
  2. every line that an earlier version of the handoff held and the current one lacks. The earlier versions are the
     whole-file Write calls and the Edit and MultiEdit `old_string` fragments to the handoff path in the transcript, and
     the handoff this one was copied from (its `Inherited` line). A shell write to the handoff leaves no version here.
An owner message is printed whole. Only a pasted block inside one is cut (_paste_cut): a run of `>` quote lines or a fenced
block longer than PASTE_CUT characters, and the cut says so.
Cost: one pass over the transcript, a JSON parse of the lines that can hold an owner message or a handoff write, run once
per compaction when the brief prints, and once at PreCompact (owner_quotes). One file written, as long as the owner's
messages. No timer, no process, no log.
Fail-open: build_extract never raises; a failed part says so in the file, and the brief still prints.
"""
import difflib
import json
import os
import re
import sys
from datetime import datetime, timezone

PASTE_CUT = 600       # characters of one pasted block kept
LOST_CUT = 300        # characters of one lost line kept
LOST_CAP = 500        # time-pinned-ok: our own clip on how many lost lines the audit agent reads, no outsider sets it
NEAR_BUDGET = 150000  # line pairs the reworded test may compare, or it is skipped
NEAR_CUTOFF = 0.75
HANDOFF_TOOLS = ("Write", "Edit", "MultiEdit")
INTERRUPTED = "[Request interrupted"
INHERITED = re.compile(r"copy of the handoff of session ([A-Za-z0-9_-]+)")
# The user record's key as the transcript writes it: JSON may put white space around the colon.
_USER_TYPE = re.compile(rb'"type"\s*:\s*"user"')
_MARK = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
QUOTE_MIN = 12        # characters of a quoted span of the handoff that may be his words
QUOTE_MAX = 400      # time-pinned-ok: our own bound on how long a quoted span is held as his words, no outsider sets it
QUOTES_KEPT = 60      # quoted spans stored for the rewrite check
_QUOTED = re.compile("[\"\u201c](?=\\S)([^\"\u201c\u201d\n]{%d,%d}\\S)[\"\u201d]" % (QUOTE_MIN - 2, QUOTE_MAX - 2))


def _lines(transcript):
    """(1-based line number, raw bytes) for each line of the transcript."""
    with open(transcript, "rb") as f:
        for n, raw in enumerate(f, 1):
            yield n, raw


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
    for n, raw in _lines(transcript):
        user = _USER_TYPE.search(raw) is not None
        queued = b"queued_command" in raw
        ask = b"AskUserQuestion" in raw
        waits = bool(asked) and any(i.encode() in raw for i in asked)
        if not (user or queued or ask or waits):
            continue
        try:
            rec = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(rec, dict) or rec.get("isSidechain") or rec.get("type") == "api-request-blob":
            continue
        content = (rec.get("message") or {}).get("content") if isinstance(rec.get("message"), dict) else None
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        for b in blocks:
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


def _handoff_names(handoff):
    return {os.path.normcase(os.path.realpath(handoff)), os.path.normcase(handoff)}


def earlier_texts(transcript, handoff):
    """[(label, text)] of the earlier versions of the handoff: `W<line>` for a Write's whole content, `E<line>` for an
    Edit's or a MultiEdit's old_string, `I<id>` for the handoff this one was copied from. The label's number is the
    transcript line. Raises OSError when the transcript cannot be read."""
    names, base = _handoff_names(handoff), os.path.basename(handoff).encode()
    out = []
    for n, raw in _lines(transcript):
        if base not in raw or b'"tool_use"' not in raw:
            continue
        try:
            rec = json.loads(raw)
        except ValueError:
            continue
        content = (rec.get("message") or {}).get("content") if isinstance(rec, dict) and isinstance(rec.get("message"), dict) else None
        if not isinstance(content, list) or rec.get("isSidechain") or rec.get("type") != "assistant":
            continue
        for b in content:
            if not (isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in HANDOFF_TOOLS):
                continue
            inp = b.get("input")
            path = inp.get("file_path") if isinstance(inp, dict) else None
            if not isinstance(path, str) or not (os.path.normcase(path) in names
                                                 or os.path.normcase(os.path.realpath(path)) in names):
                continue
            if b["name"] == "Write" and isinstance(inp.get("content"), str):
                out.append(("W%d" % n, inp["content"]))
            for edit in ([inp] if b["name"] == "Edit" else inp.get("edits") or []):
                if isinstance(edit, dict) and isinstance(edit.get("old_string"), str):
                    out.append(("E%d" % n, edit["old_string"]))
    return out


def inherited_ids(text):
    """The session ids that `text` says it was copied from, once each, in order."""
    return list(dict.fromkeys(INHERITED.findall(text)))


def inherited_texts(texts, current, handoff_path_of):
    """[(`I<id>`, text)] for each handoff that the current handoff or an earlier version says it was copied from, when
    that file still exists. `handoff_path_of` maps a session id to its handoff path."""
    ids = []
    for _label, text in [("", current)] + list(texts):
        for sid in inherited_ids(text):
            if sid not in ids:
                ids.append(sid)
    out = []
    for sid in ids:
        try:
            with open(handoff_path_of(sid), "r", encoding="utf-8", errors="replace") as f:
                out.append(("I" + sid[:8], f.read()))
        except OSError:
            continue
    return out


def _norm(line):
    return " ".join(_MARK.sub("", line).split())


def lost_lines(earlier, current):
    """[(label, line, nearest current line or "")] for each line an earlier version held and the current text lacks, once
    each, in order of first appearance. A line shorter than six characters is not one. The nearest line is the current
    line that reads at least NEAR_CUTOFF alike: the line was reworded, not dropped. It is "" for a line with no such
    match, and for every line when the pairs to compare pass NEAR_BUDGET."""
    now = [_norm(ln) for ln in current.splitlines()]
    have, seen, out = set(now), set(), []
    for label, text in earlier:
        for ln in text.splitlines():
            key = _norm(ln)
            if len(key) < 6 or key in have or key in seen:
                continue
            seen.add(key)
            out.append((label, key))
    pool = [n for n in now if n]
    near = len(out) * len(pool) <= NEAR_BUDGET
    result = []
    for label, key in out:
        match = difflib.get_close_matches(key, pool, n=1, cutoff=NEAR_CUTOFF) if near and pool else []
        result.append((label, key, match[0] if match else ""))
    return result


def _cut(text, limit=None):
    text = " <nl> ".join(ln.strip() for ln in text.strip().splitlines() if ln.strip())
    return text if limit is None or len(text) <= limit else text[:limit] + " [cut at %d characters]" % limit


def _paste_cut(text, n):
    """`text` whole, except each pasted block (a run of `>` quote lines, or a fenced block) longer than PASTE_CUT characters:
    that one is cut and says so, with the transcript line `n` that holds it whole. His own lines are never cut."""
    out, block, fenced = [], [], False

    def flush():
        body = "\n".join(block)
        if body:
            out.append(body if len(body) <= PASTE_CUT else body[:PASTE_CUT] + " [pasted block cut at %d of %d characters; "
                                                                           "the whole is at transcript line L%d]" % (PASTE_CUT, len(body), n))
        del block[:]

    for ln in text.splitlines():
        fence = ln.lstrip().startswith("```")
        fenced = fenced != fence
        if fenced or fence or ln.lstrip().startswith(">"):
            block.append(ln)
        else:
            flush()
            out.append(ln)
    flush()
    return "\n".join(out)


def owner_quotes(transcript, handoff_text, parents=()):
    """[(span, line)] for each double-quoted span of 3 or more words on a line of `handoff_text` that reads, folded, as a
    run of one of the owner's messages in `transcript` (owner_messages) or in a transcript of `parents` (the sessions this
    handoff was copied from, after /clear or a fork): the lines of the handoff that quote him. The rewrite check keeps
    each one. Raises OSError when `transcript` cannot be read; a parent that cannot be read is skipped, with a stderr line."""
    import reread_check   # the one fold of quotes, dashes and white space
    found = [(m.group(1), line) for line in handoff_text.splitlines() for m in _QUOTED.finditer(line)
             if len(m.group(1).split()) >= 3]
    if not found:
        return []
    said = "\n".join(text for _n, _when, _kind, text in owner_messages(transcript))
    for parent in parents:
        try:
            said += "\n" + "\n".join(text for _n, _when, _kind, text in owner_messages(parent))
        except OSError as e:
            sys.stderr.write("handoff_extract: a parent transcript cannot be read, so its quotes go unstored: %s\n" % e)
    said = reread_check.fold(said)
    return [(span, line) for span, line in found if reread_check.fold(span) in said]


def build_extract(session_id, transcript, handoff, handoff_path_of):
    """The extract's text. Never raises: a part that fails says why in its own place."""
    head = ["# Audit extract for session %s. A script wrote it from the transcript and the handoff; it is not a report." % session_id,
            "# Transcript: %s" % transcript, "# Handoff: %s" % handoff, ""]
    try:
        msgs = owner_messages(transcript)
        part1 = ["# Part 1. Every message the owner typed in the whole session: %d. Format: L<transcript line> <time> <kind>: <words>, whole; a pasted block may be cut and says so."
                 % len(msgs)] + ["L%d %s %s: %s" % (n, when, kind, _cut(_paste_cut(text, n))) for n, when, kind, text in msgs]
    except Exception as e:
        part1 = ["# Part 1 could not be made (%s: %s). Read the transcript for the owner's messages yourself." % (type(e).__name__, e)]
    try:
        try:
            with open(handoff, "r", encoding="utf-8", errors="replace") as f:
                current = f.read()
        except OSError:
            current = ""
        texts = earlier_texts(transcript, handoff)
        texts += inherited_texts(texts, current, handoff_path_of)
        lost = lost_lines(texts, current)
        shown = lost[:LOST_CAP]
        part2 = ["# Part 2. Lines an earlier handoff version held and the current one lacks: %d%s. %d earlier texts read (W, E: Write and Edit"
                 " calls at that transcript line; I: the handoff this one was copied from). A `reworded` mark gives the current line"
                 " that reads alike." % (len(lost), "" if len(lost) <= LOST_CAP else ", first %d shown" % LOST_CAP, len(texts))]
        for label, line, near in shown:
            part2.append("%s | %s" % (label, _cut(line, LOST_CUT)))
            if near:
                part2.append("    reworded as: %s" % _cut(near, LOST_CUT))
    except Exception as e:
        part2 = ["# Part 2 could not be made (%s: %s). Read the handoff's Write and Edit calls in the transcript yourself." % (type(e).__name__, e)]
    return "\n".join(head + part1 + [""] + part2) + "\n"
