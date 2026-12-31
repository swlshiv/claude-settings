#!/usr/bin/env python3
"""The session title status codes (decision session-title-status): the one home of the codes, the title form, the length
cap and the short repo names.

A work title is `<code> [<repo>] <Kind>: <words>` and a role title `<code> [<repo>] <Role>`, with `[<repo>-c]` in a
cloud session. Words and kind change only after the owner's message or a pull request opens or merges (`_locked`).
`code_of` splits a title, the old `<code> - <rest>` form too. `short_name` gives a repo its short name. `reminder` is the printed line that asks a session to rename
itself: `--pr-opened` (`rev`) and the merge tool (`mq`, `fin`) print it. `message_line` is the line
hooks/local_time.py prints on each message the owner types: the rename that ends a `!!` or `??`, else a title check.
`stop_line` is the Stop backstop's reason (hooks/stall_watch.py). `rules` gives the form and codes of each line: short
when the title in hand has the form. No hook that sets a title is built: such a hook only copies text from the event's
JSON, so it cannot write the words or pick the code.

Modes:
- --wrap-up: after the next-step box, prints the rename line, or a line that asks to check the whole title.
- --pr-opened: after a shell call that opens a pull request, prints the `rev` line.
- --check-rename: before a call of either rename tool, refuses a wrong title (`refusal`), or new words with
  nothing to allow them (`_locked`), and states the rule. A title
  the owner types himself does not pass through it.

`--wrap-up` is the PostToolUse hook of the next-step box (matcher mcp__ccd_turn__wrap_up on the desktop, WrapUp in the cloud). An ask that blocks wants
`!!`, any other ask wants `??`, and no ask removes either. When the code the title shows is the one the box calls
for, it asks the session to check the whole title. A line prints only where the session can rename itself, a desktop
or a cloud session (`rename_tool`).

`--pr-opened` is the PostToolUse hook of a shell call that opens a pull request (the `if` filter in settings.json). It
prints the `rev` line at once, in such a session, when the call printed a pull request URL.

No mode sends an agent a line: the session it runs in renames itself.

Cost: no child process and no file written. `--check-rename` is one process per rename call, and reads the end of the
transcript when the new title is a work title. `--pr-opened` is one process per shell call whose text holds `create`, in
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
CAP = 35  # characters of a whole title  # time-pinned-ok: bounds what the owner reads in the session list
SHORT_NAMES = {"session-mailbox": "mb", "mailaudit": "ma", "excel-ui-kit": "eu", "claude-settings": "cs", "banchi": "bc",
               "home": "ha", "ios-adblock": "ia", "degen": "dg", "q_max": "qm", "shiv-mac": "sm", "intake-triage": "it",
               "joyous": "jo", "tile-windows": "tw", "frag-head-beta": "fh", "intake-submissions": "is",
               "adblock-lists": "al", "claude-sharables": "cs2", "rea": "re", "inbox-engine": "ie", "Brewer-KYC": "bk",
               "job-cost-reporting": "jc", "glen-tools": "gt", "teams-daily-digest": "td", "note-scrape": "ns"}
KINDS = ("UX", "Feat", "Fix", "Plumb", "Rule", "Docs")
ROLES = ("Coordinator", "Triage", "Consultant")
_TITLE = re.compile(r"(?:(?P<code>\S+) )?\[(?P<repo>[a-z0-9]+)(?P<cloud>-c)?\] (?:(?P<kind>%s): (?P<words>\S.*)|"
                    r"(?P<role>%s)(?: - C\d+)?)\Z" % ("|".join(KINDS), "|".join(ROLES)))
_ENDING = re.compile(r" - C\d+\Z")
# A `#12`, `PR 12` or `card 12`. "C# 8", "Card 3D" and "PR2" are names, not numbers.
_NUMBER = re.compile(r"(?<![a-z])#\d+|\b(?:PR|card)(?:\s*#|\s+)\d+\b", re.IGNORECASE)
TOOL = "mcp__ccd_session_mgmt__set_session_title"
CLOUD_TOOL = "mcp__claude-code-remote__set_session_title"
_TITLE_LINE = re.compile(rb'"custom-title"|set_session_title')
_TITLE_OR_FAILED = re.compile(_TITLE_LINE.pattern + rb'|"is_error": ?true')
_WRITE_FRESH = "Write the words fresh from what this session is working on now."
_BZ = ("Set `bz` with your first tool call, unless a higher code applies, and at the end of the turn set the code then "
       "true. A turn that needs no other tool skips `bz`.")
CODE_WORDS = {"!!": "stopped until the owner acts", "??": "a question or offer waits",
              "bz": "this turn or your own agents or workflows run", "park": "the owner said wait",
              "rev": "pull request in review", "mq": "in the merge queue",
              "W8": "waiting on something outside the session (another session, a usage limit, a busy machine, a "
                    "run of checks)", "fin": "done, safe to archive"}
_CODE_LIST = "Codes, highest first: %s. %s." % (", ".join(CODES), "; ".join("%s %s" % (c, CODE_WORDS[c]) for c in CODES))


def code_of(title):
    """-> (code, rest) for `<code> [<repo>]...` or the old `<code> - <rest>` with a known code, else ("", title)."""
    code, sep, rest = title.partition(SEP)
    if sep and (code in CODES or code in OLD_CODES):
        return OLD_CODES.get(code, code), rest
    code, sep, rest = title.partition(" ")
    return (code, rest) if sep and code in CODES and rest.startswith("[") else ("", title)


def _letters(repo):
    """The naming rule: the first letters of the first two words of `repo`, or the first two of a one-word name."""
    words = [w for w in re.split(r"[-_.,]", repo.lower()) if w] or [repo]
    return words[0][0] + words[1][0] if len(words) > 1 else words[0][:2]


# The rows a printed line shows: those the naming rule does not give, and the one that keeps the plain letters a
# numbered row shares.
_SHOWN = [(repo, short) for repo, short in SHORT_NAMES.items()
          if short.rstrip("0123456789") != _letters(repo)
          or any(v.startswith(short) and v[len(short):].isdigit() for v in SHORT_NAMES.values())]


def short_name(repo):
    """The short name of the repo `repo` (no owner part): its row, else the first letters of its first two words, or
    of a one-word name its first two. A derived name that equals a row's takes a number."""
    if repo in SHORT_NAMES:
        return SHORT_NAMES[repo]
    short = _letters(repo)
    return short + "2" if short in SHORT_NAMES.values() else short


