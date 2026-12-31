#!/usr/bin/env python3
"""The checks a started session runs on itself: the load flag at its startup, the model check and the brief fill on its first prompt, and the role-word line on any prompt.

One hook file for two events (decision start-checks-after-call: this file is the one home of the checks run in a started
session; a start_session call cannot be checked before it, the app card, anthropics/claude-code#103832).

Modes:
- SessionStart: At a startup, flags the session when the machine is full, and records a started session's model.
- UserPromptSubmit: Blocks a started session's first prompt when it runs above Sonnet and no one named that model.
- UserPromptSubmit, quiet reports: Blocks a side-session note whose every quoted report opens with the quiet mark (decision start-checks-after-call, "Quiet child reports").

SessionStart, source `startup` (decision machine-load-brake). It never stops a session: its one line is SessionStart
additionalContext, with no `continue` and no `stopReason`. The hook cannot tell a lane from an owner session, so it flags
the start and addresses a session whose first message gives a task that opens with the Lane brief line, after any
Grant line (shared_names.lane_brief_first_line). A parent_session_id alone makes no lane: triage carries one (decision
start-checks-after-call). The text names the readings and the decision, and tells the session what to do. A session with the
line does no work and tells its parent (send_message @parent) what it started in. A session without the line (the
owner's own, the coordinator, triage) goes on.
A Haiku start is not flagged: the spawn guard already checked the owner's model name
(owner_names_model in hooks/guard_lane_start.py, re-exported by guard.py). In a local session it reads the load once (guard.read_load) and asks guard.load_full for the
readings over the full point. A cloud session is never load-flagged.

A started session also records its own model there (the hook input's optional `model`) and its caller, in one state file
of its own under the config folder's state folder. A started session is one whose transcript's line 1 is a `derived-from`
record with a source whose `via` is "launch"; that source's `id` is the caller's session id. An owner session has no such
line and records nothing. A missing model logs one unknown line and records nothing.

UserPromptSubmit (rule roles-sonnet-is-the-ceiling; decision agent-model-cap). The started session's first prompt is
matched to the caller's start_session call whose trimmed `prompt` is contained in it (read from the caller's transcript;
the host wraps the seed message, so equality never matches). When the recorded
model is above Sonnet (Opus, Fable) the hook prints {"decision": "block", "reason": ...} unless that call named that
model's family, or the owner's last typed turn before that call names it (owner_names_family in hooks/guard_lane_start.py, re-exported by guard.py; the one reader of an
owner-typed model word). A named Sonnet does not lift an Opus run. A blocked session stays blocked: its state file is kept
with a `blocked` mark, and each later prompt is blocked until the owner's override under the started session's id lifts
it. A first prompt that no call matches, a caller with no transcript and a model of no known family pass and log an
unknown. With no state file (an owner session, or a start that recorded none) the prompt passes before guard is imported.

UserPromptSubmit, role word (decision lease). A prompt with a whole line that declares the session's role prints one UserPromptSubmit
additionalContext line that tells the session to run `lease take <hat>`, which prints the hat's role text and brief paths. The whole line is
"you are" or "you're", an optional "now", an optional "the", the hat (coordinator, triage, consultant), an
optional "now", an optional "for <name>" (one word of letters, digits, _ . / -), then an optional . or !, in any case. Spaces and tabs may
surround it. A line with any other word matches nothing, so talk about roles ("are you coordinator?", "if you are the coordinator") matches
nothing. Lane and arbiter have no hat, so they match nothing. A first-prompt block comes first and prints no line. The match is one regex over
the prompt, inside the process already running.

UserPromptSubmit, brief fill (decision lane-brief-from-step). A started session's first prompt that passes, with a whole
`Step:` or `PR:` line, gets the parts it lacks (brief_from_step.start_fill) as additionalContext, in one value with the
role line, cut to the hook cap. "First" is a state file that stands with no `delivered` mark before first_prompt_block
reads it: a prompt an override lets through a block sets the mark. A start that recorded no model gets no fill. Only a prompt with such a line starts a process (git, and gh for `PR:`). A fill that fails leaves one stderr
line and keeps the role line.

Fail-open: a failed import of guard, bad JSON, a payload that is not an object, or any error prints nothing and exits 0. It
never exits 2, and starts a process only for the brief fill. It writes one file at a started session's start and deletes it when its first prompt
passes.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))

LANE_LINE = "Lane brief:"  # a copy of shared_names.LANE_BRIEF_MARKER: this hook loads with no file of ours, so that it fails open; hooks/test_start_check.py keeps them equal
LANE_AND_OWNER = (
    "Look at this session's first message. If its task opens with a `%s` line (a Grant line may come first), this "
    "session is a lane and does no work: it tells its parent (send_message to @parent) what it started in, and waits. A session without the line "
    "(the owner's own, the coordinator, triage) goes on." % LANE_LINE
)

STATE_FOLDER = "start-check"  # under <config dir>/state: one file per started session, named for its id
STATE_MAX_AGE = 2 * 24 * 3600  # time-pinned-ok: our own prune age for a file whose session never prompted, no outside system sets it
LINE_ONE_MAX = 65536  # time-pinned-ok: our own read bound on a transcript's line 1, no outside system sets it
START_CALLS_READ = 20  # the most start_session calls read back in a caller's transcript
BLOCK_REASON = (
    "This session runs on %s, above Sonnet. Its caller's start_session call did not name that model, and the owner's "
    "typed words did not name it, so its first prompt is refused (rule roles-sonnet-is-the-ceiling, decision "
    "agent-model-cap). Do no work here. Tell the caller to stop this session and restart it with start_session `model` "
    "set to sonnet, or to %s only when the owner named it."
)


ROLE_WORD = re.compile(
    r"^[ \t]*you(?:'re|\u2019re| are)[ \t]+(?:now[ \t]+)?(?:the[ \t]+)?(coordinator|triage|consultant)"
    r"(?:[ \t]+now)?(?:[ \t]+for[ \t]+[\w./-]+)?[ \t]*[.!]?[ \t]*$",
    re.IGNORECASE | re.MULTILINE)
ROLE_WORD_TEXT = (
    "The owner named this session's role: `%s`. Run `~/.claude/bin/lease take %s` now (and again after each resume). It takes the hat's lease and "
    "prints the paths of the role text and the brief template to read (decision lease; skill project-ops)."
)


def role_word_text(prompt) -> str:
    """The line to print for a prompt with a whole line that declares this session's hat (ROLE_WORD), or "" for any other prompt."""
    found = ROLE_WORD.search(prompt) if isinstance(prompt, str) else None
    if not found:
        return ""
    hat = re.sub(r"[ -]", "-", found.group(1).lower())
    return ROLE_WORD_TEXT % (hat, hat)


