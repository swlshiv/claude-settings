#!/usr/bin/env python3
"""The session title status codes (decision session-title-status): the one home of the codes, the title form, the length
cap and the short repo names.

A title is `<code> [<repo>] <role>: <words>`, and `[<repo>-c]` in a cloud session. `code_of` splits one, the old
`<code> - <rest>` form too. `short_name` gives a repo its short name. `reminder` is the printed line that asks a session to rename
itself: `--pr-opened` (`rev`) and the merge tool (`mq`, `fin`) print it. `message_line` is the line
hooks/local_time.py prints on each message: on one the owner types, the rename that ends a `!!` or `??`, else a title
check; on one no person typed, a line that ends and lowers no code. `busy_line` is the Stop backstop's reason
(hooks/stall_watch.py). No hook that sets a title is built: such a hook only copies text from the event's JSON, so it
cannot write the words or pick the code.

Modes:
- --wrap-up: after the next-step box, prints the rename line, or a line that asks to check the whole title.
- --pr-opened: after a shell call that opens a pull request, prints the `rev` line.
- --check-rename: before a call of either rename tool, refuses a wrong title (`refusal`) and states the rule. A title
  the owner types himself does not pass through it.

`--wrap-up` is the PostToolUse hook of the next-step box (matcher mcp__ccd_turn__wrap_up on the desktop, WrapUp in the cloud). An ask that blocks wants
`!!`, any other ask wants `??`, and no ask removes either. When the code the title shows is the one the box calls
for, it asks the session to check the whole title. A line prints only where the session can rename itself, a desktop
or a cloud session (`rename_tool`).

`--pr-opened` is the PostToolUse hook of a shell call that opens a pull request (the `if` filter in settings.json). It
prints the `rev` line at once, in such a session, when the call printed a pull request URL.

No mode sends an agent a line: the session it runs in renames itself.

Cost: no child process and no file written. `--check-rename` is one process per rename call. `--pr-opened` is one process per shell call whose text holds `create`, in
every kind of session. `--wrap-up` is one process per next-step box, and reads the end of the transcript. Under a `!!`
or `??`, the title underneath and a check-in the session set are looked for backward through the transcript.

Any bad input or failed read is silent: no line and no title.
"""
import json
import os
import re
import sys

CODES = ("!!", "??", "bz", "park", "rev", "mq", "W8", "fin")  # highest first
SEP = " - "  # the old form, `<code> - <rest>`, which still reads
OLD_CODES = {"held": "park", "wait": "W8"}  # in the old form only
OWNER_CLEARS = ("!!", "??")  # the codes the owner's message ends
NO_HIGHER = " and no higher code applies"  # the condition of each line that asks for a code a higher one can hide
TURN_CODES = OWNER_CLEARS + ("bz",)  # codes that hide the one underneath and never come back
COMES_BACK = ("park", "rev", "mq", "W8")  # the codes that show again once a code above them is removed
CAP = 40  # characters of a whole title  # time-pinned-ok: bounds what the owner reads in the session list
SHORT_NAMES = {"claude-settings": "cs", "degen": "dg", "banchi": "bc", "home": "ha", "mailaudit": "ma"}
ROLES = ("coo", "triage", "consultant")
_TITLE = re.compile(r"(?:(?P<code>\S+) )?\[(?P<repo>[a-z0-9]+)(?P<cloud>-c)?\](?: (?:%s))?: (?P<words>\S.*)\Z"
                    % "|".join(ROLES))
# A `#12`, `PR 12` or `card 12`. "C# 8", "Card 3D" and "PR2" are names, not numbers.
_NUMBER = re.compile(r"(?<![a-z])#\d+|\b(?:PR|card)(?:\s*#|\s+)\d+\b", re.IGNORECASE)
TOOL = "mcp__ccd_session_mgmt__set_session_title"
CLOUD_TOOL = "mcp__claude-code-remote__set_session_title"
_TITLE_LINE = re.compile(rb'"custom-title"|set_session_title')
_WRITE_FRESH = "Write the words fresh from what this session is working on now."
_BZ = ("Set `bz` with your first tool call, unless a higher code applies, and at the end of the turn set the code then "
       "true. A turn that needs no other tool skips `bz`.")
_CODE_LIST = ("Codes, highest first: %s. !! stopped until the owner acts; ?? a question or offer waits; bz this turn or "
              "your own agents or workflows run; park the owner said wait; rev pull request in review; mq in the merge "
              "queue; W8 waiting on something outside the session (another session, a usage limit, a busy machine, a "
              "run of checks); fin done, safe to archive." % ", ".join(CODES))


def code_of(title):
    """-> (code, rest) for `<code> [<repo>]...` or the old `<code> - <rest>` with a known code, else ("", title)."""
    code, sep, rest = title.partition(SEP)
    if sep and (code in CODES or code in OLD_CODES):
        return OLD_CODES.get(code, code), rest
    code, sep, rest = title.partition(" ")
    return (code, rest) if sep and code in CODES and rest.startswith("[") else ("", title)