CLOUD_LEAD = re.compile(r"\[[a-z0-9]+-c\]: ")  # the lead cloud_title writes; a reader strips it to get the words


def cloud_title(repo: str, slug: str) -> str:
    """The label bin/lane-start gives a cloud lane in `owner/name`, with no kind: the words of its slug, cut at a word to
    fit the cap, less any number or `Lane ` lead the rename check refuses. A slug of nothing else reads `New Work`. No rule reads or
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
    form = ("A title is `<code> %s <Kind>: <words>` (kinds %s), or while you hold a role's lease or hat "
            "`<code> %s <Role>` alone (%s). The code is there only when one applies."
            % (want, ", ".join(KINDS), want, ", ".join(ROLES)))
    if not found:
        return form
    if (cloud() and not found.group("cloud")) or (tool != CLOUD_TOOL and not cloud() and found.group("cloud")):
        return "The bracket of this %s session is `%s`. %s" % ("cloud" if cloud() else "local", want, form)
    words = found.group("words") or ""
    if _NUMBER.search(words):
        return "The words hold no PR, card or item number: name the thing being worked on."
    if words.startswith("Lane "):
        return "The words do not start with `Lane `: name the thing being worked on."
    return None


def _words_key(title):
    """(kind, words less an ending) of a work title, or None for a role title or a title out of the form."""
    found = _TITLE.match(title)
    return (found.group("kind"), _ENDING.sub("", found.group("words"))) if found and found.group("kind") else None


def _blocks(record, kind):
    """The content blocks of type `kind` in a transcript record."""
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [b for b in content if isinstance(b, dict) and b.get("type") == kind] if isinstance(content, list) else []


def _tail(transcript):
    """-> (the records of the transcript's last override.SEED_READ_MAX bytes, the check-in texts they set, the result
    block of each answered call by its id). All empty when the transcript cannot be read."""
    import override  # its tail reader: the one home of that read
    records, checkins = [], []
    override._tail_scan(transcript, checkins=checkins, records=records)
    return records, checkins, {b.get("tool_use_id"): b for r in records for b in _blocks(r, "tool_result")}


def _typed_by_owner(record, checkins):
    """True when the record is a message the owner typed, a slash command included."""
    import override
    from shared_names import BEHIND_BLOCK_HEADS  # the notice and event frames that are no typed word
    if str(override._text_of(record)).lstrip().startswith(("<command-name>", "<command-message>")):
        record = dict(record, message={"content": "/"})  # _owner_text drops a command: keep its checks of who sent it
    text = override._owner_text(record)
    if text is None or text.lstrip().startswith(override.INTERRUPT_NOTE):
        return False
    head = text.lstrip()
    return not (head.startswith(BEHIND_BLOCK_HEADS) or override.SESSION_TEXT_FRAME.match(head)
                or override.is_checkin_text(text, checkins))


def _result_text(block):
    content = block.get("content")
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else ""


def _opened_or_merged(call, output):
    """True when the call `call` (a tool_use block), which did not fail, opened or merged a pull request."""
    from shared_names import MERGED_AS_LINE, MERGED_BY_QUEUE_LINE, SHELL_TOOLS
    name, given = str(call.get("name")), call.get("input")
    if name.endswith("__merge_pull_request"):
        return True
    command = given.get("command") if isinstance(given, dict) else None
    shell = name in SHELL_TOOLS and isinstance(command, str)
    if not (name.endswith("__create_pull_request")
            or shell and any(word in command for word in ("create", "pulls", "merge"))):
        return False
    import stall_watch  # its pull request URL readers
    if not shell:
        return bool(stall_watch.PR_FULL_URL.search(output))
    import ci_wake  # its command split: the one home of it
    from guard_merge import GH_PULLS_ROUTE, gh_api_parts, gh_call_of
    merged = "|".join(re.sub(r"\\\{\w+\\\}", r"\\w+", re.escape(line)) for line in (MERGED_AS_LINE, MERGED_BY_QUEUE_LINE))
    if "merge" in command and re.search("^(?:%s)" % merged, output, re.MULTILINE):
        return True
    for part in ci_wake.shell_segments(command, name == "PowerShell"):
        gh = gh_call_of(part) or []
        if gh[:2] == ["pr", ci_wake.CREATE_WORD] and stall_watch.created_urls(output):
            return True
        if gh[:2] == ["pr", "merge"] and not {"--auto", "--disable-auto"} & set(gh):
            return True
        api = gh_api_parts(gh[1:]) if gh[:1] == ["api"] else None
        if api and (api[0] or ("POST" if api[1] else "GET")) == "POST" and GH_PULLS_ROUTE.fullmatch(api[2] or ""):
            return True
    return False


def _locked(hook, title):
    """Why `title` may not change the words or the kind yet, or None. The tail of the transcript shows the title before,
    and whether a typed message, an answered question box, or a pull request opened or merged, followed the last change
    of its words. A rename of another session, no title before, one out of the form, a role title on
    either side and an unreadable transcript all allow the change."""
    new = _words_key(title)
    if new is None or not _names_self(hook["tool_input"].get("session_id")):
        return None
    records, checkins, results = _tail(hook.get("transcript_path"))
    failed = {call for call, block in results.items() if block.get("is_error")}
    previous, allowed, calls = None, False, {}
    for record in records:
        uses = _blocks(record, "tool_use")
        calls.update((b.get("id"), b) for b in uses)
        shown = title_in(record)
        # A cloud title is the session's own call: not this very call, and not one that failed.
        renames = {b.get("id") for b in uses if b.get("name") == CLOUD_TOOL}
        if shown is not None and not renames & (failed | {hook.get("tool_use_id")}):
            if previous is None or _words_key(shown) != _words_key(previous):
                allowed = False
            previous = shown
        allowed = allowed or _typed_by_owner(record, checkins) or any(
            b.get("tool_use_id") in calls and not b.get("is_error")
            and (calls[b.get("tool_use_id")].get("name") == "AskUserQuestion"
                 or _opened_or_merged(calls[b.get("tool_use_id")], _result_text(b)))
            for b in _blocks(record, "tool_result"))
    if allowed or previous is None or refusal(previous, hook.get("tool_name")) or _words_key(previous) in (None, new):
        return None
    return ("The words and the kind change only after the owner sends a message or a pull request opens or merges. "
            "Keep those of `%s` and set only the code." % previous)


def _names_self(target):
    """True when a rename call's session_id `target` is this session: `self` or its own id."""
    if target == "self":
        return True
    if cloud():
        import override
        return target == override.remote_session_id()
    import lease  # the one home of the desktop host's id
    return target is not None and target == os.environ.get(lease.HOST_ID_ENV)