def flag_text(payload) -> str:
    """Why this start is flagged, or "" when it is not."""
    import guard  # imported here, inside main's try, so a failed import prints nothing
    if not isinstance(payload, dict) or payload.get("source") != "startup":
        return ""
    if guard.is_cloud():
        return ""
    full = guard.load_full(guard.read_load())
    if full:
        reading = "The machine is full: %s (decision machine-load-brake)." % ", ".join(full)
        return fit_text(LANE_AND_OWNER, [reading])
    return ""


def fit_text(remedy, readings) -> str:
    """The remedy first, then the readings. A broken helper must not silence the message, so it falls back to a plain join."""
    try:
        import hook_text
        return hook_text.fit(remedy, readings, "", "decision machine-load-brake", "additionalContext")
    except Exception:
        return "\n".join([remedy] + list(readings))


def state_folder() -> str:
    from shared_names import STATE_DIR_NAME, config_dir
    return os.path.join(config_dir(), STATE_DIR_NAME, STATE_FOLDER)


def state_path(session_id):
    """The state file of a session, or None for an id that is not a plain name. One file a session, so two sessions that
    start together never overwrite each other's record."""
    if not isinstance(session_id, str) or not re.fullmatch(r"[\w.-]+", session_id) or session_id.startswith("."):
        return None
    return os.path.join(state_folder(), session_id + ".json")


def caller_of(transcript):
    """The id of the session that started the session whose transcript is at path `transcript`, or None. Line 1 of a started
    session's transcript is a `derived-from` record whose source with `via` "launch" holds the caller's id. An owner
    session has no such line, and an unreadable transcript has no caller."""
    if not isinstance(transcript, str) or not transcript:
        return None
    try:
        with open(transcript, "rb") as handle:
            first = json.loads(handle.readline(LINE_ONE_MAX))
    except (OSError, ValueError):
        return None
    if not isinstance(first, dict) or first.get("type") != "derived-from" or not isinstance(first.get("sessions"), list):
        return None
    for source in first["sessions"]:
        if isinstance(source, dict) and source.get("via") == "launch" and isinstance(source.get("id"), str):
            return source["id"]
    return None