def short_name(repo):
    """The short name of the repo `repo` (no owner part): its row, else the first letters of its first two words, or
    of a one-word name its first two. A derived name that equals a row's takes a number."""
    if repo in SHORT_NAMES:
        return SHORT_NAMES[repo]
    words = [w for w in re.split(r"[-_.,]", repo.lower()) if w] or [repo]
    short = words[0][0] + words[1][0] if len(words) > 1 else words[0][:2]
    return short + "2" if short in SHORT_NAMES.values() else short


def cloud_title(repo: str, slug: str) -> str:
    """The label bin/lane-start gives a cloud lane in `owner/name`: the words of its slug, cut at a word to fit the cap,
    less any number or `Lane ` lead the rename check refuses. A slug of nothing else reads `New Work`. No rule reads or
    requires it (decision agent-model-cap, The lane title)."""
    lead = "[%s-c]: " % short_name(repo.rpartition("/")[2])
    text = " ".join(w[:1].upper() + w[1:] for w in slug.split("-") if w)
    cut = None
    while cut != text:  # a cut can join the words around it into a new match
        cut, text = text, " ".join(_NUMBER.sub("", text).split())
        text = re.sub(r"^(?:Lane )+", "", text)
    text = text or "New Work"
    if len(lead + text) > CAP:
        head = text[:CAP - len(lead) + 1]
        text = head.rpartition(" ")[0] or head[:-1]
    return lead + text


def refusal(title, tool):
    """Why the rename tool `tool` may not set `title`, or None. A desktop session's cloud tool call may name a cloud
    session or this one, so it takes either bracket."""
    if len(title) > CAP:
        return "The title is %d characters. The whole title, ending included, is at most %d characters." % (len(title), CAP)
    found = _TITLE.match(title)
    head = title.partition(" ")[0]
    code = found.group("code") if found else (head if head in OLD_CODES else None)
    if code is not None and code not in CODES:
        return "`%s` is not a title code. Codes, highest first: %s. No code: drop it and its space." % (code, ", ".join(CODES))
    want = "[<repo>-c]" if cloud() else "[<repo>]"
    form = ("A title is `<code> %s <role>: <words>`; the role (%s) is there only while its lease or hat is held, and the "
            "code only when one applies." % (want, ", ".join(ROLES)))
    if not found:
        return form
    if (cloud() and not found.group("cloud")) or (tool != CLOUD_TOOL and not cloud() and found.group("cloud")):
        return "The bracket of this %s session is `%s`. %s" % ("cloud" if cloud() else "local", want, form)
    words = found.group("words")
    if _NUMBER.search(words):
        return "The words hold no PR, card or item number: name the thing being worked on."
    if words.startswith("Lane "):
        return "The words do not start with `Lane `: name the thing being worked on."
    return None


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


def rules():
    """The title form and its limits, which every printed line carries."""
    bracket = "-c" if cloud() else ""
    return ("Form: `<code> [<repo>%s] <role>: <words>`, at most %d characters in all. No code: drop it and its space. "
            "Role: %s, only while you hold its lease or hat; a lane has none. An old role title such as `claude-settings "
            "Triage - C1` becomes `[cs%s] triage: <words> - C1`. <repo> is the short name of the repo of your work (keep "
            "the title's unless the work moved): %s; another repo takes the first letter of each of its first two words "
            "(split on - _ . ,), or the first two letters of a one-word name, and a number if a listed one has them (ma2). "
            "Words: in Title Case, name the thing being worked on, not the step, the distinctive word first; no repo name, "
            "`Lane <slug>:`, PR, card or item number, or state the code says; change them only when the work changes. "
            "Keep an ending such as ` - C1`."
            % (bracket, CAP, ", ".join(ROLES), bracket, ", ".join("%s %s" % row for row in SHORT_NAMES.items())))


def reminder(code, old=None, when="", otherwise=""):
    """The line that asks for a title of `code` and new words, or of new words alone when `code` is "". `old` is the
    title the session shows, named so that its ending and role are kept, never as the title to set. `when` states
    a condition the session judges, and `otherwise` what to do when it fails."""
    form = "%s[<repo>%s]: <new words>" % (code + " " if code else "", "-c" if cloud() else "")
    named = "" if old is None else " The old title was `%s`: do not copy its words." % old
    return ("Title code: %sset this session's title to `%s`%s (%s).\n"
            "%s%s%s %s %s"
            % (when, form, "" if code else ", with no code", _call_hint(), otherwise, _WRITE_FRESH, named, rules(),
               _CODE_LIST))


def check_line(title=None, after=""):
    """The line that asks a session to check its whole title, code and words, when no code change is known. A cloud
    session that never renamed itself has no title to quote. `after` is a sentence put after the line."""
    old = "read this session's old title (get_session)" if title is None else "the old title reads `%s`" % title
    return ("Title check: %s. %s If the title then differs, or its code is no longer true, set the new one (%s).%s %s %s"
            % (old, _WRITE_FRESH, _call_hint(), after, rules(), _CODE_LIST))


