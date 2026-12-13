#!/usr/bin/env python3
"""Cases for hooks/handoff_extract.py: the extract the second handoff audit reads (decision precompact-handoff, item 16).

Standard library only, and no test runner. Run it from the repository root:

    python3 hooks/test_handoff_extract.py

Part 1 of the extract lists every message the owner typed: a typed turn, a mid-turn message (a queued_command attachment)
and an answer to a question box. It leaves out tool results, check-ins, Stop feedback, interrupts, compaction summaries and
peer messages. Part 2 lists each line an earlier handoff version had and the current one lacks: the Write and Edit calls to
the handoff path in the transcript, and the handoff this one was copied from. A line the current handoff reworded is marked.

Each case writes its own transcript and handoff into its own folder under the run folder (test-temp-standard).
"""
import contextlib
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
from case_runner_test import no_cases_exit, run_cases  # noqa: E402  the one case runner (hooks/case_runner_test.py)
import handoff_extract  # noqa: E402  the module under test

ROOT = _test_temp.run_folder()
SID = "ext-session-0001"
TRANSCRIPT_TIME = "2026-12-01T17:14:00Z"   # a transcript stamp; the cases read its words, never the clock
HANDOFF_NAME = SID + ".md"
TRANSCRIPT_NAME = "transcript-" + SID + ".jsonl"


def case_dir(name):
    folder = os.path.join(ROOT, name)
    os.makedirs(folder, exist_ok=True)
    return folder


def typed(text):
    """A typed owner turn: a user record whose content is the words."""
    return {"type": "user", "message": {"content": text}, "timestamp": TRANSCRIPT_TIME}


def mid_turn(text):
    """An owner message typed while the session ran: a queued_command attachment."""
    return {"type": "attachment", "attachment": {"type": "queued_command", "prompt": text}, "timestamp": TRANSCRIPT_TIME}


def ask(tu):
    """The assistant's AskUserQuestion call with id `tu`."""
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": tu, "name": "AskUserQuestion", "input": {"questions": []}}]}, "timestamp": TRANSCRIPT_TIME}


def tool_result(tu, text, is_error=False):
    """The user record that holds the result of tool call `tu`."""
    block = {"type": "tool_result", "tool_use_id": tu, "content": text}
    if is_error:
        block["is_error"] = True
    return {"type": "user", "message": {"content": [block]}, "timestamp": TRANSCRIPT_TIME}


def write_call(tu, path, content):
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": tu, "name": "Write", "input": {"file_path": path, "content": content}}]},
        "timestamp": TRANSCRIPT_TIME}


def edit_call(tu, path, old, new):
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": tu, "name": "Edit", "input": {"file_path": path, "old_string": old, "new_string": new}}]},
        "timestamp": TRANSCRIPT_TIME}


def multi_edit_call(tu, path, edits):
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": tu, "name": "MultiEdit", "input": {"file_path": path, "edits": edits}}]},
        "timestamp": TRANSCRIPT_TIME}


def write_jsonl(folder, records, spaced=False, name=TRANSCRIPT_NAME):
    """One record per line, in the compact form Claude Code writes (no space after `:` or `,`). `spaced=True` writes the
    default JSON form instead, with a space after each `:` and `,`, so a case can pin a transcript in either form.
    `name` writes a second transcript beside the session's own, such as a parent's."""
    path = os.path.join(folder, name)
    separators = (", ", ": ") if spaced else (",", ":")
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, separators=separators) + "\n")
    return path


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def handoff_at(folder, text):
    """The current handoff file of the case, with `text` as its content."""
    return write_text(os.path.join(folder, HANDOFF_NAME), text)


def no_other_handoffs(sid):
    """handoff_path_of for a case that copies no other handoff: its path names no file."""
    return os.path.join(ROOT, "no-such-handoff-" + sid + ".md")


def extract_of(folder, records, handoff_text, handoff_path_of=no_other_handoffs, spaced=False):
    """The extract's text for one transcript and one current handoff."""
    transcript = write_jsonl(folder, records, spaced=spaced)
    handoff = handoff_at(folder, handoff_text)
    return handoff_extract.build_extract(SID, transcript, handoff, handoff_path_of)


