"""The guard's model-cap family: the agent-model-cap write ask, and the ask-alone rule that holds it.

guard.py is the only entry point, and it calls these checks in its fixed order.
Other files reach these names through `guard`.

Rule index (the full entry; guard.py keeps one line):
  ask-alone            deny. The one remaining ask (the agent-model cap write) chained with other commands. (ask-commands-run-alone)
"""
import json
import os
import re
from datetime import datetime, timezone

from shared_names import PROJECT_FROZEN_FILES
from cap_deadline import expiry_of, instant_of
from guard_core import (
    POWERSHELL_CALL, _resolved, basename, cap_safe, nested_script, refuse, segment_tokens, split_segments,
    strip_heredoc_bodies,
)


# ------------------------------------------------------------------ the agent model cap
#
# The owner's user settings cap an agent's model with `CLAUDE_CODE_SUBAGENT_MODEL` and
# `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`. User settings are one layer of the settings stack, and a
# project's own `.claude/settings.json` and `.claude/settings.local.json` override them. Decision 7
# allows a write to both, so the write that Decision 7 allows is also the write that lifts the cap.
#
# The answer is `ask`, never `deny`. The same write is how an Opus agent gets enabled on purpose,
# so the owner answers one call at a time. A wall here would only push the work off the guard's
# path.
#
# THE SETTINGS TEST IS A BASENAME, and it is taken from the RESOLVED path as well as from the
# spelling the tool passed. Rule 7 resolves its own paths with `realpath`, so a basename test on the
# spelling alone would leave rule 8 blind to a shape rule 7 already sees: a symlink named
# `alias.json` that points at a project's `.claude/settings.json`. The resolve sits inside a `try`,
# so the cannot-raise property of this rule holds. The managed settings file joins the list at the
# same price.
SETTINGS_BASENAMES = ("settings.json", "settings.local.json", "managed-settings.json")

# The cap's two variables, and a value beside one of them. The key side carries the optional
# `_FORCE` GREEDILY, so `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` reads as its own key and never as the
# shorter key followed by stray text. One value pattern covers a JSON pair (`"KEY": "value"`) and a
# shell assignment (`KEY=value`), because a heredoc body carries either.
AGENT_CAP_KEY = re.compile(r"CLAUDE_CODE_(?:WORKFLOW_)?SUBAGENT_MODEL(?:_FORCE)?")
AGENT_CAP_ASSIGN = re.compile(
    r"(CLAUDE_CODE_(?:WORKFLOW_)?SUBAGENT_MODEL(?:_FORCE)?)['\"]?\s*[:=]\s*['\"]?([A-Za-z0-9][A-Za-z0-9._\-]*)"
)

# The fields a write tool carries its content in. `old_string` stands before `new_string`, so that
# `cap_change` reads the value the edit ARRIVES at, not the value it leaves.
#
# EVERY EDIT IS READ. An earlier version of this rule read the first 200 edits of a `MultiEdit`,
# and a review MEASURED the boundary that cap bought an attacker: 199 no-op edits ahead of the cap
# change asked, 200 allowed. A bound that hides a lift is worse than no bound, and the scan is
# cheap: MEASURED 2026-09-19 on this machine, the reading takes 2.8 ms over a 2 MB blob and 11.9 ms
# over an 8 MB blob, linear, and 29 ms over an edit list of 5000. Nothing is capped here, and the
# boundary is gone: 199, 200, 201, 400 and 5000 no-op edits ahead of the lift all ask.
CAP_CONTENT_FIELDS = ("content", "old_string", "new_string", "new_source")
CAP_MAX_VALUE = 60
CAP_MAX_CHANGE = 300
CAP_MAX_PATH = 200

CAP_REASON_HEAD = "Rule (configuration): this write sets the agent model cap, which the owner's user settings hold. "
CAP_REASON_CITE = "(decision agent-model-cap, the owner's cap on the agent model lifts only with his word)"

CAP_ASK_REASON = (
    CAP_REASON_HEAD +
    "A project settings file overrides user settings, so the write lifts the cap for every "
    "agent started there. Requested: {change}. File: {where}. "
    "Approve it only when a model above Sonnet is wanted for this project. " + CAP_REASON_CITE
)