def cloud():
    """True in a cloud session."""
    from shared_names import is_cloud
    return is_cloud()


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


def rules(title=None):
    """The title form, its limits and the codes, which every printed line carries: short when `title`, the one in hand,
    already has the form, else in full."""
    bracket = "-c" if cloud() else ""
    found = _TITLE.match(title or "")
    if found and found.group("code") in (None,) + CODES:
        return ("Form: `<code> [<repo>%s] <Kind>: <words>` (kinds %s) or a role name alone, max %d, Title Case, keep an "
                "ending such as ` - C1`. Codes, highest first: %s." % (bracket, ", ".join(KINDS), CAP, ", ".join(CODES)))
    return ("Form: `<code> [<repo>%s] <Kind>: <words>`, at most %d characters in all. No code: drop it and its space. "
            "Kinds: %s. While you hold a role's lease or hat, the title is `<code> [<repo>%s] <Role>` alone (%s). An old "
            "role title such as `claude-settings Triage - C1` becomes `[cs%s] Triage - C1`. <repo> is the short name of "
            "the repo of your work (keep the title's unless the work moved): %s; another repo takes the first letter of "
            "each of its first two words (split on - _ . ,), or the first two letters of a one-word name, and a number "
            "if a listed one has them (cs2). Words: in Title Case, name the goal, not the step, the distinctive word "
            "first; several pull requests share one goal; no repo name, `Lane <slug>:`, PR, card or item number, or "
            "state the code says. Words and kind change only when the owner sends a message or a pull request opens or "
            "merges. Keep an ending such as ` - C1`. %s"
            % (bracket, CAP, ", ".join(KINDS), bracket, ", ".join(ROLES), bracket,
               ", ".join("%s %s" % row for row in _SHOWN), _CODE_LIST))