def part1_lines(text):
    """The Part 1 lines of an extract: `L<line> <time> <kind>: <words>`, between the Part 1 and Part 2 headers."""
    rows, inside = [], False
    for ln in text.splitlines():
        if ln.startswith("# Part 1."):
            inside = True
        elif ln.startswith("# Part 2"):
            break
        elif inside and ln.startswith("L"):
            rows.append(ln)
    return rows


def part2_lines(text):
    """The Part 2 lines of an extract: the `<label> | <line>` rows and the `reworded as` rows that follow them."""
    rows, after = [], False
    for ln in text.splitlines():
        if ln.startswith("# Part 2"):
            after = True
            continue
        if after and ln.strip():
            rows.append(ln)
    return rows


def kinds_and_words(text):
    """[(kind, words)] for each Part 1 line, in transcript order."""
    out = []
    for ln in part1_lines(text):
        head, _, words = ln.partition(": ")
        out.append((head.split(" ")[-1], words))
    return out


# ------------------------------------------------------------------------------ Part 1: the owner's words

def case_owner_messages_keep_typed_mid_turn_and_answers_in_order():
    """Part 1 keeps a typed turn, a mid-turn message and a question-box answer, each once and in transcript order.
    The answer is the result of an AskUserQuestion call, not a tool result."""
    folder = case_dir("kept")
    text = extract_of(folder, [
        typed("first typed turn"),
        mid_turn("a message typed while it ran"),
        ask("ask-1"),
        tool_result("ask-1", "the owner's picked answer"),
        typed("last typed turn"),
    ], "# Handoff\n")
    got = kinds_and_words(text)
    want = [("typed", "first typed turn"), ("mid-turn", "a message typed while it ran"),
            ("question-box", "the owner's picked answer"), ("typed", "last typed turn")]
    problems = []
    if got != want:
        problems.append("Part 1 kinds and words: want %r, got %r" % (want, got))
    if ": %d. Format" % len(want) not in part1_header(text):
        problems.append("the Part 1 header does not count %d messages: %r" % (len(want), part1_header(text)))
    return problems


def part1_header(text):
    """The Part 1 header line, or "" when the extract has none."""
    return next((ln for ln in text.splitlines() if ln.startswith("# Part 1.")), "")


def case_owner_messages_leave_out_tool_results_and_harness_text():
    """Part 1 leaves out a tool result, a failed question-box answer, a check-in, a promptSource system record, Stop
    feedback, an interrupt, a compaction summary and a peer message. A plain typed line stays, as the control."""
    folder = case_dir("left-out")
    text = extract_of(folder, [
        tool_result("bash-1", "ls output: a.txt b.txt"),
        ask("ask-err"),
        tool_result("ask-err", "the tool failed", is_error=True),
        {"type": "user", "isMeta": True, "message": {"content": "Time check-in: the session is idle"}, "timestamp": TRANSCRIPT_TIME},
        {"type": "user", "promptSource": "system", "message": {"content": "A scheduled check-in"}, "timestamp": TRANSCRIPT_TIME},
        typed("Stop hook feedback:\nname the item in the inbox"),
        typed("[Request interrupted by user]"),
        {"type": "user", "isCompactSummary": True, "message": {"content": "This session is being continued from before."},
         "timestamp": TRANSCRIPT_TIME},
        {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "a peer's note",
                                               "origin": {"kind": "peer"}}, "timestamp": TRANSCRIPT_TIME},
        typed("the owner's real line"),
    ], "# Handoff\n")
    got = kinds_and_words(text)
    leaked = {
        "a tool result": "ls output: a.txt b.txt",
        "an errored question-box answer": "the tool failed",
        "a check-in": "Time check-in: the session is idle",
        "a system record": "A scheduled check-in",
        "Stop hook feedback": "Stop hook feedback:",
        "an interrupt": "[Request interrupted by user]",
        "a compaction summary": "This session is being continued from before.",
        "a peer message": "a peer's note",
    }
    problems = []
    for label, words in leaked.items():
        if any(w.startswith(words) for _, w in got):
            problems.append("Part 1 leaks %s: %r" % (label, words))
    if ("typed", "the owner's real line") not in got:
        problems.append("Part 1 drops the owner's own line: got %r" % (got,))
    return problems