def log_unknown(session_id, what):
    """One guard.log line that says what could not be read. An unknown is logged, never taken for clear."""
    import guard_core
    guard_core.record("SessionStart", "noted", "started-model-unknown", "unknown: %s (session %s)" % (what, session_id))


def record_model(payload) -> None:
    """A started session's SessionStart: write its model and its caller to its own state file. An owner session writes
    nothing. Files older than STATE_MAX_AGE are dropped here, so the folder stays small."""
    if payload.get("source") != "startup":
        return
    caller = caller_of(payload.get("transcript_path"))
    path = state_path(payload.get("session_id"))
    if caller is None or path is None:
        return
    model = payload.get("model")
    if not isinstance(model, str) or not model.strip():
        log_unknown(payload.get("session_id"), "the started session's SessionStart carries no model")
        return
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    now = time.time()
    for name in os.listdir(folder):
        old = os.path.join(folder, name)
        try:
            if now - os.path.getmtime(old) > STATE_MAX_AGE:
                os.remove(old)
        except OSError:  # another session pruned it first: this session's record is still written
            import guard_core
            guard_core.record("SessionStart", "noted", "started-model-prune-race",
                              "state file %s was gone when its age was read (session %s)" % (name, payload.get("session_id")))
    write_state(path, {"model": model, "caller": caller})


def content_items(record):
    """The content items of one transcript record that are objects, [] when it holds none."""
    content = (record.get("message") or {}).get("content") if isinstance(record, dict) else None
    return [item for item in content if isinstance(item, dict)] if isinstance(content, list) else []


def start_call_names():
    """The tool names of a call that starts a session: start_session, and the start-lane mod's, whose tool_use holds the
    same `prompt` and `model`."""
    from shared_names import CREATE_SESSION_TOOL, SESSION_STARTS
    return tuple(name for name in SESSION_STARTS if name != CREATE_SESSION_TOOL)


def find_start_call(caller_transcript, started_id, prompt):
    """The caller's start_session tool_use item whose trimmed `prompt` is contained in `prompt` (the started session's first
    prompt, which the host wraps in its own text), or None. Read back from the end of the caller's
    transcript, at most START_CALLS_READ calls. Of calls with the same prompt, one whose result names the started id wins;
    with none such (the result is not written yet) the latest is taken."""
    import override
    names = start_call_names()
    only = re.compile(re.escape(started_id.encode("utf-8")) + b"|" + b"|".join(re.escape(x.encode("ascii")) for x in names))
    results, first, seen = set(), None, 0
    for record in override._records_backward(caller_transcript, only=only):
        for item in content_items(record):
            if item.get("type") == "tool_result" and started_id in json.dumps(item):
                results.add(item.get("tool_use_id"))
            elif item.get("type") == "tool_use" and item.get("name") in names:
                seen += 1
                call = item.get("input") if isinstance(item.get("input"), dict) else {}
                said = call.get("prompt")
                if isinstance(said, str) and said.strip() and said.strip() in prompt:
                    if item.get("id") in results:
                        return item
                    first = first or item
        if seen >= START_CALLS_READ:
            break
    return first


def owner_turn_before(caller_transcript, call_id) -> str:
    """The words of the owner's last typed turn that stands before the tool_use `call_id` in the transcript, "" when none."""
    import override
    passed = False
    for record in override._records_backward(caller_transcript):
        if not passed:
            passed = any(item.get("type") == "tool_use" and item.get("id") == call_id for item in content_items(record))
            continue
        text = override._owner_text(record)
        if text is not None:
            return text
    return ""


def override_lifts(session_id) -> bool:
    """True when the owner's override under the started session's own id is live. It reads through override._take_override,
    the reader a guard uses: a timed override lifts every prompt until it ends, a one-act override lifts one."""
    import override
    return override._take_override(session_id, None, override.now()) == override.LIFTED


def write_state(path, entry) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(entry, handle)
    os.replace(tmp, path)


def mark_delivered(path, entry) -> None:
    """Note in a blocked session's state file that a prompt has reached the session."""
    if not entry.get("delivered"):
        entry["delivered"] = True
        write_state(path, entry)