# An agent's cap write is refused, never asked: a permission prompt cannot time out, so an ask stalled the agent
# (decision agent-model-cap, "Reason the ceiling is a refusal and no ask"). refuse() ends it with the override line, or
# with NO_OVERRIDE: the veto (`never_lifted`, decision owner-override) covers this write, so no override lifts it.
CAP_AGENT_REASON = (
    CAP_REASON_HEAD +
    "An agent may not lift it: only the owner's own write does. Requested: {change}. File: {where}. " + CAP_REASON_CITE
)


def is_settings_file(path: str, cwd: str = "") -> bool:
    """True when the path, or the path it resolves to, names a settings file.

    The spelling is tested first, so a path that names no existing file still reads. The resolved
    spelling is tested next, which is what catches a symlink pointing at a settings file. The
    resolve is wrapped, so this predicate cannot raise.
    """
    if not path or not isinstance(path, str):
        return False
    if basename(path) in SETTINGS_BASENAMES:
        return True
    try:
        return basename(_resolved(path, cwd)) in SETTINGS_BASENAMES
    except Exception:
        return False


def _json_value_text(value) -> str:
    """Return a JSON value as text, or '' for a value that is not a scalar."""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return ""  # an object, a list or null: the key is named, the value is unread


def json_cap_values(text: str):
    """Return {key: value text} for each cap variable a JSON payload sets, else {}.

    The walk reads KEYS, so a key spelled with a JSON escape (`\\u0043LAUDE_CODE_...`) reads the
    same as a key spelled plainly, and a value the text pattern cannot read, an object or a number,
    still names its key. Content that does not parse as JSON returns {} and leaves the text passes
    to answer. The walk carries its own stack, so a deep payload cannot exhaust the interpreter's.
    """
    try:
        parsed = json.loads(text)
    except Exception:
        return {}
    found = {}
    stack = [parsed]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(key, str) and AGENT_CAP_KEY.fullmatch(key.strip()):
                    found[key.strip()] = _json_value_text(value)
                if isinstance(value, (dict, list)):
                    stack.append(value)
        elif isinstance(node, list):
            for value in node:
                if isinstance(value, (dict, list)):
                    stack.append(value)
    return found


def _cap_reading(text: str):
    """Return an ordered {key: value text} for ONE text, empty when it names no cap variable.

    Three passes. THE TEXT PATTERN reads a `"KEY": "value"` pair and a `KEY=value` assignment, for
    text that is no whole JSON document: an `Edit` fragment, a heredoc body, a `sed` expression. The
    LAST assignment of a key wins there, which is what a `sed -i` expression carries: the
    replacement stands after the text it replaces. THE BARE KEY catches a key whose value the
    pattern cannot read, `"$OPUS_ID"` or an opening brace, and leaves it empty, which prints as
    `(value unread)`: the guard never guesses a value the text does not carry. THE JSON WALK reads
    the keys of text that parses as JSON, and its value wins, because it is the value the file will
    hold.

    Inside one text a READABLE value wins over a bare mention, because a key named twice in one blob
    is a settings pair plus a mention of it, not a change.

    THE LIMIT: a key spelled with a JSON escape inside text that does NOT parse as JSON, a heredoc
    body on one shell line for instance, is out of reach of all three passes. The shell route reads
    the whole command, and a command is no JSON document.
    """
    reading = {}
    if not isinstance(text, str) or not text:
        return reading
    for found in AGENT_CAP_ASSIGN.finditer(text):
        reading[found.group(1)] = found.group(2)
    for found in AGENT_CAP_KEY.finditer(text):
        reading.setdefault(found.group(0), "")
    for key, value in json_cap_values(text).items():
        if value or key not in reading:
            reading[key] = value
    return reading