def case_empty_transcript_counts_zero_messages():
    """A transcript with no owner message: Part 1 says 0 and lists nothing."""
    folder = case_dir("empty")
    text = extract_of(folder, [tool_result("bash-2", "ok")], "# Handoff\n")
    problems = []
    if ": 0. Format" not in part1_header(text):
        problems.append("Part 1 with no owner message does not say 0: %r" % part1_header(text))
    if kinds_and_words(text):
        problems.append("Part 1 lists a line for an empty transcript: %r" % kinds_and_words(text))
    return problems


# ------------------------------------------------------------------------------ Part 2: lost lines

def case_lost_lines_come_from_earlier_write_and_edit_texts():
    """Part 2 lists a line an earlier Write holds, an Edit's old_string and a MultiEdit's old_string, when the current
    handoff lacks it. A line the current handoff still holds is not listed."""
    folder = case_dir("writes")
    current = "# Handoff\n- `#1` keep this line\n"
    text = extract_of(folder, [
        write_call("w1", os.path.join(folder, HANDOFF_NAME),
                   "# Handoff\n- `#1` keep this line\n- an old line the write dropped\n"),
        edit_call("e1", os.path.join(folder, HANDOFF_NAME), "- an edit line that is gone\n", ""),
        multi_edit_call("m1", os.path.join(folder, HANDOFF_NAME),
                        [{"old_string": "- a multi edit line that is gone", "new_string": ""}]),
    ], current)
    rows = part2_lines(text)
    problems = []
    for want in ("an old line the write dropped", "an edit line that is gone", "a multi edit line that is gone"):
        if not any(r.startswith("W") or r.startswith("E") for r in rows if r.endswith("| " + want)):
            problems.append("Part 2 has no row for %r: %r" % (want, rows))
    if any(r.endswith("| #1 keep this line") or r.endswith("| `#1` keep this line") for r in rows):
        problems.append("Part 2 lists a line the current handoff still holds: %r" % rows)
    if not any(ln.startswith("# Part 2. Lines an earlier handoff version held and the current one lacks: 3") for ln in
               text.splitlines()):
        problems.append("the Part 2 header does not count 3 lost lines")
    return problems


def case_lost_lines_come_from_the_inherited_handoff():
    """Part 2 reads the handoff this one was copied from (its `Inherited` line names the session), and lists a line it
    holds that the current handoff lacks. The label is `I` and the first eight characters of the session id."""
    folder = case_dir("inherited")
    old_sid = "oldsess12345"
    old_path = write_text(os.path.join(folder, old_sid + ".md"),
                          "# Handoff\n- `#9` an inherited line the copy dropped\n")

    def handoff_path_of(sid):
        return old_path if sid == old_sid else os.path.join(folder, "missing-" + sid + ".md")

    text = extract_of(folder, [], "# Handoff\nInherited: copy of the handoff of session %s\n" % old_sid,
                      handoff_path_of)
    rows = part2_lines(text)
    if not any(r.startswith("I" + old_sid[:8] + " | ") and r.endswith("an inherited line the copy dropped") for r in rows):
        return ["Part 2 has no I-row for the inherited handoff's lost line: %r" % rows]
    return []


OWNER_QUOTE = "keep the audit hold on the next compaction"