def awaits_first_prompt(session_id) -> bool:
    """True when the session has a state file and no prompt has reached it. Read before first_prompt_block, which deletes
    the file of a prompt that passes."""
    path = state_path(session_id)
    if path is None or not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8") as handle:
        return not json.load(handle).get("delivered")


def first_prompt_block(payload):
    """The reason to block this prompt, or "". A prompt with no state file returns before any import. The first prompt is
    judged against its own start call. A block keeps the state file, marked, so each later prompt is blocked too until the
    owner's override lifts it. Every other outcome deletes the file."""
    session_id = payload.get("session_id")
    path = state_path(session_id)
    if path is None or not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as handle:
        entry = json.load(handle)
    model, caller = entry.get("model"), entry.get("caller")
    import override
    family = override._family(model)
    if entry.get("blocked"):
        if not override_lifts(session_id):
            return BLOCK_REASON % (family, family)
        mark_delivered(path, entry)
        return ""
    if family not in override.ABOVE_SONNET:
        os.remove(path)
        if family is None:
            log_unknown(session_id, "the model %r names no known family" % (model,))
        return ""
    prompt = payload.get("prompt")
    from swlshiv_precompaction import find_transcript
    caller_transcript = find_transcript(caller)
    call = find_start_call(caller_transcript, session_id, prompt) if caller_transcript and isinstance(prompt, str) else None
    if call is None:
        os.remove(path)
        log_unknown(session_id, "no start_session call of caller %s holds this first prompt, or its transcript is unread" % (caller,))
        return ""
    if override._family(call["input"].get("model")) == family:
        os.remove(path)
        return ""
    import guard
    turn = owner_turn_before(caller_transcript, call.get("id"))
    if guard.owner_names_family({"session_id": caller, "transcript_path": caller_transcript}, family, turn=turn):
        os.remove(path)
        return ""
    # Marked before the lift: a one-act override lifts this prompt only, and a later prompt must still block.
    entry["blocked"] = True
    write_state(path, entry)
    if override_lifts(session_id):
        mark_delivered(path, entry)
        return ""
    return BLOCK_REASON % (family, family)


def fill_text(payload) -> str:
    """The parts the started session's first prompt lacks, or "" (brief_from_step.start_fill). A failed fill, and a step
    that cannot be read, give "" and one stderr line."""
    prompt, cwd = payload.get("prompt"), payload.get("cwd")
    if not isinstance(prompt, str):
        return ""
    try:
        scripts = os.path.join(HERE, "..", "skills", "project-ops", "scripts")
        if scripts not in sys.path:
            sys.path.append(scripts)
        import brief_from_step
        import git_reads
        import question_form  # its root walk
        from shared_names import holds_lane_brief_line
        root = question_form._git_root_of(cwd) if isinstance(cwd, str) and cwd else None
        added, errors = brief_from_step.start_fill(prompt, "", root, hang=git_reads.silence_window(),
                                                   lane=holds_lane_brief_line(prompt))
        for error in errors:
            print("brief fill: " + error, file=sys.stderr)
        return added
    except Exception as error:
        print("brief fill not added: %s: %s" % (type(error).__name__, " ".join(str(error).split())[:100]),
              file=sys.stderr)
        return ""


def context_text(role, prompt, added) -> str:
    """The role line and the fill as one additionalContext value within the hook cap. A cut drops quoted record lines from
    the end, and a line after them names the command that prints the rest. It keeps the role line and the fill's lines
    after the quoted block (role lines and notes), which that command does not print."""
    whole = "\n\n".join(part for part in (role, added) if part)
    if not added:
        return whole
    try:
        import brief_from_step
        import hook_text
        slug, number = brief_from_step.step_and_pr(prompt)
        slug = brief_from_step.step_of(added, slug)
        pointer = "~/.claude/bin/brief %s --role lane" % slug if slug else "pull request #%s on GitHub" % number
        lines = added.split("\n")
        fence = next((line for line in lines if line and set(line) == {"`"}), "")
        end = 1 + max((n for n, line in enumerate(lines) if (line == fence if fence else line.startswith("> "))),
                      default=len(lines) - 1)
        items, tail = lines[:end], lines[end:]
        cut = hook_text.fit(role, items, "\n".join(tail), pointer, "additionalContext", printed=fence + "\n")
        kept = cut.split("\n")
        if fence and cut != "\n".join(part for part in [role] + lines if part) and kept.count(fence) % 2:
            # Close the quoted block ahead of the command line, so the command is not read as quoted data.
            kept.insert(len(kept) - 1 - len(tail), fence)
        return "\n".join(kept)
    except Exception as error:
        print("brief fill not cut: %s: %s" % (type(error).__name__, " ".join(str(error).split())[:100]), file=sys.stderr)
        return whole