def cap_change_parts(parts) -> str:
    """Return a short reading of each cap variable the write sets or changes, else ''.

    A LATER PART IS AUTHORITATIVE, an unreadable value included. The parts arrive in the order the
    write applies them, `old_string` before `new_string`, edit after edit, so the last part that
    names a key is the part that decides what the file ends up holding. An `Edit` from `"sonnet"` to
    `"$OPUS_ID"` therefore reads `(value unread)`, never `sonnet`: naming the value being LEFT would
    tell the approver the opposite of what is being turned on.
    """
    order = []
    values = {}
    for part in parts:
        for key, value in _cap_reading(part).items():
            if key not in values:
                order.append(key)
            values[key] = value
    if not order:
        return ""
    printed = [key + " = " + (cap_safe(values[key], CAP_MAX_VALUE) or "(value unread)")
               for key in order]
    return cap_safe(", ".join(printed), CAP_MAX_CHANGE)


def cap_change(text: str) -> str:
    """The one-text reading, for the shell route, which judges a whole command."""
    return cap_change_parts([text])


def write_content_parts(tool_input):
    """Return the texts a write tool would put in the file, IN THE ORDER IT APPLIES THEM.

    A list, never one joined blob, so `cap_change_parts` can tell the value an edit leaves from the
    value it arrives at. Every edit of a `MultiEdit` is read: see the measurement beside
    CAP_CONTENT_FIELDS.
    """
    if not isinstance(tool_input, dict):
        return []
    parts = []
    for field in CAP_CONTENT_FIELDS:
        value = tool_input.get(field, "")
        if isinstance(value, str):
            parts.append(value)
    edits = tool_input.get("edits", [])
    if isinstance(edits, list):
        for edit in edits:
            if not isinstance(edit, dict):
                continue
            for field in CAP_CONTENT_FIELDS:
                value = edit.get(field, "")
                if isinstance(value, str):
                    parts.append(value)
    return parts


def _settings_caps(text: str):
    """The cap variables that a settings file's `env` block sets, or None when the text is no JSON object."""
    try:
        env = json.loads(text)
        env = env.get("env", {})
        return {key: value for key, value in env.items() if AGENT_CAP_KEY.fullmatch(key)}
    except (ValueError, AttributeError):
        return None


def cap_moves(path: str, tool_input: dict) -> bool:
    """True when an Edit, MultiEdit or Write of the settings file at `path` leaves other cap values than the file holds now,
    or leaves a file whose cap cannot be read. It judges the result, so an edit that names only the old value counts."""
    try:
        with open(path, encoding="utf-8") as handle:
            before = handle.read()
    except FileNotFoundError:
        before = "{}"
    except (OSError, ValueError):
        return True
    after = tool_input.get("content")
    if not isinstance(after, str):
        after = before
        for edit in tool_input.get("edits") or [tool_input]:
            old, new = edit.get("old_string"), edit.get("new_string")
            if not isinstance(old, str) or not isinstance(new, str) or not old or old not in after:
                return True
            after = after.replace(old, new) if edit.get("replace_all") else after.replace(old, new, 1)
    left = _settings_caps(after)
    return left is None or left != _settings_caps(before)


def cap_verdict(payload) -> str:
    """The cap write's verdict: "deny" for an agent (the payload carries a non-empty agent_id), else "ask"."""
    return "deny" if isinstance(payload, dict) and payload.get("agent_id") else "ask"


def cap_ask_reason(change: str, where: str, verdict: str = "ask") -> str:
    """Build the printed ask (or, for an agent, the printed refusal), BOUNDED BY CONSTRUCTION.

    The template is fixed, the change holds at most the cap's two keys with a value of at most
    CAP_MAX_VALUE characters each, and the path is cut at CAP_MAX_PATH. So the reason cannot run
    past roughly 800 characters however long the value or the path a tool passed. `cap_safe` does
    the cleaning and marks each cut.
    """
    template = CAP_AGENT_REASON if verdict == "deny" else CAP_ASK_REASON
    return template.format(change=cap_safe(change, CAP_MAX_CHANGE), where=cap_safe(where, CAP_MAX_PATH))


# THE LIFT PAST ITS DEADLINE, read before a spawn. `_agentCapUntil` is the field config_watch judges (its module doc says why it
# sits outside `env`). config_watch starts only for a .json Edit or Write, so an expired lift can stand until the next shell
# call or Stop. This reader gives the spawn the same answer for the one state that matters: a model key above Sonnet in a
# project settings file, and a deadline in the past. Where the field sits (top level, inside `env`) and what instant
# it names come from hooks/cap_deadline.py, the one reader config_watch uses too; that module imports no guard code, so a spawn
# does not pay config_watch's import of the whole guard. A file it cannot read, a cap at Sonnet, and a deadline it cannot parse
# give "": config_watch's own sweep judges those.


