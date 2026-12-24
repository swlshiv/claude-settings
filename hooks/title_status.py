#!/usr/bin/env python3
"""The session title status codes (decision session-title-status): the one home of the codes and the separator.

A title is `<code> - <rest>`. `code_of` splits one. `reminder` is the printed line that asks a session to rename
itself: `--pr-opened` (`rev`) and the merge tool (`mq`, `fin`) print it. `message_line` is the line
hooks/local_time.py prints when the owner's typed message ends a `!!` or `??`. No hook sets a title itself: the
desktop app's session list does not show a title that a hook set.

Modes:
- --wrap-up: after the next-step box, prints the rename line, or a line that asks to check the whole title.
- --pr-opened: after a shell call that opens a pull request, prints the `rev` line.

`--wrap-up` is the PostToolUse hook of the next-step box (matcher mcp__ccd_turn__wrap_up on the desktop, WrapUp in the cloud). An ask that blocks wants
`!!`, any other ask wants `??`, and no ask removes either. When the code the title shows is the one the box calls
for, it asks the session to check the whole title. A line prints only where the session can rename itself, a desktop
or a cloud session (`rename_tool`).

`--pr-opened` is the PostToolUse hook of a shell call that opens a pull request (the `if` filter in settings.json). It
prints the `rev` line at once, in such a session, when the call printed a pull request URL.

No mode sends an agent a line: the session it runs in renames itself.

Cost: no child process and no file written. `--pr-opened` is one process per shell call whose text holds `create`, in
every kind of session. `--wrap-up` is one process per next-step box, and reads the end of the transcript. Under a `!!`
or `??`, the title underneath and a check-in the session set are looked for backward through the transcript.

Any bad input or failed read is silent: no line and no title.
"""
import json
import os
import re
import sys

CODES = ("!!", "??", "held", "rev", "mq", "wait", "fin")  # highest first
SEP = " - "
OWNER_CLEARS = ("!!", "??")  # the codes the owner's message ends
COMES_BACK = ("held", "rev", "mq", "wait")  # the codes that show again once a code above them is removed
TOOL = "mcp__ccd_session_mgmt__set_session_title"
CLOUD_TOOL = "mcp__claude-code-remote__set_session_title"
_TITLE_LINE = re.compile(rb'"custom-title"|set_session_title')
_KEEP_ENDING = "Keep an ending such as ` - C1`."
_CODE_LIST ="Codes, highest first: %s. No code means working." % ", ".join(CODES)


def code_of(title):
    """-> (code, rest) for `<code> - <rest>` with a known code, else ("", title)."""
    code, sep, rest = title.partition(SEP)
    return (code, rest) if sep and code in CODES else ("", title)


def cloud():
    """True in a cloud session."""
    return os.environ.get("CLAUDE_CODE_REMOTE") == "true"


def rename_tool():
    """The tool this session renames itself with, or None: a terminal session has none."""
    if cloud():
        return CLOUD_TOOL
    return TOOL if os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("claude-desktop") else None


def _call_hint():
    """The rename tool's name, and in the cloud the session_id it needs."""
    if not cloud():
        return TOOL
    import override
    return "%s, session_id `%s`" % (CLOUD_TOOL, override.remote_session_id() or "<this session's id>")


def title_in(record):
    """The title a transcript record sets, or None. A desktop session writes a custom-title record. A cloud session
    writes none, so there the title is the one in its own call of the rename tool."""
    if record.get("type") == "custom-title":
        title = record.get("customTitle")
        return title if isinstance(title, str) else None
    message = record.get("message")
    blocks = message.get("content") if record.get("type") == "assistant" and isinstance(message, dict) else None
    for block in reversed(blocks if isinstance(blocks, list) else []):
        if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == CLOUD_TOOL:
            given = block.get("input")
            import override
            if isinstance(given, dict) and given.get("session_id") == override.remote_session_id():
                title = given.get("title")
                return title if isinstance(title, str) else None
    return None


def reminder(code, rest="<rest of the title>", when="", otherwise=""):
    """The line that asks for the title `<code> - <rest>`, or `<rest>` when `code` is "". `when` states a condition
    the session judges, and `otherwise` what to do when it fails."""
    title = code + SEP + rest if code else rest
    return ("Title code: %sset this session's title to `%s` (%s).\n"
            "%sIf the rest no longer says what this session is doing, rewrite it too. %s %s"
            % (when, title, _call_hint(), otherwise, _KEEP_ENDING, _CODE_LIST))