def reminder(code, old=None, when="", otherwise="", keep=False):
    """The line that asks for a title of `code` and new words, or of new words alone when `code` is "". `old` is the
    title the session shows, named so that its ending and role are kept, never as the title to set. `when` states
    a condition the session judges, and `otherwise` what to do when it fails. `keep`: the words stay and only the code
    changes. A role title has no words, so it is asked for as it reads."""
    lead = code + " " if code else ""
    body = code_of(old or "")[1]
    found = _TITLE.match(body)
    role = bool(found and found.group("role"))
    if role:
        form, words = lead + body, ""
    else:
        form = "%s[<repo>%s] <Kind>: <%s words>" % (lead, "-c" if cloud() else "", "same" if keep else "new")
        words = "Keep the words; set only the code." if keep else _WRITE_FRESH
    named = "" if old is None else " The old title was `%s`%s" % (old, "." if keep or role else ": do not copy its words.")
    return ("Title code: %sset this session's title to `%s`%s (%s).\n"
            "%s%s%s %s"
            % (when, form, "" if code else ", with no code", _call_hint(), otherwise, words, named, rules(old)))


def check_line(title=None, after="", keep=False):
    """The line that asks a session to check its title: the whole of it, or with `keep` its code alone, when no code change
    is known. A cloud session that never renamed itself has no title to quote. `after` is a sentence put after the line."""
    old = "read this session's old title (get_session)" if title is None else "the old title reads `%s`" % title
    ask = ("Keep its words; if its code is no longer true, set only the code" if keep
           else "%s If the title then differs, or its code is no longer true, set the new one" % _WRITE_FRESH)
    return "Title check: %s. %s (%s).%s %s" % (old, ask, _call_hint(), after, rules(title))