def lift_past_deadline(cwd) -> str:
    """The first project settings file of `cwd` that sets a model key above Sonnet (the Agent cap or the Workflow cap) and
    holds a deadline in the past, else "". The deadline is read as config_watch reads it: `_agentCapUntil`, at the top level or
    inside `env`. Reads the two files PROJECT_FROZEN_FILES names, once each; never raises."""
    if not isinstance(cwd, str) or not cwd:
        return ""
    for name in PROJECT_FROZEN_FILES:
        path = os.path.join(cwd, *name.lstrip("/").split("/"))
        try:
            with open(path, "rb") as handle:
                parsed = json.loads(handle.read().decode("utf-8"))
            env = parsed.get("env") if isinstance(parsed, dict) else None
            env = env if isinstance(env, dict) else {}
            raised = any(not isinstance(value, str) or value.strip().lower() != "sonnet"
                         for key, value in env.items()
                         if isinstance(key, str) and AGENT_CAP_KEY.fullmatch(key) and not key.endswith("_FORCE"))
            _where, until = expiry_of(parsed)
            deadline = instant_of(until) if raised and until is not None else None
            if deadline is not None and deadline < datetime.now(timezone.utc):
                return path
        except Exception:
            continue
    return ""


# ASK ALONE (ruling ask-commands-run-alone). A command that would ASK is held, not printed, while the other rules run, so a
# deny anywhere still wins. At the end, an ask command with any other command in the shell call (`&&`, `||`,
# `;`, `|`, a newline) is refused, and the same command alone asks as before, as does one with a named
# harmless lead or tail (harmless_commands, below). The deny
# names the command by its kind, never its text. Only the first ask command is held: it is the one that
# printed before.
PENDING_ASK = []   # [(rule, reason, matched, command, verdict)], at most one
FORCED_PUSH_LABEL = "forced push"   # the command label of a held forced push; a held push to main carries another
ASK_ALONE_REASON = ("this shell call chains a command that needs the owner's answer (%s) with "
                    "other commands. Run that command alone, in its own call, or drop it. "
                    "(decision ask-commands-run-alone, a command that asks the owner runs alone)")


def ask_command(rule: str, reason: str, matched: str, command: str, verdict: str = "ask") -> None:
    """Hold one refusal until the other rules have run, so a deny anywhere still wins. `verdict` is what it
    prints at the end: "ask" only for the owner's own cap write (rule agent-model-cap; an agent's is "deny"), "deny" for the rules that once asked
    (decision guard-remedy-not-to-owner). A held deny prints its own reason, chained or not; only the held ask
    turns into the run-alone deny when the call chains other commands (settle_ask)."""
    if not PENDING_ASK:
        PENDING_ASK.append((rule, reason, matched, rule + ", " + command, verdict))


def background_commands(segment: str) -> int:
    """The commands in one segment once an unquoted single `&` also separates them. `&&` is already
    split, and a `&` that joins a redirect (`&>`, `>&`, `<&`) is no separator. A `&` with nothing
    before it (PowerShell's call operator, the tail of `|&`) or nothing after it (a trailing job)
    adds no command. Local to ask-alone: split_segments stays as the other rules read it."""
    parts, quote, current, escaped = [], "", [], False
    for index, char in enumerate(segment):
        if escaped:
            escaped = False   # `\"` inside double quotes is text, never the closing mark
        elif quote:
            escaped = quote == '"' and char == "\\" and not POWERSHELL_CALL[0]
            quote = "" if char == quote else quote
        elif char in "'\"":
            quote = char
        elif char == "&" and segment[index - 1:index] not in (">", "<") \
                and segment[index + 1:index + 2] != ">":
            parts.append("".join(current))
            current = []
            continue
        current.append(char)
    parts.append("".join(current))
    return max(1, sum(1 for part in parts if part.strip()))