def case_owner_quotes_keep_a_quote_the_parent_transcript_holds():
    """A quote in a handoff copied from another session is the owner's when that session's transcript holds his words:
    owner_quotes keeps it when the parent is in `parents`. With no parent, the same quote is not in this session's own
    transcript, so it is dropped."""
    folder = case_dir("parent-quotes")
    transcript = write_jsonl(folder, [typed("an unrelated line typed in this session")])
    parent = write_jsonl(folder, [typed(OWNER_QUOTE)], name="parent-" + TRANSCRIPT_NAME)
    handoff_text = '- the owner said "%s" and it stands\n' % OWNER_QUOTE
    problems = []
    kept = [span for span, _line in handoff_extract.owner_quotes(transcript, handoff_text, [parent])]
    if kept != [OWNER_QUOTE]:
        problems.append("owner_quotes with the parent transcript keeps %r, want the inherited quote" % kept)
    dropped = [span for span, _line in handoff_extract.owner_quotes(transcript, handoff_text)]
    if dropped:
        problems.append("owner_quotes with no parent keeps %r, want none" % dropped)
    return problems


def case_unreadable_parent_is_skipped_with_a_stderr_line():
    """A parent transcript that cannot be read is skipped: the session's own quote is still kept, and stderr says the
    parent's quotes go unstored."""
    folder = case_dir("parent-unreadable")
    transcript = write_jsonl(folder, [typed(OWNER_QUOTE)])
    missing = os.path.join(folder, "no-such-parent.jsonl")
    handoff_text = '- the owner said "%s" and it stands\n' % OWNER_QUOTE
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        kept = [span for span, _line in handoff_extract.owner_quotes(transcript, handoff_text, [missing])]
    problems = []
    if kept != [OWNER_QUOTE]:
        problems.append("the session's own quote with an unreadable parent is %r, want it kept" % kept)
    if "a parent transcript cannot be read" not in err.getvalue():
        problems.append("no stderr line says a parent transcript cannot be read: %r" % err.getvalue()[:160])
    return problems


def case_reworded_line_is_marked_and_a_gone_line_is_not():
    """A lost line the current handoff reworded is followed by a `reworded as` row that gives the close line. A line with no
    close match gets no such row."""
    folder = case_dir("reworded")
    text = extract_of(folder, [
        write_call("w1", os.path.join(folder, HANDOFF_NAME),
                   "# Handoff\n- the handoff keeps the owner's ask about the extract\n- an unrelated line entirely gone\n"),
    ], "# Handoff\n- the handoff keeps the owners ask about the extracts\n")
    lines = text.splitlines()
    problems = []
    idx = [i for i, ln in enumerate(lines) if ln.endswith("| the handoff keeps the owner's ask about the extract")]
    if not idx:
        return ["Part 2 has no row for the reworded line: %r" % part2_lines(text)]
    nxt = lines[idx[0] + 1] if idx[0] + 1 < len(lines) else ""
    if not nxt.startswith("    reworded as: the handoff keeps the owners ask about the extracts"):
        problems.append("the reworded line has no `reworded as` mark on the next row: %r" % nxt)
    gone = [i for i, ln in enumerate(lines) if ln.endswith("| an unrelated line entirely gone")]
    if not gone:
        problems.append("Part 2 has no row for the line with no close match")
    elif gone[0] + 1 < len(lines) and lines[gone[0] + 1].startswith("    reworded as"):
        problems.append("a line with no close match is marked reworded: %r" % lines[gone[0] + 1])
    return problems


# ------------------------------------------------------------------------------ fail open

def case_missing_transcript_keeps_both_parts_and_says_why():
    """No transcript: build_extract does not raise. Part 1 says it could not be made, and Part 2 is still written."""
    folder = case_dir("no-transcript")
    handoff = handoff_at(folder, "# Handoff\n")
    try:
        text = handoff_extract.build_extract(SID, os.path.join(folder, "absent.jsonl"), handoff, no_other_handoffs)
    except Exception as e:  # a raise is the failure this case names
        return ["build_extract raised %s with no transcript: %s" % (type(e).__name__, e)]
    problems = []
    if "# Part 1 could not be made" not in text:
        problems.append("Part 1 does not say it could not be made: %r" % text[:200])
    if "# Part 2" not in text:
        problems.append("Part 2 is missing when the transcript is absent")
    return problems