def start_line():
    """The line for a desktop session that shows no title yet."""
    return ("Title check: this session has no title yet. Set one (%s). %s\n%s %s"
            % (_call_hint(), _BZ, _WRITE_FRESH, rules()))


def busy_line(title):
    """The Stop backstop's reason when `title` still reads `bz`, else None."""
    if code_of(title)[0] != "bz":
        return None
    return ("The title still reads `%s`, and no agent or workflow of this session runs. Set the code that is now true, "
            "or none, before you stop (%s). Keep the words. %s" % (title, _call_hint(), rules(title)))


def _shape_line(transcript, title):
    """The Stop backstop's reason when `title`, the one shown, breaks the form and the session's own rename call set it,
    else None. A title that the owner or the app set is not the session's to fix. A cloud session shows the title of its
    last rename call that did not fail, whatever `title` reads."""
    if not cloud() and not refusal(title, TOOL):
        return None
    import override
    records, _checkins, results = _tail(transcript)
    own = override.remote_session_id() if cloud() else "self"
    mine = None
    for record in records:
        for block in _blocks(record, "tool_use"):
            given, result = block.get("input"), results.get(block.get("id"))
            if (block.get("name") in (TOOL, CLOUD_TOOL) and isinstance(given, dict) and given.get("session_id") == own
                    and result is not None and not result.get("is_error")):
                mine = given.get("title")
    if cloud():
        title = mine
    reason = refusal(title, rename_tool()) if isinstance(title, str) and mine == title else None
    if not reason:
        return None
    return "The title `%s` is out of form. %s Set one that passes before you stop (%s)." % (title, reason, _call_hint())


def stop_line(transcript, idle):
    """The Stop backstop's reason, or None. `idle`: no agent or workflow of the session runs, so a `bz` is stale."""
    title = newest_title(transcript) if rename_tool() else None
    if title is None:
        return None
    return " ".join(filter(None, (busy_line(title) if idle else None, _shape_line(transcript, title)))) or None


def newest_title(transcript):
    """The title the transcript shows now, or None."""
    return next(_titles(transcript), None)


def applied_title(transcript):
    """newest_title, less a rename call that failed or was refused."""
    import override
    failed = set()
    for record in override._records_backward(transcript, _TITLE_OR_FAILED):
        if not isinstance(record, dict):
            continue
        failed.update(b.get("tool_use_id") for b in _blocks(record, "tool_result") if b.get("is_error"))
        uses = _blocks(record, "tool_use")
        if failed.intersection(b.get("id") for b in uses):
            record = dict(record, message={"content": [b for b in uses if b.get("id") not in failed]})
        title = title_in(record)
        if title is not None:
            return title
    return None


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


def message_line(hook, tail_titles=()):
    """The line for one message the owner typed, or None when no session list shows the title, or for a check-in or a
    fired task. Under `!!` or `??` it is the rename that drops the code; else a check of the whole title, from the title
    already in hand: no further read of the transcript. `tail_titles` are the custom titles of the transcript tail the
    message hook already read, oldest first."""
    if not rename_tool():
        return None
    shown = _shown(hook, tail_titles)
    clears = code_of(shown)[0] in OWNER_CLEARS
    import override  # a check-in or fired task reaches here before its transcript record is written
    prompt = hook.get("prompt")
    transcript = hook.get("transcript_path")
    # The transcript is read back for a check-in only under a code that the message would end.
    if (override.session_wrote(prompt, transcript if clears else None)
            or (isinstance(prompt, str) and override.FIRED_TASK.search(prompt))):
        return None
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
            return reminder("!!" if box.get("blocked") else "??", keep=True)
        return check_line(keep=True)
    code = code_of(title)[0]
    if box.get("ask"):
        want = "!!" if box.get("blocked") else "??"
        return check_line(title, keep=True) if code == want else reminder(want, title, keep=True)
    under = _code_under(transcript) if code in OWNER_CLEARS else None
    return check_line(title, keep=True) if under is None else reminder(under, title, keep=True)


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
    reason = (refusal(title, hook.get("tool_name")) or _locked(hook, title)) if isinstance(title, str) else None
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