def count_commands(text: str) -> int:
    """The commands in a shell call: its segments, a single `&` as a separator, and the commands inside a
    script handed to another interpreter (nested_script: `sh -c`, `cmd /c`, `pwsh -c`, `iex`,
    `env -S`, `eval`), which stand in place of the call that holds them."""
    commands = 0
    for segment in split_segments(text):
        if not segment.strip():
            continue
        commands += background_commands(segment)
        tokens = segment_tokens(segment)
        script = nested_script(tokens) if tokens else ""
        if script:
            commands += count_commands(script) - 1
    return commands


# THE HARMLESS ADDITIONS (decision ask-commands-run-alone). Two forms are no
# extra command beside an ask command. Before it: `cd X &&`, `export NAME=value &&`, `Set-Location X;`.
# After it: `| tail -N`, `| head -N`, `| Out-Null`, `&& echo <text>`, `; Write-Host <text>`. Each is
# read by its separator and its tokens, so `; echo`, `| cat`, `; Write-Output`, `| tee`, `| sh`, `||`
# and the aliases sl, chdir and Push-Location stay counted. A redirect, a substitution, a `&` or an
# escaped quote (`\"`, `\'`) in the segment makes it a command. Only a run of them at the head and a run at the tail count.
UNSAFE_TEXT = re.compile(r"""[<>`&]|\\["']|\$\(|\$\{""")  # an escaped quote may hide a command; a backslash in a path is fine
ASSIGN_WORD = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
COUNT_ARG = re.compile(r"^-(?:n)?\d+$|^-n\d+$")


def harmless_lead(tokens: list, end: str) -> bool:
    word, args = tokens[0].lower(), tokens[1:]
    if word == "cd" and end == "&&":
        # `cd -` is the previous folder, which no path in the command names
        return args != ["-"] and (len(args) == 1 or (len(args) == 2 and args[0] in ("-P", "-L") and args[1] != "-"))
    if word == "export" and end == "&&":
        return bool(args) and all(ASSIGN_WORD.match(arg) for arg in args)
    if word == "set-location" and end == ";":
        return len(args) == 1 or (len(args) == 2 and args[0].lower() in ("-path", "-literalpath"))
    return False


def harmless_tail(tokens: list, before: str) -> bool:
    word, args = tokens[0].lower(), tokens[1:]
    if word in ("tail", "head") and before == "|":
        return (len(args) == 1 and bool(COUNT_ARG.match(args[0]))) or (
            len(args) == 2 and args[0] == "-n" and args[1].isdigit())
    if word == "out-null" and before == "|":
        return not args
    return (word, before) in (("echo", "&&"), ("write-host", ";"))


def harmless_commands(text: str) -> int:
    """How many segments of `text` are a harmless lead or tail around the ask command. A segment
    that does not read as one form counts as a command, and the first and last are never both read
    as the ask command, so at least one segment stays."""
    ends = []
    segments = split_segments(text, ends)
    count = len(segments)

    def plain(index: int):
        segment = segments[index]
        if UNSAFE_TEXT.search(segment):
            return None
        tokens = segment_tokens(segment)
        return tokens or None

    head = 0
    while head < count - 1 and (tokens := plain(head)) and harmless_lead(tokens, ends[head]):
        head += 1
    tail = count
    while tail > head + 1 and (tokens := plain(tail - 1)) and harmless_tail(tokens, ends[tail - 2]):
        tail -= 1
    return head + count - tail


def settle_ask(tool: str, raw: str) -> None:
    if not PENDING_ASK:
        return
    rule, reason, matched, command, verdict = PENDING_ASK[0]
    # An interpreter heredoc (python, node, perl, ruby) is one command: its body is not counted line by line.
    # Strip the RAW command once. A second strip of stripped text reads a stray delimiter line as a new body.
    text = strip_heredoc_bodies(raw, shells_only=True)
    if count_commands(text) > 1:
        if verdict == "ask" and count_commands(text) - harmless_commands(text) > 1:
            refuse(tool, "deny", "ask-alone", ASK_ALONE_REASON % command, matched)
    refuse(tool, verdict, rule, reason, matched)


# The installer swaps the next line for `INSTALL_ID = "<id>"` at copy time; guard.py compares the
# ids across the modules it loads. In the repo it stays a comment, which counts as a match.
# INSTALL_ID = "uninstalled"