def check_line(title=None):
    """The line that asks a session to check its whole title, code and words, when no code change is known. A cloud
    session that never renamed itself has no title to quote."""
    reads = "read this session's title (get_session)" if title is None else "this session's title reads `%s`" % title
    return ("Title check: %s. If it no longer says what this session is doing now, or its code is no longer true, set "
            "one that does (%s). %s %s" % (reads, _call_hint(), _KEEP_ENDING, _CODE_LIST))


def _titles(transcript):
    """The transcript's custom titles, newest first. An unreadable transcript yields none."""
    import override  # its backward reader: the one home of that read
    for record in override._records_backward(transcript, _TITLE_LINE):
        title = title_in(record) if isinstance(record, dict) else None
        if title is not None:
            yield title


def _title_without_ask(rest, transcript):
    """The title to show once `!!` or `??` leaves `rest`: the code under it, read from the newest earlier title that
    carries neither, whatever its words, else `rest` alone. None when the transcript cannot be read, so the code under
    it is unknown."""
    try:
        with open(transcript, "rb"):
            pass
    except (OSError, TypeError, ValueError):
        return None
    for title in _titles(transcript):
        code = code_of(title)[0]
        if code not in OWNER_CLEARS:
            return code + SEP + rest if code in COMES_BACK else rest
    return rest


def cleared_title(hook, tail_titles=()):
    """The title an owner's message leaves, or None when it changes none. `hook` is the UserPromptSubmit payload, and
    `tail_titles` the custom titles of the transcript tail the message hook already read, oldest first: a title with no
    code costs no further read."""
    transcript = hook.get("transcript_path")
    title = hook.get("session_title")
    if not isinstance(title, str):
        title = tail_titles[-1] if tail_titles else ""
    code, rest = code_of(title)
    if code not in OWNER_CLEARS:
        return None
    import override  # a check-in or fired task reaches here before its transcript record is written
    prompt = hook.get("prompt")
    if override.session_wrote(prompt, transcript) or (isinstance(prompt, str) and override.FIRED_TASK.search(prompt)):
        return None
    return _title_without_ask(rest, transcript)


def message_line(hook, tail_titles=()):
    """The rename line for one owner's message, or None when the title keeps its code or no session list shows it."""
    title = cleared_title(hook, tail_titles) if rename_tool() else None
    return None if title is None else reminder(*code_of(title))


def wrap_up_line(hook):
    """The line for one next-step box: a rename when the box changes the code, else a check of the whole title. None
    when the transcript holds no title."""
    box = hook.get("tool_input") if isinstance(hook, dict) else None
    if not isinstance(box, dict) or not box:
        return None
    transcript = hook.get("transcript_path")
    title = next(_titles(transcript), None)
    if title is None:
        if not cloud():
            return None
        if box.get("ask"):
            return reminder("!!" if box.get("blocked") else "??")
        return check_line()
    code, rest = code_of(title)
    if box.get("ask"):
        want = "!!" if box.get("blocked") else "??"
        return check_line(title) if code == want else reminder(want, rest)
    under = _title_without_ask(rest, transcript) if code in OWNER_CLEARS else None
    return check_line(title) if under is None else reminder(*code_of(under))


def pr_opened_line(hook):
    """The `rev` line when a shell call opened a pull request and printed its URL, else None."""
    import ci_wake  # its command split and reply reader: the one home of each
    import stall_watch
    from guard_merge import gh_call_of
    command = (hook.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return None
    powershell = hook.get("tool_name") == "PowerShell"
    if not any((gh_call_of(part) or [])[:2] == ["pr", ci_wake.CREATE_WORD] for part in ci_wake.shell_segments(command, powershell)):
        return None
    out = ci_wake.streams(hook.get("tool_response"))[0]
    if not any(stall_watch.PR_FULL_URL.fullmatch(line.strip()) for line in out.splitlines()):
        return None
    return reminder("rev", when="at the end of this turn, if this pull request is still in review and no higher code applies, ")


MODES = {"--wrap-up": wrap_up_line, "--pr-opened": pr_opened_line}


def main(argv):
    try:
        mode = next((MODES[a] for a in argv if a in MODES), None)
        if mode and rename_tool():
            hook = json.loads(sys.stdin.buffer.read().decode("utf-8"))
            line = None if hook.get("agent_id") else mode(hook)
            if line:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": line}}))
    except Exception:  # advisory: a title is never worth an error in the session
        pass
    return 0


if __name__ == "__main__":
    try:
        import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    except ImportError:
        pass
    else:
        utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