def case_owner_message_of_1750_characters_prints_whole():
    """An owner message of 1,750 characters prints whole in Part 1. Only a pasted block inside a message is cut, so the
    message's length alone cuts nothing."""
    folder = case_dir("whole-1750")
    msg = ("owner words kept whole. " * 73)[:1750]
    if len(msg) != 1750:
        return ["fixture: the message is %d characters, want 1750" % len(msg)]
    text = extract_of(folder, [typed(msg)], "# Handoff\n")
    problems = []
    got = kinds_and_words(text)
    if got != [("typed", msg)]:
        problems.append("the 1,750-character message is not whole in Part 1: got %d line(s), the first %d characters of "
                        "its words are %r" % (len(got), 60, (got[0][1] if got else "")[:60]))
    if "[cut at" in text or "[pasted block cut" in text:
        problems.append("Part 1 carries a cut mark on a message with no pasted block")
    return problems


def case_pasted_block_is_cut_with_its_mark():
    """Only a pasted block inside an owner message is cut, at 600 characters: the cut says so and names the transcript
    line that holds the whole block. The words around the block stay whole. The control: a fenced block of 600
    characters or fewer stays whole."""
    folder = case_dir("pasted-cut")
    block = "> " + "pasted " * 143   # 1,003 characters: over the paste cut
    msg = "Here is what I pasted:\n" + block + "\nThat is all, keep it whole."
    ctrl = "Look:\n```\n" + "code " * 100 + "\n```\nDone."   # the fenced block is about 500 characters
    text = extract_of(folder, [typed(msg), typed(ctrl)], "# Handoff\n")
    rows = part1_lines(text)
    if len(rows) != 2:
        return ["Part 1 holds %d line(s), want 2" % len(rows)]
    line_no = rows[0].split(" ")[0]
    words, ctrl_words = rows[0].partition(": ")[2], rows[1].partition(": ")[2]
    mark = "[pasted block cut at 600 of %d characters; the whole is at transcript line %s]" % (len(block), line_no)
    problems = []
    if not words.startswith("Here is what I pasted: <nl> "):
        problems.append("the words before the pasted block are not whole: %r" % words[:80])
    if block[:600] not in words or mark not in words:
        problems.append("the pasted block is not cut at 600 characters with its mark: %r" % words[-160:])
    if not words.endswith(" <nl> That is all, keep it whole."):
        problems.append("the words after the pasted block are not whole: %r" % words[-60:])
    if "pasted block cut" in ctrl_words or not ctrl_words.endswith(" <nl> Done."):
        problems.append("the control: a fenced block under 600 characters is not whole: %r" % ctrl_words[-120:])
    return problems


def case_spaced_transcript_owner_message_is_found():
    """A transcript in the default JSON form, with a space after each colon, still holds the owner's typed message: Part 1
    prints it whole. The compact form is the case above; this is the spaced one."""
    folder = case_dir("spaced-transcript")
    msg = "Keep this spaced line whole."
    text = extract_of(folder, [typed(msg)], "# Handoff\n", spaced=True)
    got = kinds_and_words(text)
    if got != [("typed", msg)]:
        return ["the owner message is not in Part 1 of a spaced transcript: got %r, want [('typed', %r)]" % (got, msg)]
    return []

CASES = (
    case_owner_messages_keep_typed_mid_turn_and_answers_in_order,
    case_owner_messages_leave_out_tool_results_and_harness_text,
    case_empty_transcript_counts_zero_messages,
    case_lost_lines_come_from_earlier_write_and_edit_texts,
    case_lost_lines_come_from_the_inherited_handoff,
    case_owner_quotes_keep_a_quote_the_parent_transcript_holds,
    case_unreadable_parent_is_skipped_with_a_stderr_line,
    case_reworded_line_is_marked_and_a_gone_line_is_not,
    case_missing_transcript_keeps_both_parts_and_says_why,
    case_owner_message_of_1750_characters_prints_whole,
    case_pasted_block_is_cut_with_its_mark,
    case_spaced_transcript_owner_message_is_found,
)


def main():
    no = no_cases_exit(CASES, "test_handoff_extract")
    if no is not None:
        return no
    return run_cases(CASES)


if __name__ == "__main__":
    sys.exit(main())