def start_line():
    """The line for a desktop session that shows no title yet."""
    return ("Title check: this session has no title yet. Set one (%s). %s\n%s %s %s"
            % (_call_hint(), _BZ, _WRITE_FRESH, rules(), _CODE_LIST))


def machine_line():
    """The line for a turn that a message no person typed starts."""
    return ("Title: no person typed this message, so it ends no code and lowers none; a code changes only when the work "
            "does (%s). %s\n%s %s" % (_call_hint(), _BZ, rules(), _CODE_LIST))


def busy_line(title):
    """The Stop backstop's reason when `title` still reads `bz`, else None."""
    if code_of(title)[0] != "bz":
        return None
    return ("The title still reads `%s`, and no agent or workflow of this session runs. Set the code that is now true, "
            "or none, before you stop (%s). %s Do not copy the old title's words. %s %s"
            % (title, _call_hint(), _WRITE_FRESH, _CODE_LIST, rules()))


def newest_title(transcript):
    """The title the transcript shows now, or None."""
    return next(_titles(transcript), None)


def _titles(transcript):
    """The transcript's custom titles, newest first. An unreadable transcript yields none."""
    import override  # its backward reader: the one home of that read
    for record in override._records_backward(transcript, _TITLE_LINE):
        title = title_in(record) if isinstance(record, dict) else None
        if title is not None:
            yield title


def _code_under(transcript):
    """The code to show once `!!` or `??` is gone: that of the newest earlier title whose code is not a turn's own
    (TURN_CODES), when it comes back, else "". None when the transcript cannot be read, so the code is unknown."""
    try:
        with open(transcript, "rb"):
            pass
    except (OSError, TypeError, ValueError):
        return None
    for title in _titles(transcript):
        code = code_of(title)[0]
        if code not in TURN_CODES:
            return code if code in COMES_BACK else ""
    return ""


def _shown(hook, tail_titles):
    """The title the session shows: the one the hook is given, else the newest of `tail_titles`, else ""."""
    title = hook.get("session_title")
    if isinstance(title, str):
        return title
    return tail_titles[-1] if tail_titles else ""


def message_line(hook, tail_titles=(), typed=True):
    """The line for one message, or None when no session list shows the title. `typed` is False for one the message hook
    knows no person typed, and a check-in or a fired task is found here too. On a typed one under `!!` or `??` it is the
    rename that drops the code; else a check of the whole title, from the title already in hand: no further read of the
    transcript. `tail_titles` are the custom titles of the transcript tail the message hook already read, oldest
    first."""
    if not rename_tool():
        return None
    shown = _shown(hook, tail_titles)
    clears = code_of(shown)[0] in OWNER_CLEARS
    import override  # a check-in or fired task reaches here before its transcript record is written
    prompt = hook.get("prompt")
    transcript = hook.get("transcript_path")
    # The transcript is read back for a check-in only under a code that the message would end.
    if (not typed or override.session_wrote(prompt, transcript if clears else None)
            or (isinstance(prompt, str) and override.FIRED_TASK.search(prompt))):
        return machine_line()
    if clears:
        code = _code_under(transcript)
        return None if code is None else "%s\n%s" % (reminder(code, shown), _BZ)
    if not shown and not cloud():
        return start_line()
    return check_line(shown or None, after=" Do this at the end of the turn. " + _BZ)


def wrap_up_line(hook):
    """The line for one next-step box: a rename when the box changes the code, else a check of the whole title. None
    when the transcript holds no title."""
    box = hook.get("tool_input") if isinstance(hook, dict) else None
    if not isinstance(box, dict) or not box:
        return None
    transcript = hook.get("transcript_path")
    title = newest_title(transcript)
    if title is None:
        if not cloud():
            return None
        if box.get("ask"):
            return reminder("!!" if box.get("blocked") else "??")
        return check_line()
    code = code_of(title)[0]
    if box.get("ask"):
        want = "!!" if box.get("blocked") else "??"
        return check_line(title) if code == want else reminder(want, title)
    under = _code_under(transcript) if code in OWNER_CLEARS else None
    return check_line(title) if under is None else reminder(under, title)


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
    return reminder("rev", when="at the end of this turn, if this pull request is still in review%s, " % NO_HIGHER)


MODES = {"--wrap-up": wrap_up_line, "--pr-opened": pr_opened_line}


def check_rename(hook):
    """Print the refusal of a wrong title."""
    given = hook.get("tool_input")
    title = given.get("title") if isinstance(given, dict) else None
    reason = refusal(title, hook.get("tool_name")) if isinstance(title, str) else None
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": "Title refused. %s (decision session-title-status)" % reason}}))


def main(argv):
    try:
        if "--check-rename" in argv:
            check_rename(json.loads(sys.stdin.buffer.read().decode("utf-8")))
            return 0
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