def quiet_note_reason(prompt) -> str:
    """The one-line reason to drop `prompt`, or "". It is the app's side-session note, in which every quoted report opens
    with the quiet mark (a report a blocked turn made, HOOK_BLOCK_PREFIX then the mark, counts). Anything else is left
    alone: owner text, an unmarked report, a note of another shape (failed, stopped, waiting), a note that does not
    parse. The app's own Linked-sessions blocks and side-sessions-event frames are not owner text. A string scan: no
    file read, no process."""
    import shared_names as names
    # Imported by name so the rule audit can read the cite in the block reason.
    from shared_names import QUIET_REPORT_REASON
    if not isinstance(prompt, str) or names.SIDE_NOTE_TURN_END not in prompt:
        return ""
    reminder = re.compile(r"<system-reminder>\n(.*?)\n</system-reminder>", re.S)
    event = re.compile(r"<%s>.*?</%s>" % (names.SIDE_SESSIONS_EVENT_NAME, names.SIDE_SESSIONS_EVENT_NAME), re.S)
    rest = event.sub("", reminder.sub("", prompt))
    if rest.strip():
        return ""
    reports = 0
    for block in reminder.findall(prompt):
        if block.startswith(names.SIDE_NOTE_APP_LEADS):
            continue
        head, lead, tail = block.partition(names.SIDE_NOTE_REPORT_LEAD)
        # The whole block must be the app's own sentence from end to end: an extra sentence (waiting, stopped) before or
        # after the report, or a second report, makes it a note this hook does not know, and it passes.
        if not (lead and re.fullmatch(r'The session ".*" you started \([^)]*\)%s%s%s'
                % (re.escape(names.SIDE_NOTE_TURN_END), names.SIDE_NOTE_HEAD_SUFFIX_RE, names.SIDE_NOTE_HEAD_END_RE), head)):
            return ""
        quoted = tail.lstrip()
        cut = quoted.rfind('"' + names.SIDE_NOTE_REPORT_TRAIL)
        if not quoted.startswith('"') or cut < 1:
            return ""
        if not re.fullmatch(names.SIDE_NOTE_TRAILER_RE, quoted[cut + 1:]):
            return ""
        report = quoted[1:cut].replace(names.SIDE_NOTE_BREAK, "\n").strip()
        blocked = report.startswith(names.HOOK_BLOCK_PREFIX)
        if blocked:
            report = report[len(names.HOOK_BLOCK_PREFIX):].strip()
        if not report.startswith(names.QUIET_REPORT_MARK):
            return ""
        # A note for a child's own blocked prompt quotes the hook's reason line, then the whole prompt over many lines.
        own_prompt = blocked and "\n" in report and report.split("\n", 1)[0].strip() == QUIET_REPORT_REASON
        if "\n" in report and not own_prompt:
            return ""
        # That prompt may itself hold a note, whose quotes the app makes single. Any other further report lead is a second report.
        after = next((line.strip() for line in report.split("\n")[1:] if line.strip()), "")
        nested = quoted.split(names.SIDE_NOTE_REPORT_LEAD)[1:]
        if nested and not (own_prompt and after.startswith("Original prompt:") and all(part.startswith("'") for part in nested)):
            return ""
        reports += 1
    return QUIET_REPORT_REASON if reports else ""


def main() -> int:
    try:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        payload = json.loads(sys.stdin.read())
        if not isinstance(payload, dict):
            return 0
        if payload.get("hook_event_name") == "UserPromptSubmit":
            first = awaits_first_prompt(payload.get("session_id"))
            reason = first_prompt_block(payload)
            if reason:
                print(json.dumps({"decision": "block", "reason": reason}))
                return 0
            quiet = quiet_note_reason(payload.get("prompt"))
            if quiet:
                print(json.dumps({"decision": "block", "reason": quiet, "suppressOriginalPrompt": True}))
                return 0
            prompt = payload.get("prompt")
            text = context_text(role_word_text(prompt), prompt, fill_text(payload) if first else "")
            if text:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))
            return 0
        try:
            record_model(payload)
        except Exception:  # a failed record must not silence the load flag
            pass
        text = flag_text(payload)
        if text:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
